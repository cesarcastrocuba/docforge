"""Release provenance manifest generation and verification for DocForge."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlsplit

import pypdf

from docforge.diagrams.model import find_diagram_blocks
from docforge.data import data_files
from docforge.design import resolve_brand_path
from docforge.ingest.extractors import compute_file_sha256
from docforge.models.document import DocumentIR
from docforge.profiles import profile_for, resolve_base_docx, resolve_base_pptx
from docforge.project import find_project_root
from docforge.renderers.base import parse_draft_markdown, resolve_template
from docforge.renderers.package_meta import app_page_count, read_package, set_app_pages
from docforge.renderers.registry import RendererRegistry
from docforge.validate.prose import find_offer


def get_docforge_version() -> str:
    """Return installed docforge version or fallback."""
    try:
        from importlib.metadata import version

        return version("docforge")
    except Exception:
        return "0.1.0"


def get_git_commit(cwd: Optional[Path] = None) -> Optional[str]:
    """Return HEAD commit hash if inside a git repository, else None."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0:
            commit = res.stdout.strip()
            return commit if commit else None
    except Exception:
        pass
    return None


def collect_inputs(draft_path: Path, ir: Optional[DocumentIR] = None) -> Dict[Path, str]:
    """Collect every file the build read as paths relative to project root with their SHA-256."""
    root = find_project_root(draft_path.parent) or draft_path.parent
    root = root.resolve()
    if ir is None:
        ir = parse_draft_markdown(draft_path, root=root)

    inputs: Dict[Path, str] = {}

    def to_rel(p: Path) -> Path:
        try:
            return p.resolve().relative_to(root)
        except (ValueError, OSError):
            return Path(p.name)

    def add_input(p: Optional[Path]) -> None:
        if p is not None and p.is_file():
            rel = to_rel(p)
            if rel not in inputs:
                inputs[rel] = compute_file_sha256(p)

    # 1. The draft itself
    add_input(draft_path)

    # 2. Local images referenced in markdown content
    for match in re.finditer(r"!\[.*?\]\(([^)]+)\)", ir.markdown_content):
        ref = match.group(1).strip().split()[0].strip("\"'")
        if not (ref.startswith(("http://", "https://", "ftp://", "data:")) or ref.startswith("//")):
            candidate = (draft_path.parent / unquote(urlsplit(ref).path)).resolve()
            add_input(candidate)

    for match in re.finditer(r'<img\b[^>]*src=["\']([^"\']+)["\']', ir.markdown_content, re.IGNORECASE):
        ref = match.group(1).strip()
        if not (ref.startswith(("http://", "https://", "ftp://", "data:")) or ref.startswith("//")):
            candidate = (draft_path.parent / unquote(urlsplit(ref).path)).resolve()
            add_input(candidate)

    # 3. Diagram import files referenced
    for block in find_diagram_blocks(ir.markdown_content):
        for line in block.source.splitlines():
            line = line.strip()
            if line.startswith(("import:", "from:", "file:")):
                ref = line.split(":", 1)[1].strip().strip("\"'")
                add_input((draft_path.parent / ref).resolve())

    for match in re.finditer(r'[\'"]?([^\s\'"<>()\n]+\.(?:mmd|mermaid|d2))[\'"]?', ir.markdown_content):
        ref = match.group(1).strip()
        add_input((draft_path.parent / ref).resolve())

    # 4. Profile checks: offer.md and profile.md
    profile = ir.profile or profile_for(ir)
    if profile.checks.evidence:
        from docforge.packs import PackError, application_layout

        try:
            main, resources = application_layout(root)
        except PackError:
            main, resources = None, None
        if resources is not None:
            add_input(root / resources / "profile.md")
        if ir.frontmatter.doc_type != main:
            add_input(root / "resources" / ir.frontmatter.doc_type / "profile.md")

    if profile.checks.ats or profile.checks.evidence:
        offer = find_offer(draft_path)
        add_input(offer)

    # 5. Base DOCX / PPTX templates
    if profile.base_docx:
        p = resolve_base_docx(profile.base_docx, root)
        add_input(p or (root / profile.base_docx).resolve())
    if profile.base_pptx:
        p = resolve_base_pptx(profile.base_pptx, root)
        add_input(p or (root / profile.base_pptx).resolve())

    # 6. Template files the project owns. A pack template lives outside the
    # project and cannot be recorded as a releasable input, like before the move.
    try:
        tpl = resolve_template(ir.frontmatter, root / "templates", root)
        if tpl.resolve().is_relative_to(root):
            add_input(tpl)
    except Exception:
        pass

    # 7. Project profile YAML if present
    for suffix in (".yaml", ".yml"):
        add_input(root / "profiles" / f"{profile.name}{suffix}")

    # 8. The brand: the selected tokens file (frontmatter, then project), if any
    try:
        add_input(resolve_brand_path(ir.frontmatter, root, draft_path))
    except (OSError, ValueError):
        pass

    # 9. Data files bound into the draft (frontmatter ``data``)
    for path in data_files(draft_path, ir.frontmatter):
        add_input(path)

    # 10. The import record of a draft made by ``docforge import`` (R12)
    imported = draft_path.parent / "provenance.yaml"
    if imported.is_file():
        add_input(imported)

    # 11. Source registry, retired list and local source copies
    from docforge.sources import source_inputs

    for path in source_inputs(draft_path, ir.frontmatter, root):
        add_input(path)

    return inputs


def release_assets(draft_path: Path, ir: Optional[DocumentIR] = None) -> List[Path]:
    """Inputs that live beside the draft (images, diagram imports, data files),
    relative to the draft's folder.

    A release keeps a copy of each at the same relative path, so the published
    draft can be rebuilt from its own folder by ``docforge verify``.
    """
    root = (find_project_root(draft_path.parent) or draft_path.parent).resolve()
    folder = draft_path.resolve().parent
    # The offer is checked, not rendered, so a rebuild does not need it.
    skipped = {draft_path.resolve()}
    offer = find_offer(draft_path)
    if offer is not None:
        skipped.add(Path(offer).resolve())
    assets = []
    for relative in collect_inputs(draft_path, ir):
        path = (root / relative).resolve()
        if path not in skipped and path.is_relative_to(folder):
            assets.append(path.relative_to(folder))
    return sorted(assets)


def build_provenance_manifest(
    release_dir: Path,
    draft_path: Path,
    ir: DocumentIR,
    root: Optional[Path] = None,
    published_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Construct schema 1 provenance manifest dictionary."""
    root = root or find_project_root(draft_path.parent) or draft_path.parent
    root = root.resolve()
    profile = ir.profile or profile_for(ir)

    if hasattr(profile, "spec") and hasattr(profile.spec, "model_dump"):
        spec_dict = profile.spec.model_dump(mode="json")
        spec_dict["_profile_name"] = profile.name
        profile_dump = json.dumps(spec_dict, sort_keys=True).encode("utf-8")
    elif hasattr(profile, "model_dump"):
        profile_dump = json.dumps(profile.model_dump(mode="json"), sort_keys=True).encode("utf-8")
    else:
        profile_dump = json.dumps({"name": profile.name}, sort_keys=True).encode("utf-8")
    profile_sha256 = hashlib.sha256(profile_dump).hexdigest()

    template_dir = root / "templates"
    template_files: Dict[str, str] = {}
    try:
        tpl_path = resolve_template(ir.frontmatter, template_dir, root)
        if tpl_path.is_file() and tpl_path.resolve().is_relative_to(root):
            rel_tpl = tpl_path.resolve().relative_to(root).as_posix()
            template_files[rel_tpl] = compute_file_sha256(tpl_path)
    except Exception:
        pass

    input_records = collect_inputs(draft_path, ir)
    inputs_dict = {
        (p.as_posix() if hasattr(p, "as_posix") else str(p)): sha
        for p, sha in sorted(input_records.items(), key=lambda x: str(x[0]))
    }

    outputs: Dict[str, Dict[str, Any]] = {}
    # Copies of the draft's own inputs are sources, not outputs.
    assets = {path.as_posix() for path in release_assets(draft_path, ir)}
    for p in sorted(release_dir.iterdir()):
        if p.name in (draft_path.name, "draft.md", "release.json", "manifest.json") or p.name in assets:
            continue
        if p.is_file():
            outputs[p.name] = {
                "sha256": compute_file_sha256(p),
                "bytes": p.stat().st_size,
            }
    # Clean copies for sending live in share/; they are outputs too.
    share_dir = release_dir / "share"
    if share_dir.is_dir():
        for p in sorted(share_dir.rglob("*")):
            if p.is_file():
                relative = p.relative_to(release_dir).as_posix()
                outputs[relative] = {
                    "sha256": compute_file_sha256(p),
                    "bytes": p.stat().st_size,
                }

    published_at_str = published_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    from docforge.diagrams.icons import icons_used

    icon_records = [
        {
            "id": icon.id,
            "pack": icon.pack,
            "release": icon.release,
            "sha256": icon.sha256,
        }
        for icon in icons_used(
            ir.markdown_content, icon_theme=ir.frontmatter.icon_theme
        )
    ]

    return {
        "schema": 1,
        "docforge": {
            "version": get_docforge_version(),
            "git_commit": get_git_commit(root),
        },
        "python": platform.python_version(),
        "published_at": published_at_str,
        "profile": {
            "name": profile.name,
            "sha256": profile_sha256,
        },
        "template": {
            "name": ir.frontmatter.template,
            "files": template_files,
        },
        "icons": icon_records,
        "inputs": inputs_dict,
        "outputs": outputs,
    }


def write_release_manifest(
    release_dir: Path,
    draft_path: Path,
    ir: DocumentIR,
    root: Optional[Path] = None,
    published_at: Optional[str] = None,
) -> Path:
    """Generate and write manifest.json next to published files."""
    manifest = build_provenance_manifest(
        release_dir, draft_path, ir, root=root, published_at=published_at
    )
    manifest_path = release_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest_path


CHECKSUM_NAME = "SHA256SUMS.txt"
_CHECKSUM_LINE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+)$")


def write_sha256sums(release_dir: Path) -> Path:
    """Write the sha256sum-format checksums of every release file except the list itself."""
    release_dir = Path(release_dir)
    files = sorted(
        (
            path
            for path in release_dir.rglob("*")
            if path.is_file() and path.name != CHECKSUM_NAME
        ),
        key=lambda path: path.relative_to(release_dir).as_posix(),
    )
    lines = [
        f"{compute_file_sha256(path)}  {path.relative_to(release_dir).as_posix()}"
        for path in files
    ]
    target = release_dir / CHECKSUM_NAME
    target.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return target


def verify_sha256sums(release_dir: Path) -> List["ArtifactVerification"]:
    """Check SHA256SUMS.txt; an absent file means a legacy release and is skipped."""
    release_dir = Path(release_dir)
    checksum_path = release_dir / CHECKSUM_NAME
    if not checksum_path.is_file():
        return []
    try:
        lines = checksum_path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        return [
            ArtifactVerification(
                name=CHECKSUM_NAME,
                status="different",
                details=f"cannot read checksum file: {error}",
            )
        ]

    results: List[ArtifactVerification] = []
    listed: set[str] = set()
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        match = _CHECKSUM_LINE.match(line)
        if match is None:
            results.append(
                ArtifactVerification(
                    name=CHECKSUM_NAME,
                    status="different",
                    details=f"malformed checksum line {number}",
                )
            )
            continue
        expected, relative = match.group(1).lower(), match.group(2).strip()
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            results.append(
                ArtifactVerification(
                    name=relative,
                    status="different",
                    details="invalid path in SHA256SUMS.txt",
                )
            )
            continue
        if relative in listed:
            results.append(
                ArtifactVerification(
                    name=relative,
                    status="different",
                    details="duplicate entry in SHA256SUMS.txt",
                )
            )
            continue
        listed.add(relative)
        candidate = release_dir / path
        if not candidate.is_file():
            results.append(ArtifactVerification(name=relative, status="missing", details="file is missing"))
        elif compute_file_sha256(candidate) != expected:
            results.append(
                ArtifactVerification(name=relative, status="different", details="checksum mismatch")
            )
        else:
            results.append(ArtifactVerification(name=relative, status="identical"))

    for path in release_dir.rglob("*"):
        if not path.is_file() or path.name == CHECKSUM_NAME:
            continue
        relative = path.relative_to(release_dir).as_posix()
        if relative not in listed:
            results.append(
                ArtifactVerification(
                    name=relative,
                    status="different",
                    details="file is not listed in SHA256SUMS.txt",
                )
            )
    return results


def compare_pdf_content(pdf1: Path, pdf2: Path) -> bool:
    """Compare two PDFs by extracted text and page count."""
    try:
        r1 = pypdf.PdfReader(str(pdf1))
        r2 = pypdf.PdfReader(str(pdf2))
        if len(r1.pages) != len(r2.pages):
            return False
        for page1, page2 in zip(r1.pages, r2.pages):
            t1 = (page1.extract_text() or "").strip()
            t2 = (page2.extract_text() or "").strip()
            if t1 != t2:
                return False
        return True
    except Exception:
        return False


@dataclass
class ArtifactVerification:
    name: str
    status: str  # "identical" | "equivalent" | "different"
    details: Optional[str] = None


@dataclass
class InputVerification:
    path: str
    status: str  # "ok" | "changed" | "missing"


@dataclass
class VerificationResult:
    has_manifest: bool
    release_dir: Path
    inputs: List[InputVerification] = field(default_factory=list)
    icons: List[InputVerification] = field(default_factory=list)
    artifacts: List[ArtifactVerification] = field(default_factory=list)
    checksums: List[ArtifactVerification] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        if not self.has_manifest:
            return True
        return all(a.status in ("identical", "equivalent") for a in self.artifacts) and all(
            check.status in ("identical", "equivalent", "ok") for check in self.checksums
        )


def verify_release(release_dir: Path, root: Optional[Path] = None) -> VerificationResult:
    """Rebuild a release in a temporary directory and verify against manifest.json.

    Never modifies release_dir or published/.
    """
    manifest_path = release_dir / "manifest.json"
    if not manifest_path.is_file():
        return VerificationResult(has_manifest=False, release_dir=release_dir)

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return VerificationResult(has_manifest=False, release_dir=release_dir)

    root = root or find_project_root(release_dir) or release_dir.parent
    root = root.resolve()
    checksums = verify_sha256sums(release_dir)

    # 1. Compare inputs
    input_results: List[InputVerification] = []
    recorded_inputs: Dict[str, str] = manifest.get("inputs", {})
    for rel_path, recorded_sha in recorded_inputs.items():
        candidate = root / rel_path
        if not candidate.is_file():
            input_results.append(InputVerification(path=rel_path, status="missing"))
        elif compute_file_sha256(candidate) != recorded_sha:
            input_results.append(InputVerification(path=rel_path, status="changed"))
        else:
            input_results.append(InputVerification(path=rel_path, status="ok"))

    # 1b. Compare the icon releases recorded in the manifest against the cache.
    from docforge.diagrams.icons import resolve_icon

    icon_results: List[InputVerification] = []
    for record in manifest.get("icons", []) or []:
        icon_id = str(record.get("id", ""))
        release = str(record.get("release", ""))
        label = f"{icon_id}@{release}"
        resolved = resolve_icon(icon_id, {record.get("pack", ""): release})
        if resolved is None:
            icon_results.append(InputVerification(path=label, status="missing"))
        elif resolved.sha256 != record.get("sha256"):
            icon_results.append(InputVerification(path=label, status="changed"))
        else:
            icon_results.append(InputVerification(path=label, status="ok"))

    # 2. Rebuild in a temporary directory
    draft_file = release_dir / "draft.md"
    if not draft_file.is_file():
        # Look for any .md file
        md_files = [p for p in release_dir.glob("*.md") if p.name != "README.md"]
        if md_files:
            draft_file = md_files[0]
        else:
            return VerificationResult(
                has_manifest=True,
                release_dir=release_dir,
                inputs=input_results,
                artifacts=[
                    ArtifactVerification(
                        name="draft.md", status="different", details="draft file missing in release"
                    )
                ],
                checksums=checksums,
            )

    ir = parse_draft_markdown(draft_file, root=root)
    template_dir = root / "templates"
    registry = RendererRegistry()

    artifact_results: List[ArtifactVerification] = []
    recorded_outputs: Dict[str, Dict[str, Any]] = manifest.get("outputs", {})

    with tempfile.TemporaryDirectory() as temp_dir_str:
        temp_dir = Path(temp_dir_str)
        for artifact_name, meta in recorded_outputs.items():
            published_art = release_dir / artifact_name
            if not published_art.is_file():
                artifact_results.append(
                    ArtifactVerification(
                        name=artifact_name,
                        status="different",
                        details="missing from published release directory",
                    )
                )
                continue

            # Check if published artifact has been tampered with compared to manifest sha256
            expected_sha = meta.get("sha256")
            if expected_sha and compute_file_sha256(published_art) != expected_sha:
                artifact_results.append(
                    ArtifactVerification(
                        name=artifact_name,
                        status="different",
                        details="published artifact hash does not match manifest",
                    )
                )
                continue

            # A clean share copy is not reproducible from the draft alone (notes
            # and comments are gone by design); its checksum is the record.
            if artifact_name.startswith("share/"):
                artifact_results.append(
                    ArtifactVerification(
                        name=artifact_name,
                        status="identical",
                        details="clean share copy; verified by checksum",
                    )
                )
                continue

            # Determine format
            fmt = artifact_name.rsplit(".", 1)[-1].lower()
            temp_output = temp_dir / artifact_name
            try:
                renderer = registry.get(fmt)
                res = renderer.render(ir, temp_output, template_dir)
                if not res.success or not temp_output.is_file():
                    artifact_results.append(
                        ArtifactVerification(
                            name=artifact_name,
                            status="different",
                            details=f"rebuild failed: {res.error_message}",
                        )
                    )
                    continue
                if fmt == "docx":
                    # A build writes the page count measured from its PDF.
                    sibling = release_dir / Path(artifact_name).with_suffix(".pdf").name
                    recorded_pages = app_page_count(read_package(published_art))
                    if recorded_pages is not None and sibling.is_file():
                        try:
                            set_app_pages(
                                temp_output,
                                kind="docx",
                                page_count=len(pypdf.PdfReader(str(sibling)).pages),
                            )
                        except Exception:  # A missing page count must not fail verification.
                            pass
            except Exception as e:
                artifact_results.append(
                    ArtifactVerification(
                        name=artifact_name,
                        status="different",
                        details=f"rebuild exception: {e}",
                    )
                )
                continue

            # Compare rebuilt vs published
            if temp_output.read_bytes() == published_art.read_bytes():
                artifact_results.append(ArtifactVerification(name=artifact_name, status="identical"))
            elif fmt == "pdf":
                if compare_pdf_content(temp_output, published_art):
                    artifact_results.append(
                        ArtifactVerification(
                            name=artifact_name,
                            status="equivalent",
                            details="PDF content and page count match",
                        )
                    )
                else:
                    artifact_results.append(
                        ArtifactVerification(
                            name=artifact_name,
                            status="different",
                            details="PDF text content or page count differed",
                        )
                    )
            else:
                artifact_results.append(
                    ArtifactVerification(
                        name=artifact_name,
                        status="different",
                        details="bytes differed",
                    )
                )

    return VerificationResult(
        has_manifest=True,
        release_dir=release_dir,
        inputs=input_results,
        icons=icon_results,
        artifacts=artifact_results,
        checksums=checksums,
    )
