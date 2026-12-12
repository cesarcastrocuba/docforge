"""Validation of long-document features: cross-references, duplicate IDs, and section skeletons."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from diagramforge import find_diagram_blocks

from docforge.longdoc.processor import (
    CROSSREF_PATTERN,
    EXPLICIT_ID_PATTERN,
    TABLE_CAPTION_LINE_PATTERN,
)
from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.profiles import DocumentProfile, get_profile

CODE_FENCE_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})")
HTML_COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)
IMAGE_PATTERN = re.compile(r"!\[(.*?)\]\((.*?)\)(?:\{#(.*?)\})?")


def _visible_lines_and_blocks(markdown: str) -> List[Tuple[int, str]]:
    """Return line numbers and visible text (excluding fenced code and inline code)."""
    lines = markdown.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    visible: List[Tuple[int, str]] = []

    for idx, line in enumerate(lines, start=1):
        fence_match = CODE_FENCE_PATTERN.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                continue

        if in_fence:
            continue

        # Strip inline code spans
        cleaned = re.sub(r"`[^`]*`", " ", line)
        # Strip comments
        cleaned = re.sub(r"<!--.*?-->", " ", cleaned)
        visible.append((idx, cleaned))

    return visible


class LongDocValidator:
    """Validates cross-references, IDs, and section requirements in long documents."""

    def _add_issue(
        self,
        report: ValidationReport,
        level: str,
        rule: str,
        message: str,
        line: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        det = dict(details) if details else {}
        if line is not None:
            det["line"] = line
        report.issues.append(
            ValidationIssue(
                level=level,
                rule=rule,
                message=message,
                details=det if det else None,
            )
        )
        if level.lower() == "error":
            report.is_valid = False

    def validate(
        self,
        ir: DocumentIR,
        root: Optional[Path] = None,
        profile: Optional[DocumentProfile] = None,
    ) -> ValidationReport:
        if profile is None:
            profile = get_profile(ir.frontmatter.doc_type, root)
        report = ValidationReport(
            target_path=ir.source_file or Path("draft.md"), is_valid=True, issues=[]
        )
        self.check(ir, root, report, profile)
        return report

    def check(
        self,
        ir: DocumentIR,
        root: Optional[Path],
        report: ValidationReport,
        profile: DocumentProfile,
    ) -> None:
        fm = ir.frontmatter
        markdown = ir.markdown_content

        # 1. Collect all defined IDs
        defined_ids: Dict[str, int] = {}  # id -> line number
        duplicate_ids: Set[str] = set()

        # Find heading IDs and image IDs
        lines = markdown.splitlines()
        for line_no, line in enumerate(lines, start=1):
            # Check explicit ID on headings: ## Title {#sec-id}
            if line.lstrip().startswith("#"):
                m = EXPLICIT_ID_PATTERN.search(line)
                if m:
                    label_id = m.group(1)
                    if label_id in defined_ids:
                        duplicate_ids.add(label_id)
                    else:
                        defined_ids[label_id] = line_no

            # Check table captions: : Caption {#tbl-id}
            tbl_match = TABLE_CAPTION_LINE_PATTERN.match(line.strip())
            if tbl_match:
                m = EXPLICIT_ID_PATTERN.search(tbl_match.group(1))
                if m:
                    tbl_id = m.group(1)
                    if tbl_id in defined_ids:
                        duplicate_ids.add(tbl_id)
                    else:
                        defined_ids[tbl_id] = line_no

            # Check image captions: ![Alt](url){#fig-id}
            for img_match in IMAGE_PATTERN.finditer(line):
                fig_id = img_match.group(3)
                if fig_id:
                    if fig_id in defined_ids:
                        duplicate_ids.add(fig_id)
                    else:
                        defined_ids[fig_id] = line_no

        # Check diagram blocks with id: fig-...
        for block in find_diagram_blocks(markdown):
            # Extract id from YAML
            for d_line in block.source.splitlines():
                d_match = re.match(r"^\s*id:\s*([A-Za-z0-9:_-]+)\s*$", d_line)
                if d_match:
                    diag_id = d_match.group(1)
                    if diag_id in defined_ids:
                        duplicate_ids.add(diag_id)
                    else:
                        defined_ids[diag_id] = block.line

        # Report duplicate IDs
        for dup_id in sorted(duplicate_ids):
            self._add_issue(
                report,
                level="error",
                rule="xref_duplicate",
                message=f"Duplicate identifier '{dup_id}'",
                line=defined_ids.get(dup_id),
            )

        # 2. Collect references (@prefix-...)
        referenced_ids: Set[str] = set()
        visible_lines = _visible_lines_and_blocks(markdown)
        for line_no, line_text in visible_lines:
            for xref_match in CROSSREF_PATTERN.finditer(line_text):
                ref_id = xref_match.group(1)
                referenced_ids.add(ref_id)
                if ref_id not in defined_ids:
                    # Also check if it references standard auto annex IDs like ann-a, ann-b
                    if not re.match(r"^ann-[a-z]$", ref_id):
                        self._add_issue(
                            report,
                            level="error",
                            rule="xref_unknown",
                            message=f"Unknown cross-reference '@{ref_id}'",
                            line=line_no,
                        )

        # 3. Check require_caption_ids
        require_caption_ids = getattr(fm, "require_caption_ids", None)
        if require_caption_ids is None:
            require_caption_ids = profile.require_caption_ids

        if require_caption_ids:
            for line_no, line in enumerate(lines, start=1):
                # Table caption missing ID
                tbl_match = TABLE_CAPTION_LINE_PATTERN.match(line.strip())
                if tbl_match:
                    m = EXPLICIT_ID_PATTERN.search(tbl_match.group(1))
                    if not m:
                        self._add_issue(
                            report,
                            level="error",
                            rule="caption_missing_id",
                            message=f"Table caption missing explicit identifier: '{tbl_match.group(1)}'",
                            line=line_no,
                        )
                # Image caption missing ID
                for img_match in IMAGE_PATTERN.finditer(line):
                    alt_text = img_match.group(1).strip()
                    fig_id = img_match.group(3)
                    if alt_text and not fig_id:
                        self._add_issue(
                            report,
                            level="error",
                            rule="caption_missing_id",
                            message=f"Figure caption missing explicit identifier: '{alt_text}'",
                            line=line_no,
                        )

            # Diagram blocks missing ID
            for block in find_diagram_blocks(markdown):
                has_id = any(
                    re.match(r"^\s*id:\s*([A-Za-z0-9:_-]+)\s*$", d_line)
                    for d_line in block.source.splitlines()
                )
                if not has_id:
                    self._add_issue(
                        report,
                        level="error",
                        rule="caption_missing_id",
                        message=f"Diagram missing explicit identifier (line {block.line})",
                        line=block.line,
                    )

        # 4. Check require_references
        require_refs = getattr(fm, "require_references", None)
        if require_refs is None:
            require_refs = profile.require_references

        if require_refs:
            for def_id, line_no in sorted(defined_ids.items()):
                if def_id.startswith(("fig-", "tbl-")) and def_id not in referenced_ids:
                    self._add_issue(
                        report,
                        level="warning",
                        rule="figure_unreferenced",
                        message=f"Figure or table '{def_id}' is never referenced",
                        line=line_no,
                    )

        # 5. Check sections
        sections_check = getattr(fm, "sections_check", None)
        if sections_check is None:
            sections_check = profile.sections_check

        if sections_check and profile.sections:
            self._validate_sections(ir, report, profile)

    def _validate_sections(
        self, ir: DocumentIR, report: ValidationReport, profile: DocumentProfile
    ) -> None:
        fm = ir.frontmatter
        markdown = ir.markdown_content
        lines = markdown.splitlines()

        # Parse headings in document
        doc_headings: List[Dict[str, Any]] = []
        for line_no, line in enumerate(lines, start=1):
            if line.lstrip().startswith("#"):
                m_level = len(line) - len(line.lstrip("#"))
                raw_title = line.lstrip("#").strip()
                id_m = EXPLICIT_ID_PATTERN.search(raw_title)
                explicit_id = id_m.group(1) if id_m else None
                clean_title = EXPLICIT_ID_PATTERN.sub("", raw_title).strip()
                # Remove number prefix if present: "1. Executive Summary" -> "Executive Summary"
                clean_title = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", clean_title).strip()
                doc_headings.append(
                    {
                        "level": m_level,
                        "raw": line,
                        "title": clean_title,
                        "id": explicit_id,
                        "line": line_no,
                    }
                )

        found_sections: Dict[str, Dict[str, Any]] = {}

        for sec in profile.sections:
            if sec.id in ("cover", "toc"):
                continue

            # Look for matching heading
            matched_heading: Optional[Dict[str, Any]] = None
            for h in doc_headings:
                if h["id"] == f"sec-{sec.id}" or h["id"] == sec.id:
                    matched_heading = h
                    break
                # Match title
                sec_es = sec.title.get("es", "").casefold()
                sec_en = sec.title.get("en", "").casefold()
                h_title = h["title"].casefold()
                if (sec_es and sec_es == h_title) or (sec_en and sec_en == h_title):
                    matched_heading = h
                    break

            if matched_heading is None:
                if sec.required:
                    self._add_issue(
                        report,
                        level="error",
                        rule="section_missing",
                        message=f"Required section '{sec.id}' is missing",
                    )
            else:
                found_sections[sec.id] = matched_heading
                # Check if section is empty
                h_line = matched_heading["line"]
                # Find the next heading's line
                # The section runs to the next heading of its level or higher,
                # so text under its subsections counts (MADR's pros and cons).
                next_h_line = len(lines) + 1
                for h in doc_headings:
                    if h["line"] > h_line and h["level"] <= matched_heading["level"]:
                        next_h_line = min(next_h_line, h["line"])

                section_text = "\n".join(
                    line
                    for line in lines[h_line : next_h_line - 1]
                    if not line.lstrip().startswith("#")
                )
                # Remove HTML comments
                clean_text = HTML_COMMENT_PATTERN.sub("", section_text).strip()
                if not clean_text:
                    self._add_issue(
                        report,
                        level="warning",
                        rule="section_empty",
                        message=f"Section '{sec.id}' is empty",
                        line=h_line,
                    )

        # Check section order if strict
        section_order = getattr(fm, "section_order", None) or profile.section_order or "loose"
        if section_order == "strict":
            declared_order = [s.id for s in profile.sections if s.id not in ("cover", "toc") and s.id in found_sections]
            actual_order = sorted(declared_order, key=lambda sid: found_sections[sid]["line"])
            if declared_order != actual_order:
                # Find the first misplaced section
                for decl_id, act_id in zip(declared_order, actual_order, strict=False):
                    if decl_id != act_id:
                        self._add_issue(
                            report,
                            level="error",
                            rule="section_order",
                            message=f"Section '{act_id}' appears out of declared order",
                            line=found_sections[act_id]["line"],
                        )
                        break
