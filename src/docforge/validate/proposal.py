"""Proposal-specific validation rules: mandatory metadata, images, and financial figures."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional
from urllib.parse import unquote, urlparse

from lxml import html as lxml_html

from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.proposals import parse_currency_amount
from docforge.renderers.base import markdown_to_html
from docforge.sources import document_markdown

_TOTAL_LABEL = re.compile(r"^(?:sub\s*-?\s*total|total|importe\s+total|precio\s+total)\b", re.IGNORECASE)
_CURRENCY_AMOUNT = re.compile(r"[€$£]\s*\d[\d.,]*|\b\d[\d.,]*\s*(?:€|\$|£|(?:EUR|USD|GBP)\b)")
_EXPLICIT_TOTAL = re.compile(
    r"\b(?:importe\s+total|precio\s+total|coste\s+total|costo\s+total|total\s+amount)\b", re.IGNORECASE
)
_MAX_TOTAL_LABEL_WORDS = 4


def _is_total_label(cell: str) -> bool:
    return (
        bool(_TOTAL_LABEL.match(cell))
        and len(cell.split()) <= _MAX_TOTAL_LABEL_WORDS
        and parse_currency_amount(cell) is None
    )


def _signed_amount(text: str) -> Optional[float]:
    """Read an amount, treating a leading minus or accounting parentheses as negative."""
    amount = parse_currency_amount(text)
    if amount is None:
        return None
    negative = re.match(r"^[€$£]?\s*[-−–]", text) or (text.startswith("(") and text.endswith(")"))
    return -amount if negative else amount


class ProposalValidator:
    """Validates commercial proposal requirements, dates, images, and numeric coherence."""

    REQUIRED_FIELDS = ("client", "reference", "date", "valid_until")

    def check(self, ir: DocumentIR, root: Optional[Path], report: ValidationReport) -> None:
        self._check_required_fields_and_dates(ir, report)
        self._check_images(ir, root, report)
        self._check_financial_coherence(ir, root, report)

    def _check_required_fields_and_dates(self, ir: DocumentIR, report: ValidationReport) -> None:
        fm: Any = ir.frontmatter
        profile = getattr(ir, "profile", None)
        required = profile.required_frontmatter if profile else self.REQUIRED_FIELDS

        for field in required:
            val = getattr(fm, field, None)
            if val is None and ir.raw_frontmatter:
                val = ir.raw_frontmatter.get(field)
            if val is None or (isinstance(val, (str, list, dict)) and not val):
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule=f"proposal_missing_{field}",
                        message=f"Missing required proposal field '{field}'",
                        details={"field": field},
                    )
                )

        # Check date format and valid_until >= date
        date_obj = None
        if fm.date:
            try:
                date_obj = datetime.strptime(str(fm.date).strip(), "%Y-%m-%d").date()
            except ValueError:
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule="proposal_date_format",
                        message=f"Proposal date '{fm.date}' must be in YYYY-MM-DD format",
                    )
                )

        valid_until_obj = None
        if fm.valid_until:
            try:
                valid_until_obj = datetime.strptime(str(fm.valid_until).strip(), "%Y-%m-%d").date()
            except ValueError:
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule="proposal_date_format",
                        message=f"Proposal valid_until '{fm.valid_until}' must be in YYYY-MM-DD format",
                    )
                )

        if date_obj and valid_until_obj and valid_until_obj < date_obj:
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="proposal_valid_until_before_date",
                    message=(
                        f"Proposal validity end date ({fm.valid_until}) cannot be earlier "
                        f"than proposal date ({fm.date})"
                    ),
                    details={"date": str(fm.date), "valid_until": str(fm.valid_until)},
                )
            )

    def _check_images(self, ir: DocumentIR, root: Optional[Path], report: ValidationReport) -> None:
        sources: List[str] = []

        # Markdown image syntax: ![alt](src)
        for match in re.finditer(r"!\[.*?\]\((.*?)\)", ir.markdown_content):
            src = match.group(1).strip()
            # Clean possible title in markdown link: (src "title")
            src = src.split()[0] if src else ""
            if src:
                sources.append(src)

        # HTML img syntax: <img ... src="...">
        for match in re.finditer(r"""<img\s+[^>]*src=["'](.*?)["']""", ir.markdown_content, re.IGNORECASE):
            src = match.group(1).strip()
            if src and src not in sources:
                sources.append(src)

        draft_dir = ir.source_file.parent if ir.source_file else (root or Path("."))
        project_root = root.resolve() if root else draft_dir.resolve()

        for src in sources:
            parsed = urlparse(src)
            if parsed.scheme in ("http", "https", "ftp") or src.startswith("//"):
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule="proposal_image_remote",
                        message=f"Remote image URLs are forbidden in proposals: {src}",
                        details={"src": src},
                    )
                )
                continue

            clean_path = unquote(parsed.path)
            resolved_img = (draft_dir / clean_path).resolve()

            if not (resolved_img == project_root or project_root in resolved_img.parents):
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule="proposal_image_outside_project",
                        message=f"Referenced image is outside project directory: {src}",
                        details={"src": src, "resolved_path": str(resolved_img)},
                    )
                )
            elif not resolved_img.is_file():
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule="proposal_image_missing",
                        message=f"Referenced image does not exist: {src}",
                        details={"src": src, "resolved_path": str(resolved_img)},
                    )
                )

    def _check_financial_coherence(self, ir: DocumentIR, root: Optional[Path], report: ValidationReport) -> None:
        body_html = markdown_to_html(
            document_markdown(ir, root),
            diagram_style=ir.frontmatter.diagram_style,
            icon_theme=ir.frontmatter.icon_theme,
        )
        if not body_html.strip():
            return

        html_root = lxml_html.fragment_fromstring(body_html, create_parent="div")
        table_totals: List[float] = []

        # 1. Check table totals. Each total, subtotal included, closes the amounts above it,
        # so "Subtotal, VAT, Total" adds up as it reads.
        for table in html_root.xpath(".//table"):
            body = [[c.text_content().strip() for c in row.xpath("./th|./td")] for row in table.xpath(".//tr")[1:]]
            flags = [any(_is_total_label(cell) for cell in cells) for cells in body]
            columns = {
                index
                for cells, is_total in zip(body, flags, strict=False) if is_total
                for index, cell in enumerate(cells)
                if parse_currency_amount(cell) is not None
            }
            for column in sorted(columns):
                running, seen, unknown = 0.0, False, False
                for cells, is_total in zip(body, flags, strict=False):
                    text = cells[column] if column < len(cells) else ""
                    if not text:
                        continue
                    amount = _signed_amount(text)
                    if not is_total:
                        if amount is None or "%" in text:
                            unknown = True
                        else:
                            running, seen = running + amount, True
                        continue
                    if amount is None:
                        continue
                    if unknown or not seen:
                        table_totals.append(amount)
                        report.issues.append(ValidationIssue(
                            level="warning",
                            rule="proposal_table_total_indeterminate",
                            message=f"Could not determine or parse numeric sum for total column {column + 1}",
                        ))
                    elif abs(running - amount) > 0.01:
                        report.issues.append(ValidationIssue(
                            level="error",
                            rule="proposal_table_total_mismatch",
                            message=(
                                f"Table total mismatch in column {column + 1}: sum of items is "
                                f"{running:,.2f} but total row states {amount:,.2f}"
                            ),
                            details={"calculated_sum": running, "stated_total": amount},
                        ))
                    else:
                        table_totals.append(amount)
                    running, seen, unknown = amount, True, False

        # 2. Check text totals against table totals
        text_paragraphs = [p.text_content() for p in html_root.xpath(".//p|.//li|.//blockquote")]
        full_text = "\n".join(text_paragraphs)
        sentences = re.split(r"(?<!\d)\.(?:\s+|$)|[\n\r]+", full_text)

        for s in sentences:
            s_clean = s.strip()
            if not s_clean:
                continue
            if re.search(r"\b(importe\s+total|total\s+amount|precio\s+total|coste\s+total|costo\s+total|total)\b", s_clean, re.IGNORECASE):
                # Look for numbers/currency in this sentence
                # A bare "total of 3 phases" is no amount: prefer figures with a currency.
                matches = _CURRENCY_AMOUNT.findall(s_clean)
                if not matches and _EXPLICIT_TOTAL.search(s_clean):
                    matches = re.findall(r"\d[\d.,]*", s_clean)
                extracted = [amount for m in matches if (amount := parse_currency_amount(m)) is not None]

                if extracted and table_totals:
                    for amt in extracted:
                        if not any(abs(amt - tt) < 0.01 for tt in table_totals):
                            report.issues.append(
                                ValidationIssue(
                                    level="error",
                                    rule="proposal_text_total_mismatch",
                                    message=(
                                        f"Total amount cited in text ({amt:,.2f}) does not match table total "
                                        f"({table_totals[0]:,.2f})"
                                    ),
                                    details={"text_amount": amt, "table_totals": table_totals},
                                )
                            )
                elif re.search(r"\b(importe\s+total|precio\s+total|coste\s+total|costo\s+total|total\s+amount)\b", s_clean, re.IGNORECASE):
                    # Sentence explicitly discusses total figure, but no unambiguous number was parsed
                    report.issues.append(
                        ValidationIssue(
                            level="warning",
                            rule="proposal_text_total_indeterminate",
                            message=f"Text mentions total but figure could not be determined: '{s_clean}'",
                        )
                    )
