"""Risk register, doc type ``risk-register``.

The register follows ISO 31000:2018, *Risk management - Guidelines*, and uses its
process vocabulary: scope, context and criteria (clause 6.3), risk identification,
analysis and evaluation (6.4), treatment (6.5, with the treatment options of
6.5.2), monitoring and review (6.6) and recording and reporting (6.7).

The register holds five kinds of entry: risks, assumptions, issues, dependencies
and technical debt. ISO 31000:2018 has no categories for assumptions, issues and
dependencies, and it does not treat them as sources of uncertainty; the RAID
grouping is common project-management practice that this type adds. Scoring
technical debt with the same likelihood x impact product as a risk, and using that
product at all (6.4.3 speaks of consequences, not impact), are DocForge's choices.
All of this is stated in the type's documentation.

Only risks and technical debt are scored: the heat matrix, the bands and the
high-risk warnings use those two kinds alone, so every table agrees with the
register. Assumptions, issues and dependencies keep an owner, a due date and a
status.

A scored item uses ``likelihood x impact`` on a 1 to ``scale`` scale, 5 by default.
The bands are DocForge's choice: high from ``3N^2/5``, medium from ``N^2/4``,
rounded down, which on the default scale gives 15 and 6.

The heat matrix, the register, the RAID log and the summary are generated from
the rows declared in ``data.items``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.data import number as format_number
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

KINDS = ("risk", "assumption", "issue", "dependency", "debt")
KIND_LABELS = {
    "risk": {"en": "Risk", "es": "Riesgo"},
    "assumption": {"en": "Assumption", "es": "Supuesto"},
    "issue": {"en": "Issue", "es": "Incidencia"},
    "dependency": {"en": "Dependency", "es": "Dependencia"},
    "debt": {"en": "Technical debt", "es": "Deuda técnica"},
}
# The RAID acronym orders the non-risk kinds this way; debt closes the list.
RAID_KINDS = ("assumption", "issue", "dependency")
SCORED_KINDS = ("risk", "debt")

TREATMENTS = ("avoid", "reduce", "share", "retain", "pursue")
TREATMENT_LABELS = {
    "avoid": {"en": "Avoid", "es": "Evitar"},
    "reduce": {"en": "Reduce", "es": "Reducir"},
    "share": {"en": "Share", "es": "Compartir"},
    "retain": {"en": "Retain", "es": "Retener"},
    "pursue": {"en": "Pursue", "es": "Aprovechar (oportunidad)"},
}

ITEM_STATUSES = ("open", "in-progress", "closed")
STATUS_LABELS = {
    "open": {"en": "Open", "es": "Abierto"},
    "in-progress": {"en": "In progress", "es": "En curso"},
    "closed": {"en": "Closed", "es": "Cerrado"},
}

BANDS = ("high", "medium", "low")
BAND_LABELS = {
    "high": {"en": "High", "es": "Alto"},
    "medium": {"en": "Medium", "es": "Medio"},
    "low": {"en": "Low", "es": "Bajo"},
}
NOT_SCORED = "not-scored"
NOT_SCORED_LABELS = {"en": "Not scored", "es": "Sin puntuación"}

DOC_STATUSES = ("draft", "active", "closed")
DOC_STATUS_LABELS = {
    "draft": {"en": "Draft", "es": "Borrador"},
    "active": {"en": "Active", "es": "Activo"},
    "closed": {"en": "Closed", "es": "Cerrado"},
}

DEFAULT_SCALE = 5
MIN_SCALE = 3
MAX_SCALE = 10

MATRIX_MARKER = "<!-- risk-matrix -->"
REGISTER_MARKER = "<!-- risk-register -->"
RAID_MARKER = "<!-- raid-log -->"
SUMMARY_MARKER = "<!-- risk-summary -->"

MATRIX_TABLE_ID = "tbl-risk-matrix"
REGISTER_TABLE_ID = "tbl-risk-register"
TREATMENT_TABLE_ID = "tbl-risk-treatment"
RAID_TABLE_IDS = {
    "assumption": "tbl-raid-assumptions",
    "issue": "tbl-raid-issues",
    "dependency": "tbl-raid-dependencies",
}
SUMMARY_KIND_TABLE_ID = "tbl-risk-summary-kind"
SUMMARY_BAND_TABLE_ID = "tbl-risk-summary-band"

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ADR_REFERENCE = re.compile(r"^ADR-(\d+)$", re.IGNORECASE)


class RiskRegisterFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the risk-register doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("initiative", "Iniciativa", "Initiative", None),
        ("version", "Versión", "Version", None),
        ("status_display", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("review_date", "Fecha de revisión", "Review date", None),
    )

    model_config = ConfigDict(extra="forbid")

    initiative: str = Field(..., description="Initiative the register belongs to")
    version: Optional[str] = Field(None, description="Version of the register")
    status: str = Field("draft", description="draft, active or closed")
    owner: Optional[str] = Field(None, description="Accountable owner of the register")
    review_date: Optional[str] = Field(
        None, description="Next review date (YYYY-MM-DD); overdue items are measured against it"
    )
    scale: int = Field(
        DEFAULT_SCALE,
        description=f"Likelihood and impact run from 1 to this value ({MIN_SCALE} to {MAX_SCALE})",
    )

    @field_validator("initiative")
    @classmethod
    def _initiative_not_blank(cls, value: str) -> str:
        cleaned = str(value or "").strip()
        if not cleaned:
            raise ValueError("must name the initiative the register belongs to")
        return cleaned

    @field_validator("version", "owner", mode="before")
    @classmethod
    def _blank_is_absent(cls, value: Any) -> Any:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_status(cls, value: Any) -> str:
        key = re.sub(r"[\s_]+", "-", str(value or "").strip().lower())
        if key in DOC_STATUSES:
            return key
        raise ValueError(
            f"Invalid status '{value}'. Must be one of: {', '.join(DOC_STATUSES)}"
        )

    @field_validator("review_date", mode="before")
    @classmethod
    def _iso_date(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        # An unquoted YAML date arrives as datetime.date, not as text.
        if isinstance(value, datetime):
            value = value.date()
        text = value.isoformat() if isinstance(value, date) else str(value).strip()
        if not text:
            return None
        if not _ISO_DATE.match(text):
            raise ValueError(f"'{text}' is not a date in the form YYYY-MM-DD")
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError as error:
            raise ValueError(f"'{text}' is not a valid date: {error}") from error

    @field_validator("scale", mode="before")
    @classmethod
    def _scale_in_range(cls, value: Any) -> int:
        if isinstance(value, bool):
            raise ValueError(f"scale must be an integer from {MIN_SCALE} to {MAX_SCALE}")
        try:
            number = float(str(value).strip().replace(",", "."))
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"scale must be an integer from {MIN_SCALE} to {MAX_SCALE}"
            ) from error
        if not number.is_integer():
            raise ValueError(f"scale must be an integer from {MIN_SCALE} to {MAX_SCALE}")
        scale = int(number)
        if not MIN_SCALE <= scale <= MAX_SCALE:
            raise ValueError(
                f"scale {scale} is outside {MIN_SCALE} to {MAX_SCALE}; the thresholds "
                "scale with it, and a larger matrix no longer fits a page"
            )
        return scale

    @property
    def status_display(self) -> str:
        """The document status with its document capitalisation, in the draft language."""
        language = "es" if str(getattr(self, "language", "") or "").lower().startswith("es") else "en"
        return DOC_STATUS_LABELS.get(self.status, {}).get(language, self.status)


@dataclass(frozen=True)
class Item:
    """One entry of the register, with its normalised kind, scores and dates."""

    id: str
    kind: str
    kind_raw: str
    title: str
    description: str
    likelihood: Optional[int]
    impact: Optional[int]
    treatment: str
    treatment_raw: str
    owner: str
    due: str
    due_raw: str
    status: str
    status_raw: str
    related: Tuple[str, ...] = ()
    likelihood_raw: str = ""
    impact_raw: str = ""

    @property
    def score(self) -> Optional[int]:
        """Likelihood x impact, or None when either value is missing or unusable."""
        if self.likelihood is None or self.impact is None:
            return None
        return self.likelihood * self.impact

    @property
    def is_open(self) -> bool:
        """Closed items are no longer open; everything else, including no status, is."""
        return self.status != "closed"


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def _label(labels: Mapping[str, Dict[str, str]], value: Any, language: str) -> str:
    key = _text(value).lower()
    entry = labels.get(key)
    if entry is None:
        return _text(value) or "—"
    return entry["es" if _spanish(language) else "en"]


def _integer(value: Any) -> Optional[int]:
    """An integer score, or None when the cell is empty or not an integer.

    A decimal comma is accepted, so a spreadsheet that writes ``3,0`` scores 3.
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    text = _text(value).replace(",", ".")
    if not text:
        return None
    try:
        parsed = float(text)
    except ValueError:
        return None
    return int(parsed) if parsed.is_integer() else None


def _iso_date(value: Any) -> Optional[str]:
    """An ISO date from a date object or a string, or None when it cannot be read."""
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    text = value.isoformat() if isinstance(value, date) else _text(value)
    if not text or not _ISO_DATE.match(text):
        return None
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _references(value: Any) -> Tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = re.split(r"[,;]", str(value or ""))
    return tuple(item.strip() for item in items if item.strip() and item.strip() != "-")


def normalize_kind(value: Any) -> Optional[str]:
    key = re.sub(r"[\s_]+", "-", _text(value).lower())
    return key if key in KINDS else None


def normalize_treatment(value: Any) -> Optional[str]:
    return _text(value).lower() if _text(value).lower() in TREATMENTS else None


def normalize_item_status(value: Any) -> Optional[str]:
    key = re.sub(r"[\s_]+", "-", _text(value).lower())
    return key if key in ITEM_STATUSES else None


def band_thresholds(scale: int = DEFAULT_SCALE) -> Tuple[int, int]:
    """The high and medium thresholds, as integers, for a 1 to ``scale`` matrix."""
    maximum = scale * scale
    return (3 * maximum) // 5, maximum // 4


def band_for(score: Optional[int], scale: int = DEFAULT_SCALE) -> Optional[str]:
    """The band of a score: high, medium or low, per the documented thresholds."""
    if score is None:
        return None
    high, medium = band_thresholds(scale)
    if score >= high:
        return "high"
    if score >= medium:
        return "medium"
    return "low"


def _declared(frontmatter: Any) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get("items") if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_items(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The register rows, or None when the draft declares no data file."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter)
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'items' needs the draft path")
    rows = load_data(Path(draft_path), {"items": path}, root)["items"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'items' must be a list of rows")
    return rows


def items_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Item]:
    """Turn raw rows into items, refusing a row without an id rather than dropping it."""
    from docforge.data import DataError

    items: List[Item] = []
    for row in rows:
        identifier = _text(row.get("id"))
        if not identifier:
            raise DataError("data_type", "a register row has no 'id'")
        kind_raw = _text(row.get("kind"))
        treatment_raw = _text(row.get("treatment"))
        status_raw = _text(row.get("status"))
        due_raw = _text(row.get("due"))
        items.append(
            Item(
                id=identifier,
                kind=normalize_kind(kind_raw) or "",
                kind_raw=kind_raw,
                title=_text(row.get("title")),
                description=_text(row.get("description")),
                likelihood=_integer(row.get("likelihood")),
                impact=_integer(row.get("impact")),
                likelihood_raw=_text(row.get("likelihood")),
                impact_raw=_text(row.get("impact")),
                treatment=normalize_treatment(treatment_raw) or "",
                treatment_raw=treatment_raw,
                owner=_text(row.get("owner")),
                due=_iso_date(row.get("due")) or "",
                due_raw=due_raw,
                status=normalize_item_status(status_raw) or "",
                status_raw=status_raw,
                related=_references(row.get("related")),
            )
        )
    return items


def scale_of(frontmatter: Any) -> int:
    """The declared scale, or the default when the frontmatter has none."""
    value = getattr(frontmatter, "scale", None)
    return int(value) if isinstance(value, int) and value > 0 else DEFAULT_SCALE


def _escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    aligns: Sequence[str],
    caption: str,
    caption_id: str,
) -> str:
    separator = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(_escape(header) for header in headers) + " |",
        "| " + " | ".join(separator[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_escape(cell) for cell in row) + " |" for row in rows)
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def _band_label(band: Optional[str], language: str) -> str:
    if band is None:
        return NOT_SCORED_LABELS["es" if _spanish(language) else "en"]
    return _label(BAND_LABELS, band, language)


def _status_label(item: Item, language: str) -> str:
    return STATUS_LABELS.get(item.status, {}).get(
        "es" if _spanish(language) else "en", item.status_raw or "—"
    )


def _treatment_label(item: Item, language: str) -> str:
    return TREATMENT_LABELS.get(item.treatment, {}).get(
        "es" if _spanish(language) else "en", item.treatment_raw or "—"
    )


def scored_items(items: Sequence[Item]) -> List[Item]:
    """Risks and technical debt, by score descending and then by id."""
    return sorted(
        (item for item in items if item.kind in SCORED_KINDS),
        key=lambda item: (-(item.score or 0), item.id.casefold(), item.id),
    )


def _grouped_order(items: Sequence[Item], kinds: Sequence[str]) -> List[Item]:
    """Items of the given kinds, in kind order and then id, independent of file order."""
    rank = {kind: index for index, kind in enumerate(kinds)}
    return sorted(
        (item for item in items if item.kind in rank),
        key=lambda item: (rank[item.kind], item.id.casefold(), item.id),
    )


def build_risk_matrix(
    items: Sequence[Item], scale: int = DEFAULT_SCALE, language: str = "en"
) -> str:
    """The likelihood x impact matrix, with the ids of the scored items in each cell.

    Only risks and technical debt are placed: every other kind is not scored, so it
    never appears here and the matrix agrees with the register.
    """
    spanish = _spanish(language)
    placed = [item for item in items if item.kind in SCORED_KINDS]
    # Word gives every column the same width: past six steps the full corner label
    # no longer fits its column, so it shortens and the caption spells it out.
    if scale <= 6:
        corner = "Probabilidad \\ Impacto" if spanish else "Likelihood \\ Impact"
        caption = (
            "Matriz de probabilidad × impacto" if spanish else "Likelihood × impact matrix"
        )
    else:
        corner = "P \\ I" if spanish else "L \\ I"
        caption = (
            "Matriz de probabilidad × impacto (P = probabilidad, I = impacto)"
            if spanish
            else "Likelihood × impact matrix (L = likelihood, I = impact)"
        )
    headers = [
        corner,
        *[format_number(value, 0, language) for value in range(1, scale + 1)],
    ]
    body: List[List[str]] = []
    for likelihood in range(scale, 0, -1):
        cells = []
        for impact in range(1, scale + 1):
            ids = sorted(
                (
                    item.id
                    for item in placed
                    if item.likelihood == likelihood and item.impact == impact
                ),
                key=lambda identifier: (identifier.casefold(), identifier),
            )
            cells.append(", ".join(ids) or "—")
        body.append([format_number(likelihood, 0, language), *cells])
    return _table(
        headers,
        body,
        ["left", *["left"] * scale],
        caption,
        MATRIX_TABLE_ID,
    )


def build_risk_register(
    items: Sequence[Item], scale: int = DEFAULT_SCALE, language: str = "en"
) -> str:
    """Two tables: the score and band of each risk or debt item, then its treatment.

    Splitting the register keeps each table within four or five columns, so Word,
    which gives every column the same width, keeps the title readable and does not
    break labels in the middle of a word. The two axes of the score are in the
    heat matrix, which lists the ids of every cell.
    """
    spanish = _spanish(language)
    scored = scored_items(items)
    scoring_headers = (
        ["ID", "Título", "Puntuación", "Banda"]
        if spanish
        else ["ID", "Title", "Score", "Band"]
    )
    scoring_rows = [
        [
            item.id,
            item.title or "—",
            format_number(item.score, 0, language) if item.score is not None else "—",
            _band_label(band_for(item.score, scale), language),
        ]
        for item in scored
    ]
    treatment_headers = (
        ["ID", "Tratamiento", "Responsable", "Vencimiento", "Estado"]
        if spanish
        else ["ID", "Treatment", "Owner", "Due", "Status"]
    )
    treatment_rows = [
        [
            item.id,
            _treatment_label(item, language),
            item.owner or "—",
            item.due or item.due_raw or "—",
            _status_label(item, language),
        ]
        for item in scored
    ]
    return "\n\n".join(
        (
            _table(
                scoring_headers,
                scoring_rows,
                ["left", "left", "right", "left"],
                "Riesgos y deuda técnica por puntuación"
                if spanish
                else "Risks and technical debt by score",
                REGISTER_TABLE_ID,
            ),
            _table(
                treatment_headers,
                treatment_rows,
                ["left", "left", "left", "left", "left"],
                "Tratamiento, responsabilidad y estado"
                if spanish
                else "Treatment, ownership and status",
                TREATMENT_TABLE_ID,
            ),
        )
    )


def build_raid_log(items: Sequence[Item], language: str = "en") -> str:
    """One table per kind, in RAID order, each sorted by id.

    The kind is the caption, so the table keeps five columns and Word, which gives
    every column the same width, does not wrap the titles to six lines for a kind
    column that would only repeat itself.
    """
    spanish = _spanish(language)
    headers = (
        ["ID", "Título", "Responsable", "Vencimiento", "Estado"]
        if spanish
        else ["ID", "Title", "Owner", "Due", "Status"]
    )
    captions = {
        "assumption": "Suposiciones registradas" if spanish else "Recorded assumptions",
        "issue": "Incidencias registradas" if spanish else "Recorded issues",
        "dependency": "Dependencias registradas" if spanish else "Recorded dependencies",
    }
    tables: List[str] = []
    for kind in RAID_KINDS:
        members = _grouped_order(items, (kind,))
        if not members:
            continue
        rows = [
            [
                item.id,
                item.title or "—",
                item.owner or "—",
                item.due or item.due_raw or "—",
                _status_label(item, language),
            ]
            for item in members
        ]
        tables.append(
            _table(
                headers,
                rows,
                ["left", "left", "left", "left", "left"],
                captions[kind],
                RAID_TABLE_IDS[kind],
            )
        )
    return "\n\n".join(tables)


def _counts(
    items: Sequence[Item], matches
) -> Tuple[int, int, int]:
    """Open, in-progress and closed counts of the items that match."""
    selected = [item for item in items if matches(item)]
    open_count = sum(1 for item in selected if item.status == "open")
    progress = sum(1 for item in selected if item.status == "in-progress")
    closed = sum(1 for item in selected if item.status == "closed")
    return open_count, progress, closed


def build_risk_summary(
    items: Sequence[Item], scale: int = DEFAULT_SCALE, language: str = "en"
) -> str:
    """Two tables: the open, in-progress and closed count per kind, and per band.

    The per-kind table counts every entry. The per-band table counts risks and
    technical debt only, because those are the kinds this type scores; an entry
    without a usable score appears as *Not scored*.
    """
    spanish = _spanish(language)
    headers = (
        ["Tipo", "Abiertos", "En curso", "Cerrados", "Total"]
        if spanish
        else ["Kind", "Open", "In progress", "Closed", "Total"]
    )
    aligns = ["left", "right", "right", "right", "right"]
    kind_rows: List[List[str]] = []
    kind_totals = [0, 0, 0]
    for kind in KINDS:
        counts = _counts(items, lambda item, wanted=kind: item.kind == wanted)
        kind_totals = [left + right for left, right in zip(kind_totals, counts, strict=False)]
        kind_rows.append(
            [
                _label(KIND_LABELS, kind, language),
                *(format_number(value, 0, language) for value in counts),
                format_number(sum(counts), 0, language),
            ]
        )
    kind_rows.append(
        [
            "**Total**",
            *(f"**{format_number(value, 0, language)}**" for value in kind_totals),
            f"**{format_number(sum(kind_totals), 0, language)}**",
        ]
    )

    band_rows: List[List[str]] = []
    band_totals = [0, 0, 0]
    scored = [item for item in items if item.kind in SCORED_KINDS]
    for band in (*BANDS, NOT_SCORED):
        counts = _counts(
            scored,
            lambda item, wanted=band: (
                band_for(item.score, scale) == wanted
                if wanted != NOT_SCORED
                else band_for(item.score, scale) is None
            ),
        )
        band_totals = [left + right for left, right in zip(band_totals, counts, strict=False)]
        band_rows.append(
            [
                _band_label(None if band == NOT_SCORED else band, language),
                *(format_number(value, 0, language) for value in counts),
                format_number(sum(counts), 0, language),
            ]
        )
    band_rows.append(
        [
            "**Total**",
            *(f"**{format_number(value, 0, language)}**" for value in band_totals),
            f"**{format_number(sum(band_totals), 0, language)}**",
        ]
    )

    band_headers = (
        ["Banda", "Abiertos", "En curso", "Cerrados", "Total"]
        if spanish
        else ["Band", "Open", "In progress", "Closed", "Total"]
    )
    return "\n\n".join(
        (
            _table(
                headers,
                kind_rows,
                aligns,
                "Elementos por tipo" if spanish else "Items per kind",
                SUMMARY_KIND_TABLE_ID,
            ),
            _table(
                band_headers,
                band_rows,
                aligns,
                "Elementos por banda" if spanish else "Items per band",
                SUMMARY_BAND_TABLE_ID,
            ),
        )
    )


def _empty_notes(language: str) -> Dict[str, str]:
    """One short note per marker, so no section repeats the same sentence twice."""
    if _spanish(language):
        return {
            MATRIX_MARKER: "_La matriz se genera a partir de `data.items` en cuanto el "
            "registro tenga riesgos o deuda técnica._",
            REGISTER_MARKER: "_No se han declarado elementos: añade `data.items` con las "
            "columnas id, kind, title, description, likelihood, impact, treatment, owner, "
            "due, status y related._",
            RAID_MARKER: "_No hay supuestos, incidencias ni dependencias registrados._",
            SUMMARY_MARKER: "_El resumen por tipo y por banda se genera a partir de "
            "`data.items`._",
        }
    return {
        MATRIX_MARKER: "_The matrix is generated from `data.items` once the register has "
        "risks or technical debt._",
        REGISTER_MARKER: "_No register items declared: add `data.items` with the columns id, "
        "kind, title, description, likelihood, impact, treatment, owner, due, status and "
        "related._",
        RAID_MARKER: "_No assumptions, issues or dependencies recorded._",
        SUMMARY_MARKER: "_The summary per kind and per band is generated from `data.items`._",
    }


def expand_risk_register_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the register markers with the tables computed from ``data.items``."""
    if getattr(frontmatter, "doc_type", "") != "risk-register":
        return markdown
    markers = (MATRIX_MARKER, REGISTER_MARKER, RAID_MARKER, SUMMARY_MARKER)
    if not any(marker in markdown for marker in markers):
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    language = _text(getattr(frontmatter, "language", "")) or "en"
    scale = scale_of(frontmatter)
    try:
        items = items_from_rows(load_items(frontmatter, draft_path, root) or [])
    except DataError as error:
        raise PackError(str(error)) from error

    if items:
        tables = {
            MATRIX_MARKER: build_risk_matrix(items, scale, language),
            REGISTER_MARKER: build_risk_register(items, scale, language),
            RAID_MARKER: (
                build_raid_log(items, language)
                if any(item.kind in RAID_KINDS for item in items)
                else (
                    "_No hay supuestos, incidencias ni dependencias registrados._"
                    if _spanish(language)
                    else "_No assumptions, issues or dependencies recorded._"
                )
            ),
            SUMMARY_MARKER: build_risk_summary(items, scale, language),
        }
    else:
        tables = _empty_notes(language)
    for marker, table in tables.items():
        markdown = markdown.replace(marker, table)
    return markdown


def check_risk_register(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the register: kinds, scores, ids, references, treatment and review."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue
    from docforge.packs.architecture.adr_registry import get_known_adr_ids

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    frontmatter = ir.frontmatter
    scale = scale_of(frontmatter)
    try:
        items = items_from_rows(load_items(frontmatter, ir.source_file, root) or [])
    except DataError as error:
        issue("error", "risk_data", str(error))
        return
    if not items:
        return

    review_date = _iso_date(getattr(frontmatter, "review_date", None))
    source_file = ir.source_file
    draft_dir = Path(source_file).parent if source_file else None
    known_adrs = get_known_adr_ids(root, draft_dir)
    known_ids = {item.id.casefold() for item in items}

    seen: Dict[str, str] = {}
    for item in items:
        key = item.id.casefold()
        if key in seen:
            issue(
                "error",
                "risk_duplicate_id",
                f"Item id '{item.id}' is declared more than once (also as '{seen[key]}'); "
                "ids are compared without regard to case",
            )
        else:
            seen[key] = item.id

        if not item.kind:
            issue(
                "error",
                "risk_unknown_kind",
                f"Item {item.id} has kind '{item.kind_raw}'; use one of {', '.join(KINDS)}",
            )

        if not item.title:
            issue(
                "error",
                "risk_title_missing",
                f"Item {item.id} has no title; every entry needs a short name",
            )

        for attribute, raw, label in (
            ("likelihood", item.likelihood_raw, "likelihood"),
            ("impact", item.impact_raw, "impact"),
        ):
            value = getattr(item, attribute)
            if value is None:
                if raw:
                    issue(
                        "error",
                        "risk_score_range",
                        f"Item {item.id} has {label} '{raw}'; use an integer from 1 to {scale}",
                    )
                elif item.kind in SCORED_KINDS:
                    issue(
                        "error",
                        "risk_score_range",
                        f"Item {item.id} is a {item.kind} with no {label}; "
                        f"use an integer from 1 to {scale}",
                    )
            elif not 1 <= value <= scale:
                issue(
                    "error",
                    "risk_score_range",
                    f"Item {item.id} has {label} {value}; use an integer from 1 to {scale}",
                )

        if item.treatment_raw and not item.treatment:
            issue(
                "error",
                "risk_unknown_treatment",
                f"Item {item.id} has treatment '{item.treatment_raw}'; use one of "
                f"{', '.join(TREATMENTS)}",
            )

        if not item.status:
            where = f"status '{item.status_raw}'" if item.status_raw else "no status"
            issue(
                "error",
                "risk_unknown_status",
                f"Item {item.id} has {where}; use one of {', '.join(ITEM_STATUSES)}",
            )

        for reference in item.related:
            adr = _ADR_REFERENCE.match(reference)
            if adr is not None:
                if int(adr.group(1)) not in known_adrs:
                    issue(
                        "error",
                        "risk_unknown_reference",
                        f"Item {item.id} relates to unknown ADR '{reference}'",
                    )
                continue
            if reference.casefold() not in known_ids:
                issue(
                    "error",
                    "risk_unknown_reference",
                    f"Item {item.id} relates to unknown item '{reference}'",
                )

        # Bands belong to the scored kinds alone, so a 5 x 5 assumption cannot raise
        # a high-risk warning that the register and the summary would not show.
        band = band_for(item.score, scale) if item.kind in SCORED_KINDS else None
        if band == "high" and item.is_open and (not item.treatment or not item.owner):
            missing = [
                label
                for label, value in (("treatment", item.treatment), ("owner", item.owner))
                if not value
            ]
            issue(
                "warning",
                "risk_high_without_treatment",
                f"Item {item.id} is a high risk that is still open without "
                f"{' and '.join(missing)}",
            )

        if item.due_raw and not item.due:
            issue(
                "warning",
                "risk_due_invalid",
                f"Item {item.id} has due date '{item.due_raw}'; use the form YYYY-MM-DD",
            )
        elif item.due and review_date and item.is_open and item.due < review_date:
            issue(
                "warning",
                "risk_overdue",
                f"Item {item.id} was due on {item.due}, before the review date {review_date}, "
                "and is still open",
            )

        if band == "high" and item.treatment == "retain" and item.is_open:
            issue(
                "warning",
                "risk_retained_high",
                f"Item {item.id} retains a high risk; retention needs an explicit "
                "acceptance by the owner",
            )


__all__ = [
    "BANDS",
    "DEFAULT_SCALE",
    "ITEM_STATUSES",
    "Item",
    "KINDS",
    "MATRIX_MARKER",
    "RAID_MARKER",
    "RAID_KINDS",
    "RAID_TABLE_IDS",
    "REGISTER_MARKER",
    "RiskRegisterFields",
    "SUMMARY_MARKER",
    "TREATMENTS",
    "band_for",
    "band_thresholds",
    "build_raid_log",
    "build_risk_matrix",
    "build_risk_register",
    "build_risk_summary",
    "check_risk_register",
    "expand_risk_register_tables",
    "items_from_rows",
    "load_items",
    "normalize_item_status",
    "normalize_kind",
    "normalize_treatment",
    "scale_of",
    "scored_items",
]
