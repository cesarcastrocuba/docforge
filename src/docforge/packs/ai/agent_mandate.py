"""Agent mandate, doc type ``agent-mandate``.

A mandate is the written authorisation of an AI agent: what it may do, for whom, within which
limits and until when, on two or three pages that the business owner signs. The technical rights
are derived from it, and the limits hold at a control point the model cannot influence.

Three data files feed the tables:

- ``data.actions``: ``id``, ``action``, ``system``, ``authority`` (``informs``, ``recommends``,
  ``after-approval``, ``within-limits``, ``alone`` or ``prohibited``), ``reversible`` and
  ``approver`` (who approves the case, or takes it over above the limit);
- ``data.limits``: ``id``, ``actions`` (action ids, or ``all``), ``per`` (``case``, ``customer``,
  ``hour``, ``day``, ``week``, ``month`` or ``total``), ``value``, ``unit``, ``enforced_by`` and
  ``when_reached``;
- ``data.effects`` (optional): ``change``, ``read_by`` (the people, systems and agents that act on
  it), ``consequence``, ``measure`` and ``owner``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.ai.common import check_validity, ids_of, unknown
from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import (
    CoverField,
    CoverMetaMixin,
    choices,
    ids_report,
    label,
    load,
    normalize,
)

AUTHORITY = {
    "informs": ("1 Informs", "1 Informa"),
    "recommends": ("2 Recommends", "2 Recomienda"),
    "after-approval": ("3 Acts after approval", "3 Actúa tras aprobación"),
    "within-limits": ("4 Acts within limits", "4 Actúa dentro de límites"),
    "alone": ("5 Acts alone", "5 Actúa sola"),
    "prohibited": ("Prohibited", "Prohibida"),
}
AUTHORITY_ALIASES = {
    "1": "informs",
    "2": "recommends",
    "3": "after-approval",
    "4": "within-limits",
    "5": "alone",
    "never": "prohibited",
    "forbidden": "prohibited",
}
ACTS = ("within-limits", "alone")
PER = {
    "case": ("per case", "por caso"),
    "customer": ("per customer", "por cliente"),
    "hour": ("per hour", "por hora"),
    "day": ("per day", "por día"),
    "week": ("per week", "por semana"),
    "month": ("per month", "por mes"),
    "total": ("in total", "en total"),
}
SINGLE = ("case",)
# A limit written in the instructions of the model is a request, not a limit.
IN_THE_MODEL = re.compile(r"\b(prompt|instructions?|model|agent|instrucci[oó]n(es)?|modelo|agente)\b", re.I)

CARD_MARKER = "<!-- mandate-card -->"
ACTIONS_MARKER = "<!-- mandate-actions -->"
PROHIBITED_MARKER = "<!-- mandate-prohibited -->"
LIMITS_MARKER = "<!-- mandate-limits -->"
EFFECTS_MARKER = "<!-- mandate-effects -->"
MARKERS = (CARD_MARKER, ACTIONS_MARKER, PROHIBITED_MARKER, LIMITS_MARKER, EFFECTS_MARKER)
SOURCES = ("actions", "limits", "effects")


class AgentMandateFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the agent-mandate doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("agent", "Agente", "Agent", None),
        ("mandate_id", "Mandato", "Mandate", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
    )
    CARD_FIELDS: ClassVar[Tuple[Tuple[str, str, str], ...]] = (
        ("agent", "Agente", "Agent"),
        ("task", "Tarea", "Task"),
        ("principal", "Actúa en nombre de", "Acts on behalf of"),
        ("owner", "Responsable", "Owner"),
        ("identity", "Identidad", "Identity"),
        ("off_switch", "Quién puede detenerlo", "Who can stop it"),
        ("fallback", "Si se detiene", "If stopped"),
        ("approved_by", "Aprobado por", "Approved by"),
    )

    model_config = ConfigDict(extra="forbid")

    agent: Optional[str] = Field(None, description="Name of the agent")
    mandate_id: Optional[str] = Field(None, description="Identifier, such as AM-003")
    version: Optional[str] = Field(None, description="Version of the mandate")
    status: Optional[str] = Field(None, description="Draft, approved, suspended or withdrawn")
    task: Optional[str] = Field(None, description="The agent's task in one sentence")
    principal: Optional[str] = Field(None, description="The unit or persons on whose behalf it acts")
    owner: Optional[str] = Field(None, description="The business role accountable for what it does")
    identity: Optional[str] = Field(None, description="The agent's own identity in the identity system")
    off_switch: Optional[str] = Field(None, description="The roles that may stop it at once")
    fallback: Optional[str] = Field(None, description="How the work is done while the agent is stopped")
    valid_from: Optional[str] = Field(None, description="First day the mandate holds")
    valid_until: Optional[str] = Field(None, description="Last day the mandate holds")
    approved_by: Optional[str] = Field(None, description="Who approved the mandate")

    @field_validator("agent", "mandate_id", "version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("valid_from", "valid_until", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)


def _authority(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("authority"), AUTHORITY, AUTHORITY_ALIASES)


def _per(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("per"), PER)


def _covers(limit: Dict[str, Any], action: Dict[str, Any]) -> bool:
    named = {t.key(item) for item in ids_of(limit.get("actions"))}
    return "all" in named or t.key(action.get("id")) in named


def build_card(frontmatter: Any, language: str) -> str:
    spanish = t.spanish(language)
    body = []
    for name, es, en in AgentMandateFields.CARD_FIELDS:
        value = t.text(getattr(frontmatter, name, None))
        if value:
            body.append([es if spanish else en, value])
    start, end = (t.text(getattr(frontmatter, name, None)) for name in ("valid_from", "valid_until"))
    if start or end:
        body.append(["Vigencia" if spanish else "Valid", f"{start or '…'} – {end or '…'}"])
    headers = ["Campo", "Mandato"] if spanish else ["Field", "Mandate"]
    return t.table(headers, body, t.pick(language, "The mandate at a glance", "El mandato de un vistazo"), "tbl-mandate-card")


def build_actions(rows: Sequence[Dict[str, Any]], language: str) -> str:
    order = list(AUTHORITY)
    allowed = [row for row in rows if _authority(row) != "prohibited"]
    allowed.sort(key=lambda row: order.index(_authority(row) or "informs"))
    body = []
    for row in allowed:
        undo = t.boolean(row.get("reversible"))
        body.append(
            [
                t.text(row.get("id")),
                t.text(row.get("action")),
                t.text(row.get("system")),
                label(AUTHORITY, _authority(row), row.get("authority"), language),
                t.text(row.get("reversible")) if undo is None else (t.pick(language, "Yes", "Sí") if undo else "No"),
                t.text(row.get("approver")),
            ]
        )
    headers = (
        ["ID", "Acción", "Sistema", "Autoridad", "Reversible", "Aprueba o asume"]
        if t.spanish(language)
        else ["ID", "Action", "System", "Authority", "Reversible", "Approves or takes over"]
    )
    return t.table(headers, body, t.pick(language, "Permitted actions and their authority", "Acciones permitidas y su autoridad"), "tbl-mandate-actions")


def build_prohibited(rows: Sequence[Dict[str, Any]], language: str) -> str:
    banned = [row for row in rows if _authority(row) == "prohibited"]
    if not banned:
        return t.note(language, "No prohibited actions declared.", "No se han declarado acciones prohibidas.")
    lines = []
    for row in banned:
        system = t.text(row.get("system"))
        lines.append(f"- **{t.text(row.get('id'))}:** {t.text(row.get('action'))}" + (f" ({system})" if system else ""))
    return "\n".join(lines)


def build_limits(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = []
    for row in rows:
        named = ids_of(row.get("actions"))
        everything = "all" in {t.key(item) for item in named}
        body.append(
            [
                t.text(row.get("id")),
                t.pick(language, "All", "Todas") if everything else ", ".join(named),
                " ".join(filter(None, (t.text(row.get("value")), t.text(row.get("unit"))))),
                label(PER, _per(row), row.get("per"), language),
                t.text(row.get("enforced_by")),
                t.text(row.get("when_reached")),
            ]
        )
    headers = (
        ["ID", "Acciones", "Límite", "Alcance", "Dónde se aplica", "Al alcanzarlo"]
        if t.spanish(language)
        else ["ID", "Actions", "Limit", "Scope", "Enforced by", "When it is reached"]
    )
    return t.table(headers, body, t.pick(language, "Limits and where they are enforced", "Límites y dónde se aplican"), "tbl-mandate-limits")


def build_effects(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [[t.text(row.get(name)) for name in ("change", "read_by", "consequence", "measure", "owner")] for row in rows]
    headers = (
        ["Qué cambia el agente", "Quién lo lee", "Consecuencia posible", "Medida que lo muestra", "Responsable de la medida"]
        if t.spanish(language)
        else ["What the agent changes", "Who reads it", "Possible consequence", "Measure that shows it", "Owner of the measure"]
    )
    return t.table(headers, body, t.pick(language, "Effects on others, indirect ones included", "Efectos en otros, incluidos los indirectos"), "tbl-mandate-effects")


def expand_agent_mandate(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the mandate's markers with tables built from the frontmatter and the data files."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        actions, limits, effects = (loaded.get(name) or [] for name in SOURCES)

        def missing(name: str, columns: str) -> str:
            return t.note(
                language,
                f"No {name} declared: add `data.{name}` with {columns}.",
                f"Falta `data.{name}`: añádelo con {columns}.",
            )

        no_actions = missing("actions", "id, action, system, authority and reversible")
        return {
            CARD_MARKER: build_card(frontmatter, language),
            ACTIONS_MARKER: build_actions(actions, language) if actions else no_actions,
            PROHIBITED_MARKER: build_prohibited(actions, language) if actions else no_actions,
            LIMITS_MARKER: build_limits(limits, language)
            if limits else missing("limits", "id, actions, per, value, unit and enforced_by"),
            EFFECTS_MARKER: build_effects(effects, language) if effects else missing("effects", "change, read_by and measure"),
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="agent-mandate", markers=MARKERS, build=build, sources=SOURCES,
    )


def _check_actions(say: t.Reporter, actions: t.Rows, limits: t.Rows) -> None:
    for row in actions:
        identifier = t.text(row.get("id")) or "?"
        authority = _authority(row)
        if not t.text(row.get("action")):
            say.error("mandate_action_missing", f"Action {identifier} does not say what the agent does")
        if authority is None:
            say.error("mandate_authority_invalid",
                      f"Action {identifier} has authority '{t.text(row.get('authority'))}'; use {choices(AUTHORITY)}")
            continue
        if authority == "after-approval" and not t.text(row.get("approver")):
            say.error("mandate_approver_missing", f"Action {identifier} needs an approval and names no approver")
        if authority not in ACTS:
            continue
        if t.boolean(row.get("reversible")) is not True:
            say.warning("mandate_irreversible_alone",
                        f"Action {identifier} is taken without a person and is not marked reversible; ask for approval or say how it is undone")
        mine: List[Dict[str, Any]] = [limit for limit in limits if _covers(limit, row)]
        if authority == "within-limits" and not mine:
            say.error("mandate_limit_missing", f"Action {identifier} acts within limits and no limit covers it")
        elif mine and all(_per(limit) in SINGLE for limit in mine):
            say.warning("mandate_total_missing",
                        f"Action {identifier} is limited per case only; a hundred small cases are one large one, so add a limit per customer or period")
    if not any(_authority(row) == "prohibited" for row in actions):
        say.warning("mandate_prohibited_missing", "No prohibited action: say what the agent must never do")


def _check_limits(say: t.Reporter, actions: t.Rows, limits: t.Rows) -> None:
    for row in limits:
        identifier = t.text(row.get("id")) or "?"
        named = ids_of(row.get("actions"))
        if not named:
            say.error("mandate_limit_action_unknown", f"Limit {identifier} names no action; list action ids or 'all'")
        for action in unknown([item for item in named if t.key(item) != "all"], actions):
            say.error("mandate_limit_action_unknown", f"Limit {identifier} names action '{action}', which data.actions does not declare")
        if _per(row) is None:
            say.error("mandate_limit_scope_invalid", f"Limit {identifier} has per '{t.text(row.get('per'))}'; use {choices(PER)}")
        value = t.decimal(row.get("value"))
        if value is None or value < 0:
            say.error("mandate_limit_value_invalid", f"Limit {identifier} has value '{t.text(row.get('value'))}'; use a number")
        enforced = t.text(row.get("enforced_by"))
        if not enforced:
            say.error("mandate_enforcement_missing", f"Limit {identifier} does not say where it is enforced")
        elif IN_THE_MODEL.search(enforced):
            say.error("mandate_enforced_by_model",
                      f"Limit {identifier} is enforced by '{enforced}'; an instruction to the model is a request, so enforce it outside the model")
        if not t.text(row.get("when_reached")):
            say.warning("mandate_limit_outcome_missing", f"Limit {identifier} does not say what happens when it is reached")


def check_agent_mandate(ir: Any, root: Optional[Path], report: Any) -> None:
    """An owner, an identity, an off switch and an end; every action has its authority and its limits."""
    say = t.Reporter(report)
    frontmatter = ir.frontmatter
    for name, why in (
        ("identity", "its actions cannot be told apart from a person's"),
        ("off_switch", "nobody knows who may stop it"),
    ):
        if not getattr(frontmatter, name, None):
            say.error(f"mandate_{name}_missing", f"No {name}: {why}")
    if not getattr(frontmatter, "fallback", None):
        say.warning("mandate_fallback_missing", "No fallback: say how the work is done while the agent is stopped")
    start = getattr(frontmatter, "valid_from", None) or getattr(frontmatter, "date", None)
    check_validity(say, frontmatter, "mandate", "a mandate", t.iso_date(start))
    loaded = [load(ir, root, say, name, "mandate") for name in SOURCES]
    if any(rows is None for rows in loaded):
        return
    actions, limits, effects = loaded
    if not actions:
        say.warning("mandate_actions_missing", "The mandate declares no actions; add data.actions")
        return
    ids_report(say, actions, "mandate_action", "action")
    ids_report(say, limits, "mandate_limit", "limit")
    _check_actions(say, actions, limits)
    _check_limits(say, actions, limits)
    acting = any(_authority(row) in ACTS for row in actions)
    if acting and not effects:
        say.warning("mandate_effects_missing", "The agent changes something and data.effects is empty: say who reads what it changes")
    for row in effects:
        if not t.text(row.get("read_by")):
            say.warning("mandate_effect_unread", f"Effect '{t.text(row.get('change'))}' does not say who reads it, other agents included")
