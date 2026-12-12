"""Architecture principles: fields, generated principle sections and checks.

The document type follows the TOGAF architecture principle template: a name, a
statement, a rationale and the implications, grouped by the four architecture
domains (business, data, application and technology).
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

PRINCIPLE_DOMAINS = ("business", "data", "application", "technology")
PRINCIPLES_MARKER = "<!-- principles -->"

_ALIASES = {
    "statement": ("statement", "declaracion"),
    "rationale": ("rationale", "justificacion"),
    "implications": ("implications", "implicaciones"),
    "status": ("status", "estado"),
}

_LABELS = {
    "en": {
        "statement": "Statement",
        "rationale": "Rationale",
        "implications": "Implications",
        "status": "Status",
        "domain": "Domain",
    },
    "es": {
        "statement": "Declaración",
        "rationale": "Justificación",
        "implications": "Implicaciones",
        "status": "Estado",
        "domain": "Dominio",
    },
}


class PrinciplesFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the principles doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("scope", "Alcance", "Scope", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    scope: Optional[str] = Field(None, description="Business, programme or portfolio the principles govern")
    owner: Optional[str] = Field(None, description="Body accountable for the principles")


def is_spanish(language: Any) -> bool:
    return str(language or "").lower().startswith("es")


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _domain_display(value: Any) -> str:
    text = _text(value)
    return text[:1].upper() + text[1:] if text else ""


def _domain_rank(value: Any) -> int:
    key = _text(value).casefold()
    return PRINCIPLE_DOMAINS.index(key) if key in PRINCIPLE_DOMAINS else len(PRINCIPLE_DOMAINS)


def _principle_block(row: Mapping[str, Any], language: str) -> str:
    labels = _LABELS["es" if is_spanish(language) else "en"]
    identifier = _text(row.get("id"))
    name = _text(row.get("name")) or identifier
    heading = f"{identifier} · {name}" if identifier and name and identifier != name else (name or identifier)
    lines = [f"## {heading}", ""]
    domain = _domain_display(row.get("domain"))
    if domain:
        lines.extend([f"**{labels['domain']}:** {domain}", ""])
    for key in ("statement", "rationale", "implications", "status"):
        lines.extend([f"### {labels[key]}", ""])
        value = _text(row.get(key))
        if value:
            lines.extend([value, ""])
    return "\n".join(lines).rstrip()


def build_principles_sections(
    rows: Any, language: Any
) -> str:
    """The H2-per-principle Markdown for the declared data rows."""
    spanish = is_spanish(language)
    if not isinstance(rows, list):
        return f"_{'No se han declarado principios en los datos.' if spanish else 'No principles are declared in the data.'}_"
    clean = [row for row in rows if isinstance(row, Mapping)]
    if not clean:
        return f"_{'No se han declarado principios en los datos.' if spanish else 'No principles are declared in the data.'}_"
    # Stable sort keeps the authored order inside each TOGAF domain.
    ordered = sorted(clean, key=lambda row: _domain_rank(row.get("domain")))
    blocks = [_principle_block(row, str(language or "")) for row in ordered]
    return "\n\n".join(block for block in blocks if block)


def expand_principles(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- principles -->`` with one H2 section per declared principle."""
    if getattr(frontmatter, "doc_type", "") != "principles":
        return markdown
    if PRINCIPLES_MARKER not in markdown:
        return markdown
    declared = getattr(frontmatter, "data", None) or {}
    if "principles" not in declared:
        spanish = is_spanish(getattr(frontmatter, "language", None))
        return markdown.replace(
            PRINCIPLES_MARKER,
            "_Escriba un H2 por principio con sus cuatro H3._"
            if spanish
            else "_Write one H2 per principle with its four H3 headings._",
        )
    try:
        from docforge.data import load_data

        loaded = load_data(Path(draft_path), frontmatter, root)
        sections = build_principles_sections(
            loaded.get("principles"), getattr(frontmatter, "language", None)
        )
    except Exception:  # A generated section must never break the build.
        spanish = is_spanish(getattr(frontmatter, "language", None))
        sections = (
            "_No se han podido leer los principios declarados._"
            if spanish
            else "_The declared principles could not be read._"
        )
    return markdown.replace(PRINCIPLES_MARKER, sections)


def _key(text: Any) -> str:
    """Case- and accent-insensitive heading key."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().strip(" .:").split())


def _clean_heading(text: str) -> str:
    without_id = re.sub(r"\{#[^}]+\}", "", text).strip()
    return re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", without_id).strip()


def _heading(line: str) -> Optional[Tuple[int, str]]:
    match = re.match(r"^(#{1,6})\s+(.*)$", line)
    if match is None:
        return None
    return len(match.group(1)), _clean_heading(match.group(2))


def _principles_section(markdown: str) -> Optional[List[str]]:
    lines = markdown.splitlines()
    start: Optional[int] = None
    headings = [
        (index, line, parsed)
        for index, line in enumerate(lines)
        if (parsed := _heading(line)) is not None and parsed[0] == 1
    ]
    # Prefer the canonical section heading, then accept a descriptive title.
    for index, line, parsed in headings:
        if "sec-principles" in line or _key(parsed[1]) in ("principles", "principios"):
            start = index + 1
            break
    if start is None:
        for index, _line, parsed in headings:
            if re.search(r"principles|principios", _key(parsed[1])):
                start = index + 1
                break
    if start is None:
        return None
    end = len(lines)
    for index in range(start, len(lines)):
        parsed = _heading(lines[index])
        if parsed is not None and parsed[0] == 1:
            end = index
            break
    return lines[start:end]


def _principle_blocks(section: Sequence[str]) -> List[Tuple[str, List[str]]]:
    blocks: List[Tuple[str, List[str]]] = []
    current_title: Optional[str] = None
    current_lines: List[str] = []

    def flush() -> None:
        if current_title is not None:
            blocks.append((current_title, list(current_lines)))

    for line in section:
        parsed = _heading(line)
        if parsed is not None and parsed[0] <= 2:
            flush()
            current_title = parsed[1] if parsed[0] == 2 else None
            current_lines = []
            continue
        if current_title is not None:
            current_lines.append(line)
    flush()
    return blocks


def _subsections(lines: Sequence[str]) -> Dict[str, List[str]]:
    found: Dict[str, List[str]] = {}
    current: Optional[str] = None
    for line in lines:
        parsed = _heading(line)
        if parsed is not None and parsed[0] <= 3:
            current = _key(parsed[1]) if parsed[0] == 3 else None
            if current is not None:
                found.setdefault(current, [])
            continue
        if current is not None:
            found[current].append(line)
    return found


def _body(lines: Sequence[str]) -> str:
    text = "\n".join(lines)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    return text.strip()


def _identity(title: str) -> Tuple[Optional[str], str]:
    match = re.match(r"^([A-Za-z]{1,5}-\d+)\s*(?:[·:|—–-]\s*)?(.*)$", title)
    if match:
        return match.group(1).upper(), match.group(2).strip() or title
    return None, title.strip()


def _declared_domain(lines: Sequence[str]) -> Optional[str]:
    match = re.search(
        r"(?im)^\s*(?:\*\*)?(domain|dominio)(?:\*\*)?\s*:\s*(?:\*\*)?\s*([^\n·|]*)",
        "\n".join(lines),
    )
    if match is None:
        return None
    value = match.group(2).replace("*", "").strip()
    return value or None


def check_principles(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate principles rules: completeness, duplicates and TOGAF domains."""
    section = _principles_section(ir.markdown_content)
    if section is None:
        return

    blocks = _principle_blocks(section)
    identifiers: Dict[str, int] = {}
    names: Dict[str, int] = {}

    for title, lines in blocks:
        identifier, name = _identity(title)
        if identifier:
            identifiers[identifier] = identifiers.get(identifier, 0) + 1
        names[name.casefold()] = names.get(name.casefold(), 0) + 1

        subsections = _subsections(lines)
        missing = []
        for part in ("statement", "rationale", "implications"):
            aliases = _ALIASES[part]
            body = next(
                (_body(value) for key, value in subsections.items() if key in aliases),
                "",
            )
            if not body:
                missing.append(part)
        if missing:
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="principle_incomplete",
                    message=f"Principle '{name}' is incomplete: missing {', '.join(missing)}",
                )
            )
            report.is_valid = False

        domain = _declared_domain(lines)
        if domain is not None and domain.casefold() not in PRINCIPLE_DOMAINS:
            report.issues.append(
                ValidationIssue(
                    level="warning",
                    rule="principle_domain_invalid",
                    message=(
                        f"Principle '{name}' declares domain '{domain}'; "
                        f"use one of {', '.join(PRINCIPLE_DOMAINS)}"
                    ),
                )
            )

    for identifier, count in identifiers.items():
        if count > 1:
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="principle_duplicate",
                    message=f"Principle id '{identifier}' is used by {count} principles",
                )
            )
            report.is_valid = False
    for name, count in names.items():
        if count > 1:
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="principle_duplicate",
                    message=f"Principle name '{name}' is used by {count} principles",
                )
            )
            report.is_valid = False
