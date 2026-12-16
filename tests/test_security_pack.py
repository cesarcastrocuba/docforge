"""Tests for the security pack: its types, samples, scaffolds and checks."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

import pytest

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import clear_cache, family_of, pack_for
from docforge.packs.security.checks import TYPE_CHECKS
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "security"
NEW_TYPES = (
    "control-matrix",
    "security-requirements",
    "detection-spec",
    "ir-playbook",
    "exercise-plan",
    "incident-report",
    "disclosure-policy",
)
# The samples show one warning each where the case is meant to show what the check catches.
EXPECTED_WARNINGS = {
    "detection-spec": {"detection_case_failed"},
    "incident-report": {"incident_notification_late"},
}


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def test_every_security_type_is_in_the_security_pack():
    for doc_type in ("threat-model",) + NEW_TYPES:
        assert pack_for(doc_type).name == "security", doc_type
        assert family_of(doc_type).id == "security", doc_type
        assert doc_type in TYPE_CHECKS


@pytest.mark.parametrize("doc_type", NEW_TYPES)
@pytest.mark.parametrize("language", ["en", "es"])
def test_scaffold_has_no_errors(tmp_path: Path, doc_type: str, language: str):
    draft = create_document_scaffold(tmp_path, "case", doc_type=doc_type, language=language)[0]
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    TYPE_CHECKS[doc_type](ir, tmp_path, report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors


def _copy(tmp_path: Path, doc_type: str) -> Path:
    target = tmp_path / doc_type
    shutil.copytree(
        EXAMPLES / doc_type,
        target,
        ignore=shutil.ignore_patterns("*.pdf", "*.docx", "previews", ".build.json"),
    )
    return target


def _check(folder: Path, doc_type: str) -> ValidationReport:
    draft = folder / "draft.md"
    ir = parse_draft_markdown(draft, root=folder)
    report = ValidationReport(target_path=draft, is_valid=True)
    TYPE_CHECKS[doc_type](ir, folder, report)
    return report


@pytest.mark.parametrize("doc_type", NEW_TYPES)
def test_sample_checks_give_only_the_intended_warnings(tmp_path: Path, doc_type: str):
    report = _check(_copy(tmp_path, doc_type), doc_type)
    assert [i for i in report.issues if i.level == "error"] == []
    warnings = {i.rule for i in report.issues if i.level == "warning"}
    assert warnings == EXPECTED_WARNINGS.get(doc_type, set())


def _edit(path: str, old: str, new: str) -> Callable[[Path], None]:
    def apply(folder: Path) -> None:
        file = folder / path
        text = file.read_text(encoding="utf-8")
        assert old in text, (path, old)
        file.write_text(text.replace(old, new, 1), encoding="utf-8")

    return apply


BREAKS = [
    ("ir-playbook", _edit("data/steps.csv", ",detect,", ",guess,"), "playbook_phase_invalid"),
    ("ir-playbook", _edit("data/steps.csv", ",SOC analyst,,", ",,,"), "playbook_owner_missing"),
    ("ir-playbook", _edit("data/steps.csv", "S-02,", "S-01,"), "playbook_step_duplicate"),
    ("detection-spec", _edit("data/cases.csv", ",alert,pass,", ",alarm,pass,"), "detection_expected_invalid"),
    ("detection-spec", _edit("data/cases.csv", "alert,pass", "alert,maybe"), "detection_result_invalid"),
    ("detection-spec", _edit("draft.md", "T1110", "X1110"), "detection_attack_invalid"),
    ("incident-report", _edit("data/timeline.csv", "2026-10-14T01:52Z", "yesterday"), "incident_time_invalid"),
    ("incident-report", _edit("data/timeline.csv", ",event,detect", ",rumour,detect"), "incident_kind_invalid"),
    ("incident-report", _edit("data/notifications.csv", "nis2-early-warning", "nis3"), "incident_regime_invalid"),
    ("control-matrix", _edit("data/controls.csv", "A.5.1,", "A.5.99,"), "control_id_invalid"),
    ("control-matrix", _edit("data/controls.csv", "A.5.2,Security roles,yes", "A.5.2,Security roles,maybe"),
     "control_applicable_invalid"),
    ("exercise-plan", _edit("data/injects.csv", "Open a case and page the incident manager,O-1",
                            "Open a case and page the incident manager,O-9"), "exercise_objective_unknown"),
    ("security-requirements", _edit("data/requirements.csv", "SR-01,V6.2.1,", "SR-01,6.2,"),
     "requirement_asvs_invalid"),
    ("security-requirements", _edit("data/requirements.csv", ",1,met,test,", ",4,met,test,"),
     "requirement_level_invalid"),
    ("disclosure-policy", _edit("data/timelines.csv", "acknowledge,3,", "acknowledge,soon,"),
     "disclosure_days_invalid"),
    ("disclosure-policy", _edit("data/timelines.csv", "acknowledge,", "wait,"), "disclosure_stage_invalid"),
]


@pytest.mark.parametrize("doc_type,breaker,code", BREAKS, ids=[b[2] for b in BREAKS])
def test_a_broken_sample_reports_its_check(tmp_path: Path, doc_type: str, breaker, code: str):
    folder = _copy(tmp_path, doc_type)
    breaker(folder)
    rules = {i.rule for i in _check(folder, doc_type).issues}
    assert code in rules, rules


@pytest.mark.parametrize("doc_type", NEW_TYPES)
def test_sample_builds_and_validates(tmp_path: Path, doc_type: str):
    folder = _copy(tmp_path, doc_type)
    built = api.build(folder, formats=["docx", "pdf"])
    assert built.ok, built.problems
    report = api.validate(folder, generate_previews=False)
    assert report.ok, report.problems
    assert [p for p in report.problems if p.severity == "error"] == []
    assert [p for p in report.problems if p.code == "diagram_too_wide"] == []
    text = (folder / "draft.md").read_text(encoding="utf-8")
    assert "<!--" in text  # the sample uses generated markers
