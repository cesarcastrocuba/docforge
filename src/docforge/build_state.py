"""Records which sources each compiled artifact was built from, in <output_dir>/.build.json."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import unquote, urlsplit

from docforge.ingest.extractors import compute_file_sha256

BUILD_RECORD_NAME = ".build.json"
ARTIFACT_FORMATS = ("docx", "pdf")


def load_build_record(output_dir: Path) -> Dict[str, Any]:
    """Read the build record, treating a missing or corrupt file as empty."""
    try:
        record = json.loads((output_dir / BUILD_RECORD_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def _template_reference(template_path: Path, root: Optional[Path]) -> str:
    """Store a template path that resolves the same way from any project subdirectory."""
    if root is None:
        return str(template_path)
    try:
        return template_path.resolve().relative_to(Path(root).resolve()).as_posix()
    except (OSError, ValueError):
        return str(template_path.resolve())



def _input_hashes(draft_file: Path, root: Path) -> Dict[str, Optional[str]]:
    """Snapshot local render inputs without changing or fetching any resource."""
    from lxml import html

    from docforge.profiles import resolve_base_docx, resolve_base_pptx
    from docforge.renderers.base import markdown_to_html, parse_draft_markdown

    ir = parse_draft_markdown(draft_file, root=root)
    profile = ir.profile
    paths = {root / "profiles" / f"{profile.name}{suffix}" for suffix in (".yaml", ".yml")}
    from docforge.design import DIRECTORY, resolve_brand_path
    paths.add(root / "resources/brand/tokens.json")
    paths.add(DIRECTORY / "tokens.json")
    selected_brand = resolve_brand_path(ir.frontmatter, root, draft_file)
    if selected_brand is not None:
        paths.add(selected_brand.resolve())
    body = html.fragment_fromstring(
        markdown_to_html(
            ir.markdown_content,
            diagram_style=ir.frontmatter.diagram_style,
            icon_theme=ir.frontmatter.icon_theme,
        ),
        create_parent="div",
    )
    for node in body.xpath(".//img[@src]"):
        reference = urlsplit(node.get("src"))
        if reference.scheme or reference.netloc:
            continue
        path = (draft_file.parent / unquote(reference.path)).resolve()
        # The renderers forbid external images; never inspect them for bookkeeping.
        if path.is_relative_to(root):
            paths.add(path)
    from docforge.data import data_files

    for path in data_files(draft_file, ir.frontmatter):
        if path.is_relative_to(root):
            paths.add(path)
    from docforge.sources import source_inputs

    for path in source_inputs(draft_file, ir.frontmatter, root):
        if path.is_relative_to(root):
            paths.add(path)
    for configured, resolver in ((profile.base_docx, resolve_base_docx), (profile.base_pptx, resolve_base_pptx)):
        if configured:
            paths.add(resolver(configured, root) or (root / configured).resolve())
    return {
        Path(os.path.relpath(path, root)).as_posix(): compute_file_sha256(path) if path.is_file() else None
        for path in sorted(paths)
    }


def _changed_inputs(entry: Dict[str, Any], root: Path) -> List[str]:
    """Old records without input hashes keep their previous freshness semantics."""
    changes = []
    for reference, expected in entry.get("input_sha256", {}).items():
        path = root / reference
        current = compute_file_sha256(path) if path.is_file() else None
        if current != expected:
            state = "changed" if current is not None else "disappeared"
            changes.append(f"{reference} ({state})")
    return changes


def record_build(
    draft_file: Path,
    output_dir: Path,
    formats: Iterable[str],
    template_path: Optional[Path],
    root: Optional[Path] = None,
) -> None:
    """Store the source hashes of freshly built formats, keeping those of the others."""
    record = load_build_record(output_dir)
    artifacts = record.setdefault(draft_file.stem, {})
    draft_hash = compute_file_sha256(draft_file)
    from docforge.project import find_project_root

    input_root = Path(root or find_project_root(draft_file.parent) or draft_file.parent).resolve()
    inputs = _input_hashes(draft_file, input_root)
    for fmt in formats:
        entry: Dict[str, Any] = {"draft_sha256": draft_hash, "input_sha256": inputs}
        if fmt == "txt":
            entry["artifact_sha256"] = compute_file_sha256(output_dir / f"{draft_file.stem}.txt")
        # A DOCX is built from the profile's styles; the other formats depend on a template.
        if fmt in ("pdf", "pptx") and template_path is not None:
            entry["template_path"] = _template_reference(template_path, root)
            entry["template_sha256"] = compute_file_sha256(template_path)
        artifacts[fmt] = entry
    (output_dir / BUILD_RECORD_NAME).write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def artifact_problems(
    draft_file: Path, output_dir: Path, root: Optional[Path] = None,
    formats: Iterable[str] = ARTIFACT_FORMATS,
) -> List[Dict[str, str]]:
    """List artifacts that are missing or no longer match their sources."""
    stem = draft_file.stem
    artifacts = load_build_record(output_dir).get(stem, {})
    draft_hash = compute_file_sha256(draft_file)
    rebuild = f"Run 'docforge build' on {draft_file}."
    problems: List[Dict[str, str]] = []

    for fmt in formats:
        name = f"{stem}.{fmt}"
        entry = artifacts.get(fmt)
        reason = None
        rule = "stale_artifact"
        if not (output_dir / name).exists():
            rule = "missing_artifact"
            reason = "does not exist"
        elif entry is None:
            reason = "has no build record"
        elif entry.get("draft_sha256") != draft_hash:
            reason = f"is older than {draft_file.name}"
        elif fmt == "txt" and entry.get("artifact_sha256") != compute_file_sha256(output_dir / name):
            reason = "does not match its recorded text export"
        elif entry.get("template_path"):
            template = Path(entry["template_path"])
            if not template.is_absolute():
                template = (Path(root) if root is not None else Path.cwd()) / template
            if not template.is_file():
                reason = f"was built with a template that is no longer available ({template})"
            elif compute_file_sha256(template) != entry.get("template_sha256"):
                reason = f"is older than its template ({template})"
        if reason is None:
            from docforge.project import find_project_root

            input_root = Path(root or find_project_root(draft_file.parent) or draft_file.parent).resolve()
            changes = _changed_inputs(entry, input_root)
            if changes:
                reason = "has stale inputs: " + ", ".join(changes)
        if reason:
            problems.append({"rule": rule, "message": f"{name} {reason}. {rebuild}"})
    return problems


def clear_previews(output_dir: Path, stem: str) -> None:
    """Remove page previews, which no longer describe the document once it changes."""
    for pattern in (f"{stem}_page-*.png", f"{stem}_slide-*.png", f"{stem}-*.png"):
        for png in (output_dir / "previews").glob(pattern):
            png.unlink()
