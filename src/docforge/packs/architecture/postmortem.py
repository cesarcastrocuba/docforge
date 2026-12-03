"""Blameless incident postmortem, doc type ``postmortem``.

The document follows Google's *Site Reliability Engineering* (O'Reilly, 2016),
chapter 15 "Postmortem Culture: Learning from Failure" for the blameless intent,
and appendix D "Example Postmortem" for the section order and the shape of the
action items. *The Site Reliability Workbook* (O'Reilly, 2018), chapter 10
"Postmortem Culture: Learning from Failure", supplies the practice around action
items (type, priority, owner and tracking bug) and the review of a draft.

The incident metrics, the timeline and the two action tables are generated from
the four incident instants in the frontmatter and from ``data.timeline`` and
``data.actions``, so the prose never carries a hand-copied duration or order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docforge.data import number as format_number
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin
from docforge.packs.architecture.lld import section_text

METRICS_MARKER = "<!-- postmortem-metrics -->"
TIMELINE_MARKER = "<!-- postmortem-timeline -->"
ACTIONS_MARKER = "<!-- postmortem-actions -->"

METRICS_TABLE_ID = "tbl-postmortem-metrics"
TIMELINE_TABLE_ID = "tbl-postmortem-timeline"
ACTIONS_TABLE_ID = "tbl-postmortem-actions"
OWNERS_TABLE_ID = "tbl-postmortem-action-owners"

# The four levels are DocForge's choice: the books describe impact, not a scale.
SEVERITIES = ("sev1", "sev2", "sev3", "sev4")
SEVERITY_LABELS = {
    "sev1": {"en": "SEV-1", "es": "SEV-1"},
    "sev2": {"en": "SEV-2", "es": "SEV-2"},
    "sev3": {"en": "SEV-3", "es": "SEV-3"},
    "sev4": {"en": "SEV-4", "es": "SEV-4"},
}
_SEVERITY_ALIASES = {
    "sev-1": "sev1",
    "sev-2": "sev2",
    "sev-3": "sev3",
    "sev-4": "sev4",
    "s1": "sev1",
    "s2": "sev2",
    "s3": "sev3",
    "s4": "sev4",
    "1": "sev1",
    "2": "sev2",
    "3": "sev3",
    "4": "sev4",
}

STATUSES = ("draft", "in-review", "final")
STATUS_LABELS = {
    "draft": {"en": "Draft", "es": "Borrador"},
    "in-review": {"en": "In review", "es": "En revisión"},
    "final": {"en": "Final", "es": "Final"},
}
_STATUS_ALIASES = {
    "in_review": "in-review",
    "in review": "in-review",
    "review": "in-review",
    "complete": "final",
    "completed": "final",
}

# Appendix D uses mitigate, prevent and process; detect appears in the Workbook.
# "repair" and "investigate" of the Workbook examples are recorded as process.
ACTION_TYPES = ("mitigate", "prevent", "detect", "process")
TYPE_LABELS = {
    "mitigate": {"en": "Mitigate", "es": "Mitigar"},
    "prevent": {"en": "Prevent", "es": "Prevenir"},
    "detect": {"en": "Detect", "es": "Detectar"},
    "process": {"en": "Process", "es": "Proceso"},
}
PRIORITIES = ("p0", "p1", "p2")
ACTION_STATUSES = ("open", "done")
ACTION_STATUS_LABELS = {
    "open": {"en": "Open", "es": "Abierta"},
    "done": {"en": "Done", "es": "Hecha"},
}

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class PostmortemFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the postmortem doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("incident_id", "Incidente", "Incident", None),
        ("service", "Servicio", "Service", None),
        ("severity_display", "Severidad", "Severity", None),
        ("status_display", "Estado", "Status", None),
        ("authors", "Autores", "Authors", None),
        ("started_display", "Inicio", "Started", None),
        ("resolved_display", "Resolución", "Resolved", None),
    )

    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(..., description="Incident identifier, for example INC-2026-041")
    service: str = Field(..., description="Service or system affected by the incident")
    severity: str = Field(..., description="sev1, sev2, sev3 or sev4 (DocForge's levels)")
    status: str = Field("draft", description="draft, in-review or final")
    authors: List[str] = Field(default_factory=list, description="People who wrote the postmortem")
    started: str = Field(..., description="When the incident began, ISO 8601 with offset")
    detected: str = Field(..., description="When it was detected, ISO 8601 with offset")
    mitigated: str = Field(..., description="When the impact stopped, ISO 8601 with offset")
    resolved: str = Field(..., description="When it was resolved, ISO 8601 with offset")

    @field_validator("incident_id", "service", mode="before")
    @classmethod
    def _required_text(cls, value: Any) -> str:
        text = "" if value is None else str(value).strip()
        if not text:
            raise ValueError("must not be empty")
        return text

    @field_validator("authors", mode="before")
    @classmethod
    def _one_author(cls, value: Any) -> Any:
        if value is None:
            return []
        if isinstance(value, str):
            return [value] if value.strip() else []
        return value

    @field_validator("severity", mode="before")
    @classmethod
    def _normalize_severity(cls, value: Any) -> str:
        normalized = normalize_severity(value)
        if normalized is None:
            raise ValueError(
                f"Invalid severity '{value}'. Must be one of: {', '.join(SEVERITIES)}"
            )
        return normalized

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_status(cls, value: Any) -> str:
        normalized = normalize_status(value)
        if normalized is None:
            raise ValueError(f"Invalid status '{value}'. Must be one of: {', '.join(STATUSES)}")
        return normalized

    @field_validator("started", "detected", "mitigated", "resolved", mode="before")
    @classmethod
    def _timestamp(cls, value: Any) -> str:
        return parse_timestamp(value, "an incident instant").isoformat()

    @model_validator(mode="after")
    def _iso_document_date(self) -> "PostmortemFields":
        raw = getattr(self, "date", None)
        if raw in (None, ""):
            return self
        if isinstance(raw, datetime):
            raw = raw.date()
        text = raw.isoformat() if isinstance(raw, date) else str(raw).strip()
        if not _ISO_DATE.match(text):
            raise ValueError(f"date '{text}' is not a date in the form YYYY-MM-DD")
        try:
            date.fromisoformat(text)
        except ValueError as error:
            raise ValueError(f"date '{text}' is not a valid date: {error}") from error
        return self

    @property
    def severity_display(self) -> str:
        """The severity with the document language's capitalisation."""
        language = "es" if _spanish(getattr(self, "language", "")) else "en"
        return SEVERITY_LABELS.get(self.severity, {}).get(language, self.severity)

    @property
    def status_display(self) -> str:
        """The status with the document language's spelling."""
        language = "es" if _spanish(getattr(self, "language", "")) else "en"
        return STATUS_LABELS.get(self.status, {}).get(language, self.status)

    @property
    def started_display(self) -> str:
        return display_timestamp(self.started)

    @property
    def resolved_display(self) -> str:
        return display_timestamp(self.resolved)


@dataclass(frozen=True)
class TimelineEntry:
    """One row of the incident timeline."""

    time: datetime
    event: str
    source: str = ""


@dataclass(frozen=True)
class Action:
    """One action item, with the labels and the raw cells it came from."""

    id: str
    action: str
    type: str
    type_raw: str
    priority: str
    priority_raw: str
    owner: str
    due: str
    status: str
    status_raw: str
    ticket: str = ""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def _language(frontmatter: Any) -> str:
    return _text(getattr(frontmatter, "language", "")) or "en"


def normalize_severity(value: Any) -> Optional[str]:
    """The canonical severity, or None when the value is not one of the four levels."""
    key = re.sub(r"\s+", " ", _text(value).lower()).replace("_", "-")
    if key in SEVERITIES:
        return key
    compact = key.replace(" ", "")
    if compact in SEVERITIES:
        return compact
    return _SEVERITY_ALIASES.get(key) or _SEVERITY_ALIASES.get(compact)


def normalize_status(value: Any) -> Optional[str]:
    """The canonical document status, or None when it is not draft, in-review or final."""
    key = re.sub(r"\s+", " ", _text(value).lower()).replace("_", "-")
    if key in STATUSES:
        return key
    return _STATUS_ALIASES.get(key)


def normalize_action_type(value: Any) -> Optional[str]:
    key = _text(value).lower()
    return key if key in ACTION_TYPES else None


def normalize_priority(value: Any) -> Optional[str]:
    key = _text(value).lower()
    return key if key in PRIORITIES else None


def normalize_action_status(value: Any) -> Optional[str]:
    key = _text(value).lower()
    return key if key in ACTION_STATUSES else None


def parse_timestamp(value: Any, field: str = "a timestamp") -> datetime:
    """An aware datetime from ISO 8601 text or from a YAML date-time; raises ValueError.

    A time without an offset is refused: the metrics and the timeline compare
    instants, and a local time would make the comparison depend on the reader.
    """
    if value is None:
        raise ValueError(f"{field} must be an ISO 8601 date-time with a UTC offset")
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        raise ValueError(
            f"{field} '{value.isoformat()}' is a date; an ISO 8601 date-time with a "
            "UTC offset is required"
        )
    else:
        text = _text(value)
        if not text:
            raise ValueError(f"{field} must be an ISO 8601 date-time with a UTC offset")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as error:
            raise ValueError(
                f"{field} '{text}' is not an ISO 8601 date-time with a UTC offset"
            ) from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raised = parsed.isoformat()
        raise ValueError(f"{field} '{raised}' has no UTC offset")
    return parsed


def _zone_suffix(parsed: datetime) -> str:
    """``Z`` for UTC, ``+01:00`` otherwise."""
    offset = parsed.utcoffset() or timedelta(0)
    if offset == timedelta(0):
        return "Z"
    compact = parsed.strftime("%z")
    return f"{compact[:3]}:{compact[3:]}"


def display_timestamp(value: Any) -> str:
    """A date-time to the minute in ISO 8601 form: ``2026-11-18 09:12Z`` or with an offset."""
    try:
        parsed = parse_timestamp(value)
    except ValueError:
        return _text(value)
    return f"{parsed.strftime('%Y-%m-%d %H:%M')}{_zone_suffix(parsed)}"


def display_time(value: Any, reference: Any) -> str:
    """A timeline instant to the minute, converted to ``reference``'s UTC offset.

    Every row of the timeline is shown on the incident's reference clock, so a log
    written in another offset reads in the same column as the rest. The date
    appears only when the entry falls on a different day from the reference.
    """
    try:
        parsed = parse_timestamp(value)
        anchor = parse_timestamp(reference)
    except ValueError:
        return display_timestamp(value)
    local = parsed.astimezone(anchor.tzinfo)
    shown = f"{local.strftime('%H:%M')}{_zone_suffix(local)}"
    if local.date() == anchor.date():
        return shown
    return f"{local.strftime('%Y-%m-%d')} {shown}"


def _date_text(value: Any) -> str:
    """A due date as ISO text; a YAML data file may hand over a date or a datetime."""
    from docforge.data import DataError

    if value is None:
        return ""
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    text = _text(value)
    if not text:
        return ""
    if not _ISO_DATE.match(text):
        raise DataError("data_type", f"due date '{text}' is not a date in the form YYYY-MM-DD")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as error:
        raise DataError("data_type", f"due date '{text}' is not a valid date: {error}") from error


def _declared(frontmatter: Any, name: str) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get(name) if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path], name: str
) -> Optional[List[Dict[str, Any]]]:
    """The rows of ``data.<name>``, or None when the draft declares no such file."""
    from docforge.data import DataError, load_data

    if _declared(frontmatter, name) is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", f"'{name}' needs the draft path")
    rows = load_data(Path(draft_path), frontmatter, root).get(name)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", f"data '{name}' must be a list of rows")
    return rows


def timeline_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[TimelineEntry]:
    """Turn raw rows into timeline entries in file order; a row without a time is an error."""
    from docforge.data import DataError

    entries: List[TimelineEntry] = []
    for row in rows:
        event = _text(row.get("event"))
        raw_time = row.get("time")
        if not event:
            raise DataError("data_type", "a timeline row has no 'event'")
        try:
            when = parse_timestamp(raw_time, "timeline 'time'")
        except ValueError as error:
            raise DataError("data_type", str(error)) from error
        entries.append(
            TimelineEntry(time=when, event=event, source=_text(row.get("source")))
        )
    return entries


def actions_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Action]:
    """Turn raw rows into action items; missing ids and action text are errors."""
    from docforge.data import DataError

    actions: List[Action] = []
    for row in rows:
        identifier = _text(row.get("id"))
        if not identifier:
            raise DataError("data_type", "an action row has no 'id'")
        text = _text(row.get("action"))
        if not text:
            raise DataError("data_type", f"action '{identifier}' has no 'action' text")
        raw_type = _text(row.get("type"))
        raw_priority = _text(row.get("priority"))
        raw_status = _text(row.get("status"))
        actions.append(
            Action(
                id=identifier,
                action=text,
                type=normalize_action_type(raw_type) or "",
                type_raw=raw_type,
                priority=normalize_priority(raw_priority) or "",
                priority_raw=raw_priority,
                owner=_text(row.get("owner")),
                due=_date_text(row.get("due")),
                status=normalize_action_status(raw_status) or "",
                status_raw=raw_status,
                ticket=_text(row.get("ticket")),
            )
        )
    return actions


def _priority_key(action: Action) -> Tuple[int, str, str]:
    """P0 first, then by id; an unknown priority sorts last so the table still prints."""
    rank = PRIORITIES.index(action.priority) if action.priority in PRIORITIES else len(PRIORITIES)
    return (rank, action.id.casefold(), action.id)


def sorted_actions(actions: Sequence[Action]) -> List[Action]:
    """The action items in the table's order, independent of the file's row order."""
    return sorted(actions, key=_priority_key)


def sorted_timeline(entries: Sequence[TimelineEntry]) -> List[TimelineEntry]:
    """The timeline in time order; equal instants keep their file order."""
    return sorted(entries, key=lambda entry: entry.time)


def format_elapsed(value: timedelta, language: str = "en") -> str:
    """A duration as ``2d 4h 12m`` in English and ``2 d 4 h 12 min`` in Spanish."""
    spanish = _spanish(language)
    total = int(round(abs(value.total_seconds())))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    parts: List[str] = []
    for amount, unit, spanish_unit in (
        (days, "d", "d"),
        (hours, "h", "h"),
        (minutes, "m", "min"),
        (seconds, "s", "s"),
    ):
        if amount == 0:
            continue
        shown = format_number(amount, 0, language)
        parts.append(f"{shown} {spanish_unit}" if spanish else f"{shown}{unit}")
    if not parts:
        return "0 min" if spanish else "0m"
    return " ".join(parts)


def format_offset(value: timedelta, language: str = "en") -> str:
    """An offset from ``started`` as ``+H:MM`` (hours and minutes, signed).

    The compact form fits the timeline's offset column, and ``+26:05`` reads the
    same in both languages without a word to translate.
    """
    minutes = int(round(abs(value.total_seconds()) / 60))
    hours, rest = divmod(minutes, 60)
    sign = "-" if value.total_seconds() < 0 else "+"
    return f"{sign}{hours}:{rest:02d}"


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _table(
    headers: Sequence[str],
    aligns: Sequence[str],
    rows: Sequence[Sequence[str]],
    caption: str,
    caption_id: str,
) -> str:
    separator = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(_cell(header) for header in headers) + " |",
        "| " + " | ".join(separator[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows)
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def build_metrics_table(frontmatter: Any, language: str = "en") -> str:
    """The incident intervals, each over a different span of the four instants.

    Time to detect, time to mitigate, time to resolve (from mitigation to the
    close) and the impact duration (from the start to mitigation) partition the
    incident; the total duration covers all of it from start to close.
    """
    spanish = _spanish(language)
    try:
        started = parse_timestamp(getattr(frontmatter, "started", None), "started")
        detected = parse_timestamp(getattr(frontmatter, "detected", None), "detected")
        mitigated = parse_timestamp(getattr(frontmatter, "mitigated", None), "mitigated")
        resolved = parse_timestamp(getattr(frontmatter, "resolved", None), "resolved")
    except ValueError:
        durations = ["—"] * 5
    else:
        durations = [
            format_elapsed(detected - started, language),
            format_elapsed(mitigated - detected, language),
            format_elapsed(resolved - mitigated, language),
            format_elapsed(resolved - started, language),
            format_elapsed(mitigated - started, language),
        ]
    arrow = "→"
    start = "Inicio" if spanish else "Started"
    detect = "Detección" if spanish else "Detected"
    mitigate = "Mitigación" if spanish else "Mitigated"
    resolve = "Resolución" if spanish else "Resolved"
    body = [
        [
            "Tiempo de detección" if spanish else "Time to detect",
            f"{start} {arrow} {detect}",
            durations[0],
        ],
        [
            "Tiempo de mitigación" if spanish else "Time to mitigate",
            f"{detect} {arrow} {mitigate}",
            durations[1],
        ],
        [
            "Tiempo de resolución" if spanish else "Time to resolve",
            f"{mitigate} {arrow} {resolve}",
            durations[2],
        ],
        [
            "Duración total" if spanish else "Total duration",
            f"{start} {arrow} {resolve}",
            durations[3],
        ],
        [
            "Duración del impacto" if spanish else "Impact duration",
            f"{start} {arrow} {mitigate}",
            durations[4],
        ],
    ]
    return _table(
        ["Métrica", "Intervalo", "Duración"]
        if spanish
        else ["Metric", "Interval", "Duration"],
        ["left", "left", "right"],
        body,
        "Métricas del incidente" if spanish else "Incident metrics",
        METRICS_TABLE_ID,
    )


def build_timeline_table(
    entries: Sequence[TimelineEntry], started: Any, language: str = "en"
) -> str:
    """The timeline in time order, on ``started``'s clock, with the offset from it."""
    spanish = _spanish(language)
    try:
        reference = parse_timestamp(started, "started")
    except ValueError:
        reference = None
    body = []
    for entry in sorted_timeline(entries):
        offset = format_offset(entry.time - reference, language) if reference else "—"
        shown = (
            display_time(entry.time, started) if reference else display_timestamp(entry.time)
        )
        body.append([f"{offset}\u00a0{shown}", entry.event, entry.source or "—"])
    return _table(
        ["Desde el inicio / hora", "Evento", "Fuente"]
        if spanish
        else ["Offset and time", "Event", "Source"],
        ["left", "left", "left"],
        body,
        "Cronología del incidente" if spanish else "Incident timeline",
        TIMELINE_TABLE_ID,
    )


def _type_label(action: Action, language: str) -> str:
    labels = TYPE_LABELS.get(action.type)
    if labels is None:
        return action.type_raw or "—"
    return labels["es" if _spanish(language) else "en"]


def _action_status_label(action: Action, language: str) -> str:
    labels = ACTION_STATUS_LABELS.get(action.status)
    if labels is None:
        return action.status_raw or "—"
    return labels["es" if _spanish(language) else "en"]


def build_action_tables(actions: Sequence[Action], language: str = "en") -> str:
    """The action items in two tables: what to do, then who owns it and when.

    Appendix D prints one wide table (action, type, owner, bug); split in two, the
    action text keeps its width in the PDF and in Word, which gives every column
    the same width. The id travels inside the action cell so Word does not spend a
    third of the table on four characters.
    """
    spanish = _spanish(language)
    ordered = sorted_actions(actions)
    what = _table(
        ["ID y acción", "Prioridad y tipo"]
        if spanish
        else ["ID and action", "Priority and type"],
        ["left", "left"],
        [
            [
                f"{item.id} · {item.action}",
                f"{item.priority.upper() or '—'} · {_type_label(item, language)}",
            ]
            for item in ordered
        ],
        "Acciones" if spanish else "Action items",
        ACTIONS_TABLE_ID,
    )
    owners = _table(
        ["ID", "Responsable", "Vencimiento", "Estado", "Ticket"]
        if spanish
        else ["ID", "Owner", "Due", "Status", "Ticket"],
        ["left", "left", "left", "left", "left"],
        [
            [
                item.id,
                item.owner or "—",
                item.due or "—",
                _action_status_label(item, language),
                item.ticket or "—",
            ]
            for item in ordered
        ],
        "Responsables y seguimiento de las acciones"
        if spanish
        else "Action ownership",
        OWNERS_TABLE_ID,
    )
    return what + "\n\n" + owners


def _timeline_note(language: str) -> str:
    return (
        "_No se ha declarado una cronología: añade `data.timeline` con las columnas time, "
        "event y source._"
        if _spanish(language)
        else "_No timeline declared: add `data.timeline` with the columns time, event and "
        "source._"
    )


def _actions_note(language: str) -> str:
    return (
        "_No se han declarado acciones: añade `data.actions` con las columnas id, action, "
        "type, priority, owner, due, status y ticket._"
        if _spanish(language)
        else "_No actions declared: add `data.actions` with the columns id, action, type, "
        "priority, owner, due, status and ticket._"
    )


def expand_postmortem_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the postmortem markers with the tables computed from the data files."""
    if getattr(frontmatter, "doc_type", "") != "postmortem":
        return markdown
    markers = (METRICS_MARKER, TIMELINE_MARKER, ACTIONS_MARKER)
    if not any(marker in markdown for marker in markers):
        return markdown

    from docforge.data import DataError
    from docforge.packs import PackError

    language = _language(frontmatter)
    try:
        timeline = timeline_from_rows(load_rows(frontmatter, draft_path, root, "timeline") or [])
        actions = actions_from_rows(load_rows(frontmatter, draft_path, root, "actions") or [])
    except DataError as error:
        raise PackError(str(error)) from error

    tables = {
        METRICS_MARKER: build_metrics_table(frontmatter, language),
        TIMELINE_MARKER: (
            build_timeline_table(timeline, getattr(frontmatter, "started", None), language)
            if timeline
            else _timeline_note(language)
        ),
        ACTIONS_MARKER: (
            build_action_tables(actions, language) if actions else _actions_note(language)
        ),
    }
    for marker, table in tables.items():
        markdown = markdown.replace(marker, table)
    return markdown


def lessons_text(markdown: str) -> Optional[str]:
    """The body of the Lessons Learned section, or None when the section is absent.

    ``lld.section_text`` matches the ``{#sec-lessons_learned}`` id (even with
    extra attributes such as ``.unnumbered``) or the whole title, and ignores
    heading-like lines inside a fenced block.
    """
    return section_text(
        markdown, "lessons_learned", ("Lessons Learned", "Lecciones Aprendidas")
    )


def _direct_text(body: str) -> str:
    """The text before the first subheading of a section, with comments removed.

    This is the span the core ``section_empty`` warning measures: a section whose
    only content sits under its subheadings already has that warning.
    """
    fence: Optional[str] = None
    direct: List[str] = []
    for line in body.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if fence is not None:
            if marker and marker.group(1)[0] == fence and line.strip() == marker.group(1):
                fence = None
            direct.append(line)
            continue
        if marker is not None:
            fence = marker.group(1)
            direct.append(line)
            continue
        if re.match(r"^#{1,6}\s+", line):
            break
        direct.append(line)
    return re.sub(r"<!--.*?-->", "", "\n".join(direct), flags=re.DOTALL).strip()


def lessons_are_empty(markdown: str) -> bool:
    """True when the Lessons Learned section exists but holds no prose.

    Headings, HTML comments and images do not count as prose; a section that
    already triggers ``section_empty`` is not reported again here.
    """
    body = lessons_text(markdown)
    if body is None:
        return False
    if not _direct_text(body):
        return False
    prose = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    prose = "\n".join(
        line
        for line in prose.splitlines()
        if not re.match(r"^#{1,6}\s+", line)
        and not re.fullmatch(r"\s*!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?\s*", line)
    )
    return not prose.strip()


def check_postmortem(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the incident instants, the timeline and the action items."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    frontmatter = ir.frontmatter
    instants: Dict[str, Optional[datetime]] = {}
    for name in ("started", "detected", "mitigated", "resolved"):
        try:
            instants[name] = parse_timestamp(getattr(frontmatter, name, None), name)
        except ValueError as error:
            issue("error", "postmortem_data", str(error))
            instants[name] = None
    for earlier, later in (("started", "detected"), ("detected", "mitigated"), ("mitigated", "resolved")):
        first = instants.get(earlier)
        second = instants.get(later)
        if first is not None and second is not None and second < first:
            issue(
                "error",
                "postmortem_time_order",
                f"'{later}' ({display_timestamp(second)}) is before '{earlier}' "
                f"({display_timestamp(first)}); the incident must read "
                "started <= detected <= mitigated <= resolved",
            )

    try:
        timeline = timeline_from_rows(load_rows(frontmatter, ir.source_file, root, "timeline") or [])
    except DataError as error:
        issue("error", "postmortem_data", str(error))
        timeline = []
    try:
        actions = actions_from_rows(load_rows(frontmatter, ir.source_file, root, "actions") or [])
    except DataError as error:
        issue("error", "postmortem_data", str(error))
        actions = []

    times = [entry.time for entry in timeline]
    if times and times != sorted(times):
        issue(
            "warning",
            "postmortem_timeline_unsorted",
            "The timeline rows are not in time order; the generated table sorts them, "
            "but the data file should read in order",
        )

    seen: Dict[str, str] = {}
    for action in actions:
        key = action.id.casefold()
        if key in seen:
            issue(
                "error",
                "postmortem_duplicate_action",
                f"Action id '{action.id}' is declared more than once (also as "
                f"'{seen[key]}'); ids are compared without regard to case",
            )
        else:
            seen[key] = action.id

        if not action.type:
            issue(
                "error",
                "postmortem_unknown_action_type",
                f"Action '{action.id}' uses unknown type '{action.type_raw}'; use one of "
                f"{', '.join(ACTION_TYPES)}",
            )
        if not action.priority:
            issue(
                "error",
                "postmortem_unknown_priority",
                f"Action '{action.id}' uses unknown priority '{action.priority_raw}'; use "
                f"one of {', '.join(PRIORITIES)}",
            )
        if not action.status:
            issue(
                "error",
                "postmortem_unknown_action_status",
                f"Action '{action.id}' uses unknown status '{action.status_raw}'; use one "
                f"of {', '.join(ACTION_STATUSES)}",
            )

        missing = [
            label
            for label, value in (("owner", action.owner), ("due date", action.due))
            if not value
        ]
        if missing:
            issue(
                "warning",
                "postmortem_action_without_owner",
                f"Action '{action.id}' has no {', '.join(missing)}",
            )

    if not any(action.type == "prevent" for action in actions):
        issue(
            "warning",
            "postmortem_no_prevent_action",
            "No action of type 'prevent': an action that stops the incident from "
            "recurring is the point of the postmortem",
        )

    status = normalize_status(getattr(frontmatter, "status", "")) or _text(
        getattr(frontmatter, "status", "")
    )
    if status == "final":
        open_p0 = [
            action.id
            for action in sorted_actions(actions)
            if action.priority == "p0" and action.status != "done"
        ]
        if open_p0:
            issue(
                "error",
                "postmortem_final_with_open_p0",
                f"Status is 'final' while P0 action(s) {', '.join(open_p0)} are still "
                "open; close them or keep the document in review",
            )

    if lessons_are_empty(ir.markdown_content):
        issue(
            "warning",
            "postmortem_lessons_empty",
            "The Lessons Learned section has no prose: record what went well, what went "
            "wrong and where the team got lucky",
        )


__all__ = [
    "ACTIONS_MARKER",
    "ACTIONS_TABLE_ID",
    "ACTION_STATUSES",
    "ACTION_TYPES",
    "Action",
    "METRICS_MARKER",
    "METRICS_TABLE_ID",
    "OWNERS_TABLE_ID",
    "PRIORITIES",
    "PostmortemFields",
    "SEVERITIES",
    "STATUSES",
    "TIMELINE_MARKER",
    "TIMELINE_TABLE_ID",
    "TimelineEntry",
    "actions_from_rows",
    "build_action_tables",
    "build_metrics_table",
    "build_timeline_table",
    "check_postmortem",
    "display_timestamp",
    "display_time",
    "expand_postmortem_tables",
    "format_elapsed",
    "format_offset",
    "lessons_are_empty",
    "lessons_text",
    "load_rows",
    "normalize_action_status",
    "normalize_action_type",
    "normalize_priority",
    "normalize_severity",
    "normalize_status",
    "parse_timestamp",
    "sorted_actions",
    "sorted_timeline",
    "timeline_from_rows",
]
