"""Validation gate for presentations (deck check)."""

from __future__ import annotations

import re
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from lxml import etree
from PIL import ImageFont
import pypdf
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn

from docforge.build_state import clear_previews
from docforge.deck import (
    ALLOWED_LAYOUTS,
    BodyItem,
    CondensedSheet,
    DeckSyntaxError,
    SlideData,
    calculate_column_widths,
    deck_variants,
    group_condensed_sheets,
    parse_chart_number,
    parse_deck_slides,
    plain_text,
    prepare_variant_slides,
    resolve_deck_image,
    share_artifact_path,
    timeline_card_lines,
    variant_artifact_path,
)
from docforge.diagrams import DiagramError, build_scene, parse_diagram
from docforge.diagrams.pptx import MIN_DIAGRAM_FONT_PT, fit_scale, scene_min_font_size
from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.profiles import DocumentProfile, profile_for
from docforge.renderers.base import is_spanish
from docforge.renderers.deck_condensed import panel_fix_hint, plan_sheet
from docforge.renderers.pptx_renderer import (
    COMPARISON_FONT_PT,
    KICKER_FONT_PT,
    SOURCE_FONT_PT,
    TABLE_FONT_PT,
    TIMELINE_DETAIL_FONT_PT,
    TIMELINE_GATE_FONT_PT,
    TIMELINE_HEADER_FONT_PT,
    TIMELINE_SPAN_FONT_PT,
    FontResolver,
    body_region,
    card_overflow_details,
    condensed_panel_measure,
    condensed_panel_regions,
    condensed_sheet_geometry,
    content_placeholders,
    find_layout,
    is_picture_placeholder,
    measured_lines,
    open_base_presentation,
)
from docforge.sources import deck_markdown
from docforge.validate.evidence import (
    NUMBER_PATTERN,
    PERCENT_PATTERN,
    Facts,
    month_years,
    name_candidates,
    normalize_number,
)
from docforge.validate.prose import Line

_EMU_PER_PT = 12700
_AVERAGE_CHAR_WIDTH = 0.5  # of the font size, for proportional sans-serif text
_BOLD_CHAR_WIDTH = 0.55
_LINE_HEIGHT = 1.2
_PARAGRAPH_GAP = 0.2
_INSET_PT = 7.2  # default left and right text inset
_VERTICAL_INSET_PT = 3.6
_LEVEL_INDENT_PT = 27.0
_DEFAULT_FONT_PT = 18.0
_CELL_MARGIN_PT = 7.2
_KICKER_RESERVE_PT = 21.6  # ~0.30 in reserved above title when Kicker is present
_MAX_BULLETS = 6
_MAX_WORDS = 60
_MAX_TIMELINE_PHASES = 6
_MIN_CARDS = 2
_MAX_CARDS = 6
_MAX_CARD_BULLETS = 4
_SLIDE_COUNT_TOLERANCE = 3
_COVER_LAYOUTS = ("title", "closing", "section", "appendix")

ALLOWED_CHART_TYPES = {"bar", "column", "line", "pie"}
_FontResolver = FontResolver
_measured_lines = measured_lines


def _level_size(element: Any, level: int) -> Optional[float]:
    """Font size set for one list level in a list style, if any."""
    if element is None:
        return None
    properties = element.find(qn(f"a:lvl{level + 1}pPr"))
    run = properties.find(qn("a:defRPr")) if properties is not None else None
    size = run.get("sz") if run is not None else None
    return int(size) / 100 if size else None


def _font_size(placeholder: Any, layout: Any, level: int, is_title: bool) -> float:
    """Follow PowerPoint's inheritance: layout placeholder, master placeholder, master style."""
    size = _level_size(placeholder._element.txBody.find(qn("a:lstStyle")), level)
    if size:
        return size
    master = layout.slide_master
    wanted = PP_PLACEHOLDER.TITLE if is_title else PP_PLACEHOLDER.BODY
    for candidate in master.placeholders:
        if candidate.placeholder_format.type == wanted:
            size = _level_size(candidate._element.txBody.find(qn("a:lstStyle")), level)
            if size:
                return size
    styles = master._element.find(qn("p:txStyles"))
    if styles is not None:
        return _level_size(styles.find(qn("p:titleStyle" if is_title else "p:bodyStyle")), level) or _DEFAULT_FONT_PT
    return _DEFAULT_FONT_PT


def _lines(text: str, width_pt: float, size: float, char_width: float = _AVERAGE_CHAR_WIDTH) -> int:
    per_line = max(1, int(max(12.0, width_pt) / (size * char_width)))
    return max(1, len(textwrap.wrap(plain_text(text), per_line)))


def _title_shape(layout: Any) -> Optional[Any]:
    for placeholder in layout.placeholders:
        if placeholder.placeholder_format.type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
            return placeholder
    return None


class DeckValidator:
    """Validates presentation structure, overflow, material coherence, and previews."""

    def check(
        self,
        ir: DocumentIR,
        output_dir: Optional[Path],
        root: Optional[Path],
        report: ValidationReport,
        generate_previews: bool = True,
    ) -> None:
        draft_file = ir.source_file
        draft_dir = draft_file.parent if draft_file else Path.cwd()
        root = root or draft_dir
        profile = profile_for(ir)
        stem = draft_file.stem if draft_file else "draft"

        slides = parse_deck_slides(
            deck_markdown(ir, root),
            line_offset=ir.body_line_offset,
            strict=False,
        )
        self._check_syntax_errors(slides, report)
        valid_slides = [slide for slide in slides if not slide.syntax_errors]
        # The full deck is what the first pass reports: `condensed: only` slides
        # do not appear in it, so they must not shift the numbers of the rest.
        self._number_slides(
            [slide for slide in valid_slides if not slide.condensed_only]
        )

        from docforge.renderers.pptx_renderer import deck_font_scale

        self._font_scale = deck_font_scale(ir)
        self._base_template_error: Optional[str] = None
        try:
            self._base_prs = open_base_presentation(profile, root)
            self._base_resolver = FontResolver(self._base_prs, which=shutil.which)
        except Exception as error:  # noqa: BLE001 - reported as a deck_template error
            self._base_prs = None
            self._base_resolver = None
            self._base_template_error = str(error)

        self._check_placeholders(ir, report)
        self._check_diagrams(
            valid_slides,
            profile,
            root,
            report,
            diagram_style=ir.frontmatter.diagram_style,
            icon_theme=ir.frontmatter.icon_theme,
        )
        self._check_layouts(valid_slides, report)
        self._check_layout_limits(valid_slides, report)
        self._check_step_ribbon(
            valid_slides, list(getattr(ir.frontmatter, "steps", None) or []), report
        )
        self._check_images(valid_slides, draft_dir, root, report)
        self._check_charts(valid_slides, report)
        self._check_unrendered(valid_slides, profile, root, report)
        self._check_overflow(valid_slides, profile, root, report)
        self._check_material_and_sources(valid_slides, draft_dir, report)
        self._check_density_and_count(valid_slides, ir, draft_dir, report)
        if generate_previews and output_dir:
            self._generate_slide_previews(output_dir, stem, report)

        variants = deck_variants(ir.frontmatter)
        if "share" in variants:
            self._check_share_variant(
                slides=valid_slides,
                all_slides=slides,
                ir=ir,
                profile=profile,
                output_dir=output_dir,
                root=root,
                stem=stem,
                report=report,
                generate_previews=generate_previews,
            )
        elif generate_previews and output_dir:
            clear_previews(output_dir, f"{stem}.share")

        for condensed_variant in ("condensed", "condensed-share"):
            if condensed_variant in variants:
                self._check_condensed_variant(
                    variant=condensed_variant,
                    slides=valid_slides,
                    ir=ir,
                    profile=profile,
                    output_dir=output_dir,
                    root=root,
                    stem=stem,
                    report=report,
                    generate_previews=generate_previews,
                )
            elif generate_previews and output_dir:
                suffix = ".condensed" if condensed_variant == "condensed" else ".condensed.share"
                clear_previews(output_dir, f"{stem}{suffix}")

    def _number_slides(self, slides: Sequence[SlideData]) -> None:
        """Number slides the way the variant being checked shows them (1-based)."""
        self._slide_numbers = {
            id(slide): position for position, slide in enumerate(slides, start=1)
        }

    def _slide_ref(self, slide: SlideData) -> str:
        """Name a slide by its variant position, or as a condensed-only slide."""
        number = getattr(self, "_slide_numbers", {}).get(id(slide))
        if number is not None:
            return f"Slide {number}"
        if slide.condensed_only:
            return "Condensed-only slide"
        return f"Slide {slide.index}"

    @staticmethod
    def _add(
        report: ValidationReport,
        level: str,
        rule: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        if any(
            existing.rule == rule and existing.message == message
            for existing in report.issues
        ):
            return
        report.issues.append(
            ValidationIssue(level=level, rule=rule, message=message, details=details)
        )
        if level == "error":
            report.is_valid = False

    def _check_syntax_errors(
        self, slides: Sequence[SlideData], report: ValidationReport
    ) -> None:
        for slide in slides:
            for err in slide.syntax_errors:
                self._add(
                    report,
                    "error",
                    err.rule,
                    str(err),
                    details={"line": err.line},
                )

    def _check_layout_limits(
        self, slides: Sequence[SlideData], report: ValidationReport
    ) -> None:
        for slide in slides:
            if slide.layout == "timeline":
                count = len(slide.timeline_phases)
                if count == 0:
                    self._add(
                        report,
                        "error",
                        "deck_timeline_empty",
                        f"{self._slide_ref(slide)} (line {slide.start_line}): 'timeline' layout has no phases. "
                        "Hint: add 1 to 6 items formatted as '- Name | W1–2 | gate G1: details'.",
                        details={"line": slide.start_line},
                    )
                elif count > _MAX_TIMELINE_PHASES:
                    extra_line = slide.timeline_phases[_MAX_TIMELINE_PHASES].line
                    self._add(
                        report,
                        "error",
                        "deck_timeline_too_many_phases",
                        f"{self._slide_ref(slide)} (line {extra_line}): timeline has {count} phases "
                        f"(maximum {_MAX_TIMELINE_PHASES}). "
                        "Hint: group sub-steps into phase details or split across two timeline slides.",
                        details={"line": extra_line},
                    )
            elif slide.layout == "cards":
                count = len(slide.cards)
                if count < _MIN_CARDS:
                    self._add(
                        report,
                        "error",
                        "deck_cards_count",
                        f"{self._slide_ref(slide)} (line {slide.start_line}): 'cards' layout has {count} card(s), "
                        f"but requires {_MIN_CARDS} to {_MAX_CARDS} cards. "
                        "Hint: add '## Card' headings or switch to the 'content' layout.",
                        details={"line": slide.start_line},
                    )
                elif count > _MAX_CARDS:
                    extra_line = slide.cards[_MAX_CARDS].line
                    self._add(
                        report,
                        "error",
                        "deck_cards_count",
                        f"{self._slide_ref(slide)} (line {extra_line}): 'cards' layout has {count} cards "
                        f"(maximum {_MAX_CARDS}). "
                        "Hint: group related items or split into two 'cards' slides.",
                        details={"line": extra_line},
                    )
                for card in slide.cards:
                    if len(card.bullets) > _MAX_CARD_BULLETS:
                        self._add(
                            report,
                            "error",
                            "deck_card_too_many_bullets",
                            f"{self._slide_ref(slide)} (line {card.line}): card '{plain_text(card.title)}' "
                            f"has {len(card.bullets)} bullets (maximum {_MAX_CARD_BULLETS} per card). "
                            "Hint: keep at most four concise bullets per card.",
                            details={"line": card.line},
                        )

    def _check_step_ribbon(
        self,
        slides: Sequence[SlideData],
        steps: Sequence[str],
        report: ValidationReport,
    ) -> None:
        """The ribbon must show every label in two lines at 8 pt or more."""
        prs = getattr(self, "_base_prs", None)
        if prs is None:
            return
        from docforge.renderers.deck_ribbon import (
            active_steps,
            ribbon_overflow,
            section_ribbon_width,
        )

        resolver = getattr(self, "_base_resolver", None)
        font_scale = getattr(self, "_font_scale", 1.0)
        for slide in slides:
            if slide.layout != "section" or not slide.steps_active:
                continue
            if not steps:
                self._add(
                    report,
                    "warning",
                    "deck_steps_without_ribbon",
                    f"{self._slide_ref(slide)} (line {slide.steps_line}): 'Steps:' names part of "
                    "the method, but the frontmatter has no 'steps:' list, so no ribbon is drawn.",
                    details={"line": slide.steps_line},
                )
                continue
            try:
                active_steps(steps, slide)
            except DeckSyntaxError as err:
                self._add(
                    report, "error", err.rule, str(err), details={"line": err.line}
                )
                continue
            detail = ribbon_overflow(
                steps,
                section_ribbon_width(prs, slide.title),
                resolver,
                font_scale=font_scale,
            )
            if detail:
                self._overflow(report, slide, "step ribbon", detail)

    def _check_share_variant(
        self,
        *,
        slides: Sequence[SlideData],
        all_slides: Sequence[SlideData],
        ir: DocumentIR,
        profile: DocumentProfile,
        output_dir: Optional[Path],
        root: Path,
        stem: str,
        report: ValidationReport,
        generate_previews: bool,
    ) -> None:
        if all_slides and all(s.private for s in all_slides):
            self._add(
                report,
                "error",
                "deck_share_empty",
                "Share variant has no slides because every slide is marked '<!-- private -->'.",
            )
            return

        share_slides = prepare_variant_slides(slides, "share")
        self._number_slides(share_slides)
        if share_slides:
            self._check_unrendered(share_slides, profile, root, report)
            self._check_overflow(share_slides, profile, root, report, warn_font=False)

        if output_dir is None:
            return

        draft_ref = ir.source_file or (output_dir / f"{stem}.md")
        rebuild = f"Run 'docforge build' on {draft_ref}."

        if "pptx" in profile.default_formats:
            share_pptx = share_artifact_path(output_dir / f"{stem}.pptx")
            if not share_pptx.is_file():
                self._add(
                    report,
                    "error",
                    "missing_artifact",
                    f"{share_pptx.name} does not exist. {rebuild}",
                )
            else:
                try:
                    prs = Presentation(str(share_pptx))
                    report.page_counts["share_pptx"] = len(prs.slides)
                    if any(sl.has_notes_slide and sl.notes_slide.notes_text_frame.text.strip() for sl in prs.slides):
                        self._add(
                            report,
                            "error",
                            "deck_share_notes_present",
                            f"{share_pptx.name} still contains speaker notes.",
                        )
                except Exception as exc:  # noqa: BLE001
                    self._add(
                        report,
                        "error",
                        "pptx_integrity",
                        f"Corrupt or unreadable PPTX ({share_pptx.name}): {exc}",
                    )

        if "pdf" in profile.default_formats:
            share_pdf = share_artifact_path(output_dir / f"{stem}.pdf")
            if not share_pdf.is_file():
                self._add(
                    report,
                    "error",
                    "missing_artifact",
                    f"{share_pdf.name} does not exist. {rebuild}",
                )
            else:
                try:
                    reader = pypdf.PdfReader(str(share_pdf))
                    pages = len(reader.pages)
                    report.page_counts["share_pdf"] = pages
                    if ir.frontmatter.max_pages is not None and pages > ir.frontmatter.max_pages:
                        self._add(
                            report,
                            "error",
                            "max_pages_exceeded",
                            f"{share_pdf.name} has {pages} pages, exceeding target max of {ir.frontmatter.max_pages}",
                        )
                except Exception as exc:  # noqa: BLE001
                    self._add(
                        report,
                        "error",
                        "pdf_integrity",
                        f"Corrupt or unreadable PDF ({share_pdf.name}): {exc}",
                    )
                if generate_previews:
                    self._generate_slide_previews(output_dir, f"{stem}.share", report)

    def _check_condensed_variant(
        self,
        *,
        variant: str,
        slides: Sequence[SlideData],
        ir: DocumentIR,
        profile: DocumentProfile,
        output_dir: Optional[Path],
        root: Path,
        stem: str,
        report: ValidationReport,
        generate_previews: bool,
    ) -> None:
        """Compose every condensed sheet with the renderer's own measurement."""
        prepared = prepare_variant_slides(slides, variant)
        self._number_slides(prepared)
        items = group_condensed_sheets(prepared)
        if not prepared:
            self._add(
                report,
                "error",
                "deck_condensed_empty",
                f"The '{variant}' variant has no slides.",
            )
            return
        sheets = [item for item in items if isinstance(item, CondensedSheet)]

        prs = getattr(self, "_base_prs", None)
        resolver = getattr(self, "_base_resolver", None)
        fallback_region = (
            int(48 * _EMU_PER_PT),
            int(126 * _EMU_PER_PT),
            int(864 * _EMU_PER_PT),
            int(356.4 * _EMU_PER_PT),
        )
        spanish = is_spanish(ir.frontmatter)
        steps = list(getattr(ir.frontmatter, "steps", None) or [])

        for sheet in sheets:
            show_ribbon = bool(steps and sheet.section.steps_active)
            if prs is not None:
                region = condensed_sheet_geometry(
                    prs,
                    sheet.title,
                    sheet.kicker,
                    resolver,
                    # Condensed sizes are drawn sizes: no brand scale.
                    font_scale=1.0,
                    steps=steps,
                    show_ribbon=show_ribbon,
                ).body
            else:
                region = fallback_region
            layout = plan_sheet(
                sheet,
                region,
                lambda member, width, body_pt: condensed_panel_measure(
                    member, width, body_pt, spanish, resolver
                ),
            )
            sheet_name = plain_text(sheet.title) or f"section {sheet.section.index}"
            hint = panel_fix_hint(layout.panels[0]) if layout.panels else ""
            if layout.word_split and layout.required_height <= layout.available_height:
                self._add(
                    report,
                    "error",
                    "deck_condensed_overflow",
                    f"Condensed sheet '{sheet_name}' (variant {variant}, line {sheet.start_line}) "
                    f"cannot keep every table word whole at {layout.body_pt:.1f} pt; a column is "
                    f"narrower than its longest word. Give the table more width (a different "
                    f"'beside' arrangement) or shorten a cell. {hint}",
                    details={"line": sheet.start_line},
                )
            elif layout.overflow:
                need_in = layout.required_height / _EMU_PER_PT / 72.0
                have_in = layout.available_height / _EMU_PER_PT / 72.0
                percent = (
                    round((layout.required_height - layout.available_height) / layout.required_height * 100)
                    if layout.required_height
                    else 0
                )
                biggest = sorted(
                    layout.panels, key=lambda panel: panel.required, reverse=True
                )[:2]
                names = ", ".join(
                    f"'{plain_text(panel.slide.title) or f'slide {panel.slide.index}'}' "
                    f"({panel.required / _EMU_PER_PT / 72.0:.1f} in)"
                    for panel in biggest
                )
                self._add(
                    report,
                    "error",
                    "deck_condensed_overflow",
                    f"Condensed sheet '{sheet_name}' (variant {variant}, line {sheet.start_line}) "
                    f"needs {need_in:.1f} in at {layout.body_pt:.1f} pt, the body has "
                    f"{have_in:.1f} in (cut about {percent} %). Biggest panels: {names}. {hint}",
                    details={"line": sheet.start_line},
                )
            for panel in layout.panels:
                panel_slide = panel.slide
                self._check_condensed_dropped_content(
                    panel_slide, sheet_name, variant, report
                )
                if panel_slide.has_diagram and panel_slide.diagram_source:
                    diagram_region = condensed_panel_regions(
                        panel_slide,
                        panel.content_region,
                        layout.body_pt,
                        spanish,
                        resolver,
                    ).primary
                    self._check_condensed_diagram(
                        panel_slide, diagram_region, sheet_name, variant,
                        ir, report,
                    )

        if output_dir is None:
            return

        rebuild = f"Run 'docforge build' on {ir.source_file or (output_dir / f'{stem}.md')}."
        if "pptx" in profile.default_formats:
            variant_pptx = variant_artifact_path(output_dir / f"{stem}.pptx", variant)
            if not variant_pptx.is_file():
                self._add(
                    report,
                    "error",
                    "missing_artifact",
                    f"{variant_pptx.name} does not exist. {rebuild}",
                )
            else:
                try:
                    deck = Presentation(str(variant_pptx))
                    report.page_counts[f"{variant}_pptx"] = len(deck.slides)
                    if variant == "condensed-share" and any(
                        slide.has_notes_slide
                        and slide.notes_slide.notes_text_frame.text.strip()
                        for slide in deck.slides
                    ):
                        self._add(
                            report,
                            "error",
                            "deck_share_notes_present",
                            f"{variant_pptx.name} still contains speaker notes.",
                        )
                except Exception as exc:  # noqa: BLE001
                    self._add(
                        report,
                        "error",
                        "pptx_integrity",
                        f"Corrupt or unreadable PPTX ({variant_pptx.name}): {exc}",
                    )

        if "pdf" in profile.default_formats:
            variant_pdf = variant_artifact_path(output_dir / f"{stem}.pdf", variant)
            if not variant_pdf.is_file():
                self._add(
                    report,
                    "error",
                    "missing_artifact",
                    f"{variant_pdf.name} does not exist. {rebuild}",
                )
            else:
                try:
                    pages = len(pypdf.PdfReader(str(variant_pdf)).pages)
                    report.page_counts[f"{variant}_pdf"] = pages
                    if ir.frontmatter.max_pages is not None and pages > ir.frontmatter.max_pages:
                        self._add(
                            report,
                            "error",
                            "max_pages_exceeded",
                            f"{variant_pdf.name} has {pages} pages, exceeding target max of "
                            f"{ir.frontmatter.max_pages}",
                        )
                except Exception as exc:  # noqa: BLE001
                    self._add(
                        report,
                        "error",
                        "pdf_integrity",
                        f"Corrupt or unreadable PDF ({variant_pdf.name}): {exc}",
                    )
                if generate_previews:
                    suffix = ".condensed" if variant == "condensed" else ".condensed.share"
                    self._generate_slide_previews(
                        output_dir,
                        stem,
                        report,
                        pdf_name=variant_pdf.name,
                        suffix=suffix,
                    )

    def _check_condensed_dropped_content(
        self,
        slide: SlideData,
        sheet_name: str,
        variant: str,
        report: ValidationReport,
    ) -> None:
        """Warn when a panel cannot show something the slide still carries."""
        dropped: Optional[str] = None
        if slide.layout == "image" and slide.body:
            dropped = "its text (an image panel draws only the picture)"
        elif slide.layout == "content" and slide.images and slide.body:
            dropped = "its text beside the image"
        elif slide.layout in ("cards", "timeline", "comparison") and slide.body:
            dropped = f"its text outside the {slide.layout} block"
        if dropped is None:
            return
        title = plain_text(slide.title) or f"slide {slide.index}"
        self._add(
            report,
            "warning",
            "deck_condensed_content_dropped",
            f"Condensed sheet '{sheet_name}' (variant {variant}) panel '{title}' "
            f"cannot show {dropped}. Move it to speaker notes ('Note:') or shorten the panel.",
            details={"line": slide.start_line},
        )

    def _check_condensed_diagram(
        self,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        sheet_name: str,
        variant: str,
        ir: DocumentIR,
        report: ValidationReport,
    ) -> None:
        """The diagram-size check, measured at the condensed panel region."""
        from docforge.renderers.pptx_renderer import region_size_pt

        try:
            scene = build_scene(
                parse_diagram(slide.diagram_source or ""),
                caption=False,
                style=ir.frontmatter.diagram_style,
                icon_theme=ir.frontmatter.icon_theme,
                region=region_size_pt(region),
            )
        except DiagramError:
            return
        smallest = scene_min_font_size(scene) * fit_scale(scene, region)
        if smallest and smallest < MIN_DIAGRAM_FONT_PT:
            self._add(
                report,
                "warning",
                "deck_diagram_small",
                f"Condensed sheet '{sheet_name}' (variant {variant}) diagram on "
                f"{self._slide_ref(slide).lower()} prints its smallest text at {smallest:.1f} pt (below the "
                f"{MIN_DIAGRAM_FONT_PT:.0f} pt minimum). Use fewer elements or split the diagram.",
            )

    def _check_placeholders(self, ir: DocumentIR, report: ValidationReport) -> None:
        # Check frontmatter and body
        full_text = ir.markdown_content
        for key, val in ir.raw_frontmatter.items():
            if isinstance(val, str):
                full_text += f"\n{val}"

        matches = re.findall(r"(\[TODO(?::.*?)?\]|\{\{.*?\}\})", full_text, flags=re.IGNORECASE)
        for m in sorted(set(matches)):
            self._add(report, "error", "unresolved_placeholder", f"Unresolved placeholder in presentation: {m}")

    def _check_diagrams(
        self,
        slides: List[SlideData],
        profile: DocumentProfile,
        root: Path,
        report: ValidationReport,
        *,
        diagram_style: Optional[str] = None,
        icon_theme: Any = None,
    ) -> None:
        """A slide may hold one diagram, in the content layout (optionally below a short lead)."""
        for slide in slides:
            if slide.diagram_count > 1:
                self._add(
                    report,
                    "error",
                    "deck_diagram_count",
                    f"{self._slide_ref(slide)} has {slide.diagram_count} diagram blocks; "
                    "a slide can hold only one.",
                )
            if not slide.has_diagram:
                continue
            if slide.layout != "content":
                self._add(
                    report,
                    "error",
                    "deck_diagram_layout",
                    f"{self._slide_ref(slide)} has a diagram in the '{slide.layout}' layout; "
                    "a diagram needs the 'content' layout.",
                )
            if slide.table_rows or slide.chart_type or slide.images:
                self._add(
                    report,
                    "error",
                    "deck_diagram_mixed",
                    f"{self._slide_ref(slide)} mixes a diagram with other content. "
                    "Put the diagram alone on its slide.",
                )
        self._check_diagram_size(
            slides, profile, root, report, diagram_style=diagram_style, icon_theme=icon_theme
        )

    def _check_diagram_size(
        self,
        slides: List[SlideData],
        profile: DocumentProfile,
        root: Path,
        report: ValidationReport,
        *,
        diagram_style: Optional[str] = None,
        icon_theme: Any = None,
    ) -> None:
        """Warn when fitting a diagram in the body would print its text below 8 pt."""
        from docforge.renderers.pptx_renderer import content_subregions, region_size_pt

        sources = [
            slide for slide in slides
            if slide.has_diagram and slide.diagram_source and slide.layout == "content"
        ]
        if not sources:
            return
        prs = getattr(self, "_base_prs", None)
        if prs is None:
            return  # _check_overflow reports the template problem
        resolver = getattr(self, "_base_resolver", None) or FontResolver(prs, which=shutil.which)
        layout = find_layout(prs, "content")
        boxes = [p for p in content_placeholders(layout) if not is_picture_placeholder(p)]
        region = body_region(prs, boxes[0] if boxes else None)
        font_scale = getattr(self, "_font_scale", 1.0)
        for slide in sources:
            diag_region = content_subregions(
                slide, region, resolver, font_scale=font_scale
            ).primary
            try:
                scene = build_scene(
                    parse_diagram(slide.diagram_source),
                    caption=False,
                    style=diagram_style,
                    icon_theme=icon_theme,
                    region=region_size_pt(diag_region),
                )
            except DiagramError:
                continue  # the diagram checks report the syntax problem
            smallest = scene_min_font_size(scene) * fit_scale(scene, diag_region)
            if smallest and smallest < MIN_DIAGRAM_FONT_PT:
                self._add(
                    report,
                    "warning",
                    "deck_diagram_small",
                    f"{self._slide_ref(slide)} diagram prints its smallest text at {smallest:.1f} pt "
                    f"(below the {MIN_DIAGRAM_FONT_PT:.0f} pt minimum). "
                    "Use fewer elements or split the diagram across two slides.",
                )

    def _check_layouts(self, slides: List[SlideData], report: ValidationReport) -> None:
        for slide in slides:
            if slide.layout not in ALLOWED_LAYOUTS:
                self._add(
                    report,
                    "error",
                    "deck_unknown_layout",
                    f"{self._slide_ref(slide)} specifies unknown layout '{slide.layout}'. "
                    f"Allowed layouts: {', '.join(sorted(ALLOWED_LAYOUTS))}",
                    details={"line": slide.start_line},
                )

    def _check_images(self, slides: List[SlideData], draft_dir: Path, root: Path, report: ValidationReport) -> None:
        for slide in slides:
            for _, reference in slide.images:
                path, rule, reason = resolve_deck_image(reference, draft_dir, root)
                if path is None:
                    self._add(report, "error", rule, f"{self._slide_ref(slide)}: {reason}.")

    def _check_unrendered(
        self,
        slides: Sequence[SlideData],
        profile: DocumentProfile,
        root: Path,
        report: ValidationReport,
    ) -> None:
        """A slide must never lose content silently: each layout shows only certain things."""
        from docforge.renderers.pptx_renderer import content_lead_error

        content_region = (int(48 * _EMU_PER_PT), int(126 * _EMU_PER_PT), int(864 * _EMU_PER_PT), int(356.4 * _EMU_PER_PT))
        resolver: Optional[FontResolver] = getattr(self, "_base_resolver", None)
        prs = getattr(self, "_base_prs", None)
        if prs is not None:
            try:
                c_layout = find_layout(prs, "content")
                c_boxes = [p for p in content_placeholders(c_layout) if not is_picture_placeholder(p)]
                content_region = body_region(prs, c_boxes[0] if c_boxes else None)
            except (OSError, ValueError):
                pass
        font_scale = getattr(self, "_font_scale", 1.0)

        for slide in slides:
            problems: List[str] = []
            if slide.table_count > 1:
                problems.append("more than one table")
            if len(slide.images) > 1:
                problems.append("more than one image")
            if slide.layout in _COVER_LAYOUTS + ("two-column", "timeline", "cards") and (
                slide.table_rows or slide.images
            ):
                problems.append(f"a table or image in the '{slide.layout}' layout")
            if slide.layout == "two-column" and len(slide.columns) > 2:
                problems.append("more than two columns")
            if slide.layout == "image" and slide.table_rows and (slide.body or slide.images):
                problems.append("a table together with other content")
            if slide.layout == "content" and slide.table_rows and slide.images:
                problems.append("a table together with other content")
            if slide.layout == "comparison" and (slide.body or slide.images or slide.chart_type):
                problems.append("other content or charts in the 'comparison' layout")
            if slide.layout == "image" and not slide.images:
                problems.append("the 'image' layout without an image")
            if problems:
                self._add(
                    report,
                    "error",
                    "deck_unrendered_content",
                    f"{self._slide_ref(slide)} cannot show {' and '.join(problems)}. Split it into several slides.",
                )
            if slide.has_appendix_index and slide.layout == "content" and (
                slide.table_rows or slide.chart_type or slide.images or slide.has_diagram
            ):
                self._add(
                    report,
                    "error",
                    "deck_content_dropped",
                    f"{self._slide_ref(slide)} mixes an appendix index with a table, chart, image or diagram, "
                    "which would be dropped. Move the extra content to speaker notes ('Note:') or to another slide.",
                    details={"line": slide.start_line},
                )
            lead_err = content_lead_error(
                slide, content_region, resolver, font_scale=font_scale
            )
            if lead_err is not None:
                self._add(
                    report,
                    "error",
                    "deck_content_dropped",
                    lead_err,
                    details={"line": slide.start_line},
                )
            if not slide.title and slide.layout != "appendix" and not slide.has_appendix_index:
                self._add(report, "warning", "deck_missing_title", f"{self._slide_ref(slide)} has no title.")

    def _check_overflow(
        self,
        slides: Sequence[SlideData],
        profile: DocumentProfile,
        root: Path,
        report: ValidationReport,
        *,
        warn_font: bool = True,
    ) -> None:
        """Estimate each text against the real box and font of the template's layout."""
        prs = getattr(self, "_base_prs", None)
        if prs is None:
            self._add(
                report,
                "error",
                "deck_template",
                getattr(self, "_base_template_error", None) or "Base presentation not available.",
            )
            return

        resolver = getattr(self, "_base_resolver", None) or FontResolver(prs, which=shutil.which)
        font_scale = getattr(self, "_font_scale", 1.0)
        if not resolver.available and warn_font:
            self._add(
                report,
                "warning",
                "deck_font_unavailable",
                "Could not resolve the template font with fc-match; using estimated text widths.",
            )

        for slide in slides:
            if slide.layout not in ALLOWED_LAYOUTS:
                continue
            layout = find_layout(prs, slide.layout)
            boxes = [p for p in content_placeholders(layout) if not is_picture_placeholder(p)]
            title_box = _title_shape(layout)
            region = body_region(prs, boxes[0] if boxes else None)

            if slide.kicker:
                kicker_w_pt = (
                    (title_box.width if title_box is not None else prs.slide_width * 0.86)
                    / _EMU_PER_PT
                )
                if _measured_lines(slide.kicker, kicker_w_pt, KICKER_FONT_PT, resolver, bold=True) > 2:
                    self._overflow(report, slide, "kicker", "more than two lines")

            if slide.title and title_box is not None and slide.layout != "appendix":
                size = _font_size(title_box, layout, 0, True)
                reserve = (
                    _KICKER_RESERVE_PT
                    if slide.kicker and slide.layout == "section"
                    else 0.0
                )
                self._fit(
                    report,
                    slide,
                    "title",
                    [(slide.title, 0)],
                    title_box,
                    layout,
                    True,
                    size,
                    resolver=resolver,
                    height_reserve_pt=reserve,
                )

            if slide.layout == "appendix":
                self._fit_appendix_divider(report, slide, prs, title_box, resolver)
            elif slide.layout in _COVER_LAYOUTS:
                items = ([BodyItem(slide.subtitle)] if slide.subtitle else []) + list(slide.body)
                if boxes and items:
                    self._fit_items(report, slide, "text", items, boxes[0], layout, resolver=resolver)
            elif slide.layout == "two-column":
                left, right = slide.two_columns()
                if len(boxes) >= 2:
                    self._fit_items(report, slide, "left column", left, boxes[0], layout, resolver=resolver)
                    self._fit_items(report, slide, "right column", right, boxes[1], layout, resolver=resolver)
            elif slide.layout == "timeline":
                self._fit_timeline(report, slide, region, resolver)
            elif slide.layout == "cards":
                self._fit_cards(report, slide, region, resolver)
            elif slide.layout == "comparison":
                if slide.table_rows:
                    self._fit_comparison_table(report, slide, region, resolver)
            elif slide.has_appendix_index:
                idx_items = [
                    BodyItem(f"{label}  {title}")
                    for label, title in slide.appendix_entries
                ]
                if boxes and idx_items:
                    share = 0.48 if (not slide.body and len(idx_items) > 6) else 1.0
                    check_slice = idx_items[: (len(idx_items) + 1) // 2] if share < 1.0 else list(slide.body) + idx_items
                    self._fit_items(
                        report, slide, "appendix index", check_slice, boxes[0], layout,
                        width_share=share, resolver=resolver,
                    )
            elif slide.table_rows and boxes and not slide.chart_type:
                self._fit_table(
                    report, slide, boxes[0], resolver,
                    region=region, font_scale=font_scale,
                )
            elif boxes and slide.body and not slide.has_diagram and not slide.chart_type:
                # Text beside an image gets half of the body area.
                beside_image = bool(slide.images) and slide.layout == "content"
                self._fit_items(
                    report, slide, "text", slide.body, boxes[0], layout,
                    width_share=0.5 if beside_image else 1.0, resolver=resolver,
                )

            if slide.source_citation:
                source_frac = 0.74 if slide.appendix_label else 0.84
                width = prs.slide_width * source_frac / _EMU_PER_PT - 2 * _INSET_PT
                if _measured_lines(f"Source: {slide.source_citation}", width, SOURCE_FONT_PT, resolver) > 2:
                    self._overflow(report, slide, "source", "more than two lines")

    def _fit_appendix_divider(
        self,
        report: ValidationReport,
        slide: SlideData,
        prs: Any,
        title_box: Optional[Any],
        resolver: Optional[_FontResolver],
    ) -> None:
        width_pt = ((title_box.width if title_box is not None else prs.slide_width * 0.84) / _EMU_PER_PT) - 7.2
        avail_pt = (prs.slide_height * 0.90) / _EMU_PER_PT - (93.6 if slide.has_appendix_index else 144.0)
        used = 0.0
        if slide.kicker:
            used += 21.6
        if slide.title:
            t_lines = _measured_lines(slide.title, width_pt, 30.0, resolver, bold=True, is_title=True)
            used += max(52.0, t_lines * 30.0 * 1.25 + 10.0) + 6.0
        sub_lines = ([slide.subtitle] if slide.subtitle else []) + [item.text for item in slide.body]
        for s_line in sub_lines:
            used += _measured_lines(s_line, width_pt, 14.0, resolver) * 14.0 * 1.3 + 4.0
        if sub_lines:
            used += 16.0
        if slide.has_appendix_index and slide.appendix_entries:
            entries = slide.appendix_entries
            col_entries = entries[: (len(entries) + 1) // 2] if len(entries) > 6 else entries
            col_w = (width_pt - 21.6) / 2 if len(entries) > 6 else width_pt
            for lbl, ttl in col_entries:
                used += _measured_lines(f"{lbl}   {ttl}", col_w, 13.0, resolver) * 13.0 * 1.35 + 6.0
        if used > avail_pt:
            self._overflow(report, slide, "appendix", f"about {used:.0f} pt of text in a {avail_pt:.0f} pt area")

    def _fit_timeline(
        self,
        report: ValidationReport,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        resolver: Optional[_FontResolver],
    ) -> None:
        phases = slide.timeline_phases
        if not phases or len(phases) > _MAX_TIMELINE_PHASES:
            return
        _, _, rw_emu, rh_emu = region
        rw_pt = rw_emu / _EMU_PER_PT
        rh_pt = rh_emu / _EMU_PER_PT
        n = len(phases)
        gap_pt = 7.2
        col_w_pt = (rw_pt - (n - 1) * gap_pt) / n
        has_details = any(timeline_card_lines(p) for p in phases)
        has_gates = any(p.gate for p in phases)

        if slide.timeline_axis is not None:
            gutter_w_pt = rw_pt * 0.22 - 7.2
            bars_h_pt = rh_pt * (0.44 if (has_details or has_gates) else 0.82) - 26.0
            lane_h_pt = max(18.0, bars_h_pt / n)
            for phase in phases:
                label_lines = _measured_lines(
                    f"{phase.name}  {phase.span}",
                    gutter_w_pt,
                    TIMELINE_HEADER_FONT_PT,
                    resolver,
                    bold=True,
                )
                used_label = label_lines * TIMELINE_HEADER_FONT_PT * _LINE_HEIGHT
                if used_label > lane_h_pt + 6.0:
                    self._overflow(
                        report,
                        slide,
                        f"timeline phase '{plain_text(phase.name)}'",
                        f"about {used_label:.0f} pt of label in a {lane_h_pt:.0f} pt lane",
                    )
            cards_avail_pt = rh_pt * 0.56 - 10.0
            show_title = True
        else:
            chev_h_pt = 49.0 if (has_details or has_gates) else min(86.4, rh_pt * 0.45)
            for phase in phases:
                inner_w = max(20.0, col_w_pt - 24.0)
                name_lines = _measured_lines(phase.name, inner_w, TIMELINE_HEADER_FONT_PT, resolver, bold=True)
                span_lines = _measured_lines(phase.span, inner_w, TIMELINE_SPAN_FONT_PT, resolver)
                used_chev = (
                    name_lines * TIMELINE_HEADER_FONT_PT * _LINE_HEIGHT
                    + span_lines * TIMELINE_SPAN_FONT_PT * _LINE_HEIGHT
                )
                if used_chev > chev_h_pt:
                    self._overflow(
                        report,
                        slide,
                        f"timeline chevron '{plain_text(phase.name)}'",
                        f"about {used_chev:.0f} pt of text in a {chev_h_pt:.0f} pt chevron",
                    )
            cards_avail_pt = rh_pt - chev_h_pt - 7.2
            show_title = False

        if has_details or has_gates:
            gate_h_pt = 28.8
            for phase in phases:
                if phase.gate:
                    gate_w_pt = max(18.0, col_w_pt - 24.5)
                    gate_lines = _measured_lines(phase.gate, gate_w_pt, TIMELINE_GATE_FONT_PT, resolver, bold=True)
                    used_gate = gate_lines * TIMELINE_GATE_FONT_PT * _LINE_HEIGHT
                    if used_gate > gate_h_pt + 2.0:
                        self._overflow(
                            report,
                            slide,
                            f"timeline gate '{plain_text(phase.name)}'",
                            f"about {used_gate:.0f} pt of gate text in a {gate_h_pt:.0f} pt box",
                        )
                if timeline_card_lines(phase):
                    detail_avail = cards_avail_pt - (gate_h_pt + 3.6 if phase.gate else 0.0) - 10.0
                    if show_title:
                        detail_avail -= 21.6
                    inner_w = max(20.0, col_w_pt - 12.0 - 16.0)
                    used_details = 0.0
                    for item in timeline_card_lines(phase):
                        d_lines = _measured_lines(item, inner_w, TIMELINE_DETAIL_FONT_PT, resolver)
                        used_details += d_lines * TIMELINE_DETAIL_FONT_PT * _LINE_HEIGHT + 2.5
                    if used_details > max(12.0, detail_avail):
                        self._overflow(
                            report,
                            slide,
                            f"timeline phase '{plain_text(phase.name)}'",
                            f"about {used_details:.0f} pt of details in a {max(12.0, detail_avail):.0f} pt box",
                        )

    def _fit_cards(
        self,
        report: ValidationReport,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        resolver: Optional[_FontResolver],
    ) -> None:
        from docforge.renderers.pptx_renderer import (
            cards_footer_pt,
            cards_regions,
            measured_lines,
        )

        cards = slide.cards
        if not cards or len(cards) > _MAX_CARDS:
            return
        footer_pt = cards_footer_pt(None)
        grid_region, footer_region = cards_regions(slide, region, footer_pt, resolver)
        # Same measurement the renderer uses: if it fits here, it cannot clip there.
        for card, detail in card_overflow_details(
            cards, grid_region, False, resolver, columns=slide.cards_columns
        ):
            self._overflow(report, slide, f"card '{plain_text(card.title)}'", detail)
        if footer_region is not None and slide.cards_footer:
            width_pt = footer_region[2] / _EMU_PER_PT
            lines = measured_lines(
                plain_text(slide.cards_footer), width_pt, footer_pt, resolver
            )
            if lines > 2:
                self._overflow(report, slide, "cards footer", "more than two lines")

    def _fit_comparison_table(
        self,
        report: ValidationReport,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        resolver: Optional[_FontResolver],
    ) -> None:
        _, _, width_emu, height_emu = region
        columns = max(len(row) for row in slide.table_rows)
        total_width_pt = width_emu / _EMU_PER_PT
        col_widths_pt = calculate_column_widths(slide.table_rows, columns, total_width_pt)
        used = 0.0
        for row_index, row in enumerate(slide.table_rows):
            lines = max(
                _measured_lines(
                    cell,
                    col_widths_pt[c] - 2 * _CELL_MARGIN_PT,
                    COMPARISON_FONT_PT,
                    resolver,
                    bold=(row_index == 0 or c == 0),
                )
                for c, cell in enumerate(row)
                if c < len(col_widths_pt)
            )
            used += lines * COMPARISON_FONT_PT * _LINE_HEIGHT + 2 * _CELL_MARGIN_PT
        available = height_emu / _EMU_PER_PT
        if used > available:
            self._overflow(report, slide, "comparison table", f"about {used:.0f} pt of table in a {available:.0f} pt area")

    def _fit_items(
        self,
        report: ValidationReport,
        slide: SlideData,
        label: str,
        items: Sequence[BodyItem],
        box: Any,
        layout: Any,
        width_share: float = 1.0,
        resolver: Optional[_FontResolver] = None,
    ) -> None:
        if not items:
            return
        texts = [(item.text, item.level) for item in items]
        self._fit(
            report, slide, label, texts, box, layout, False, None, width_share,
            is_list=True, resolver=resolver,
        )

    def _fit(
        self,
        report: ValidationReport,
        slide: SlideData,
        label: str,
        texts: Sequence[Tuple[str, int]],
        box: Any,
        layout: Any,
        is_title: bool,
        size: Optional[float],
        width_share: float = 1.0,
        is_list: bool = False,
        resolver: Optional[_FontResolver] = None,
        height_reserve_pt: float = 0.0,
    ) -> None:
        available = box.height / _EMU_PER_PT - 2 * _VERTICAL_INSET_PT - height_reserve_pt
        width = box.width * width_share / _EMU_PER_PT - 2 * _INSET_PT
        used = 0.0
        for text, level in texts:
            font = size or _font_size(box, layout, level, is_title)
            indent = _LEVEL_INDENT_PT * (level + 1) if is_list else 0.0
            lines = _measured_lines(
                text, width - indent, font, resolver, bold=is_title, is_title=is_title
            )
            used += lines * font * _LINE_HEIGHT + font * _PARAGRAPH_GAP
        if used > available:
            self._overflow(report, slide, label, f"about {used:.0f} pt of text in a {available:.0f} pt box")

    def _fit_table(
        self,
        report: ValidationReport,
        slide: SlideData,
        box: Any,
        resolver: Optional[_FontResolver] = None,
        *,
        region: Optional[Tuple[int, int, int, int]] = None,
        font_scale: float = 1.0,
    ) -> None:
        from docforge.renderers.pptx_renderer import content_subregions

        columns = max(len(row) for row in slide.table_rows)
        total_width_pt = box.width / _EMU_PER_PT
        col_widths_pt = calculate_column_widths(slide.table_rows, columns, total_width_pt)
        used = 0.0
        for row_index, row in enumerate(slide.table_rows):
            lines = max(
                _measured_lines(
                    cell, col_widths_pt[c] - 2 * _CELL_MARGIN_PT, TABLE_FONT_PT, resolver, bold=row_index == 0
                )
                for c, cell in enumerate(row)
                if c < len(col_widths_pt)
            )
            used += lines * TABLE_FONT_PT * _LINE_HEIGHT + 2 * _CELL_MARGIN_PT
        avail_h_emu = box.height
        if region is not None:
            table_region = content_subregions(
                slide, region, resolver, font_scale=font_scale
            ).primary
            avail_h_emu = table_region[3]
        available = avail_h_emu / _EMU_PER_PT
        if used > available:
            self._overflow(report, slide, "table", f"about {used:.0f} pt of table in a {available:.0f} pt area")

    def _overflow(self, report: ValidationReport, slide: SlideData, label: str, detail: str) -> None:
        self._add(report, "error", "deck_text_overflow", f"{self._slide_ref(slide)} {label} overflows its box: {detail}.")

    def _check_charts(self, slides: List[SlideData], report: ValidationReport) -> None:
        for slide in slides:
            if not slide.chart_type or slide.layout == "comparison":
                continue
            if slide.chart_type not in ALLOWED_CHART_TYPES:
                self._add(
                    report,
                    "error",
                    "deck_unknown_chart_type",
                    f"{self._slide_ref(slide)} specifies unknown chart type '{slide.chart_type}'. "
                    f"Allowed types: {', '.join(sorted(ALLOWED_CHART_TYPES))}.",
                )
                continue

            if not slide.table_rows or len(slide.table_rows) < 2:
                self._add(
                    report,
                    "error",
                    "deck_chart_missing_data",
                    f"{self._slide_ref(slide)} chart '{slide.chart_type}' requires a table with header and data rows.",
                )
                continue

            header = slide.table_rows[0]
            num_series = len(header) - 1
            if num_series < 1:
                self._add(
                    report,
                    "error",
                    "deck_chart_missing_series",
                    f"{self._slide_ref(slide)} chart '{slide.chart_type}' requires at least one series column.",
                )
                continue

            if slide.chart_type == "pie" and num_series > 1:
                self._add(
                    report,
                    "error",
                    "deck_chart_pie_multiple_series",
                    f"{self._slide_ref(slide)} pie chart has {num_series} series; pie charts support only a single series.",
                )

            for col_idx in range(1, len(header)):
                series_name = header[col_idx]
                for row_idx, row in enumerate(slide.table_rows[1:], start=2):
                    cell = row[col_idx] if col_idx < len(row) else ""
                    if parse_chart_number(cell) is None:
                        self._add(
                            report,
                            "error",
                            "deck_chart_non_numeric",
                            f"{self._slide_ref(slide)} chart series '{series_name}' has non-numeric cell '{cell}' at row {row_idx}.",
                        )

    def _check_material_and_sources(self, slides: List[SlideData], draft_dir: Path, report: ValidationReport) -> None:
        material_dir = draft_dir / "material"
        material_files = sorted(material_dir.glob("*.md")) if material_dir.is_dir() else []
        if not material_files:
            self._check_sources(slides, report)
            return

        # Only the material and the brief vouch for a figure, never the draft's own frontmatter.
        facts = Facts()
        for path in material_files + [draft_dir / "brief.md"]:
            if path.is_file():
                facts.add(path.read_text(encoding="utf-8", errors="replace"))

        texts = [text for slide in slides for text in self._slide_texts(slide)]
        draft_text = "\n".join(texts)
        missing = [t for t in NUMBER_PATTERN.findall(draft_text) if normalize_number(t) not in facts.numbers]
        missing += [f"{t}%" for t in PERCENT_PATTERN.findall(draft_text) if normalize_number(t) not in facts.percents]
        for token in dict.fromkeys(missing):
            self._add(
                report, "error", "deck_unsupported_figure",
                f"Figure '{token}' in the presentation is not in material/ or brief.md.",
            )
        for month, year in sorted(month_years(draft_text) - facts.dates, key=lambda d: (d[1], d[0])):
            self._add(
                report, "error", "deck_unsupported_date",
                f"Date '{month:02d}/{year}' in the presentation is not in material/ or brief.md.",
            )

        names = dict.fromkeys(
            word
            for text in texts
            for word, _ in name_candidates(Line("text", text, ""), False)
            if not facts.has_name(word)
        )
        if names:
            self._add(
                report, "warning", "deck_unsupported_name",
                f"Names not found in material/: {', '.join(names)}.",
            )

    @staticmethod
    def _slide_texts(slide: SlideData) -> List[str]:
        from docforge.sources import DECK_SECTION_NUMBER

        # A section number such as '2 · Design' numbers the part; it is not a claim,
        # as the citation checks already agree.
        texts = slide.visible_texts() + [line for line in slide.notes.splitlines() if line.strip()]
        return [DECK_SECTION_NUMBER.sub(lambda m: m.group("lead"), text) for text in texts]

    def _check_sources(self, slides: List[SlideData], report: ValidationReport) -> None:
        """With only a topic, figures need a citation on their own slide."""
        for slide in slides:
            if slide.source_citation:
                continue
            found = list(dict.fromkeys(NUMBER_PATTERN.findall("\n".join(self._slide_texts(slide)))))
            if found:
                self._add(
                    report, "warning", "deck_unsourced_figure",
                    f"{self._slide_ref(slide)} contains figure(s) ({', '.join(found)}) without a cited source. "
                    "Add a 'Source:' line or provide material/.",
                )

    def _check_density_and_count(
        self, slides: List[SlideData], ir: DocumentIR, draft_dir: Path, report: ValidationReport
    ) -> None:
        for slide in slides:
            if len(slide.bullets) > _MAX_BULLETS:
                self._add(
                    report, "warning", "deck_too_many_bullets",
                    f"{self._slide_ref(slide)} has {len(slide.bullets)} bullets (recommended maximum: {_MAX_BULLETS}).",
                )
            count = sum(len(plain_text(text).split()) for text in [slide.title] + [i.text for i in slide.body])
            if count > _MAX_WORDS:
                self._add(
                    report, "warning", "deck_too_many_words",
                    f"{self._slide_ref(slide)} has {count} words (recommended maximum: {_MAX_WORDS}).",
                )

        target = getattr(ir.frontmatter, "slides", None)
        brief = draft_dir / "brief.md"
        if not target and brief.is_file():
            match = re.search(r"Target Slides\*\*:\s*(\d+)", brief.read_text(encoding="utf-8"))
            target = int(match.group(1)) if match else None
        full_count = sum(1 for slide in slides if not slide.condensed_only)
        if target and abs(full_count - target) >= _SLIDE_COUNT_TOLERANCE:
            self._add(
                report, "warning", "deck_slide_count_mismatch",
                f"Presentation has {full_count} slides, but {target} were requested.",
            )

    def _generate_slide_previews(
        self,
        output_dir: Path,
        stem: str,
        report: ValidationReport,
        *,
        pdf_name: Optional[str] = None,
        suffix: str = "_slide",
    ) -> None:
        pdf_path = output_dir / (pdf_name or f"{stem}.pdf")
        if not pdf_path.is_file():
            return
        pdftoppm = shutil.which("pdftoppm")
        if pdftoppm is None:
            self._add(report, "warning", "deck_previews", "pdftoppm is not installed; no slide previews were generated.")
            return

        previews_dir = output_dir / "previews"
        previews_dir.mkdir(parents=True, exist_ok=True)
        prefix = f"{stem}{suffix}"
        for stale in list(previews_dir.glob(f"{prefix}-*.png")):
            stale.unlink()
        # Older builds named the full deck's previews ``draft_page-NN.png``;
        # clear those too so a stale page never sits beside the new slides.
        page_prefix = f"{stem}_page"
        for stale in list(previews_dir.glob(f"{page_prefix}-*.png")):
            stale.unlink()
        try:
            subprocess.run(
                [pdftoppm, "-png", "-r", "100", str(pdf_path), str(previews_dir / prefix)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                timeout=120,
            )
        except (OSError, subprocess.SubprocessError) as error:
            self._add(report, "warning", "deck_previews", f"Slide previews could not be generated: {error}")
            return
        report.preview_images.extend(
            img.resolve().as_posix() for img in sorted(previews_dir.glob(f"{prefix}-*.png"))
        )
