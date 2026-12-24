"""Tests for the AI pack: its types, samples, scaffolds and checks."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

import pytest

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import clear_cache, family_of, pack_for
from docforge.packs.ai.checks import TYPE_CHECKS
from docforge.packs.ai.depth import review
from docforge.packs.ai.hooks import data_columns
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "ai"
TYPES = ("ai-impact-assessment", "agent-mandate")


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _copy(tmp_path: Path, doc_type: str) -> Path:
    target = tmp_path / doc_type
    shutil.copytree(
        EXAMPLES / doc_type, target,
        ignore=shutil.ignore_patterns("*.pdf", "*.docx", "previews", ".build.json"),
    )
    return target


def _check(folder: Path, doc_type: str) -> ValidationReport:
    draft = folder / "draft.md"
    ir = parse_draft_markdown(draft, root=folder)
    report = ValidationReport(target_path=draft, is_valid=True)
    TYPE_CHECKS[doc_type](ir, folder, report)
    return report


def _edit(path: str, old: str, new: str) -> Callable[[Path], None]:
    def apply(folder: Path) -> None:
        file = folder / path
        text = file.read_text(encoding="utf-8")
        assert old in text, (path, old)
        file.write_text(text.replace(old, new, 1), encoding="utf-8")

    return apply


@pytest.mark.parametrize("doc_type", TYPES)
def test_the_type_is_in_the_ai_pack(doc_type: str):
    assert pack_for(doc_type).name == "ai"
    assert family_of(doc_type).id == "ai"
    assert "owner" in data_columns(doc_type)
    assert data_columns("sad") is None


@pytest.mark.parametrize("doc_type", TYPES)
@pytest.mark.parametrize("language", ["en", "es"])
def test_scaffold_has_no_errors(tmp_path: Path, doc_type: str, language: str):
    draft = create_document_scaffold(tmp_path, "case", doc_type=doc_type, language=language)[0]
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    TYPE_CHECKS[doc_type](ir, tmp_path, report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize("doc_type", TYPES)
def test_sample_has_no_findings(tmp_path: Path, doc_type: str):
    folder = _copy(tmp_path, doc_type)
    assert _check(folder, doc_type).issues == []
    assert review(doc_type, (folder / "draft.md").read_text(encoding="utf-8")) == []


IMPACT = "ai-impact-assessment"
MANDATE = "agent-mandate"
BREAKS = [
    (IMPACT, _edit("data/parties.csv", ",excluded,", ",absent,"), "impact_relation_invalid"),
    (IMPACT, _edit("data/parties.csv", "P-02,", "P-01,"), "impact_party_duplicate"),
    (IMPACT, _edit("data/parties.csv", "P-06,Residents", "P-07,Visitors,society,1,no,\nP-06,Residents"),
     "impact_party_unassessed"),
    (IMPACT, _edit("data/impacts.csv", "I-05,P-01,dignity", "I-05,P-01,honour"), "impact_category_invalid"),
    (IMPACT, _edit("data/impacts.csv", "I-05,P-01,dignity,harm", "I-05,P-01,dignity,loss"), "impact_effect_invalid"),
    (IMPACT, _edit("data/impacts.csv", "too late,severe", "too late,huge"), "impact_severity_invalid"),
    (IMPACT, _edit("data/impacts.csv", "severe,possible", "severe,maybe"), "impact_likelihood_invalid"),
    (IMPACT, _edit("data/impacts.csv", "I-05,P-01,", "I-05,,"), "impact_party_missing"),
    (IMPACT, _edit("data/impacts.csv", "I-05,P-01,", "I-05,P-09,"), "impact_party_unknown"),
    (IMPACT, _edit("data/impacts.csv", "M-03 M-05", "M-03 M-55"), "impact_measure_unknown"),
    (IMPACT, _edit("data/impacts.csv", "M-03 M-05", ""), "impact_harm_untreated"),
    (IMPACT, _edit("data/impacts.csv", "M-03 M-05", "M-07"), "impact_attention_only"),
    (IMPACT, _edit("data/impacts.csv", "M-03 M-05,slight", "M-03 M-05,"), "impact_residual_invalid"),
    (IMPACT, _edit("data/impacts.csv", "M-05 M-07,noticeable", "M-05 M-07,serious"), "impact_residual_higher"),
    (IMPACT, _edit("data/impacts.csv", "M-01 M-02 M-03,serious", "M-01 M-02 M-03,severe"), "impact_severe_accepted"),
    (IMPACT, _edit("data/impacts.csv", '"Weekly report of the trial"', ""), "impact_evidence_missing"),
    (IMPACT, _edit("data/measures.csv", "its reason\",avoid", "its reason\",hope"), "impact_measure_kind_invalid"),
    (IMPACT, _edit("data/measures.csv", "housing office,tested", "housing office,soon"), "impact_measure_status_invalid"),
    (IMPACT, _edit("data/measures.csv", "Communication office,", ","), "impact_measure_owner_missing"),
    (IMPACT, _edit("data/measures.csv", '"Test report T-2, 4 December 2026"', ""), "impact_test_unproven"),
    (IMPACT, _edit("data/measures.csv", "planned,2027-02-15", "planned,"), "impact_measure_due_missing"),
    (IMPACT, _edit("draft.md", 'decided_by: "City board for digital services"\n', ""), "impact_decider_missing"),
    (IMPACT, _edit("draft.md", 'valid_until: "2027-12-15"\n', ""), "impact_validity_missing"),
    (IMPACT, _edit("draft.md", 'valid_until: "2027-12-15"', 'valid_until: "2026-12-01"'), "impact_validity_past"),
    (IMPACT, _edit("draft.md", 'valid_until: "2027-12-15"', 'valid_until: "2029-12-15"'), "impact_validity_long"),
    (IMPACT, _edit("draft.md", 'frequency: "Every working day, about 40 applications a day"\n', ""),
     "impact_fria_incomplete"),
    (IMPACT, _edit("draft.md", "<!-- fria-map -->", ""), "impact_fria_unmapped"),
    (IMPACT, _edit("draft.md", '  impacts: "data/impacts.csv"\n', ""), "impact_rows_missing"),
    (MANDATE, _edit("draft.md", 'identity: "agent-invoice-matching"\n', ""), "mandate_identity_missing"),
    (MANDATE, _edit("draft.md", "off_switch:", "subtitle:"), "mandate_off_switch_missing"),
    (MANDATE, _edit("draft.md", "fallback:", "subtitle:"), "mandate_fallback_missing"),
    (MANDATE, _edit("draft.md", 'valid_until: "2027-07-10"\n', ""), "mandate_validity_missing"),
    (MANDATE, _edit("draft.md", 'valid_until: "2027-07-10"', 'valid_until: "2027-01-01"'), "mandate_validity_past"),
    (MANDATE, _edit("draft.md", '  actions: "data/actions.csv"\n', ""), "mandate_actions_missing"),
    (MANDATE, _edit("draft.md", '  effects: "data/effects.csv"\n', ""), "mandate_effects_missing"),
    (MANDATE, _edit("data/effects.csv", "Released invoices,Cash planning of the finance department,", "Released invoices,,"),
     "mandate_effect_unread"),
    (MANDATE, _edit("data/actions.csv", ",recommends,", ",suggests,"), "mandate_authority_invalid"),
    (MANDATE, _edit("data/actions.csv", "after-approval,yes,Accounts payable employee", "after-approval,yes,"),
     "mandate_approver_missing"),
    (MANDATE, _edit("data/actions.csv", "within-limits,yes", "within-limits,no"), "mandate_irreversible_alone"),
    (MANDATE, _edit("data/actions.csv", "A-02,", "A-01,"), "mandate_action_duplicate"),
    (MANDATE, _edit("data/limits.csv", "L-04,A-04", "L-04,A-02"), "mandate_limit_missing"),
    (MANDATE, _edit("data/limits.csv", "L-04,A-04,week", "L-04,A-04,case"), "mandate_total_missing"),
    (MANDATE, _edit("data/limits.csv", "L-04,A-04", "L-04,A-44"), "mandate_limit_action_unknown"),
    (MANDATE, _edit("data/limits.csv", "A-02,day", "A-02,shift"), "mandate_limit_scope_invalid"),
    (MANDATE, _edit("data/limits.csv", '"5,000"', "low"), "mandate_limit_value_invalid"),
    (MANDATE, _edit("data/limits.csv", "Mail gateway", ""), "mandate_enforcement_missing"),
    (MANDATE, _edit("data/limits.csv", "Mail gateway", "System prompt"), "mandate_enforced_by_model"),
    (MANDATE, _edit("data/limits.csv", "An employee calls the supplier", ""), "mandate_limit_outcome_missing"),
]


@pytest.mark.parametrize("doc_type,breaker,code", BREAKS, ids=[b[2] for b in BREAKS])
def test_a_broken_sample_reports_its_check(tmp_path: Path, doc_type: str, breaker, code: str):
    folder = _copy(tmp_path, doc_type)
    breaker(folder)
    rules = {issue.rule for issue in _check(folder, doc_type).issues}
    assert code in rules, rules


@pytest.mark.parametrize("effect", ["benefit", "harm"])
def test_an_assessment_weighs_benefits_and_harms(tmp_path: Path, effect: str):
    folder = _copy(tmp_path, IMPACT)
    file = folder / "data" / "impacts.csv"
    rows = file.read_text(encoding="utf-8").splitlines()
    file.write_text("\n".join(row for row in rows if f",{effect}," not in row) + "\n", encoding="utf-8")
    assert "impact_one_sided" in {issue.rule for issue in _check(folder, IMPACT).issues}


def test_a_mandate_without_prohibitions_is_questioned(tmp_path: Path):
    folder = _copy(tmp_path, MANDATE)
    file = folder / "data" / "actions.csv"
    rows = file.read_text(encoding="utf-8").splitlines()
    file.write_text("\n".join(row for row in rows if "prohibited" not in row) + "\n", encoding="utf-8")
    assert "mandate_prohibited_missing" in {issue.rule for issue in _check(folder, MANDATE).issues}


def test_the_depth_review_asks_what_is_missing():
    impact = {rule for rule, _ in review(IMPACT, "# Affected Parties\n\nEverybody.\n")}
    assert impact == {"depth_thin", "depth_impact_participation", "depth_impact_alternatives",
                      "depth_impact_misuse", "depth_impact_monitoring"}
    mandate = {rule for rule, _ in review(MANDATE, "# Off Switch\n\nThere is one.\n")}
    assert mandate == {"depth_thin", "depth_mandate_switch", "depth_mandate_open_tasks", "depth_mandate_change"}


@pytest.mark.parametrize("doc_type", TYPES)
@pytest.mark.parametrize("language", ["en", "es"])
def test_sample_builds_and_validates(tmp_path: Path, doc_type: str, language: str):
    folder = _copy(tmp_path, doc_type)
    _edit("draft.md", 'language: "en"', f'language: "{language}"')(folder)
    built = api.build(folder, formats=["docx", "pdf"])
    assert built.ok, built.problems
    if language == "en":
        report = api.validate(folder, generate_previews=False)
        assert report.ok, report.problems
        assert [p for p in report.problems if p.severity == "error"] == []
