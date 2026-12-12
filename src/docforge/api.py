"""Silent Python interface to DocForge's deterministic operations.

Paths in public results are relative to the detected project (or the current
working directory outside a project). Validation findings are results; operational failures
raise :class:`DocforgeError`. No CLI or terminal renderer is imported here.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
from collections import Counter
from contextlib import redirect_stdout
from functools import wraps
from pathlib import Path
from typing import Any, Literal

from diagramforge import (
    DiagramError,
    build_scene,
    check_diagram_source,
    diagram_to_yaml,
    draft_diagram_style,
    draft_icon_theme,
    find_diagram_blocks,
    import_file,
    parse_diagram,
    place_diagram,
    scene_to_svg,
)
from diagramforge.page import (
    fit_diagram,
    page_geometry_for_template,
    resolve_orientation,
)
from pydantic import BaseModel, Field, PrivateAttr

from docforge.build_state import artifact_problems, clear_previews, record_build
from docforge.design import TokenError, resolve_tokens, using_tokens
from docforge.doctor import check_environment
from docforge.functions import (
    check_slug,
    load_applications,
    match_requirements,
    prepare_interview,
    published_diff,
    track_application,
)
from docforge.models.document import ValidationIssue, ValidationReport
from docforge.packs import application_doc_types, pack_hook
from docforge.profiles import resolve_base_pptx
from docforge.project import find_project_root, require_project_root
from docforge.provenance import verify_release
from docforge.publish.manager import ReleaseManager, existing_versions, latest_release
from docforge.renderers.base import (
    document_author,
    document_display_title,
    draft_date,
    final_output_stem,
    parse_draft_markdown,
    resolve_template,
)
from docforge.renderers.package_meta import set_app_pages
from docforge.renderers.registry import RendererRegistry
from docforge.scaffold import validate_slug
from docforge.sources import (
    CitationChecker,
    check_source_files,
    citation_usage,
    load_registry,
    load_registry_for_ir,
)
from docforge.validate.ats import ATSValidator
from docforge.validate.checker import DocumentValidator
from docforge.validate.lint import StyleLinter


class Problem(BaseModel):
    code: str
    severity: Literal["error", "warning", "info"]
    message: str
    file: str | None = None
    line: int | None = None
    # Element, frame and relation ids the problem names, for machine consumers.
    ids: list[str] = Field(default_factory=list)


class Result(BaseModel):
    command: str
    ok: bool
    data: dict = Field(default_factory=dict)
    problems: list[Problem] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    # Original typed facts for the human CLI renderer; never serialized.
    _context: dict = PrivateAttr(default_factory=dict)

    @property
    def context(self) -> dict:
        """Typed operation facts used by the human presentation layer."""
        return self._context


class DocforgeError(Exception):
    """An operational failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def operation(function):
    """Keep third-party stdout out of callers and normalize operational errors."""

    @wraps(function)
    def call(*args, **kwargs):
        # Plugins may print while loading or rendering. This buffer is local to
        # the call and discarded; diagnostics we control are structured problems.
        with redirect_stdout(io.StringIO()):
            try:
                return function(*args, **kwargs)
            except DocforgeError:
                raise
            except (
                Exception
            ) as error:  # The public boundary normalizes operational failures.
                raise DocforgeError(
                    f"{function.__name__}_failed", str(error)
                ) from error

    return call


def relative_path(path: Path | str, root: Path | None) -> str:
    return Path(
        os.path.relpath(Path(path).resolve(), (root or Path.cwd()).resolve())
    ).as_posix()


def target_files(target: Path | str) -> tuple[Path, Path, Path | None]:
    path = Path(target)
    draft = path / "draft.md" if path.is_dir() else path
    return draft, draft.parent, find_project_root(draft.parent) or find_project_root()


def problem_code(name: str) -> str:
    """Preserve rule IDs, deriving snake_case only for legacy check labels."""
    return (
        re.sub(
            r"[^a-z0-9]+", "_", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()
        ).strip("_")
        or "validation"
    )


def validation_problems(report: ValidationReport, root: Path | None) -> list[Problem]:
    problems = []
    for issue in report.issues:
        details = issue.details or {}
        file = details.get("file") or details.get("path") or report.target_path
        problems.append(
            Problem(
                code=problem_code(issue.rule),
                severity=issue.level,  # type: ignore[arg-type]  # error, warning or info
                message=issue.message,
                file=relative_path(file, root),
                line=details.get("line"),
                ids=list(details.get("ids") or ()),
            )
        )
    return problems


def diagram_problem(
    problem, file: Path, root: Path | None, line: int | None = None
) -> Problem:
    return Problem(
        code=problem.rule,
        severity=problem.severity,
        message=problem.message,
        file=relative_path(file, root),
        line=line,
        ids=list(getattr(problem, "ids", ()) or ()),
    )


def result(
    command: str, *, data=None, problems=None, artifacts=None, **context
) -> Result:
    found = problems or []
    value = Result(
        command=command,
        ok=not any(p.severity == "error" for p in found),
        data=data or {},
        problems=found,
        artifacts=artifacts or [],
    )
    value.context.update(context)
    return value


@operation
def build(
    target: Path | str,
    formats: list[str] | str | None = None,
    *,
    template_dir: Path | str | None = None,
    diagrams: str = "svg",
    notes: bool = True,
) -> Result:
    from docforge.renderers.text_exports import DIAGRAM_MODES

    if diagrams not in DIAGRAM_MODES:
        raise DocforgeError(
            "export_diagrams", f"--diagrams must be one of {', '.join(DIAGRAM_MODES)}"
        )
    draft, directory, root = target_files(target)
    if not draft.is_file():
        raise DocforgeError("draft_not_found", f"Draft markdown not found at {draft}")
    ir = parse_draft_markdown(draft, root=root)
    if isinstance(formats, str) and formats:
        formats = [f.strip().lower() for f in formats.split(",") if f.strip()]
    elif formats is None or formats == "":
        formats = list(ir.profile.default_formats)
    else:
        formats = list(formats)
    if template_dir is None:
        if root is None:
            raise DocforgeError(
                "project_not_found",
                "Could not locate a DocForge project root to find the default templates. Run this command inside the project or pass --templates.",
            )
        template_dir = root / "templates"
    template_dir = Path(template_dir)
    registry = RendererRegistry()
    registry.configure_exports(diagrams=diagrams, notes=notes)
    problems = [
        Problem(code="plugin_warning", severity="warning", message=w)
        for w in registry.warnings
    ]
    for fmt in formats:
        registry.get(fmt)
    template = (
        resolve_base_pptx(ir.profile.base_pptx, root)
        if "pptx" in ir.profile.default_formats
        else resolve_template(ir.frontmatter, template_dir, root)
        if "pdf" in formats
        else None
    )
    rendered = registry.render_all(
        ir=ir,
        formats=formats,
        output_dir=directory,
        base_stem=draft.stem,
        template_dir=template_dir,
    )
    for item in rendered:
        problems.extend(
            Problem(
                code="render_warning",
                severity="warning",
                message=w,
                file=relative_path(draft, root),
            )
            for w in item.warnings
        )
        if not item.success:
            problems.append(
                Problem(
                    code="render_failed",
                    severity="error",
                    message=item.error_message or f"{item.format} rendering failed",
                    file=relative_path(draft, root),
                )
            )
    # The page count a DOCX reports comes from the PDF built in the same run.
    pdf_pages = next(
        (r.page_count for r in rendered if r.format == "pdf" and r.page_count), None
    )
    docx_output = next(
        (r.output_path for r in rendered if r.format == "docx" and r.success), None
    )
    if pdf_pages and docx_output is not None and docx_output.is_file():
        set_app_pages(docx_output, kind="docx", page_count=pdf_pages)
    clear_previews(directory, draft.stem)
    record_build(
        draft, directory, [r.format for r in rendered if r.success], template, root=root
    )
    return result(
        "build",
        data={
            "formats": formats,
            "pages": {
                r.format: r.page_count for r in rendered if r.page_count is not None
            },
        },
        problems=problems,
        artifacts=[relative_path(r.output_path, root) for r in rendered if r.success]
        + [relative_path(directory / ".build.json", root)],
        ir=ir,
        rendered=rendered,
        root=root,
        draft=draft,
    )


@operation
def validate(target: Path | str, *, generate_previews: bool = True) -> Result:
    draft, directory, root = target_files(target)
    report = DocumentValidator().validate_package(
        draft, output_dir=directory, root=root, generate_previews=generate_previews
    )
    from docforge.importing import read_provenance
    from docforge.models.document import ValidationIssue

    # R12: where the draft's imported parts came from.
    for record in read_provenance(draft.parent):
        added: Any = record.get("added_sections") or []
        sections: Any = record.get("sections") or []
        report.issues.append(ValidationIssue(
            level="info",
            rule="import_provenance",
            message=(
                f"imported from {record.get('source')} ({record.get('format')}, "
                f"{record.get('imported_on')}): {len(sections)} section(s)"
                + (f"; added to fill: {', '.join(added)}" if added else "")
            ),
        ))
    checks = ["markdown_syntax"]
    # A syntax failure returns before the remaining gates run.
    if not any(i.rule == "markdown_syntax" for i in report.issues):
        ir = parse_draft_markdown(draft, root=root)
        checks += ["unresolved_placeholders", "diagrams", "artifact_freshness", "sources"]
        checks += [
            fmt
            for fmt in ir.profile.default_formats
            if (directory / f"{draft.stem}.{fmt}").exists()
        ]
        checks += [
            name
            for name in ("ats", "evidence", "language", "proposal", "deck")
            if getattr(ir.profile.checks, name)
        ]
    return result(
        "validate",
        data={"checks": checks},
        problems=validation_problems(report, root),
        artifacts=[relative_path(p, root) for p in report.preview_images],
        report=report,
        root=root,
        draft=draft,
    )


@operation
def lint(target: Path | str) -> Result:
    draft, _, root = target_files(target)
    if not draft.is_file():
        raise DocforgeError("draft_not_found", f"Draft markdown not found at {draft}")
    ir = parse_draft_markdown(draft, root=root)
    report = StyleLinter().lint(ir, root)
    doc_type = getattr(ir.frontmatter, "doc_type", "") or ""
    depth = pack_hook(doc_type, "review_depth", root)
    if depth is not None:
        for rule, message in depth(doc_type, ir.markdown_content):
            report.issues.append(ValidationIssue(level="warning", rule=rule, message=message))
    problems = validation_problems(report, root)
    for problem in problems:
        problem.severity = "warning"
    return result("lint", problems=problems, report=report, draft=draft)


@operation
def ats_check(target: Path | str) -> Result:
    draft, directory, root = target_files(target)
    report = ATSValidator().validate_package(draft)
    files = []
    for fmt in ("pdf", "docx"):
        path = directory / f"{draft.stem}.{fmt}"
        files.append(
            {
                "file": relative_path(path, root),
                "format": fmt,
                "exists": path.is_file(),
                "bytes": path.stat().st_size if path.is_file() else None,
                "pages": report.page_counts.get(fmt),
            }
        )
    return result(
        "ats-check",
        data={"files": files},
        problems=validation_problems(report, root),
        report=report,
        draft=draft,
    )


def _suggest_diagrams(path, root, text, is_yaml, blocks, write) -> Result:
    """``docforge diagram --suggest [--write]`` (diagrams phase 16 R1)."""
    from diagramforge.placement import suggested_source

    sources = [text] if is_yaml else [block.source for block in blocks]
    lines = [1] if is_yaml else [block.line for block in blocks]
    suggestions: list[dict[str, Any]] = []
    problems = []
    for source, line in zip(sources, lines, strict=False):
        try:
            new_source, placed = suggested_source(source)
        except DiagramError as error:
            problems.append(
                Problem(
                    code="diagram_syntax",
                    severity="error",
                    message=str(error),
                    file=relative_path(path, root),
                    line=line,
                )
            )
            new_source, placed = source, []
        suggestions.append({"line": line, "yaml": new_source, "placed": placed})
    artifacts = []
    changed = any(item["placed"] for item in suggestions)
    if write and changed and not any(p.severity == "error" for p in problems):
        if is_yaml:
            updated = suggestions[0]["yaml"]
        else:
            all_lines = text.splitlines(keepends=True)
            updated = text
            for block, item in sorted(
                zip(blocks, suggestions, strict=False), key=lambda pair: pair[0].start, reverse=True
            ):
                if not item["placed"]:
                    continue
                opening = all_lines[block.line - 1]
                count = len(block.source.splitlines(keepends=True))
                body = "".join(all_lines[block.line : block.line + count])
                indent = opening[: len(opening) - len(opening.lstrip())]
                new_body = "".join(
                    (indent + row) if row.strip() else row
                    for row in item["yaml"].splitlines(keepends=True)
                )
                body_start = block.start + len(opening)
                updated = updated[:body_start] + new_body + updated[body_start + len(body) :]
        path.write_text(updated, encoding="utf-8")
        artifacts.append(relative_path(path, root))
    return result(
        "diagram",
        data={"suggestions": suggestions, "written": bool(artifacts)},
        problems=problems,
        artifacts=artifacts,
        sources=sources,
        lines=lines,
        path=path,
        suggest=True,
    )


def _report_diagrams(path, root, sources, lines, found, deck_region, deck_regions, baseline):
    """Phase 18 R4: measure every block; write nothing."""
    import json

    from diagramforge.report import compare, measure

    entries = []
    problems = []
    for index, (source, line, issues) in enumerate(zip(sources, lines, found, strict=False)):
        if any(p.severity == "error" for p in issues):
            problems.extend(diagram_problem(p, path, root, line) for p in issues if p.severity == "error")
            continue
        region = deck_region(index, source) if deck_regions is not None else None
        entry = measure(source, region=region, problems=issues)
        entry["line"] = line
        entries.append(entry)
    if baseline is not None:
        baseline_path = Path(baseline)
        if not baseline_path.is_file():
            raise DocforgeError("file_not_found", f"File not found at {baseline_path}")
        before = json.loads(baseline_path.read_text(encoding="utf-8"))
        if isinstance(before, dict):
            # A saved ``--report --json`` envelope, or just its data.
            before = before.get("data", before).get("diagrams", [])
        entries = compare(entries, before)
    return result(
        "diagram",
        data={"version": 1, "file": relative_path(path, root), "diagrams": entries},
        problems=problems,
        report=True,
    )


@operation
def diagram(
    draft,
    check=True,
    *,
    output=None,
    print_layout=False,
    import_target=None,
    fenced=False,
    diagram_type=None,
    variant="full",
    suggest=False,
    write=False,
    report=False,
    baseline=None,
    to="svg",
    width=None,
    no_source=False,
    compare_image=None,
    recognise=False,
) -> Result:
    from diagramforge.exports import DEFAULT_WIDTH, FORMATS, export_suffix

    from docforge.deck import ALL_DECK_VARIANTS

    if to not in FORMATS:
        raise DocforgeError(
            "diagram_export_format", f"--to must be one of {', '.join(FORMATS)}"
        )
    suffix = export_suffix(to)

    if variant not in ALL_DECK_VARIANTS:
        raise DocforgeError(
            "deck_variant_unknown",
            f"Unknown deck variant '{variant}'; expected one of "
            "'full', 'share', 'condensed' or 'condensed-share'",
        )
    if str(draft) == "compare":
        from diagramforge.compare import compare

        if import_target is None or compare_image is None:
            raise DocforgeError(
                "diagram_compare_missing",
                "Usage: docforge diagram compare <diagram.yaml> <image>",
            )
        yaml_path = Path(import_target)
        if not yaml_path.is_file():
            raise DocforgeError("file_not_found", f"File not found at {yaml_path}")
        try:
            target, problems = compare(
                yaml_path, Path(compare_image), Path(output) if output else None, render=diagram
            )
        except DiagramError as error:
            raise DocforgeError("diagram_compare_failed", str(error)) from error
        root = find_project_root(yaml_path.parent) or find_project_root()
        return result(
            "diagram",
            data={"diagrams": [], "compare": str(target) if target else None},
            artifacts=[relative_path(target, root)] if target else [],
            problems=list(problems),
        )
    if str(draft) == "import":
        if import_target is None:
            raise DocforgeError(
                "diagram_import_missing",
                "Missing file to import: docforge diagram import <file.mmd|.d2|.drawio|.puml|.svg|.png|.pdf>",
            )
        path = Path(import_target)
        if not path.is_file():
            raise DocforgeError("file_not_found", f"File not found at {path}")
        imported = import_file(path, diagram_type=diagram_type, recognise=recognise)
        text = imported.source_text or diagram_to_yaml(imported.diagram)
        if imported.confidence:
            from diagramforge.recognise import with_confidence

            text = with_confidence(text, imported.confidence)
        if not text.endswith("\n"):
            text += "\n"
        if fenced:
            text = f"```diagram\n{text}```\n"
        root = find_project_root(path.parent) or find_project_root()
        artifacts = []
        if output is not None:
            output = Path(output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text, encoding="utf-8")
            artifacts.append(relative_path(output, root))
        return result(
            "diagram",
            data={"diagrams": [], "yaml": text},
            artifacts=artifacts,
            problems=[
                Problem(
                    code=note_code.group(1) if (note_code := re.match(r"(import_[a-z_]+): ", n)) else "diagram_import_note",
                    severity="info",
                    message=re.sub(r"^import_[a-z_]+: ", "", n),
                )
                for n in imported.notes
            ],
            imported=imported,
            output=output,
        )
    path = Path(draft)
    if not path.is_file():
        raise DocforgeError("file_not_found", f"File not found at {path}")
    root = find_project_root(path.parent) or find_project_root()
    text = path.read_text(encoding="utf-8")
    is_yaml = path.suffix.lower() in (".yaml", ".yml")
    from diagramforge.infra import register_model_dir

    register_model_dir(path.parent)
    style = None if is_yaml else draft_diagram_style(text)
    if style is not None and style not in ("classic", "outline", "cloud"):
        raise DocforgeError(
            "diagram_style",
            "diagram_style: Input should be 'classic', 'outline' or 'cloud'",
        )
    icon_theme = None if is_yaml else draft_icon_theme(text)
    if icon_theme is not None and not (
        isinstance(icon_theme, str)
        or (
            isinstance(icon_theme, list)
            and all(isinstance(item, str) for item in icon_theme)
        )
    ):
        raise DocforgeError(
            "icon_theme",
            "icon_theme: use a pack name or a list of pack names in priority order",
        )
    blocks = [] if is_yaml else find_diagram_blocks(text)
    if suggest or write:
        return _suggest_diagrams(path, root, text, is_yaml, blocks, write)
    sources = [text] if is_yaml else [b.source for b in blocks]
    lines = [1] if is_yaml else [b.line for b in blocks]
    names = (
        [f"{path.stem}{suffix}"]
        if is_yaml
        else [f"{path.stem}-diagram-{b.index + 1}{suffix}" for b in blocks]
    )
    directory = (
        Path(output)
        if output is not None
        else path.parent
        if is_yaml
        else path.parent / "previews"
    )
    brand_frontmatter = None
    deck_ir = None
    deck_regions = None
    if not is_yaml:
        try:
            parsed_ir = parse_draft_markdown(path, root=root)
            brand_frontmatter = parsed_ir.frontmatter
            if parsed_ir.profile.checks.deck:
                from docforge.renderers.pptx_renderer import deck_diagram_regions

                deck_ir = parsed_ir
                deck_regions = deck_diagram_regions(parsed_ir, root, variant=variant)
        except (OSError, ValueError):
            pass  # Diagram-only Markdown needs no document frontmatter.
    try:
        brand = resolve_tokens(brand_frontmatter, root=root or path.parent, draft=path)
    except TokenError as error:
        raise DocforgeError("brand_invalid", str(error)) from error
    def deck_region(index: int, source: str):
        if deck_regions is None:
            return None
        try:
            diagram_id = getattr(parse_diagram(source), "id", None)
        except Exception:  # noqa: BLE001 - the diagram checks report syntax
            diagram_id = None
        line = lines[index] if index < len(lines) else None
        region, warning = deck_regions.resolve(diagram_id=diagram_id, line=line)
        if warning is not None:
            deck_region_warnings.append((line, warning))
        return region

    deck_region_warnings: list[tuple[int | None, str]] = []
    found = [
        check_diagram_source(
            s,
            icon_theme=icon_theme,
            region=deck_region(idx, s),
        )
        for idx, s in enumerate(sources)
    ]
    if len(sources) > 1:
        from diagramforge.crossblock import document_problems

        for block_index, problem in document_problems(sources):
            found[block_index] = [*found[block_index], problem]
    if report:
        return _report_diagrams(
            path, root, sources, lines, found, deck_region, deck_regions, baseline
        )
    problems = []
    for region_line, region_warning in sorted(
        set(deck_region_warnings), key=lambda item: (item[0] is None, item[0] or 0)
    ):
        problems.append(
            Problem(
                code="diagram_slide_region",
                severity="warning",
                message=region_warning,
                file=relative_path(path, root),
                line=region_line,
            )
        )
    diagrams = []
    artifacts = []
    layouts = []
    for index, (source, line, name, issues) in enumerate(
        zip(sources, lines, names, found, strict=False), 1
    ):
        problems.extend(diagram_problem(p, path, root, line) for p in issues)
        if any(p.severity == "error" for p in issues) and not print_layout:
            continue
        if any(p.rule == "diagram_layout_mixed" for p in issues):
            continue
        block_region = deck_region(index - 1, source) if deck_regions is not None else None
        try:
            parsed = parse_diagram(source)
            if getattr(parsed, "type", None) == "infra-model":
                continue  # a model draws nothing; its views do (phase 17)
            with using_tokens(brand):
                scene = build_scene(
                    parsed, style=style, icon_theme=icon_theme, region=block_region
                )
            for warning in scene.warnings:
                problems.append(
                    Problem(
                        code="diagram_icon_no_fallback",
                        severity="warning",
                        message=warning,
                        file=relative_path(path, root),
                        line=line,
                    )
                )
            if deck_ir is not None:
                orientation = "landscape"
            else:
                geometry = page_geometry_for_template(None)
                if not is_yaml:
                    try:
                        ir = parse_draft_markdown(path, root=root)
                        geometry = page_geometry_for_template(
                            resolve_template(
                                ir.frontmatter, root / "templates" if root else path.parent, root
                            )
                        )
                    except (OSError, ValueError):
                        pass  # Bare Markdown diagram snippets need no document frontmatter.
                orientation = resolve_orientation(parsed.orientation, scene, geometry)
            diagrams.append(
                {
                    "index": index,
                    "type": parsed.type,
                    "title": parsed.title,
                    "orientation": orientation,
                }
            )
            if deck_ir is None:
                # The printed scene has no caption: the figure caption is separate
                # and the height fit already reserves its headroom.
                with using_tokens(brand):
                    printed = build_scene(parsed, caption=False, style=style)
                fit = fit_diagram(printed, geometry, orientation)
                if fit.warning:
                    diagram_name = (
                        parsed.title or getattr(parsed, "id", None) or f"diagram {index}"
                    )
                    problems.append(
                        Problem(
                            code="diagram_too_tall",
                            severity="warning",
                            message=f"{diagram_name}: {fit.warning}",
                            file=relative_path(path, root),
                            line=line,
                        )
                    )
            if print_layout:
                from diagramforge.icons.theme import freeze_diagram_icons

                layouts.append(
                    diagram_to_yaml(
                        freeze_diagram_icons(
                            place_diagram(parsed, region=block_region), icon_theme
                        ),
                        include_layout=False,
                    )
                )
            elif not check:
                from diagramforge.exports import write_export

                directory.mkdir(parents=True, exist_ok=True)
                target = directory / name
                if to == "svg":
                    svg = scene_to_svg(scene)
                    if not no_source:
                        from diagramforge.embed import embed_svg

                        svg = embed_svg(svg, source)
                    target.write_text(svg, encoding="utf-8")
                else:
                    with using_tokens(brand):
                        write_export(scene, parsed, target, to, width or DEFAULT_WIDTH)
                    if to == "png" and not no_source and target.is_file():
                        from diagramforge.embed import embed_png

                        target.write_bytes(embed_png(target.read_bytes(), source))
                if to == "mermaid":
                    from diagramforge.mermaid_export import mermaid_dropped

                    problems.append(
                        Problem(
                            code="diagram_export_lossy",
                            severity="info",
                            message="the Mermaid export keeps elements, frames, relations "
                            "and labels; it drops " + ", ".join(mermaid_dropped(parsed)),
                            file=relative_path(path, root),
                            line=line,
                        )
                    )
                artifacts.append(relative_path(target, root))
        except DiagramError as error:
            problems.append(
                Problem(
                    code="diagram_syntax",
                    severity="error",
                    message=str(error),
                    file=relative_path(path, root),
                    line=line,
                )
            )
    data: dict[str, Any] = {"diagrams": diagrams}
    if print_layout:
        data["layouts"] = layouts
    return result(
        "diagram",
        data=data,
        problems=problems,
        artifacts=artifacts,
        sources=sources,
        lines=lines,
        found=found,
        names=names,
        directory=directory,
        path=path,
    )


@operation
def icons_sync(
    pack: str,
    *,
    source: Path | str | None = None,
    release: str | None = None,
    accept_terms: bool = False,
) -> Result:
    """Download one icon pack into the cache, after the user accepts its terms."""
    from diagramforge.icons import IconPackError, IconTermsError, sync_pack

    try:
        synced = sync_pack(
            pack,
            source=Path(source) if source is not None else None,
            release=release,
            accept_terms=accept_terms,
        )
    except IconTermsError as error:
        raise DocforgeError("icons_terms_not_accepted", str(error)) from error
    except IconPackError as error:
        raise DocforgeError("icons_sync", str(error)) from error
    problems = [
        Problem(code="icon_png_missing", severity="warning", message=warning)
        for warning in synced.warnings
    ]
    return result(
        "icons-sync",
        data={
            "pack": synced.pack,
            "release": synced.release,
            "changed": synced.changed,
            "icons": synced.icon_count,
            "png": synced.png_count,
            "cache": str(synced.cache_root),
            "terms": synced.terms,
        },
        problems=problems,
    )


@operation
def icons_list(pack: str | None = None, search: str | None = None) -> Result:
    """List the indexed icons, or search them by id, title, alias or technology."""
    from diagramforge.icons import (
        available_packs,
        find_icons,
        icon_files,
        load_index,
    )

    packs = available_packs()
    if pack is not None and pack not in packs:
        raise DocforgeError(
            "icon_pack_unknown",
            f"unknown icon pack '{pack}'; known icon packs: {', '.join(packs) or '(none)'}",
        )
    if search:
        entries = find_icons(search, pack)
    else:
        entries = [entry for name in ([pack] if pack else packs) for entry in load_index(name)]
    rows = [
        {
            "id": entry.id,
            "title": entry.title,
            "pack": entry.pack,
            "category": entry.category,
            "synced": icon_files(entry.id) is not None,
        }
        for entry in entries
    ]
    return result("icons-list", data={"icons": rows, "search": search or ""})


@operation
def icons_status() -> Result:
    """Where the cache is, which releases are synced and whether terms are accepted."""
    from diagramforge.icons import cache_root, pack_rows

    return result(
        "icons-status",
        data={"cache": str(cache_root()), "packs": pack_rows()},
    )


@operation
def icons_show(icon_id: str) -> Result:
    """The resolved files, title, pack and release of one icon."""
    from diagramforge.icons import icon_files, icon_problems, index_entry

    entry = index_entry(icon_id)
    if entry is None:
        problems = icon_problems(icon_id)
        message = problems[0].message if problems else f"unknown icon '{icon_id}'"
        raise DocforgeError("icon_unknown", message)
    files = icon_files(icon_id)
    if files is None:
        raise DocforgeError(
            "icon_not_synced",
            f"icon '{entry.id}' is not synced; run `docforge icons sync {entry.pack}`",
        )
    from diagramforge.icons import icon_size_from_svg

    svg_path, png_path, release = files
    svg = svg_path.read_bytes()
    width, height = icon_size_from_svg(svg)
    return result(
        "icons-show",
        data={
            "id": entry.id,
            "title": entry.title,
            "pack": entry.pack,
            "release": release,
            "svg": str(svg_path),
            "png": str(png_path) if png_path is not None else None,
            "sha256": hashlib.sha256(svg).hexdigest(),
            "width": width,
            "height": height,
        },
    )


@operation
def import_document(
    source: Path | str,
    *,
    doc_type: str,
    to: Path | str | None = None,
    slug: str | None = None,
    language: str | None = None,
) -> Result:
    """Turn an existing document into a DocForge draft folder (R7, R8, R12)."""
    from docforge.importing import ImportError_
    from docforge.importing import import_document as run_import

    root = require_project_root()
    try:
        done = run_import(
            Path(source), doc_type, root,
            to=Path(to) if to is not None else None, slug=slug, language=language,
        )
    except ImportError_ as error:
        raise DocforgeError("import_failed", str(error)) from error
    problems = [Problem(code=code, severity="info", message=message) for code, message in done.notes]
    if done.added_sections:
        problems.append(Problem(
            code="import_placeholders",
            severity="info",
            message="added with a placeholder to fill: " + ", ".join(done.added_sections),
        ))
    return result(
        "import",
        data={
            "draft": relative_path(done.draft, root),
            "imported_sections": done.imported_sections,
            "added_sections": done.added_sections,
            "images": [relative_path(p, root) for p in done.images],
        },
        artifacts=[relative_path(p, root) for p in [done.draft, done.provenance, *done.images]],
        problems=problems,
    )


def data_check(target: Path | str) -> Result:
    """Report how each declared data file maps to the document type (R11)."""
    from docforge.data_check import check as check_data

    draft, _, root = target_files(target)
    if not draft.is_file():
        raise DocforgeError("draft_not_found", f"Draft markdown not found at {draft}")
    found = check_data(draft, root)
    problems = [
        Problem(code=item["code"], severity="error", message=item["message"],
                file=relative_path(draft, root), line=item.get("line"))
        for item in found["problems"]
    ]
    if not problems and found["data"]:
        checked = validate(target, generate_previews=False)
        problems += [p for p in checked.problems if p.code.startswith("data_")]
    return result(
        "data-check",
        data={"doc_type": found["doc_type"], "data": found["data"]},
        problems=problems,
    )


def sources(target: Path | str | None = None, *, check: bool = False) -> Result:
    """List the source registry and usage, or run only citation/source checks."""
    draft = None
    root = None
    ir = None
    if target is not None:
        draft, _, root = target_files(target)
        if not draft.is_file():
            raise DocforgeError("draft_not_found", f"Draft markdown not found at {draft}")
        ir = parse_draft_markdown(draft, root=root)
        registry = load_registry_for_ir(ir, root)
        usage = citation_usage(ir.markdown_content)
    else:
        root = require_project_root()
        registry = load_registry(None, {}, root)
        usage = Counter()

    report = ValidationReport(
        target_path=draft or (require_project_root() if root is None else root) / "resources" / "sources.yaml",
        is_valid=True,
        issues=[] if check and ir is not None else list(registry.issues),
    )
    if check and ir is not None:
        CitationChecker().check(ir, root, report, include_claims=False)
    elif check:
        check_source_files(registry, None, root, report)
    report.is_valid = not any(issue.level == "error" for issue in report.issues)

    rows = []
    for source in registry.sources.values():
        rows.append(
            {
                "id": source.id,
                "title": source.title,
                "publisher": source.publisher,
                "date": source.date,
                "url": source.url,
                "file": source.file,
                "facts": list(source.facts),
                "origin": source.origin,
                "used": usage.get(source.id, 0),
            }
        )
    return result(
        "sources",
        data={"sources": rows, "retired": sorted(registry.retired)},
        problems=validation_problems(report, root),
        report=report,
        registry=registry,
        draft=draft,
        root=root,
    )


@operation
def match(slug: str) -> Result:
    root = require_project_root()
    requirements, has_profile = match_requirements(root, slug)
    problems = (
        []
        if has_profile
        else [
            Problem(
                code="profile_unavailable",
                severity="warning",
                message="Profile not found or unreadable; profile-only evidence could not be checked.",
            )
        ]
    )
    return result(
        "match",
        data={
            "requirements": [
                {
                    "text": r.text,
                    "status": "not_claimable"
                    if r.forbidden
                    else "profile_only"
                    if r.group == "profile"
                    else r.group,
                    "terms": list(r.terms),
                }
                for r in requirements
            ]
        },
        problems=problems,
        requirements=requirements,
        has_profile=has_profile,
    )


@operation
def verify(
    target: Path | str,
    version: str | None = None,
    domain: str | None = None,
    *,
    root: Path | str | None = None,
) -> Result:
    """Rebuild a published release in a temporary directory and verify it."""
    project = Path(root).resolve() if root is not None else require_project_root()
    release_dir = Path(target)
    if not (release_dir.is_dir() and (release_dir / "draft.md").is_file()):
        published = project / "published"
        if domain:
            domains = [domain]
        elif published.is_dir():
            domains = sorted(path.name for path in published.iterdir() if path.is_dir())
        else:
            from docforge.packs import application_layout

            domains = [application_layout(project)[0]]
        candidates = []
        for name in domains:
            slug_dir = published / name / str(target)
            if not slug_dir.is_dir():
                continue
            versions = existing_versions(slug_dir)
            if not versions:
                continue
            wanted = int(version.lstrip("v")) if version else max(versions)
            if wanted in versions:
                candidates.append(slug_dir / f"v{wanted}")
        if not candidates:
            raise DocforgeError(
                "release_not_found", f"No published release found for '{target}'."
            )
        release_dir = candidates[0]
    release_dir = release_dir.resolve()

    verification = verify_release(release_dir, root=project)

    # Merge the manifest's rebuild verdict with the byte checksums. A checksum
    # failure wins because it is the more precise statement about the file.
    artifacts: dict[str, Any] = {item.name: item for item in verification.artifacts}
    for check in verification.checksums:
        current = artifacts.get(check.name)
        if current is None or check.status in ("different", "missing"):
            artifacts[check.name] = check

    problems: list[Problem] = []
    if verification.has_manifest:
        for item in artifacts.values():
            if item.status in ("identical", "equivalent"):
                continue
            detail = f": {item.details}" if item.details else ""
            problems.append(
                Problem(
                    code="artifact_different",
                    severity="error",
                    message=f"Artifact '{item.name}' is {item.status}{detail}",
                    file=relative_path(release_dir / item.name, project),
                )
            )
        for item in verification.inputs:
            if item.status == "ok":
                continue
            problems.append(
                Problem(
                    code="input_changed",
                    severity="info",
                    message=f"Input {item.status} since release: {item.path}",
                    file=relative_path(project / item.path, project),
                )
            )
        for item in verification.icons:
            if item.status == "ok":
                continue
            problems.append(
                Problem(
                    code="icon_changed",
                    severity="info",
                    message=f"Icon {item.status} in the cache: {item.path}",
                )
            )

    return result(
        "verify",
        data={
            "release": relative_path(release_dir, project),
            "has_manifest": verification.has_manifest,
            "icons": [
                {
                    "id": item.path.split("@", 1)[0],
                    "release": item.path.split("@", 1)[-1],
                    "status": item.status,
                }
                for item in verification.icons
            ],
            "artifacts": [
                {"name": item.name, "status": item.status, "details": item.details}
                for item in artifacts.values()
            ],
            "inputs": [
                {"path": item.path, "status": item.status}
                for item in verification.inputs
            ],
        },
        problems=problems,
        verification=verification,
        release_dir=release_dir,
        root=project,
    )


@operation
def status() -> Result:
    root = require_project_root()
    drafts = sorted((root / "workspace").glob("*/*/draft.md"))
    history = load_applications(root) if drafts else {}
    applications: dict[str, Any] = {}
    rows = []
    diagnostics = []
    problems = []
    for draft in drafts:
        slug = draft.parent.name
        last = (history.get(slug) or [{}])[-1]
        entry = applications.setdefault(
            slug,
            {
                "slug": slug,
                "latest": {},
                "stale": False,
                "sent": last.get("sent"),
                "state": last.get("status"),
            },
        )
        try:
            ir = parse_draft_markdown(draft)
            domain = ir.frontmatter.doc_type
        except Exception as error:  # One broken draft must not hide the rest.
            domain = draft.parent.parent.name
            message = f"{domain}/{slug}: invalid draft: {error}"
            diagnostics.append(message)
            problems.append(
                Problem(
                    code="invalid_draft",
                    severity="error",
                    message=message,
                    file=relative_path(draft, root),
                )
            )
            entry["stale"] = True
            entry["latest"][domain] = None
            rows.append((domain, slug, "none", "[red]invalid[/red]", last))
            continue
        latest = latest_release(root, domain, slug)
        found = artifact_problems(
            draft, draft.parent, root=root, formats=ir.profile.default_formats
        )
        labels = sorted(
            {"missing" if p["rule"] == "missing_artifact" else "stale" for p in found}
        )
        entry["latest"][domain] = latest.name if latest else None
        entry["stale"] |= bool(found)
        state = ", ".join(labels) if labels else "up to date"
        color = "yellow" if labels else "green"
        rows.append(
            (
                domain,
                slug,
                latest.name if latest else "none",
                f"[{color}]{state}[/{color}]",
                last,
            )
        )
    return result(
        "status",
        data={"applications": list(applications.values())},
        problems=problems,
        rows=rows,
        diagnostics=diagnostics,
    )


@operation
def packs(name: str | None = None) -> Result:
    """List the discovered packs, or one pack with every file it ships."""
    from docforge.packs import PackError, load_packs

    root = find_project_root()
    try:
        discovered = load_packs(root)
    except PackError as error:
        raise DocforgeError("pack_error", str(error)) from error

    entries = []
    for pack in discovered:
        entry = {
            "name": pack.name,
            "version": pack.version,
            "description": pack.description,
            "doc_types": list(pack.doc_types),
            "default_doc_type": pack.default_doc_type,
            "application": pack.application,
            "resources": pack.resources,
            "source": pack.source,
            "detail": pack.detail,
            "path": str(pack.root),
        }
        if name is not None:
            entry["files"] = pack.files()
        entries.append(entry)

    if name is not None:
        entries = [entry for entry in entries if entry["name"] == name]
        if not entries:
            available = ", ".join(sorted(pack.name for pack in discovered))
            raise DocforgeError(
                "unknown_pack",
                f"Unknown pack '{name}'. Available packs: {available}.",
            )
    return result("packs", data={"packs": entries}, packs=entries)


@operation
def publish(
    target: Path | str,
    *,
    domain: str | None = None,
    notes: str | None = None,
    force: bool = False,
    share: bool = False,
) -> Result:
    draft, _, root = target_files(target)
    checked = validate(draft, generate_previews=False)
    if not checked.ok:
        checked.command = "publish"
        checked.data = {}
        return checked
    if root is None:
        raise DocforgeError(
            "project_not_found",
            "Could not locate a DocForge project to publish into. Run this command inside the project directory (the one containing workspace/, published/ or templates/).",
        )
    directory = ReleaseManager(base_dir=root).publish_release(
        draft_file=draft, domain=domain, notes=notes, force=force, share=share
    )
    data: dict[str, Any] = {"version": directory.name, "directory": relative_path(directory, root)}
    if share:
        data["share"] = [
            path.relative_to(directory).as_posix()
            for path in sorted((directory / "share").glob("*"))
            if path.is_file()
        ]
    return result(
        "publish",
        data=data,
        problems=checked.problems,
        artifacts=[
            relative_path(p, root) for p in sorted(directory.rglob("*")) if p.is_file()
        ],
        directory=directory,
    )


@operation
def share(
    target: Path | str | None = None,
    *,
    out: Path | str | None = None,
    keep_notes: bool = False,
    check: Path | str | None = None,
) -> Result:
    """Write clean copies of a draft's built artifacts, or inspect one file."""
    from docforge.delivery import ShareError, inspect_traces, share_copy

    if check is not None:
        path = Path(check)
        root = find_project_root(path.parent)
        try:
            traces = inspect_traces(path)
        except ShareError as error:
            raise DocforgeError(error.code, str(error)) from error
        problems = [
            Problem(
                code="share_trace",
                severity="error",
                message=trace,
                file=relative_path(path, root),
            )
            for trace in traces
        ]
        return result(
            "share",
            data={
                "file": relative_path(path, root),
                "traces": traces,
                "clean": not traces,
            },
            problems=problems,
            traces=traces,
            path=path,
        )

    if target is None:
        raise DocforgeError(
            "share_target_missing", "Name a draft, a folder, or pass --check <file>."
        )
    draft, directory, root = target_files(target)
    if not draft.is_file():
        raise DocforgeError("draft_not_found", f"Draft markdown not found at {draft}")
    ir = parse_draft_markdown(draft, root=root)
    formats = list(ir.profile.default_formats)
    stale = artifact_problems(draft, directory, root=root, formats=formats)
    if stale:
        return result(
            "share",
            problems=[
                Problem(
                    code=problem["rule"],
                    severity="error",
                    message=problem["message"],
                    file=relative_path(draft, root),
                )
                for problem in stale
            ],
            draft=draft,
            root=root,
        )

    output_dir = Path(out) if out is not None else directory / "share"
    stem = final_output_stem(ir.frontmatter, ir.profile)
    author = document_author(ir.frontmatter, ir.profile)
    title = document_display_title(ir.frontmatter, ir.profile)
    date = draft_date(ir)
    reports = []
    artifacts = []
    files = []
    for fmt in formats:
        if fmt not in ("docx", "pptx", "pdf"):
            continue
        source = directory / f"{draft.stem}.{fmt}"
        if not source.is_file():
            continue
        destination = output_dir / f"{stem}.{fmt}"
        try:
            report = share_copy(
                source,
                destination,
                author=author,
                title=title,
                date=date,
                language=ir.frontmatter.language,
                keep_notes=keep_notes,
            )
        except ShareError as error:
            raise DocforgeError(error.code, str(error)) from error
        reports.append(report)
        artifacts.append(relative_path(report.output, root))
        files.append(
            {
                "source": relative_path(report.source, root),
                "output": relative_path(report.output, root),
                "format": report.format,
                "removed": list(report.removed),
                "metadata": dict(report.metadata),
            }
        )
    if not reports:
        raise DocforgeError(
            "share_no_artifacts",
            f"No built DOCX, PPTX or PDF artifact found for {draft}. Run 'docforge build' first.",
        )
    return result(
        "share",
        data={"output": relative_path(output_dir, root), "files": files},
        artifacts=artifacts,
        reports=reports,
        output_dir=output_dir,
        root=root,
    )


@operation
def release(slug: str, *, notes: str | None = None, force: bool = False) -> Result:
    root = require_project_root()
    slug = validate_slug(slug)
    domains = application_doc_types(root)
    if not domains:
        raise DocforgeError(
            "no_application_pack",
            "No pack declares 'application: true', so there is no CV and cover letter to release.",
        )
    drafts = [
        root / "workspace" / d / slug / "draft.md"
        for d in domains
    ]
    missing = [relative_path(p, root) for p in drafts if not p.is_file()]
    if missing:
        raise DocforgeError(
            "draft_not_found",
            f"Cannot release '{slug}': missing draft(s): {', '.join(missing)}. Run 'docforge new {slug}' first.",
        )
    problems = []
    artifacts = []
    failures: list[Any] = []
    for draft in drafts:
        try:
            built = build(draft, ["docx", "pdf"])
            problems.extend(built.problems)
            artifacts.extend(built.artifacts)
            failures.extend(
                f"{relative_path(draft, root)}: {r.format.upper()} failed: {r.error_message}"
                for r in built.context["rendered"]
                if not r.success
            )
        except DocforgeError as error:
            problems.append(
                Problem(
                    code=error.code,
                    severity="error",
                    message=error.message,
                    file=relative_path(draft, root),
                )
            )
            failures.append(f"{relative_path(draft, root)}: {error.message}")
    if failures:
        return result(
            "release", problems=problems, artifacts=artifacts, build_failures=failures
        )
    reports = [(draft, validate(draft, generate_previews=False)) for draft in drafts]
    for _, checked in reports:
        problems.extend(checked.problems)
    if any(not checked.ok for _, checked in reports):
        return result(
            "release",
            problems=problems,
            artifacts=artifacts,
            invalid=[(d, c.context["report"]) for d, c in reports if not c.ok],
            root=root,
        )
    manager = ReleaseManager(base_dir=root)
    for draft in drafts:
        try:
            manager.check_release(draft, force=force)
        except (OSError, ValueError, RuntimeError) as error:
            raise DocforgeError(
                "release_failed", f"Cannot release '{slug}': {error}"
            ) from error
    directories = []
    try:
        for draft in drafts:
            directories.append(manager.publish_release(draft, notes=notes, force=force))
    except Exception as error:
        for directory in directories:
            shutil.rmtree(directory, ignore_errors=True)
            try:
                directory.parent.rmdir()
            except OSError:
                pass
        raise DocforgeError(
            "release_rolled_back", f"Release aborted and rolled back: {error}"
        ) from error
    releases = [
        {"version": p.name, "directory": relative_path(p, root)} for p in directories
    ]
    artifacts.extend(
        relative_path(p, root)
        for d in directories
        for p in sorted(d.rglob("*"))
        if p.is_file()
    )
    return result(
        "release",
        data={**releases[0], "releases": releases},
        problems=problems,
        artifacts=artifacts,
        directories=directories,
        root=root,
    )


@operation
def doctor() -> Result:
    diagnostic = check_environment()
    problems = []
    for name, info in diagnostic["python_packages"].items():
        if not info["installed"]:
            problems.append(
                Problem(
                    code="package_missing",
                    severity="error",
                    message=f"{name}: {info['error']}",
                )
            )
    for name, installed in diagnostic["fonts"].items():
        if not installed:
            problems.append(
                Problem(
                    code="font_missing",
                    severity="error",
                    message=f"Font missing: {name}",
                )
            )
    for name, info in diagnostic["system_binaries"].items():
        if not info["installed"]:
            problems.append(
                Problem(
                    code="binary_missing",
                    severity="warning",
                    message=f"Optional tool missing: {name}",
                )
            )
    problems.extend(
        Problem(code="plugin_warning", severity="warning", message=w)
        for w in diagnostic.get("plugin_warnings", [])
    )
    plugins = [
        {"kind": kind, **p}
        for kind, entries in diagnostic.get("plugins", {}).items()
        for p in entries
    ]
    return result(
        "doctor",
        data={
            "binaries": diagnostic["system_binaries"],
            "packages": diagnostic["python_packages"],
            "plugins": plugins,
            "fonts": diagnostic["fonts"],
            "python_version": diagnostic["python_version"],
        },
        problems=problems,
        diagnostic=diagnostic,
    )


@operation
def track(slug, *, sent=None, to=None, status=None, date=None, notes=None) -> Result:
    root = require_project_root()
    check_slug(slug)
    artifacts = []
    if any(value is not None for value in (sent, to, status, date, notes)):
        if sent is None or to is None or status is None:
            raise DocforgeError(
                "track_options", "Recording an event requires --sent, --to and --status"
            )
        track_application(root, slug, sent, to, status, date, notes)
        artifacts.append(relative_path(root / "published" / "applications.yaml", root))
    entries = load_applications(root).get(slug, [])
    return result("track", data={"history": entries}, artifacts=artifacts)


@operation
def diff(slug: str, a: str, b: str, domain: str | None = None) -> Result:
    outputs = published_diff(require_project_root(), slug, a, b, domain)
    return result(
        "diff",
        data={
            "diff": [
                line for output in outputs for line in output.splitlines(keepends=True)
            ]
        },
        outputs=outputs,
    )


@operation
def prep(slug: str, force: bool = False) -> Result:
    root = require_project_root()
    output = prepare_interview(root, slug, force)
    return result("prep", artifacts=[relative_path(output, root)], output=output)
