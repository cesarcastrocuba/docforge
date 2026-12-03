"""Architecture Contract and Statement of Architecture Work, following TOGAF Standard 10th Edition.

Covers two architecture governance deliverables:
1. Statement of Architecture Work: request and background, scope, vision reference, roles and
   responsibilities, approach, plan and deliverables, acceptance criteria, risks, approvals.
2. Architecture Contract: parties, scope, architecture and principles to comply with,
   deliverables, conformance requirements, measures, governance and dispensations, change
   process, sign-off.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

CONTRACT_SIGNATURES_MARKER = "<!-- contract-signatures -->"
CONTRACT_SIGNATURES_TABLE_ID = "tbl-contract-signatures"

CONTRACT_KINDS = ("statement-of-work", "contract")
CONTRACT_STATUSES = ("draft", "agreed", "signed", "closed")

# Sections required per kind: list of (section_id, list_of_acceptable_titles, descriptive_name)
_SOW_REQUIRED_SECTIONS: Sequence[Tuple[str, Sequence[str], str]] = (
    (
        "request_and_background",
        ("Request and Background", "Solicitud y Antecedentes"),
        "Request and Background",
    ),
    (
        "scope",
        ("Scope", "Alcance"),
        "Scope",
    ),
    (
        "architecture_vision_reference",
        ("Architecture Vision Reference", "Referencia a la Visión de Arquitectura", "Architecture Vision", "Visión de Arquitectura"),
        "Architecture Vision Reference",
    ),
    (
        "roles_and_responsibilities",
        ("Roles and Responsibilities", "Roles y Responsabilidades"),
        "Roles and Responsibilities",
    ),
    (
        "approach",
        ("Approach", "Enfoque"),
        "Approach",
    ),
    (
        "plan_and_deliverables",
        ("Plan and Deliverables", "Plan y Entregables"),
        "Plan and Deliverables",
    ),
    (
        "acceptance_criteria",
        ("Acceptance Criteria", "Criterios de Aceptación"),
        "Acceptance Criteria",
    ),
    (
        "risks",
        ("Risks", "Riesgos"),
        "Risks",
    ),
    (
        "approvals",
        ("Approvals", "Aprobaciones", "Approvals and Sign-off", "Aprobaciones y Firmas"),
        "Approvals",
    ),
)

_CONTRACT_REQUIRED_SECTIONS: Sequence[Tuple[str, Sequence[str], str]] = (
    (
        "parties",
        ("Parties", "Partes"),
        "Parties",
    ),
    (
        "scope",
        ("Scope", "Alcance"),
        "Scope",
    ),
    (
        "architecture_and_principles",
        (
            "Architecture and Principles to Comply With",
            "Arquitectura y Principios de Cumplimiento",
            "Architecture and Principles",
            "Arquitectura y Principios",
        ),
        "Architecture and Principles to Comply With",
    ),
    (
        "deliverables",
        ("Deliverables", "Entregables"),
        "Deliverables",
    ),
    (
        "conformance_requirements",
        ("Conformance Requirements", "Requisitos de Conformidad"),
        "Conformance Requirements",
    ),
    (
        "measures",
        ("Measures", "Métricas y Medidas", "Métricas", "Medidas"),
        "Measures",
    ),
    (
        "governance_and_dispensations",
        ("Governance and Dispensations", "Gobierno y Dispensas"),
        "Governance and Dispensations",
    ),
    (
        "change_process",
        ("Change Process", "Proceso de Cambio"),
        "Change Process",
    ),
    (
        "sign_off",
        ("Sign-off", "Sign-Off", "Firma y Aceptación", "Firma", "Firmas"),
        "Sign-off",
    ),
)


class Signatory(BaseModel):
    """Signatory in an architecture contract or statement of architecture work."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Full name of signatory")
    role: str = Field(..., description="Role or title of signatory")
    date: Optional[str] = Field(None, description="Signature date YYYY-MM-DD")
    organization: Optional[str] = Field(None, description="Organization or department of signatory")

    @field_validator("date", mode="before")
    @classmethod
    def _coerce_date(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value).strip() or None


class ArchContractFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the arch-contract doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("kind", "Tipo", "Kind", None),
        ("initiative", "Iniciativa", "Initiative", None),
        ("parties", "Partes", "Parties", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
    )

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(..., description="Kind: statement-of-work | contract")
    initiative: str = Field(..., description="Name of the architecture initiative")
    parties: List[str] = Field(
        default_factory=list, description="Parties entering into the contract or statement of work"
    )
    version: Optional[str] = Field("1.0.0", description="Document version")
    status: str = Field("draft", description="Status: draft | agreed | signed | closed")
    signatories: List[Signatory] = Field(
        default_factory=list, description="Signatories with name, role, date, organization"
    )

    @field_validator("kind")
    @classmethod
    def _validate_kind(cls, value: str) -> str:
        cleaned = str(value or "").strip().lower()
        if cleaned not in CONTRACT_KINDS:
            valid = ", ".join(CONTRACT_KINDS)
            raise ValueError(f"Invalid kind '{value}'. Must be one of: {valid}")
        return cleaned

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: str) -> str:
        cleaned = str(value or "").strip().lower()
        if cleaned not in CONTRACT_STATUSES:
            valid = ", ".join(CONTRACT_STATUSES)
            raise ValueError(f"Invalid status '{value}'. Must be one of: {valid}")
        return cleaned

    @field_validator("parties", mode="before")
    @classmethod
    def _parties_list(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [p.strip() for p in value.split(",") if p.strip()]
        return value


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def _escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _table(
    headers: Sequence[str], rows: Sequence[Sequence[Any]], aligns: Sequence[str]
) -> str:
    separators = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(separators[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_escape(cell) for cell in row) + " |" for row in rows)
    return "\n".join(lines)


def _caption(language: str, caption_id: str, english: str, spanish_text: str) -> str:
    text = spanish_text if _spanish(language) else english
    return f": {text} {{#{caption_id}}}"


def contract_signatures_table(
    signatories: Sequence[Any], language: str = "en"
) -> str:
    """Build sign-off table from signatories."""
    spanish = _spanish(language)
    headers = (
        ["Firmante", "Rol / Organización", "Fecha de Firma", "Estado"]
        if spanish
        else ["Signatory", "Role / Organization", "Date Signed", "Status"]
    )

    rows: List[List[str]] = []
    for sig in signatories:
        name = getattr(sig, "name", None) or (sig.get("name") if isinstance(sig, dict) else "")
        role = getattr(sig, "role", None) or (sig.get("role") if isinstance(sig, dict) else "")
        org = getattr(sig, "organization", None) or (sig.get("organization") if isinstance(sig, dict) else "")
        sig_date = getattr(sig, "date", None) or (sig.get("date") if isinstance(sig, dict) else "")

        role_desc = f"{_text(role)} ({_text(org)})" if org and role else (_text(role) or _text(org))
        date_str = _text(sig_date)
        if date_str:
            status_str = "Firmado" if spanish else "Signed"
        else:
            date_str = "—"
            status_str = "Pendiente" if spanish else "Pending"

        rows.append([_text(name), role_desc, date_str, status_str])

    return _table(headers, rows, ["left", "left", "center", "center"])


def expand_contract_signatures(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Preprocessor: replace ``<!-- contract-signatures -->`` with generated table."""
    if getattr(frontmatter, "doc_type", "") != "arch-contract":
        return markdown
    if CONTRACT_SIGNATURES_MARKER not in markdown:
        return markdown

    language = _text(getattr(frontmatter, "language", "")) or "en"
    raw_signatories = getattr(frontmatter, "signatories", None) or []
    if raw_signatories:
        rendered = contract_signatures_table(raw_signatories, language) + "\n\n" + _caption(
            language,
            CONTRACT_SIGNATURES_TABLE_ID,
            "Architecture contract signatories and approvals",
            "Firmantes y aprobaciones del contrato de arquitectura",
        )
    else:
        note = (
            "_No hay firmantes registrados._"
            if _spanish(language)
            else "_No signatories recorded._"
        )
        rendered = note

    return markdown.replace(CONTRACT_SIGNATURES_MARKER, rendered)


def _extract_section(
    markdown: str, section_id: str, titles: Sequence[str]
) -> Optional[str]:
    """Extract section body skipping fenced code blocks and matching anchor or whole clean title."""
    lines = markdown.splitlines()
    start_idx: Optional[int] = None
    target_level: Optional[int] = None
    in_fence = False
    fence_char = ""
    fence_len = 0

    expected_id = f"sec-{section_id}".casefold()
    alt_id = section_id.casefold()
    expected_titles = [t.casefold() for t in titles]

    for i, line in enumerate(lines):
        stripped = line.strip()
        m_fence = re.match(r"^(`{3,}|~{3,})", stripped)
        if m_fence:
            marker = m_fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue

        if in_fence:
            continue

        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            heading_content = m.group(2).strip()

            if start_idx is None:
                matched = False
                # 1. Match explicit ID anchor: {#sec-...} or {#...}
                m_anchor = re.search(r"\{#([^}]+)\}", heading_content)
                if m_anchor:
                    anchor = m_anchor.group(1).strip().casefold()
                    if anchor == expected_id or anchor == alt_id:
                        matched = True

                # 2. Match whole clean title
                if not matched:
                    clean_title = re.sub(r"\{#[^}]+\}", "", heading_content).strip()
                    clean_title = re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", clean_title).strip()
                    if clean_title.casefold() in expected_titles:
                        matched = True

                if matched:
                    target_level = level
                    start_idx = i + 1
            else:
                if level <= (target_level or 1):
                    return "\n".join(lines[start_idx:i])

    if start_idx is not None:
        return "\n".join(lines[start_idx:])
    return None


def check_arch_contract(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate arch-contract rules: contract_signed_without_signatures, contract_missing_section, contract_acceptance_empty."""
    fm = ir.frontmatter
    content = ir.markdown_content

    kind = str(getattr(fm, "kind", "statement-of-work") or "statement-of-work").strip().lower()
    status = str(getattr(fm, "status", "draft") or "draft").strip().lower()
    signatories = getattr(fm, "signatories", None) or []

    # 1. contract_signed_without_signatures (error, status signed but a signatory without date)
    if status == "signed":
        if not signatories:
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="contract_signed_without_signatures",
                    message="Document status is 'signed' but no signatories are recorded",
                )
            )
            report.is_valid = False
        else:
            for sig in signatories:
                sig_name = getattr(sig, "name", None) or (sig.get("name") if isinstance(sig, dict) else "Unknown")
                sig_date = getattr(sig, "date", None) or (sig.get("date") if isinstance(sig, dict) else None)
                if not sig_date or not str(sig_date).strip():
                    report.issues.append(
                        ValidationIssue(
                            level="error",
                            rule="contract_signed_without_signatures",
                            message=f"Signatory '{sig_name}' lacks a signature date in signed contract",
                        )
                    )
                    report.is_valid = False

    # 2. contract_missing_section (error, a section required by kind is absent)
    required_specs = _CONTRACT_REQUIRED_SECTIONS if kind == "contract" else _SOW_REQUIRED_SECTIONS
    for sec_id, titles, desc_name in required_specs:
        sec_text = _extract_section(content, sec_id, titles)
        if sec_text is None:
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="contract_missing_section",
                    message=f"Required section for {kind} '{desc_name}' ({sec_id}) is missing",
                )
            )
            report.is_valid = False

    # 3. contract_acceptance_empty (warning, acceptance section is empty)
    if kind == "contract":
        acceptance_sec = _extract_section(
            content, "conformance_requirements", ("Conformance Requirements", "Requisitos de Conformidad")
        )
    else:
        acceptance_sec = _extract_section(
            content, "acceptance_criteria", ("Acceptance Criteria", "Criterios de Aceptación")
        )

    if acceptance_sec is not None:
        # Strip comments, markers, fenced code blocks, and subheadings
        clean = re.sub(r"<!--.*?-->", "", acceptance_sec, flags=re.DOTALL)
        clean = re.sub(r"^(`{3,}|~{3,})[\s\S]*?\1", "", clean, flags=re.MULTILINE)
        clean = re.sub(r"^#{1,6}\s+.*$", "", clean, flags=re.MULTILINE).strip()
        if not clean:
            report.issues.append(
                ValidationIssue(
                    level="warning",
                    rule="contract_acceptance_empty",
                    message="Acceptance criteria or conformance requirements section is empty",
                )
            )
