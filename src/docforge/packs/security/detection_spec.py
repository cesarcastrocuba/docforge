"""Detection specification, doc type ``detection-spec``.

One detection, written as Palantir's Alerting and Detection Strategy (ADS) framework lays it out:
goal, categorization, strategy abstract, technical context, blind spots and assumptions, false
positives, validation, priority and response. The categorization uses MITRE ATT&CK technique
ids (``attack`` in the frontmatter, such as ``T1110.004``); ``status`` and ``level`` use the
values of the Sigma rule specification, and a Sigma rule may sit in the draft as a ``yaml``
block. The validation cases live in ``data.cases``: ``id``, ``description``, ``expected``
(``alert`` or ``no-alert``), ``result`` (``pass``, ``fail`` or ``not-run``) and ``date``.
``<!-- detection-summary -->`` becomes the detection's facts and ``<!-- validation-cases -->``
its cases.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Literal, Optional, Sequence, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import (
    CoverField,
    CoverMetaMixin,
    ids_report,
    label,
    load,
    normalize,
)

ATTACK_ID = re.compile(r"^T\d{4}(\.\d{3})?$")
EXPECTED = {"alert": ("Alert", "Alerta"), "no-alert": ("No alert", "Sin alerta")}
EXPECTED_ALIASES = {"true-positive": "alert", "tp": "alert", "benign": "no-alert", "false-positive": "no-alert", "none": "no-alert"}
RESULTS = {"pass": ("Pass", "Superada"), "fail": ("Fail", "Fallida"), "not-run": ("Not run", "No ejecutada")}
RESULT_ALIASES = {"passed": "pass", "ok": "pass", "failed": "fail", "pending": "not-run", "untested": "not-run"}

SUMMARY_MARKER = "<!-- detection-summary -->"
CASES_MARKER = "<!-- validation-cases -->"
MARKERS = (SUMMARY_MARKER, CASES_MARKER)
_FENCE = re.compile(r"^```ya?ml[^\n]*\n(.*?)^```", re.S | re.M)


class DetectionSpecFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the detection-spec doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("detection_id", "Identificador", "Detection", None),
        ("status", "Estado", "Status", None),
        ("level", "Nivel", "Level", None),
        ("attack", "ATT&CK", "ATT&CK", None),
        ("owner", "Responsable", "Owner", None),
        ("version", "Versión", "Version", None),
    )

    model_config = ConfigDict(extra="forbid")

    detection_id: Optional[str] = Field(None, description="Identifier, such as DET-0042")
    status: Optional[Literal["experimental", "test", "stable", "deprecated", "unsupported"]] = Field(
        None, description="Maturity, with the values of the Sigma rule specification"
    )
    level: Optional[Literal["informational", "low", "medium", "high", "critical"]] = Field(
        None, description="Severity of an alert, with the values of the Sigma rule specification"
    )
    attack: List[str] = Field(default_factory=list, description="MITRE ATT&CK technique ids")
    data_sources: List[str] = Field(default_factory=list, description="Logs and telemetry the detection reads")
    owner: Optional[str] = Field(None, description="Detection engineer or team")
    version: Optional[str] = Field(None, description="Version of the detection")

    @field_validator("detection_id", "version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("attack", "data_sources", mode="before")
    @classmethod
    def _as_list(cls, value: Any) -> List[str]:
        return list(t.items(value)) if value is not None else []


def build_summary(frontmatter: Any, language: str) -> str:
    rows = [
        (t.pick(language, "Detection", "Detección"), t.text(getattr(frontmatter, "detection_id", None))),
        (t.pick(language, "Status", "Estado"), t.text(getattr(frontmatter, "status", None))),
        (t.pick(language, "Level", "Nivel"), t.text(getattr(frontmatter, "level", None))),
        ("MITRE ATT&CK", ", ".join(getattr(frontmatter, "attack", None) or [])),
        (t.pick(language, "Data sources", "Fuentes de datos"), ", ".join(getattr(frontmatter, "data_sources", None) or [])),
        (t.pick(language, "Owner", "Responsable"), t.text(getattr(frontmatter, "owner", None))),
    ]
    headers = [t.pick(language, "Field", "Campo"), t.pick(language, "Value", "Valor")]
    return t.table(headers, [list(row) for row in rows], t.pick(language, "The detection", "La detección"), "tbl-detection-summary")


def build_cases(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [
        [
            t.text(row.get("id")),
            t.text(row.get("description")),
            label(EXPECTED, normalize(row.get("expected"), EXPECTED, EXPECTED_ALIASES), row.get("expected"), language),
            label(RESULTS, normalize(row.get("result"), RESULTS, RESULT_ALIASES), row.get("result"), language),
            t.text(row.get("date")),
        ]
        for row in rows
    ]
    headers = (
        ["ID", "Caso", "Esperado", "Resultado", "Fecha"] if t.spanish(language)
        else ["ID", "Case", "Expected", "Result", "Date"]
    )
    return t.table(headers, body, t.pick(language, "Validation cases", "Casos de validación"), "tbl-validation-cases")


def expand_detection_spec(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the detection markers with the summary and the validation cases."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("cases") or []
        cases = build_cases(rows, language) if rows else t.note(
            language,
            "No validation cases declared: add `data.cases` with id, description, expected and result.",
            "No se han declarado casos de validación: añade `data.cases` con id, description, expected y result.",
        )
        return {SUMMARY_MARKER: build_summary(frontmatter, language), CASES_MARKER: cases}

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="detection-spec", markers=MARKERS, build=build, sources=("cases",),
    )


def sigma_problems(markdown: str) -> List[str]:
    """What is missing from each Sigma rule in the draft (a ``yaml`` block with ``logsource``)."""
    problems = []
    for block in _FENCE.findall(markdown):
        try:
            rule = yaml.safe_load(block)
        except yaml.YAMLError:
            continue
        if not isinstance(rule, dict) or "logsource" not in rule:
            continue
        name = t.text(rule.get("title")) or "a Sigma rule"
        for required in ("title", "logsource", "detection"):
            if not rule.get(required):
                problems.append(f"{name} has no '{required}'")
        detection = rule.get("detection")
        if isinstance(detection, dict) and "condition" not in detection:
            problems.append(f"{name} has no detection.condition")
    return problems


def check_detection_spec(ir: Any, root: Optional[Path], report: Any) -> None:
    """ATT&CK ids, a true-positive case, results that match the status, well-formed Sigma rules."""
    say = t.Reporter(report)
    frontmatter = ir.frontmatter
    techniques = getattr(frontmatter, "attack", None) or []
    if not techniques:
        say.warning("detection_attack_missing", "No ATT&CK technique in 'attack': the ADS categorization names one or more")
    for technique in techniques:
        if not ATTACK_ID.match(technique):
            say.error("detection_attack_invalid", f"'{technique}' is not an ATT&CK technique id such as T1110 or T1110.004")
    for problem in sigma_problems(ir.markdown_content):
        say.error("detection_sigma_invalid", problem)
    rows = load(ir, root, say, "cases", "detection")
    if rows is None:
        return
    ids_report(say, rows, "detection_case", "case")
    expected = [normalize(row.get("expected"), EXPECTED, EXPECTED_ALIASES) for row in rows]
    for row, value in zip(rows, expected, strict=True):
        identifier = t.text(row.get("id")) or "?"
        if value is None:
            say.error("detection_expected_invalid", f"Case {identifier} has expected '{t.text(row.get('expected'))}'; use alert or no-alert")
        result = normalize(row.get("result"), RESULTS, RESULT_ALIASES)
        if t.text(row.get("result")) and result is None:
            say.error("detection_result_invalid", f"Case {identifier} has result '{t.text(row.get('result'))}'; use pass, fail or not-run")
        if result == "fail":
            say.warning("detection_case_failed", f"Case {identifier} fails: fix the detection or record why in Blind Spots")
        if getattr(frontmatter, "status", None) == "stable" and result != "pass":
            say.warning("detection_stable_unproven", f"The detection is stable but case {identifier} has not passed")
    if "alert" not in expected:
        say.warning("detection_true_positive_missing", "No case expects an alert: the ADS validation needs a true positive")
    if rows and "no-alert" not in expected:
        say.warning("detection_benign_missing", "No case expects silence: add a benign case that must not alert")
