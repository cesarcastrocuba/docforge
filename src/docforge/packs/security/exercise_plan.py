"""Exercise plan, doc type ``exercise-plan``.

The plan of one security exercise, in the shape of the Homeland Security Exercise and Evaluation
Program (HSEEP, 2020) and NIST SP 800-84 (tests, training and exercises for IT plans): the type
of exercise, objectives that can be evaluated, the scenario, who takes part, the Master Scenario
Events List (MSEL) of injects, how each objective is evaluated, the ground rules and the
after-action review. HSEEP exercise types are discussion-based (``seminar``, ``workshop``,
``tabletop``, ``game``) or operations-based (``drill``, ``functional``, ``full-scale``).

``data.objectives`` holds ``id``, ``objective``, ``capability`` and ``criteria`` (how it is
judged met); ``data.injects`` holds ``id``, ``time``, ``inject``, ``from``, ``to``,
``expected_action`` and ``objectives`` (the ids it tests). ``<!-- exercise-objectives -->``,
``<!-- msel -->`` and ``<!-- objective-coverage -->`` become tables.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import CoverField, CoverMetaMixin, ids_report, load

DISCUSSION = ("seminar", "workshop", "tabletop", "game")
OPERATIONS = ("drill", "functional", "full-scale")

OBJECTIVES_MARKER = "<!-- exercise-objectives -->"
MSEL_MARKER = "<!-- msel -->"
COVERAGE_MARKER = "<!-- objective-coverage -->"
MARKERS = (OBJECTIVES_MARKER, MSEL_MARKER, COVERAGE_MARKER)
_CLOCK = re.compile(r"^(\d{1,2}):(\d{2})$")
_OFFSET = re.compile(r"^T\+(\d+)\s*(m|min|h)?$", re.I)


class ExercisePlanFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the exercise-plan doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("exercise_type", "Tipo de ejercicio", "Exercise type", None),
        ("scenario", "Escenario", "Scenario", None),
        ("exercise_date", "Fecha del ejercicio", "Exercise date", None),
        ("version", "Versión", "Version", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    exercise_type: Optional[Literal["seminar", "workshop", "tabletop", "game", "drill", "functional", "full-scale"]] = Field(
        None, description="HSEEP exercise type"
    )
    scenario: Optional[str] = Field(None, description="The incident the exercise plays")
    exercise_date: Optional[str] = Field(None, description="Date of the exercise")
    version: Optional[str] = Field(None, description="Version of the plan")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Exercise director")

    @field_validator("version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("exercise_date", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)


def _minutes(value: Any) -> Optional[int]:
    """Minutes from ``HH:MM`` or an offset such as ``T+40m``; ``None`` for anything else."""
    shown = t.text(value)
    clock = _CLOCK.match(shown)
    if clock:
        return int(clock.group(1)) * 60 + int(clock.group(2))
    offset = _OFFSET.match(shown)
    if offset:
        amount = int(offset.group(1))
        return amount * 60 if (offset.group(2) or "m").lower() == "h" else amount
    return None


def build_objectives(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [[t.text(r.get("id")), t.text(r.get("objective")), t.text(r.get("capability")), t.text(r.get("criteria"))] for r in rows]
    headers = (
        ["ID", "Objetivo", "Capacidad", "Criterio de evaluación"] if t.spanish(language)
        else ["ID", "Objective", "Capability", "Evaluation criterion"]
    )
    return t.table(headers, body, t.pick(language, "Exercise objectives", "Objetivos del ejercicio"), "tbl-exercise-objectives")


def build_msel(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [
        [
            t.text(r.get("id")), t.text(r.get("time")), t.text(r.get("inject")), t.text(r.get("from")),
            t.text(r.get("to")), t.text(r.get("expected_action")), ", ".join(t.items(r.get("objectives"))),
        ]
        for r in rows
    ]
    headers = (
        ["ID", "Hora", "Inyección", "De", "Para", "Acción esperada", "Objetivos"] if t.spanish(language)
        else ["ID", "Time", "Inject", "From", "To", "Expected action", "Objectives"]
    )
    return t.table(headers, body, t.pick(language, "Master Scenario Events List (MSEL)", "Lista maestra de eventos del escenario (MSEL)"), "tbl-msel")


def build_coverage(objectives: Sequence[Dict[str, Any]], injects: Sequence[Dict[str, Any]], language: str) -> str:
    body = []
    for objective in objectives:
        target = t.key(objective.get("id"))
        tested = [t.text(i.get("id")) for i in injects if target in {t.key(o) for o in t.items(i.get("objectives"))}]
        body.append([t.text(objective.get("id")), t.text(objective.get("objective")), ", ".join(tested), str(len(tested))])
    headers = (
        ["ID", "Objetivo", "Inyecciones que lo prueban", "Total"] if t.spanish(language)
        else ["ID", "Objective", "Injects that test it", "Count"]
    )
    return t.table(
        headers, body, t.pick(language, "Objectives and the injects that test them", "Objetivos y las inyecciones que los prueban"),
        "tbl-objective-coverage", aligns=["left", "left", "left", "right"],
    )


def expand_exercise_plan(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the exercise markers with the objectives, the MSEL and their coverage."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        objectives = loaded.get("objectives") or []
        injects = loaded.get("injects") or []
        missing = t.note(
            language, "Not declared yet: add `data.objectives` and `data.injects`.",
            "Aún no declarado: añade `data.objectives` y `data.injects`.",
        )
        return {
            OBJECTIVES_MARKER: build_objectives(objectives, language) if objectives else missing,
            MSEL_MARKER: build_msel(injects, language) if injects else missing,
            COVERAGE_MARKER: build_coverage(objectives, injects, language) if objectives else missing,
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="exercise-plan", markers=MARKERS, build=build, sources=("objectives", "injects"),
    )


def check_exercise_plan(ir: Any, root: Optional[Path], report: Any) -> None:
    """Objectives that are tested and judged, injects that test something, in time order."""
    say = t.Reporter(report)
    objectives = load(ir, root, say, "objectives", "exercise")
    injects = load(ir, root, say, "injects", "exercise")
    if objectives is None or injects is None:
        return
    if not objectives:
        say.warning("exercise_objectives_missing", "No objectives: HSEEP plans an exercise from objectives that can be evaluated")
    ids_report(say, objectives, "exercise_objective", "objective")
    ids_report(say, injects, "exercise_inject", "inject")
    known = {t.key(row.get("id")) for row in objectives}
    tested: Dict[str, int] = {}
    previous: Optional[int] = None
    for row in injects:
        identifier = t.text(row.get("id")) or "?"
        if not t.text(row.get("inject")):
            say.error("exercise_inject_text_missing", f"Inject {identifier} has no text")
        targets = t.items(row.get("objectives"))
        if not targets:
            say.warning("exercise_inject_untargeted", f"Inject {identifier} tests no objective")
        for target in targets:
            if t.key(target) not in known:
                say.error("exercise_objective_unknown", f"Inject {identifier} names objective '{target}', which is not declared")
            tested[t.key(target)] = tested.get(t.key(target), 0) + 1
        minutes = _minutes(row.get("time"))
        if minutes is not None and previous is not None and minutes < previous:
            say.warning("exercise_inject_order", f"Inject {identifier} at {t.text(row.get('time'))} comes before the one above it")
        previous = minutes if minutes is not None else previous
    for row in objectives:
        identifier = t.text(row.get("id")) or "?"
        if not t.text(row.get("objective")):
            say.error("exercise_objective_text_missing", f"Objective {identifier} has no text")
        if not t.text(row.get("criteria")):
            say.warning("exercise_criteria_missing", f"Objective {identifier} has no evaluation criterion")
        if injects and not tested.get(t.key(row.get("id"))):
            say.warning("exercise_objective_untested", f"No inject tests objective {identifier}")
    if getattr(ir.frontmatter, "exercise_type", None) in OPERATIONS and not injects:
        say.warning("exercise_msel_missing", "An operations-based exercise runs from a MSEL; add data.injects")
