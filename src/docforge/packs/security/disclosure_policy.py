"""Vulnerability disclosure policy, doc type ``disclosure-policy``.

How an organisation receives, handles and publishes reports of vulnerabilities in its products
and services, following ISO/IEC 29147:2018 (vulnerability disclosure) and ISO/IEC 30111:2019
(vulnerability handling processes). The policy is published with an RFC 9116 ``security.txt``,
which the type generates from the frontmatter: ``Contact`` and ``Expires`` are required there,
and ``Expires`` should be less than a year ahead. A manufacturer of products with digital
elements also states how it meets the reporting duty of the Cyber Resilience Act (Regulation
(EU) 2024/2847, Article 14) when ``cra: true``.

``data.timelines`` (optional) holds ``stage`` (``acknowledge``, ``triage``, ``fix`` or
``disclose``), ``target_days`` and ``note``. ``<!-- disclosure-timelines -->`` and
``<!-- security-txt -->`` become a table and the ``security.txt`` file.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import (
    CoverField,
    CoverMetaMixin,
    choices,
    label,
    load,
    normalize,
)

STAGES = {
    "acknowledge": ("Acknowledge the report", "Acuse de recibo"),
    "triage": ("Triage and first assessment", "Triaje y primera valoración"),
    "fix": ("Fix or mitigation available", "Corrección o mitigación disponible"),
    "disclose": ("Public disclosure", "Divulgación pública"),
}
STAGE_ALIASES = {"acknowledgement": "acknowledge", "remediate": "fix", "remediation": "fix", "publish": "disclose"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

TIMELINES_MARKER = "<!-- disclosure-timelines -->"
SECURITY_TXT_MARKER = "<!-- security-txt -->"
MARKERS = (TIMELINES_MARKER, SECURITY_TXT_MARKER)


class DisclosurePolicyFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the disclosure-policy doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("organisation", "Organización", "Organisation", None),
        ("report_to", "Dónde informar", "Report to", None),
        ("version", "Versión", "Version", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    organisation: Optional[str] = Field(None, description="Who publishes the policy")
    report_to: List[str] = Field(default_factory=list, description="Where to report: e-mail addresses or https URLs")
    policy_url: Optional[str] = Field(None, description="Where the policy is published (https)")
    expires: Optional[str] = Field(None, description="Date the security.txt stops being valid (RFC 9116)")
    languages: List[str] = Field(default_factory=list, description="Languages reports may be written in, such as en, es")
    encryption: Optional[str] = Field(None, description="URL of the key to encrypt reports with")
    cra: Optional[bool] = Field(None, description="The organisation makes products with digital elements under the CRA")
    version: Optional[str] = Field(None, description="Version of the policy")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Product security team (PSIRT)")

    @field_validator("report_to", "languages", mode="before")
    @classmethod
    def _as_list(cls, value: Any) -> List[str]:
        return list(t.items(value)) if value is not None else []

    @field_validator("expires", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)

    @field_validator("version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)


def contact_uri(value: str) -> str:
    """An RFC 9116 ``Contact`` value: an e-mail address becomes a ``mailto:`` URI."""
    return f"mailto:{value}" if EMAIL.match(value) else value


def security_txt(frontmatter: Any) -> str:
    lines = [f"Contact: {contact_uri(contact)}" for contact in getattr(frontmatter, "report_to", None) or []]
    expires = getattr(frontmatter, "expires", None)
    if expires:
        lines.append(f"Expires: {expires}T00:00:00Z")
    if getattr(frontmatter, "encryption", None):
        lines.append(f"Encryption: {frontmatter.encryption}")
    if getattr(frontmatter, "languages", None):
        lines.append(f"Preferred-Languages: {', '.join(frontmatter.languages)}")
    if getattr(frontmatter, "policy_url", None):
        lines.append(f"Policy: {frontmatter.policy_url}")
    return "```text\n" + "\n".join(lines) + "\n```"


def build_timelines(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [
        [label(STAGES, normalize(r.get("stage"), STAGES, STAGE_ALIASES), r.get("stage"), language),
         t.text(r.get("target_days")), t.text(r.get("note"))]
        for r in rows
    ]
    headers = (
        ["Etapa", "Plazo objetivo (días)", "Nota"] if t.spanish(language) else ["Stage", "Target (days)", "Note"]
    )
    return t.table(headers, body, t.pick(language, "What a reporter can expect", "Qué puede esperar quien informa"),
                   "tbl-disclosure-timelines", aligns=["left", "right", "left"])


def expand_disclosure_policy(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the timeline and security.txt markers."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("timelines") or []
        return {
            TIMELINES_MARKER: build_timelines(rows, language) if rows else t.note(
                language, "No timelines declared: add `data.timelines` with stage and target_days.",
                "No se han declarado plazos: añade `data.timelines` con stage y target_days.",
            ),
            SECURITY_TXT_MARKER: security_txt(frontmatter),
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="disclosure-policy", markers=MARKERS, build=build, sources=("timelines",),
    )


def check_disclosure_policy(ir: Any, root: Optional[Path], report: Any) -> None:
    """A contact and a valid expiry for security.txt, known stages in order, the CRA duty when it applies."""
    say = t.Reporter(report)
    frontmatter = ir.frontmatter
    contacts = getattr(frontmatter, "report_to", None) or []
    if not contacts:
        say.error("disclosure_contact_missing", "No report_to: say where to report (an e-mail address or an https URL)")
    for contact in contacts:
        if not (EMAIL.match(contact) or contact.startswith(("https://", "mailto:", "tel:"))):
            say.error("disclosure_contact_invalid", f"Contact '{contact}' is not an e-mail address or an https, mailto or tel URI (RFC 9116)")
    expires = t.iso_date(getattr(frontmatter, "expires", None))
    today = t.iso_date(getattr(frontmatter, "date", None)) or date.today().isoformat()
    if expires is None:
        say.error("disclosure_expires_missing", "No expires date: RFC 9116 requires Expires in security.txt")
    elif expires <= today:
        say.error("disclosure_expires_past", f"security.txt expired on {expires}; set a date after the document date")
    elif date.fromisoformat(expires) > date.fromisoformat(today) + timedelta(days=366):
        say.warning("disclosure_expires_far", f"Expires {expires} is more than a year ahead; RFC 9116 recommends less than a year")
    for field in ("policy_url", "encryption"):
        value = getattr(frontmatter, field, None)
        if value and not value.startswith("https://"):
            say.error("disclosure_url_insecure", f"{field} '{value}' must be an https URL (RFC 9116)")
    rows = load(ir, root, say, "timelines", "disclosure")
    if rows is None:
        return
    order = list(STAGES)
    previous: List[Tuple[int, float]] = []
    for row in rows:
        stage = normalize(row.get("stage"), STAGES, STAGE_ALIASES)
        if stage is None:
            say.error("disclosure_stage_invalid", f"Stage '{t.text(row.get('stage'))}' is unknown; use {choices(STAGES)}")
            continue
        days = t.decimal(row.get("target_days"))
        if days is None or days < 0:
            say.error("disclosure_days_invalid", f"Stage {stage} has target_days '{t.text(row.get('target_days'))}'; use a number of days")
            continue
        index = order.index(stage)
        for other_index, other_days in previous:
            if other_index < index and other_days > days:
                say.warning("disclosure_stage_order", f"Stage {stage} ({days:g} days) is due before {order[other_index]} ({other_days:g} days)")
        previous.append((index, days))
    if getattr(frontmatter, "cra", None) and not re.search(r"ENISA|CSIRT|2024/2847|Cyber Resilience Act", ir.markdown_content, re.I):
        say.warning(
            "disclosure_cra_missing",
            "cra is true but the policy does not say how actively exploited vulnerabilities are reported to the CSIRT "
            "and ENISA (Regulation (EU) 2024/2847, Article 14)",
        )
