"""Security incident report, doc type ``incident-report``.

The report of one security incident: what happened, its impact, the timeline, the cause, the
notifications owed and the corrective actions. It follows the incident handling guidance of
NIST SP 800-61 Rev. 3 and the reporting deadlines of EU law, measured from ``aware_at`` (when
the organisation became aware of the incident):

- NIS2 (Directive (EU) 2022/2555, Article 23(4)) for a significant incident: an early warning
  within 24 hours, an incident notification within 72 hours and a final report within one month
  of the incident notification;
- GDPR (Regulation (EU) 2016/679) for a personal data breach: the supervisory authority within
  72 hours where feasible (Article 33(1), with the reasons for any delay), and the data subjects
  without undue delay when the risk to them is high (Article 34).

Commission Implementing Regulation (EU) 2024/2690 sets when an incident is significant for some
NIS2 entities; the report records the decision (``significant``), it does not compute it.
The blameless learning review of an outage is the architecture pack's ``postmortem``.

``data.timeline`` holds ``time``, ``event``, ``kind`` (``event``, ``action`` or ``milestone``)
and ``phase``; ``data.notifications`` holds ``regime``, ``recipient``, ``sent`` and
``reference``. ``<!-- incident-timeline -->`` becomes a DiagramForge ``incident-timeline``
diagram (up to twelve entries) and its table, ``<!-- notification-deadlines -->`` the deadlines
and whether each was met.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar, Dict, Literal, Optional, Sequence, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import (
    CoverField,
    CoverMetaMixin,
    add_month,
    choices,
    label,
    load,
    moment,
    normalize,
    shown_moment,
)

KINDS = {"event": ("Event", "Hecho"), "action": ("Response action", "Acción de respuesta"), "milestone": ("Milestone", "Hito")}
PHASES = {"detect": ("Detect", "Detección"), "respond": ("Respond", "Respuesta"), "recover": ("Recover", "Recuperación")}
REGIMES = {
    "nis2-early-warning": ("NIS2 early warning (Art. 23(4)(a))", "Alerta temprana NIS2 (art. 23.4.a)"),
    "nis2-notification": ("NIS2 incident notification (Art. 23(4)(b))", "Notificación de incidente NIS2 (art. 23.4.b)"),
    "nis2-final": ("NIS2 final report (Art. 23(4)(d))", "Informe final NIS2 (art. 23.4.d)"),
    "gdpr-authority": ("GDPR notification to the supervisory authority (Art. 33)", "Notificación RGPD a la autoridad de control (art. 33)"),
    "gdpr-data-subjects": ("GDPR communication to data subjects (Art. 34)", "Comunicación RGPD a los interesados (art. 34)"),
    "other": ("Other notification", "Otra notificación"),
}

TIMELINE_MARKER = "<!-- incident-timeline -->"
DEADLINES_MARKER = "<!-- notification-deadlines -->"
MARKERS = (TIMELINE_MARKER, DEADLINES_MARKER)
DIAGRAM_LIMIT = 12


class IncidentReportFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the incident-report doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("incident_id", "Incidente", "Incident", None),
        ("severity", "Gravedad", "Severity", None),
        ("incident_status", "Estado del incidente", "Incident status", None),
        ("aware_at", "Conocido el", "Aware at", None),
        ("version", "Versión", "Version", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    incident_id: Optional[str] = Field(None, description="Identifier, such as INC-2026-031")
    severity: Optional[str] = Field(None, description="Severity on the organisation's scale")
    incident_status: Optional[Literal["open", "contained", "closed"]] = Field(None, description="Where the incident stands")
    detected_at: Optional[str] = Field(None, description="When the incident was first detected (ISO date-time)")
    aware_at: Optional[str] = Field(None, description="When the organisation became aware of it (ISO date-time); deadlines run from here")
    significant: Optional[bool] = Field(None, description="A significant incident under NIS2")
    personal_data: Optional[bool] = Field(None, description="A personal data breach under the GDPR")
    version: Optional[str] = Field(None, description="Version of the report")
    owner: Optional[str] = Field(None, description="Incident manager")

    @field_validator("incident_id", "severity", "version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("detected_at", "aware_at", mode="before")
    @classmethod
    def _moment(cls, value: Any) -> Optional[str]:
        if value is None or value == "":
            return None
        parsed = moment(value)
        if parsed is None:
            raise ValueError(f"'{value}' is not a date-time such as 2026-03-14T02:10Z")
        return parsed.strftime("%Y-%m-%dT%H:%MZ")


def _kind(row: Dict[str, Any]) -> str:
    return normalize(row.get("kind"), KINDS) or "event"


def _clock(value: Optional[datetime], first: Optional[datetime], raw: Any) -> str:
    if value is None:
        return t.text(raw)
    if first is not None and value.date() == first.date():
        return value.strftime("%H:%M")
    return value.strftime("%d %b %H:%M")


def timeline_diagram(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """A DiagramForge ``incident-timeline`` block for up to twelve entries."""
    moments = [moment(row.get("time")) for row in rows]
    first = next((value for value in moments if value), None)
    phases = []
    for row in rows:
        phase = normalize(row.get("phase"), PHASES)
        if phase and phase not in phases:
            phases.append(phase)
    data: Dict[str, Any] = {
        "type": "incident-timeline",
        "id": "fig-incident-timeline",
        "title": t.pick(language, "Incident timeline", "Cronología del incidente"),
        "alt": t.pick(
            language,
            f"Timeline of the incident in {len(rows)} entries.",
            f"Cronología del incidente en {len(rows)} entradas.",
        ),
    }
    if phases and all(normalize(row.get("phase"), PHASES) for row in rows):
        data["phases"] = [{"id": name, "label": label(PHASES, name, name, language)} for name in phases]
    events = []
    for index, (row, value) in enumerate(zip(rows, moments, strict=True), start=1):
        event: Dict[str, Any] = {
            "id": f"e{index}",
            "time": _clock(value, first, row.get("time")),
            "label": t.text(row.get("event")),
            "kind": _kind(row),
        }
        if "phases" in data:
            event["phase"] = normalize(row.get("phase"), PHASES)
        events.append(event)
    data["events"] = events
    return "```diagram\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000) + "```"


def build_timeline(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [
        [
            shown_moment(moment(row.get("time"))) or t.text(row.get("time")),
            t.text(row.get("event")),
            label(KINDS, _kind(row), row.get("kind"), language),
            label(PHASES, normalize(row.get("phase"), PHASES), row.get("phase"), language),
        ]
        for row in rows
    ]
    headers = (
        ["Hora (UTC)", "Hecho", "Tipo", "Fase"] if t.spanish(language) else ["Time (UTC)", "Event", "Kind", "Phase"]
    )
    table = t.table(headers, body, t.pick(language, "Incident timeline", "Cronología del incidente"), "tbl-incident-timeline")
    if len(rows) <= DIAGRAM_LIMIT and all(t.text(row.get("event")) for row in rows):
        return timeline_diagram(rows, language) + "\n\n" + table
    return table


def due(regime: Optional[str], aware: Optional[datetime], sent: Dict[str, Optional[datetime]]) -> Optional[datetime]:
    """The deadline of a notification, or ``None`` when the law sets no fixed one."""
    if aware is None:
        return None
    if regime == "nis2-early-warning":
        return aware + timedelta(hours=24)
    if regime in ("nis2-notification", "gdpr-authority"):
        return aware + timedelta(hours=72)
    if regime == "nis2-final":
        base = sent.get("nis2-notification") or aware + timedelta(hours=72)
        return add_month(base)
    return None


def _sent_by_regime(rows: Sequence[Dict[str, Any]]) -> Dict[str, Optional[datetime]]:
    sent: Dict[str, Optional[datetime]] = {}
    for row in rows:
        regime = normalize(row.get("regime"), REGIMES)
        if regime and regime not in sent:
            sent[regime] = moment(row.get("sent"))
    return sent


def state(deadline: Optional[datetime], sent: Optional[datetime], language: str) -> str:
    if sent is None:
        return t.pick(language, "Pending", "Pendiente")
    if deadline is None:
        return t.pick(language, "Sent", "Enviada")
    if sent <= deadline:
        return t.pick(language, "On time", "En plazo")
    hours = (sent - deadline).total_seconds() / 3600
    return t.pick(language, f"Late by {hours:.0f} h", f"Con {hours:.0f} h de retraso")


def build_deadlines(rows: Sequence[Dict[str, Any]], aware: Optional[datetime], language: str) -> str:
    sent_by = _sent_by_regime(rows)
    body = []
    for row in rows:
        regime = normalize(row.get("regime"), REGIMES)
        deadline = due(regime, aware, sent_by)
        sent = moment(row.get("sent"))
        if deadline:
            shown_due = shown_moment(deadline)
        elif regime == "gdpr-data-subjects":
            shown_due = t.pick(language, "Without undue delay", "Sin dilación indebida")
        else:
            shown_due = ""
        body.append([
            label(REGIMES, regime, row.get("regime"), language),
            t.text(row.get("recipient")),
            shown_due,
            shown_moment(sent),
            state(deadline, sent, language),
            t.text(row.get("reference")),
        ])
    headers = (
        ["Obligación", "Destinatario", "Plazo (UTC)", "Enviada (UTC)", "Estado", "Referencia"]
        if t.spanish(language)
        else ["Obligation", "Recipient", "Due (UTC)", "Sent (UTC)", "State", "Reference"]
    )
    return t.table(headers, body, t.pick(language, "Notification deadlines", "Plazos de notificación"), "tbl-notification-deadlines")


def expand_incident_report(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the timeline and deadline markers."""
    aware = moment(getattr(frontmatter, "aware_at", None))

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        timeline = loaded.get("timeline") or []
        notifications = loaded.get("notifications") or []
        return {
            TIMELINE_MARKER: build_timeline(timeline, language) if timeline else t.note(
                language, "No timeline declared: add `data.timeline` with time, event and kind.",
                "No se ha declarado la cronología: añade `data.timeline` con time, event y kind.",
            ),
            DEADLINES_MARKER: build_deadlines(notifications, aware, language) if notifications else t.note(
                language, "No notifications recorded.", "No hay notificaciones registradas.",
            ),
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="incident-report", markers=MARKERS, build=build, sources=("timeline", "notifications"),
    )


def check_incident_report(ir: Any, root: Optional[Path], report: Any) -> None:
    """Readable times in order, known regimes, the notifications the incident owes and their deadlines."""
    say = t.Reporter(report)
    frontmatter = ir.frontmatter
    aware = moment(getattr(frontmatter, "aware_at", None))
    detected = moment(getattr(frontmatter, "detected_at", None))
    if aware and detected and aware < detected:
        say.warning("incident_aware_before_detected", "aware_at is earlier than detected_at; check both times")
    timeline = load(ir, root, say, "timeline", "incident")
    notifications = load(ir, root, say, "notifications", "incident")
    if timeline is None or notifications is None:
        return
    previous: Optional[datetime] = None
    for index, row in enumerate(timeline, start=1):
        raw = t.text(row.get("time"))
        value = moment(raw)
        if value is None:
            say.error("incident_time_invalid", f"Timeline entry {index} has time '{raw}'; use a date-time such as 2026-03-14T02:10Z")
        elif previous and value < previous:
            say.warning("incident_time_order", f"Timeline entry {index} ({raw}) is earlier than the one before it")
        previous = value or previous
        if not t.text(row.get("event")):
            say.error("incident_event_missing", f"Timeline entry {index} has no event")
        if t.text(row.get("kind")) and normalize(row.get("kind"), KINDS) is None:
            say.error("incident_kind_invalid", f"Timeline entry {index} has kind '{t.text(row.get('kind'))}'; use {choices(KINDS)}")
        if t.text(row.get("phase")) and normalize(row.get("phase"), PHASES) is None:
            say.error("incident_phase_invalid", f"Timeline entry {index} has phase '{t.text(row.get('phase'))}'; use {choices(PHASES)}")
    regimes = []
    sent_by = _sent_by_regime(notifications)
    for index, row in enumerate(notifications, start=1):
        regime = normalize(row.get("regime"), REGIMES)
        if regime is None:
            say.error("incident_regime_invalid", f"Notification {index} has regime '{t.text(row.get('regime'))}'; use {choices(REGIMES)}")
            continue
        regimes.append(regime)
        raw_sent = t.text(row.get("sent"))
        sent = moment(raw_sent)
        if raw_sent and sent is None:
            say.error("incident_sent_invalid", f"Notification {index} has sent '{raw_sent}'; use a date-time")
        deadline = due(regime, aware, sent_by)
        if sent and deadline and sent > deadline:
            reason = "; the notification must give the reasons for the delay (GDPR Art. 33(1))" if regime == "gdpr-authority" else ""
            say.warning("incident_notification_late", f"{label(REGIMES, regime, regime, 'en')} was sent after its deadline{reason}")
    if regimes and aware is None:
        say.error("incident_aware_missing", "Notifications are recorded but aware_at is not set; deadlines run from it")
    if getattr(frontmatter, "significant", None):
        for regime in ("nis2-early-warning", "nis2-notification", "nis2-final"):
            if regime not in regimes:
                say.warning("incident_nis2_missing", f"A significant incident owes a {label(REGIMES, regime, regime, 'en')}; record it")
    if getattr(frontmatter, "personal_data", None) and "gdpr-authority" not in regimes:
        say.warning(
            "incident_gdpr_missing",
            "A personal data breach is notified to the supervisory authority unless it is unlikely to result in a risk "
            "(GDPR Art. 33(1)); record the notification or why none was made",
        )
