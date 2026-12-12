"""RFC (Request for Comments) design proposal document type for the architecture pack.

Follows the engineering RFC / design-doc standard (IETF RFC structure, Python PEP 1 lifecycle)
with RFC 2119 / RFC 8174 requirement keywords.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, ClassVar, List, Optional, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.models.document import ValidationIssue
from docforge.packs.architecture.adr_registry import get_known_adr_ids
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin, numbered

RFC_STATUSES = ("draft", "review", "accepted", "rejected", "withdrawn", "superseded")


class RfcFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the rfc doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("rfc_id", "RFC", "RFC", numbered("RFC")),
        ("status", "Estado", "Status", None),
        ("authors", "Autores", "Authors", None),
        ("reviewers", "Revisores", "Reviewers", None),
        ("review_until", "Revisión hasta", "Review until", None),
        ("resulting_adr", "ADR resultante", "Resulting ADR", numbered("ADR")),
    )

    model_config = ConfigDict(extra="forbid")

    rfc_id: int = Field(..., description="RFC identifier integer")
    status: str = Field(
        "draft",
        description="RFC lifecycle status (draft, review, accepted, rejected, withdrawn, superseded)",
    )
    authors: List[str] = Field(default_factory=list, description="Author(s) of the RFC")
    reviewers: List[str] = Field(default_factory=list, description="Reviewer(s) of the RFC")
    created: Optional[Union[date, str]] = Field(None, description="Creation date (YYYY-MM-DD)")
    review_until: Optional[Union[date, str]] = Field(None, description="Review deadline date (YYYY-MM-DD)")
    resulting_adr: Optional[Union[int, str]] = Field(
        None, description="ADR id resulting from an accepted RFC"
    )
    supersedes: Optional[Union[int, str, List[Union[int, str]]]] = Field(
        None, description="ID(s) of RFCs superseded by this record"
    )

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: str) -> str:
        cleaned = str(value or "").strip().lower()
        if cleaned not in RFC_STATUSES:
            valid = ", ".join(RFC_STATUSES)
            raise ValueError(f"Invalid status '{value}'. Must be one of: {valid}")
        return cleaned

    @field_validator("authors", "reviewers", mode="before")
    @classmethod
    def _validate_str_list(cls, value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value.strip()]
        if isinstance(value, list):
            return [str(v).strip() for v in value]
        return [str(value).strip()]


def next_rfc_id(root: Path) -> int:
    """The next free RFC number in ``workspace/rfc/``."""
    from docforge.scaffold import next_document_number

    return next_document_number(root, "rfc", "rfc_id")


def check_rfc(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate RFC specific rules: rfc_accepted_without_adr, rfc_adr_unknown, rfc_review_closed, rfc_keywords_lowercase."""
    fm = ir.frontmatter
    content = ir.markdown_content
    source_file = ir.source_file or Path("draft.md")
    status = getattr(fm, "status", "draft")
    resulting_adr = getattr(fm, "resulting_adr", None)

    # 1. rfc_accepted_without_adr (error): status: accepted without resulting_adr
    if status == "accepted" and (resulting_adr is None or str(resulting_adr).strip() == ""):
        issue = ValidationIssue(
            level="error",
            rule="rfc_accepted_without_adr",
            message="RFC with status 'accepted' must declare 'resulting_adr'",
        )
        report.issues.append(issue)
        report.is_valid = False

    # 2. rfc_adr_unknown (error): resulting_adr is not an existing ADR
    if resulting_adr is not None and str(resulting_adr).strip() != "":
        draft_dir = source_file.parent if source_file else None
        known_ids = get_known_adr_ids(root, draft_dir)
        m = re.search(r"\d+", str(resulting_adr))
        adr_id = int(m.group(0)) if m else -1
        if adr_id not in known_ids:
            issue = ValidationIssue(
                level="error",
                rule="rfc_adr_unknown",
                message=(
                    f"RFC resulting_adr references unknown ADR: ADR-{adr_id:04d}"
                    if adr_id >= 0
                    else f"RFC resulting_adr is not a valid ADR id: '{resulting_adr}'"
                ),
            )
            report.issues.append(issue)
            report.is_valid = False

    # 3. rfc_review_closed (warning): status: review and review_until is in the past
    review_until = getattr(fm, "review_until", None)
    if status == "review" and review_until:
        try:
            if isinstance(review_until, (datetime, date)):
                until_date = review_until if isinstance(review_until, date) else review_until.date()
            else:
                until_date = datetime.strptime(str(review_until).strip()[:10], "%Y-%m-%d").date()
            if until_date < date.today():
                issue = ValidationIssue(
                    level="warning",
                    rule="rfc_review_closed",
                    message=f"RFC status is 'review' but review_until date ({until_date.isoformat()}) is in the past",
                )
                report.issues.append(issue)
        except Exception:
            pass

    # 4. rfc_keywords_lowercase (warning): "must", "should", "may" used in lowercase in the detailed design
    lines = content.splitlines()
    in_design = False
    design_level: Optional[int] = None
    matching_lines: List[int] = []
    in_fence = False

    for idx, line in enumerate(lines, start=1):
        if re.match(r"^\s*(`{3,}|~{3,})", line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        hm = re.match(r"^(#{1,6})\s+(.*)", line)
        if hm:
            level = len(hm.group(1))
            heading_title = hm.group(2)
            if not in_design:
                if (
                    re.search(
                        r"(proposal|detailed\s+design|propuesta|diseño\s+detallado)",
                        heading_title,
                        re.IGNORECASE,
                    )
                    or "{#sec-proposal}" in heading_title
                    or "{#sec-detailed_design}" in heading_title
                ):
                    in_design = True
                    design_level = level
            else:
                if level <= (design_level or 1):
                    in_design = False

        if in_design and not hm:
            # Check for lowercase keywords "must", "should", "may" (RFC 8174 requires uppercase MUST, SHOULD, MAY)
            if re.search(r"\b(must|should|may)\b", line):
                matching_lines.append(idx)

    if matching_lines:
        lines_str = ", ".join(str(l) for l in matching_lines)  # noqa: E741
        issue = ValidationIssue(
            level="warning",
            rule="rfc_keywords_lowercase",
            message=f"RFC requirement keywords in lowercase in detailed design (RFC 8174 requires uppercase MUST, SHOULD, MAY): lines {lines_str}",
            details={"line": matching_lines[0]},
        )
        report.issues.append(issue)
