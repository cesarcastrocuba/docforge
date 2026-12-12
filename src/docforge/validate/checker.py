"""Validation and quality gate checker for documents."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import pypdf
from diagramforge import (
    build_scene,
    check_diagram_source,
    find_diagram_blocks,
    parse_diagram,
)
from diagramforge.layout import (
    CELL_W,
    GAP_X,
    MARGIN,
    max_safe_diagram_width,
)
from diagramforge.page import (
    DEFAULT_GEOMETRY,
    PaperGeometry,
    fit_diagram,
    page_geometry_for_template,
    resolve_orientation,
)
from docx import Document

from docforge.build_state import artifact_problems, clear_previews
from docforge.data import DataError, expand_data
from docforge.models.document import (
    DocumentIR,
    ValidationIssue,
    ValidationReport,
)
from docforge.packs import (
    PackError,
    application_doc_types,
    apply_preprocessors,
    pack_checks,
)
from docforge.profiles import profile_for
from docforge.project import find_project_root
from docforge.renderers.base import DraftError, parse_draft_markdown
from docforge.sources import CitationChecker
from docforge.validate.ats import ATSValidator
from docforge.validate.evidence import EvidenceChecker
from docforge.validate.language import check_language


def grid_width(columns: int) -> float:
    """The width of a grid with that many columns, margins included."""
    return columns * CELL_W + max(0, columns - 1) * GAP_X + 2 * MARGIN


def max_grid_columns(width_limit: float) -> int:
    """How many grid columns fit in a width limit (the 3-column 660 pt rule)."""
    columns = 1
    while (columns + 1) * CELL_W + columns * GAP_X + 2 * MARGIN <= width_limit + 0.5:
        columns += 1
    return columns


class DocumentValidator:
    """Validates markdown drafts and compiled docx/pdf outputs."""

    PLACEHOLDER_PATTERNS = [
        re.compile(r"\{\{.*?\}\}"),
        re.compile(r"\[TODO.*?\]", re.IGNORECASE),
        re.compile(r"\[INSERT.*?\]", re.IGNORECASE),
        re.compile(r"\bTBD\b"),
        re.compile(r"\bXXXX\b"),
    ]

    def validate_package(
        self,
        draft_path: Path,
        output_dir: Optional[Path] = None,
        generate_previews: bool = True,
        root: Optional[Path] = None,
    ) -> ValidationReport:
        """Run all validation checks on draft markdown and compiled outputs."""
        if draft_path.is_dir():
            draft_path = draft_path / "draft.md"

        report = ValidationReport(
            target_path=draft_path,
            is_valid=True,
            issues=[],
            page_counts={},
            preview_images=[]
        )

        # 1. Parse and validate draft markdown
        if root is None:
            root = find_project_root(draft_path.parent)
        try:
            ir = parse_draft_markdown(draft_path, root=root, expand_data=False)
        except Exception as e:
            report.issues.append(ValidationIssue(
                level="error",
                rule="markdown_syntax",
                message=f"Failed to parse draft markdown: {e}"
            ))
            report.is_valid = False
            return report

        try:
            ir.markdown_content = expand_data(
                ir.markdown_content,
                ir.frontmatter.data,
                ir.frontmatter.language,
                draft_path,
                root=root,
                line_offset=ir.body_line_offset,
            )
        except DataError as error:
            report.issues.append(ValidationIssue(
                level="error",
                rule=error.code,
                message=str(error),
                details={
                    "line": error.line,
                    "data_file": str(error.data_file) if error.data_file is not None else None,
                },
            ))
            report.is_valid = False
            return report

        try:
            ir.markdown_content = apply_preprocessors(
                ir.markdown_content, frontmatter=ir.frontmatter, draft_path=draft_path, root=root
            )
        except PackError as error:
            report.issues.append(ValidationIssue(level="error", rule="pack_preprocess", message=str(error)))
            report.is_valid = False
            return report

        self._validate_placeholders_markdown(ir, report)
        self._validate_callouts(ir, report)
        self._validate_headings(ir, report)

        profile = profile_for(ir)
        # 2. Check compiled files in output_dir
        if output_dir is None:
            output_dir = draft_path.parent
        self._validate_diagrams(
            ir,
            report,
            profile,
            root,
            output_dir=output_dir,
            generate_previews=generate_previews,
        )
        CitationChecker().check(ir, root, report, include_claims=True)

        stem = draft_path.stem
        pdf_path = output_dir / f"{stem}.pdf"
        docx_path = output_dir / f"{stem}.docx"
        pptx_path = output_dir / f"{stem}.pptx"

        for problem in artifact_problems(
            draft_path, output_dir, root=root, formats=profile.default_formats
        ):
            report.issues.append(
                ValidationIssue(level="error", rule=problem["rule"], message=problem["message"])
            )

        if "pdf" in profile.default_formats and pdf_path.exists():
            self._validate_pdf(
                pdf_path,
                ir,
                report,
                generate_previews=generate_previews and not profile.checks.deck,
            )
        if "docx" in profile.default_formats and docx_path.exists():
            self._validate_docx(docx_path, ir, report)
        if "pptx" in profile.default_formats and pptx_path.exists():
            try:
                from pptx import Presentation

                report.page_counts["pptx"] = len(Presentation(str(pptx_path)).slides)
            except Exception:
                pass

        try:
            if profile.checks.ats:
                ATSValidator().check(ir, pdf_path, docx_path, report)
            if profile.checks.evidence:
                EvidenceChecker().check(ir, root, report)
            elif profile.name in application_doc_types(root):
                report.issues.append(ValidationIssue(
                    level="warning",
                    rule="profile_evidence_disabled",
                    message=f"{profile.source} turns off the evidence check, so invented data would not be caught",
                ))
            if profile.checks.language:
                check_language(ir, report)
            for pack_check in pack_checks(profile.name, root):
                pack_check(
                    ir=ir,
                    output_dir=output_dir,
                    root=root,
                    report=report,
                    generate_previews=generate_previews,
                )
            from docforge.longdoc.validator import LongDocValidator
            LongDocValidator().check(ir, root, report, profile)
        except DraftError as error:
            # A draft the renderers refuse (an invalid diagram, for example) is
            # one more problem to report, never a crash.
            if not any(issue.message == str(error) for issue in report.issues):
                report.issues.append(ValidationIssue(
                    level="error",
                    rule="diagram_syntax",
                    message=str(error),
                ))

        # Update overall validity
        if any(issue.level == "error" for issue in report.issues):
            report.is_valid = False

        return report

    def _validate_diagrams(
        self,
        ir: DocumentIR,
        report: ValidationReport,
        profile,
        root: Optional[Path] = None,
        output_dir: Optional[Path] = None,
        generate_previews: bool = True,
    ) -> None:
        """Check every diagram block in the draft, for every document profile."""
        preview_note = None
        deck_regions = None
        if profile.checks.deck:
            from docforge.renderers.pptx_renderer import deck_diagram_regions

            try:
                deck_regions = deck_diagram_regions(ir, root)
            except Exception as error:  # noqa: BLE001 - report it as a check error
                report.issues.append(ValidationIssue(
                    level="error",
                    rule="deck_diagram_region",
                    message=f"Could not map slide diagram regions: {error}",
                ))
        all_blocks = find_diagram_blocks(ir.markdown_content)
        draft_lines = _draft_lines(ir, all_blocks)
        from diagramforge.crossblock import document_problems

        shared_problems: dict = {}
        if len(all_blocks) > 1:
            for block_index, problem in document_problems([b.source for b in all_blocks]):
                shared_problems.setdefault(block_index, []).append(problem)
        for position, block in enumerate(all_blocks):
            block_region = None
            if deck_regions is not None:
                try:
                    diagram_id = getattr(parse_diagram(block.source), "id", None)
                except Exception:  # noqa: BLE001 - the diagram checks report syntax
                    diagram_id = None
                block_region, region_warning = deck_regions.resolve(
                    diagram_id=diagram_id,
                    line=ir.body_line_offset + block.line,
                )
                if region_warning is not None:
                    report.issues.append(ValidationIssue(
                        level="warning",
                        rule="deck_diagram_region",
                        message=f"Diagram {block.index + 1} (line {draft_lines[block.index]}): {region_warning}",
                        details={"line": draft_lines[block.index]},
                    ))
            problems = check_diagram_source(
                block.source,
                icon_theme=ir.frontmatter.icon_theme,
                region=block_region,
            ) + shared_problems.get(position, [])
            for problem in problems:
                report.issues.append(ValidationIssue(
                    level=problem.severity,
                    rule=problem.rule,
                    message=f"Diagram {block.index + 1} (line {draft_lines[block.index]}): {problem.message}",
                    details={"line": draft_lines[block.index], "ids": list(problem.ids)},
                ))
            if any(problem.severity == "error" for problem in problems) or profile.checks.deck:
                continue
            diagram = parse_diagram(block.source)
            if generate_previews and output_dir is not None:
                from diagramforge.preview import render_scene_png

                preview_scene = build_scene(
                    diagram,
                    style=ir.frontmatter.diagram_style,
                    icon_theme=ir.frontmatter.icon_theme,
                )

                name = getattr(diagram, "id", None) or str(block.index + 1)
                target = output_dir / "previews" / "diagrams" / f"{name}.png"
                note = render_scene_png(preview_scene, target)
                if note is not None:
                    preview_note = note
                elif target.is_file():
                    report.preview_images.append(target)
            scene = build_scene(
                diagram,
                caption=False,
                style=ir.frontmatter.diagram_style,
                icon_theme=ir.frontmatter.icon_theme,
            )
            for warning in scene.warnings:
                report.issues.append(
                    ValidationIssue(
                        level="warning",
                        rule="diagram_icon_no_fallback",
                        message=f"Diagram {block.index + 1} (line {draft_lines[block.index]}): {warning}",
                    )
                )
            geometry = self._template_geometry(ir, root)
            orientation = resolve_orientation(
                getattr(diagram, "orientation", "auto"), scene, geometry
            )
            fit = fit_diagram(scene, geometry, orientation)
            if fit.warning:
                title = diagram.title or getattr(diagram, "id", None) or f"diagram {block.index + 1}"
                report.issues.append(ValidationIssue(
                    level="warning",
                    rule="diagram_too_tall",
                    message=(
                        f"Diagram {block.index + 1} (line {draft_lines[block.index]}): "
                        f"{title}: {fit.warning}."
                    ),
                ))
            text_width = (
                geometry.landscape_text_width
                if orientation == "landscape"
                else geometry.portrait_text_width
            )
            limit = max_safe_diagram_width(geometry.portrait_text_width, text_width)
            if scene.width <= limit + 0.5:
                continue
            columns = max_grid_columns(limit)
            landscape_limit = max_safe_diagram_width(
                geometry.portrait_text_width, geometry.landscape_text_width
            )
            if diagram.orientation == "portrait" and scene.width <= landscape_limit + 0.5:
                advice = (
                    "Set orientation: landscape to print it on its own landscape page "
                    f"(up to {landscape_limit:.0f} pt), or use"
                )
            else:
                advice = "Use"
            report.issues.append(ValidationIssue(
                level="warning",
                rule="diagram_too_wide",
                message=(
                    f"Diagram {block.index + 1} (line {draft_lines[block.index]}): is {scene.width:.0f} pt wide, "
                    f"wider than a {'landscape' if orientation == 'landscape' else 'portrait'} "
                    f"page prints cleanly ({limit:.0f} pt). {advice} at most {columns} "
                    f"column{'s' if columns != 1 else ''} (about {grid_width(columns):.0f} pt)."
                ),
            ))
        if preview_note is not None:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="diagram_preview_skipped",
                message=preview_note,
            ))

    def _template_geometry(self, ir: DocumentIR, root: Optional[Path]) -> PaperGeometry:
        """The paper the draft's template prints on, or the A4 fallback."""
        from docforge.renderers.base import resolve_template

        template_dir = (root / "templates") if root is not None else Path("templates")
        try:
            return page_geometry_for_template(
                resolve_template(ir.frontmatter, template_dir, root)
            )
        except (DraftError, OSError, ValueError):
            return DEFAULT_GEOMETRY

    def _validate_callouts(self, ir, report: ValidationReport) -> None:
        """Warn about a blockquote marker that names no callout kind, such as ``[!DANGER]``."""
        from docforge.callouts import TITLES, unknown_marker

        offset = getattr(ir, "body_line_offset", 0) or 0
        for number, line in enumerate(ir.markdown_content.splitlines(), 1):
            stripped = line.lstrip()
            if not stripped.startswith(">"):
                continue
            kind = unknown_marker(stripped[1:].lstrip())
            if kind:
                report.issues.append(ValidationIssue(
                    level="warning",
                    rule="callout_unknown",
                    message=(
                        f"Line {number + offset}: [!{kind}] is not a callout kind; "
                        f"use one of {', '.join(k.upper() for k in TITLES)}. It renders as a plain quote."
                    ),
                    details={"line": number + offset},
                ))

    def _validate_headings(self, ir, report: ValidationReport) -> None:
        """Warn when a heading skips a level (``#`` then ``###``).

        Word, PDF, screen readers and the web pages all read the outline from the
        headings; a skipped level leaves a hole in it. The title comes from the
        front matter, so the body may start at ``#`` or ``##``. Decks are skipped:
        their headings are slide titles.
        """
        from docforge.renderers.text_exports import is_deck

        if is_deck(ir):
            return
        offset = getattr(ir, "body_line_offset", 0) or 0
        fenced = False
        previous = None
        for number, line in enumerate(ir.markdown_content.splitlines(), 1):
            if line.startswith(("```", "~~~")):
                fenced = not fenced
                continue
            match = None if fenced else re.match(r"(#{1,6})[ \t]+\S", line)
            if not match:
                continue
            level = len(match.group(1))
            if previous is None:
                previous = min(level, 2) - 1
            if level > previous + 1:
                report.issues.append(ValidationIssue(
                    level="warning",
                    rule="heading_level_skip",
                    message=(f"Line {number + offset}: '{line.strip()[:60]}' is level {level} after level "
                             f"{previous}; use {'#' * (previous + 1)} so the outline has no gap."),
                    details={"line": number + offset},
                ))
            previous = level

    def _validate_placeholders_markdown(self, ir: DocumentIR, report: ValidationReport) -> None:
        """Find leftover placeholders in markdown."""
        full_text = f"{ir.raw_frontmatter} \n {ir.markdown_content}"
        for pattern in self.PLACEHOLDER_PATTERNS:
            matches = pattern.findall(full_text)
            if matches:
                report.issues.append(ValidationIssue(
                    level="error",
                    rule="unresolved_placeholders",
                    message=f"Found {len(matches)} unresolved placeholder(s): {matches[:5]}"
                ))

    def _validate_pdf(
        self,
        pdf_path: Path,
        ir: DocumentIR,
        report: ValidationReport,
        generate_previews: bool,
    ) -> None:
        """Validate PDF readability, text content, and page bounds."""
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            num_pages = len(reader.pages)
            report.page_counts["pdf"] = num_pages

            # Max pages check
            max_pages = ir.frontmatter.max_pages
            if max_pages is not None and num_pages > max_pages:
                report.issues.append(ValidationIssue(
                    level="error",
                    rule="max_pages_exceeded",
                    message=f"PDF has {num_pages} pages, exceeding target max of {max_pages}"
                ))

            # Cover letter specific rule (default 1 page)
            if profile_for(ir).letter and num_pages > 1 and max_pages is None:
                report.issues.append(ValidationIssue(
                    level="warning",
                    rule="cover_letter_single_page",
                    message=f"Cover letter has {num_pages} pages; 1 page is strongly recommended"
                ))

            # Non-empty content
            extracted_text = "".join(p.extract_text() or "" for p in reader.pages)
            # Slides may legitimately be short or mostly images.
            if len(extracted_text.strip()) < 50 and not profile_for(ir).checks.deck:
                report.issues.append(ValidationIssue(
                    level="error",
                    rule="pdf_empty_text",
                    message="Extracted PDF text is suspiciously small (< 50 characters)"
                ))

            # Generate PNG page preview if pdftoppm is available
            pdftoppm = shutil.which("pdftoppm")
            if pdftoppm and generate_previews:
                preview_dir = pdf_path.parent / "previews"
                preview_dir.mkdir(parents=True, exist_ok=True)
                clear_previews(pdf_path.parent, pdf_path.stem)
                prefix = preview_dir / f"{pdf_path.stem}_page"
                subprocess.run(
                    [pdftoppm, "-png", "-r", "100", str(pdf_path), str(prefix)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False
                )
                generated = sorted(preview_dir.glob(f"{pdf_path.stem}_page-*.png"))
                report.preview_images.extend(generated)

        except Exception as e:
            report.issues.append(ValidationIssue(
                level="error",
                rule="pdf_integrity",
                message=f"Corrupt or unreadable PDF: {e}"
            ))

    def _validate_docx(self, docx_path: Path, ir: DocumentIR, report: ValidationReport) -> None:
        """Validate DOCX readability and content."""
        try:
            doc = Document(str(docx_path))
            text = "\n".join(p.text for p in doc.paragraphs)
            if len(text.strip()) < 50:
                report.issues.append(ValidationIssue(
                    level="error",
                    rule="docx_empty_text",
                    message="Extracted DOCX text is suspiciously small (< 50 characters)"
                ))
            if ir.frontmatter.max_pages is not None:
                self._validate_docx_pages(docx_path, ir.frontmatter.max_pages, report)
        except Exception as e:
            report.issues.append(ValidationIssue(
                level="error",
                rule="docx_integrity",
                message=f"Corrupt or unreadable DOCX: {e}"
            ))

    def _count_docx_pages(self, docx_path: Path, soffice: str) -> Optional[int]:
        """Convert a DOCX to PDF in a throwaway LibreOffice profile and count its pages."""
        with tempfile.TemporaryDirectory(prefix="docforge-soffice-") as tmp:
            workdir = Path(tmp)
            try:
                subprocess.run(
                    [
                        soffice,
                        f"-env:UserInstallation={(workdir / 'profile').as_uri()}",
                        "--headless",
                        "--convert-to", "pdf",
                        "--outdir", str(workdir),
                        str(docx_path.resolve()),
                    ],
                    capture_output=True,
                    timeout=120,
                    check=False,
                )
            except (subprocess.SubprocessError, OSError):
                return None
            converted = workdir / f"{docx_path.stem}.pdf"
            return len(pypdf.PdfReader(str(converted)).pages) if converted.exists() else None

    def _has_calibri_metrics(self) -> bool:
        """Whether Calibri, or Carlito with the same metrics, is what the DOCX will be laid out in."""
        fc_match = shutil.which("fc-match")
        if fc_match is None:
            return False
        result = subprocess.run([fc_match, "Calibri"], capture_output=True, text=True, check=False)
        match = result.stdout.lower()
        return "calibri" in match or "carlito" in match

    def _validate_docx_pages(self, docx_path: Path, max_pages: int, report: ValidationReport) -> None:
        """Check the DOCX page limit as far as this machine allows."""
        soffice = shutil.which("soffice")
        if soffice is None:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="docx_pages_unchecked",
                message="LibreOffice (soffice) is not installed; the DOCX page limit was not checked"
            ))
            return

        num_pages = self._count_docx_pages(docx_path, soffice)
        if num_pages is None:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="docx_pages_unchecked",
                message="LibreOffice could not convert the DOCX; its page limit was not checked"
            ))
            return

        report.page_counts["docx"] = num_pages
        if num_pages <= max_pages:
            return
        message = f"DOCX has {num_pages} pages, exceeding target max of {max_pages}"
        if self._has_calibri_metrics():
            report.issues.append(ValidationIssue(level="error", rule="max_pages_exceeded", message=message))
        else:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="docx_pages_approximate",
                message=f"{message}, but neither Calibri nor Carlito is installed, so a wider font "
                        "was used and the count may be too high"
            ))


def _draft_lines(ir, blocks) -> dict:
    """The line of each diagram block in the draft file, not in the body.

    A block is matched to the draft by its own text, in order, so a marker that
    expands to more lines earlier in the body does not shift the number. A
    block the draft does not hold verbatim falls back to the body line plus the
    frontmatter offset.
    """
    from diagramforge.model import find_diagram_blocks

    fallback = {block.index: block.line + ir.body_line_offset for block in blocks}
    path = getattr(ir, "source_file", None)
    try:
        raw = find_diagram_blocks(path.read_text(encoding="utf-8")) if path else []
    except OSError:
        return fallback
    lines = dict(fallback)
    cursor = 0
    for block in blocks:
        for position in range(cursor, len(raw)):
            if raw[position].source == block.source:
                lines[block.index] = raw[position].line
                cursor = position + 1
                break
    return lines
