"""Architecture Vision, following TOGAF Standard 10th Edition (ADM Phase A).

The document establishes the high-level architecture vision, business goals and drivers,
stakeholders and concerns with the power/interest stakeholder map, value proposition
and KPIs, and next steps leading to the Statement of Architecture Work.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

VISION_STAKEHOLDER_MAP_MARKER = "<!-- vision-stakeholder-map -->"
STAKEHOLDER_MAP_TABLE_ID = "tbl-stakeholder-map"

_VALID_LEVELS = {
    "high": "high",
    "low": "low",
    "alto": "high",
    "alta": "high",
    "bajo": "low",
    "baja": "low",
}

_QUADRANT_INFO = {
    ("high", "high"): {
        "strategy": {"en": "Manage closely", "es": "Gestionar de cerca"},
        "quadrant": {
            "en": "Manage Closely (High Power, High Interest)",
            "es": "Gestionar de Cerca (Alto Poder, Alto Interés)",
        },
    },
    ("high", "low"): {
        "strategy": {"en": "Keep satisfied", "es": "Mantener satisfecho"},
        "quadrant": {
            "en": "Keep Satisfied (High Power, Low Interest)",
            "es": "Mantener Satisfecho (Alto Poder, Bajo Interés)",
        },
    },
    ("low", "high"): {
        "strategy": {"en": "Keep informed", "es": "Mantener informado"},
        "quadrant": {
            "en": "Keep Informed (Low Power, High Interest)",
            "es": "Mantener Informado (Bajo Poder, Alto Interés)",
        },
    },
    ("low", "low"): {
        "strategy": {"en": "Monitor", "es": "Monitorizar"},
        "quadrant": {
            "en": "Monitor (Low Power, Low Interest)",
            "es": "Monitorizar (Bajo Poder, Bajo Interés)",
        },
    },
}

_QUADRANT_ORDER = (
    ("high", "high"),
    ("high", "low"),
    ("low", "high"),
    ("low", "low"),
)


class ArchVisionFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the arch-vision doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("initiative", "Iniciativa", "Initiative", None),
        ("sponsor", "Patrocinador", "Sponsor", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
    )

    model_config = ConfigDict(extra="forbid")

    initiative: str = Field(..., description="Name of the architecture initiative")
    sponsor: str = Field(..., description="Executive sponsor of the architecture initiative")
    version: Optional[str] = Field("1.0.0", description="Architecture vision version")
    status: Optional[str] = Field("draft", description="Status of the architecture vision")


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


def load_raw_stakeholders(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Tuple[bool, Any]:
    """Load raw stakeholder data from ``data.stakeholders``.

    Unwraps a single 'stakeholders' dict key if present. Returns (declared, raw_data).
    """
    if draft_path is None:
        return False, []
    draft = Path(draft_path)
    declarations = getattr(frontmatter, "data", None) or {}
    if "stakeholders" not in declarations or not draft.is_file():
        return False, []
    from docforge.data import load_data

    loaded = load_data(draft, declarations, root)
    raw = loaded.get("stakeholders")
    if isinstance(raw, dict) and "stakeholders" in raw and len(raw) == 1:
        raw = raw["stakeholders"]
    return True, raw


def load_stakeholders(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> List[Dict[str, str]]:
    """Load stakeholders declared in ``data.stakeholders`` as a list of dicts."""
    declared, raw = load_raw_stakeholders(frontmatter, draft_path, root)
    if not declared or not isinstance(raw, list):
        return []
    return [
        {str(key): "" if value is None else str(value).strip() for key, value in row.items()}
        for row in raw
        if isinstance(row, dict)
    ]


def normalize_power_interest(value: Any) -> Optional[str]:
    """Normalize power or interest string to 'high' or 'low', or None if invalid."""
    key = _text(value).lower()
    return _VALID_LEVELS.get(key)


def stakeholder_map_table(rows: Sequence[Dict[str, str]], language: str = "en") -> str:
    """Build stakeholder table grouped by the four TOGAF power/interest quadrants."""
    spanish = _spanish(language)
    lang_key = "es" if spanish else "en"
    headers = (
        ["Cuadrante", "Estrategia", "Parte Interesada", "Poder", "Interés", "Preocupaciones Clave"]
        if spanish
        else ["Quadrant", "Strategy", "Stakeholder", "Power", "Interest", "Key Concerns"]
    )

    level_display = {
        "high": "Alto" if spanish else "High",
        "low": "Bajo" if spanish else "Low",
    }

    # Group valid stakeholders by (power, interest)
    grouped: Dict[Tuple[str, str], List[Dict[str, str]]] = {q: [] for q in _QUADRANT_ORDER}
    for row in rows:
        p = normalize_power_interest(row.get("power"))
        i = normalize_power_interest(row.get("interest"))
        if p and i and (p, i) in grouped:
            grouped[(p, i)].append(row)

    table_rows: List[List[str]] = []
    for quad_key in _QUADRANT_ORDER:
        info = _QUADRANT_INFO[quad_key]
        quadrant_label = info["quadrant"][lang_key]
        strategy_label = info["strategy"][lang_key]
        power_str = level_display[quad_key[0]]
        interest_str = level_display[quad_key[1]]

        stakeholders_in_quad = sorted(
            grouped[quad_key], key=lambda r: _text(r.get("name")).casefold()
        )
        if stakeholders_in_quad:
            for s in stakeholders_in_quad:
                name = _text(s.get("name"))
                concerns = _text(s.get("concerns")) or "—"
                table_rows.append(
                    [quadrant_label, strategy_label, name, power_str, interest_str, concerns]
                )
        else:
            table_rows.append(
                [quadrant_label, strategy_label, "—", power_str, interest_str, "—"]
            )

    return _table(
        headers, table_rows, ["left", "left", "left", "center", "center", "left"]
    )


def expand_vision_stakeholder_map(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Preprocessor: replace ``<!-- vision-stakeholder-map -->`` with generated table."""
    if getattr(frontmatter, "doc_type", "") != "arch-vision":
        return markdown
    if VISION_STAKEHOLDER_MAP_MARKER not in markdown:
        return markdown

    language = _text(getattr(frontmatter, "language", "")) or "en"
    rows = load_stakeholders(frontmatter, draft_path, root)
    if rows:
        rendered = stakeholder_map_table(rows, language) + "\n\n" + _caption(
            language,
            STAKEHOLDER_MAP_TABLE_ID,
            "Stakeholder power/interest matrix and engagement strategies",
            "Mapa de partes interesadas y estrategias de relación",
        )
    else:
        note = (
            "_No hay partes interesadas registradas._"
            if _spanish(language)
            else "_No stakeholders recorded._"
        )
        rendered = note

    return markdown.replace(VISION_STAKEHOLDER_MAP_MARKER, rendered)


def _extract_section(
    markdown: str, section_id: str, titles: Sequence[str]
) -> Optional[str]:
    """Extract section body skipping fenced code blocks and matching anchor or exact title."""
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
                m_anchor = re.search(r"\{#([^}]+)\}", heading_content)
                if m_anchor:
                    anchor = m_anchor.group(1).strip().casefold()
                    if anchor == expected_id or anchor == alt_id:
                        matched = True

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


def _split_table_row(line: str) -> List[str]:
    """Split a markdown table row line on unescaped '|', supporting tables with or without outer pipes."""
    parts = re.split(r"(?<!\\)\|", line)
    if line.lstrip().startswith("|") and parts and not parts[0].strip():
        parts = parts[1:]
    if line.rstrip().endswith("|") and parts and not parts[-1].strip():
        parts = parts[:-1]
    return [re.sub(r"\\\|", "|", c).strip() for c in parts]


def _parse_markdown_tables(text: str) -> List[Tuple[List[str], List[List[str]]]]:
    """Parse pipe tables outside fenced code blocks.

    Returns a list of (headers, data_rows).
    """
    lines = text.splitlines()
    tables: List[Tuple[List[str], List[List[str]]]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    i = 0
    while i < len(lines):
        line = lines[i]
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
            i += 1
            continue

        if in_fence or not stripped:
            i += 1
            continue

        # Check if line looks like table header and next line is delimiter
        if "|" in line and i + 1 < len(lines):
            next_line = lines[i + 1].strip()
            # Delimiter row contains dashes and colons
            if re.match(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$", next_line):
                headers = _split_table_row(line)
                data_rows: List[List[str]] = []
                j = i + 2
                while j < len(lines):
                    row_line = lines[j]
                    row_stripped = row_line.strip()
                    if not row_stripped or "|" not in row_line or row_stripped.startswith("#"):
                        break
                    m_inner_fence = re.match(r"^(`{3,}|~{3,})", row_stripped)
                    if m_inner_fence:
                        break
                    data_rows.append(_split_table_row(row_line))
                    j += 1
                tables.append((headers, data_rows))
                i = j
                continue

        i += 1

    return tables


def check_arch_vision(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate arch-vision rules: vision_stakeholder_invalid and vision_kpi_without_target."""
    fm = ir.frontmatter
    content = ir.markdown_content
    source_file = ir.source_file or Path("draft.md")

    # 1. vision_stakeholder_invalid (error, power or interest not high | low)
    declared, raw = load_raw_stakeholders(fm, source_file, root)
    if declared:
        if not isinstance(raw, list):
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="vision_stakeholder_invalid",
                    message="Stakeholders data must be a list of stakeholder records",
                )
            )
            report.is_valid = False
        else:
            for row in raw:
                if not isinstance(row, dict):
                    report.issues.append(
                        ValidationIssue(
                            level="error",
                            rule="vision_stakeholder_invalid",
                            message=f"Stakeholder entry must be a dictionary, got {type(row).__name__}",
                        )
                    )
                    report.is_valid = False
                    continue
                name = row.get("name", "Unknown")
                raw_p = row.get("power")
                raw_i = row.get("interest")
                p = normalize_power_interest(raw_p)
                i = normalize_power_interest(raw_i)
                if p is None or i is None:
                    report.issues.append(
                        ValidationIssue(
                            level="error",
                            rule="vision_stakeholder_invalid",
                            message=(
                                f"Stakeholder '{name}' has invalid power '{raw_p}' or interest '{raw_i}'; "
                                "must be 'high' or 'low'"
                            ),
                        )
                    )
                    report.is_valid = False

    # 2. vision_kpi_without_target (warning, a KPI table row without a target value)
    kpi_section = _extract_section(
        content,
        "value_proposition_and_kpis",
        ("Value Proposition and KPIs", "Propuesta de Valor y KPIs", "Value Proposition", "Propuesta de Valor"),
    )
    if kpi_section:
        tables = _parse_markdown_tables(kpi_section)
        for headers, rows in tables:
            # Only inspect tables that have a KPI/indicator column
            has_kpi_col = any(
                re.search(
                    r"\b(kpi|indicador|indicator|m[eé]trica|metric)\b",
                    re.sub(r"[*_`]", "", h).casefold(),
                )
                for h in headers
            )
            if not has_kpi_col:
                continue

            target_col_idx = -1
            for idx, h in enumerate(headers):
                clean_h = re.sub(r"[*_`]", "", h).casefold()
                if re.search(r"\b(target|meta|valor\s*objetivo|target\s*value|objetivo)\b", clean_h):
                    target_col_idx = idx
                    break

            if target_col_idx == -1:
                report.issues.append(
                    ValidationIssue(
                        level="warning",
                        rule="vision_kpi_without_target",
                        message="KPI table lacks a target value column",
                    )
                )
            else:
                for row_cells in rows:
                    row_name = row_cells[0] if row_cells else "KPI row"
                    target_val = row_cells[target_col_idx] if target_col_idx < len(row_cells) else ""
                    clean_target = re.sub(r"[*_`]", "", target_val).strip()
                    is_missing = (
                        not clean_target
                        or clean_target.casefold() in ("n/a", "tbd", "-", "—", "–", "none", "")
                        or clean_target.startswith("[TODO")
                    )
                    if is_missing:
                        report.issues.append(
                            ValidationIssue(
                                level="warning",
                                rule="vision_kpi_without_target",
                                message=f"KPI row '{row_name}' lacks a target value",
                            )
                        )
