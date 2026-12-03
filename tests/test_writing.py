"""Tests for the evidence gate, the style review and the voice measurements."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.models.document import ValidationReport
from docforge.renderers.base import parse_draft_markdown
from docforge.validate.evidence import EvidenceChecker, normalize_number
from docforge.validate.lint import StyleLinter
from docforge.validate.prose import find_offer
from docforge.validate.voice import VoiceError, load_voice, measure, write_voice

runner = CliRunner()

PROFILE = """---
sources:
  resources/curriculum/raw/cv.md: abc
---

# Jane Doe: master profile

## Contact

- Phone: +34 600 11 22 33
- Email: jane@example.com
- LinkedIn: linkedin.com/in/jané-doe

## Experience

### Northwind | Solutions Architect
Lyon, France | November 2023 – Present

- Cut deployment time by 40% with GitHub Actions.
- Maintained 99.99% API availability on Python and Rust.
- Processed 1,200 invoices per day with more than five engineers at Initech.

### Earlier career

- Contoso | Developer | September – December 2008.

## Limits: never claim

- Experience with Mainframe or EDI.
- Go, in any form.

## Por confirmar

1. **-96 % billing** at Fabrikam, using Kubernetes.
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "resources" / "curriculum").mkdir(parents=True)
    (root / "resources" / "curriculum" / "profile.md").write_text(PROFILE, encoding="utf-8")
    (root / "templates").mkdir()
    return root


def draft(
    root: Path,
    body: str,
    doc_type: str = "curriculum",
    language: str = "en",
    **frontmatter,
) -> Path:
    directory = root / "workspace" / doc_type / "acme"
    directory.mkdir(parents=True, exist_ok=True)
    data = {
        "title": "Jane Doe",
        "doc_type": doc_type,
        "language": language,
        **frontmatter,
    }
    if doc_type in {"curriculum", "cover_letter"}:
        data["target_company"] = "Acme Corp"
        data["target_role"] = "Lead Architect (Req. 583990)"
    path = directory / "draft.md"
    path.write_text(f"---\n{yaml.safe_dump(data, allow_unicode=True)}---\n\n{body}\n", encoding="utf-8")
    return path


def evidence(root: Path, path: Path) -> ValidationReport:
    report = ValidationReport(target_path=path, is_valid=True)
    EvidenceChecker().check(parse_draft_markdown(path), root, report)
    return report


def rules(report: ValidationReport, level: str = "error") -> set[str]:
    return {issue.rule for issue in report.issues if issue.level == level}


def items(report: ValidationReport, rule: str) -> list[str]:
    return next(issue.details["items"] for issue in report.issues if issue.rule == rule)


# Evidence


def test_supported_draft_passes(project):
    path = draft(project, """## Experience

### Northwind | Solutions Architect
*Lyon, France | November 2023 – Present*

- Cut deployment time by 40% with GitHub Actions, keeping 99.99% API availability on Python and Rust.
""")
    assert evidence(project, path).issues == []


@pytest.mark.parametrize(
    "sentence, rule, item",
    [
        ("Delivered 7 integrations.", "evidence_number", "7"),
        ("Improved quality by 1200%.", "evidence_percent", "1200%"),
        ("Worked at Northwind since January 2019.", "evidence_date", "01/2019"),
        ("Worked closely with Globex teams.", "evidence_name", "Globex"),
        ("Built services with Terraform on AWS.", "evidence_name", "Terraform"),
    ],
)
def test_unsupported_facts_are_errors(project, sentence, rule, item):
    report = evidence(project, draft(project, f"## Profile\n\nThe team shipped. {sentence}"))
    assert rule in rules(report)
    assert item in items(report, rule)


def test_invented_company_in_a_job_header_is_caught_even_when_it_comes_first(project):
    report = evidence(project, draft(project, "## Experience\n\n### Globex | Solutions Architect\n"))
    assert items(report, "evidence_name") == ["Globex"]


def test_percentage_must_be_a_percentage_in_the_profile(project):
    report = evidence(project, draft(project, "## Profile\n\nMore than 1,200 invoices, up 99%."))
    assert items(report, "evidence_percent") == ["99%"]
    assert "evidence_number" in rules(report)


def test_unconfirmed_section_is_not_evidence(project):
    report = evidence(project, draft(project, "## Profile\n\nBilling fell 96% at Fabrikam, using Kubernetes."))
    assert "96%" in items(report, "evidence_percent")
    assert set(items(report, "evidence_name")) == {"Fabrikam", "Kubernetes"}


def test_resolved_conflicts_are_not_evidence(project):
    profile = project / "resources" / "curriculum" / "profile.md"
    profile.write_text(
        profile.read_text(encoding="utf-8") + "\n## Resolved conflicts\n\n- Contoso: an older CV says Quental, 2013.\n",
        encoding="utf-8",
    )
    report = evidence(project, draft(project, "## Profile\n\nI worked at Quental."))
    assert "Quental" in items(report, "evidence_name")


def test_limits_cannot_be_claimed(project):
    report = evidence(project, draft(project, "## Profile\n\nI have deep experience with Mainframe and EDI."))
    assert set(items(report, "evidence_forbidden")) == {"Mainframe", "EDI"}


def test_limits_may_be_denied(project):
    path = draft(project, "## Profile\n\nI have not worked with Mainframe, or with EDI.", doc_type="cover_letter")
    assert rules(evidence(project, path)) == set()


def test_short_names_are_case_sensitive(project):
    report = evidence(project, draft(project, "## Profile\n\nThe services used Go on AWS."))
    assert "evidence_forbidden" in rules(report)
    assert items(report, "evidence_forbidden") == ["Go"]


def test_spanish_formats_match_the_english_profile(project):
    path = draft(project, """## Experiencia

### Northwind | Solutions Architect
*Lyon, France | noviembre de 2023 – actualidad*

- Mantuve un 99,99 % de disponibilidad y 1.200 facturas, con 40 % menos de tiempo.
""", language="es")
    assert rules(evidence(project, path)) == set()


def test_month_ranges_vouch_for_both_months(project):
    assert rules(evidence(project, draft(project, "## Profile\n\nAt Contoso from September 2008."))) == set()


def test_accents_are_ignored_in_long_names(project):
    assert rules(evidence(project, draft(project, "## Profile\n\nThe team used GitHúb Actions."))) == set()


def test_target_company_and_role_are_not_claims(project):
    path = draft(project, "## Profile\n\nI am applying to Acme Corp, Req. 583990.", doc_type="cover_letter")
    assert rules(evidence(project, path)) == set()


def write_offer(project: Path, text: str) -> None:
    directory = project / "workspace" / "curriculum" / "acme"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "offer.md").write_text(text, encoding="utf-8")


def test_offer_lends_names_to_the_letter_but_not_figures(project):
    write_offer(project, "Acme uses Snowflake across 30 warehouses.")
    path = draft(project, "## Letter\n\nYour work with Snowflake across 30 warehouses.", doc_type="cover_letter")
    report = evidence(project, path)
    assert "evidence_name" not in rules(report)
    assert items(report, "evidence_number") == ["30"]


def test_offer_does_not_lend_names_to_the_cv(project):
    write_offer(project, "Acme uses Snowflake.")
    report = evidence(project, draft(project, "## Profile\n\nBuilt reports in Snowflake."))
    assert items(report, "evidence_name") == ["Snowflake"]


def test_offer_cannot_override_limits(project):
    write_offer(project, "Experience with Mainframe is required.")
    path = draft(project, "## Letter\n\nI have used Mainframe for years.", doc_type="cover_letter")
    assert "evidence_forbidden" in rules(evidence(project, path))


def test_offer_is_found_from_the_other_domain(project):
    write_offer(project, "Offer.")
    path = draft(project, "## Letter\n\nHello.", doc_type="cover_letter")
    assert find_offer(path) == (project / "workspace" / "curriculum" / "acme" / "offer.md").resolve()


def test_evidence_allow_is_accepted_and_shown(project):
    path = draft(project, "## Profile\n\nActué como Arquitecto.", language="es", evidence_allow=["Arquitecto"])
    report = evidence(project, path)
    assert rules(report) == set()
    assert "evidence_allowed" in rules(report, "warning")


def test_contact_details_must_be_in_the_profile(project):
    path = draft(project, "## Profile\n\nHello.", contact={
        "phone": "+34 600 11 22 33", "email": "other@example.com", "linkedin": "https://www.linkedin.com/in/jan%C3%A9-doe/",
    })
    assert items(evidence(project, path), "evidence_contact") == ["email: other@example.com"]


def test_quantity_words_are_a_warning(project):
    report = evidence(project, draft(project, "## Profile\n\nLed nine engineers with five partners."))
    assert rules(report) == set()
    message = next(i.message for i in report.issues if i.rule == "evidence_number_word")
    assert "nine" in message and "five" not in message


def test_generic_documents_are_not_checked(project):
    assert evidence(project, draft(project, "Costs 7 at Globex.", doc_type="generic")).issues == []


def test_missing_profile_only_warns(tmp_path):
    root = tmp_path / "bare"
    report = evidence(root, draft(root, "## Profile\n\nDelivered 7 things."))
    assert rules(report) == set()
    assert "evidence_unchecked" in rules(report, "warning")


@pytest.mark.parametrize(
    "token, value",
    [("1,200", "1200"), ("1.200", "1200"), ("99,99", "99.99"), ("99.99", "99.99"), ("07", "7"), ("8.5", "8.5")],
)
def test_number_normalization(token, value):
    assert normalize_number(token) == value


def test_invented_figure_blocks_publish(project, monkeypatch):
    from support import builtin_templates

    repo_templates = builtin_templates()
    path = draft(project, "## Experience\n\n### Northwind | Solutions Architect\n\n- Cut deployment time by 90%.\n")
    monkeypatch.chdir(project)
    assert runner.invoke(app, ["build", str(path.parent), "--templates", str(repo_templates)]).exit_code == 0
    assert runner.invoke(app, ["validate", str(path.parent)]).exit_code == 1

    result = runner.invoke(app, ["publish", str(path.parent)])
    assert result.exit_code == 1
    assert not (project / "published" / "curriculum" / "acme").exists()


# Style review


def lint(root: Path, path: Path) -> ValidationReport:
    return StyleLinter().lint(parse_draft_markdown(path), root)


def warned(report: ValidationReport) -> set[str]:
    assert all(issue.level == "warning" for issue in report.issues)
    return {issue.rule for issue in report.issues}


def test_plain_letter_has_no_warnings(project):
    path = draft(project, "Dear team,\n\nAt Northwind I cut deployment time by 40%. Acme Corp ships on Azure too.\n\n"
                          "Acme Corp is why I am writing.", doc_type="cover_letter")
    assert warned(lint(project, path)) == set()


@pytest.mark.parametrize(
    "language, body, rule",
    [
        ("en", "I am a passionate architect at Acme Corp and Acme Corp.", "style_crutch"),
        ("es", "Tengo una dilatada experiencia en Acme Corp y Acme Corp.", "style_crutch"),
        ("en", "My work at Acme Corp and Acme Corp is a tapestry of systems.", "style_metaphor"),
        ("en", "Acme Corp and Acme Corp need not only speed but also care.", "style_contrast"),
        ("es", "Acme Corp y Acme Corp piden no solo rapidez sino también cuidado.", "style_contrast"),
        ("en", "Acme Corp — and Acme Corp — wrote this — with dashes.", "style_dash_density"),
    ],
)
def test_style_habits_are_reported(project, language, body, rule):
    assert rule in warned(lint(project, draft(project, body, doc_type="cover_letter", language=language)))


def test_date_ranges_are_not_dashes(project):
    path = draft(project, "Acme Corp, 2008–2011 and pages 4–6 at Acme Corp.", doc_type="cover_letter")
    assert "style_dash_density" not in warned(lint(project, path))


def test_repeated_triads_in_prose(project):
    body = "We planned, built and shipped. They read, wrote and tested. I led, coached and hired at Acme Corp and Acme Corp."
    assert "style_triads" in warned(lint(project, draft(project, body, doc_type="cover_letter")))


def test_enumerations_in_bullets_are_not_triads(project):
    bullets = "\n".join(f"- Used Azure, AWS and SQL in project {n}." for n in range(4))
    assert "style_triads" not in warned(lint(project, draft(project, f"## Skills\n\n{bullets}\n")))


def test_uniform_sentences(project):
    body = " ".join(["Acme Corp builds very large systems every day."] * 7)
    assert "style_uniform_sentences" in warned(lint(project, draft(project, body, doc_type="cover_letter")))


def test_bullets_with_the_same_opener(project):
    bullets = "\n".join(f"- Managed thing {n}." for n in range(3))
    assert "style_bullet_openers" in warned(lint(project, draft(project, f"## Skills\n\n{bullets}\n")))


def test_experience_bullet_without_result(project):
    body = "## Professional Experience\n\n- Responsible for the platform.\n- Cut costs by 40%.\n"
    report = lint(project, draft(project, body))
    message = next(i.message for i in report.issues if i.rule == "style_bullet_no_result")
    assert message.startswith("1 of 2")


@pytest.mark.parametrize(
    "body, offer",
    [
        ("I would like to work for a good company.", None),
        ("I admire Acme Corp.", None),
        ("I admire Acme Corp and what it stands for.", "Migrate warehouses to the Snowflake platform."),
    ],
)
def test_generic_mention_of_the_company(project, body, offer):
    if offer:
        write_offer(project, offer)
    assert "style_generic_company" in warned(lint(project, draft(project, body, doc_type="cover_letter")))


def test_specific_mention_of_the_company(project):
    write_offer(project, "Migrate warehouses to the Snowflake platform.")
    path = draft(project, "Acme Corp is moving its warehouses, which I have done.", doc_type="cover_letter")
    assert "style_generic_company" not in warned(lint(project, path))


def test_generic_documents_are_not_linted(project):
    assert lint(project, draft(project, "I am passionate.", doc_type="generic")).issues == []


def test_lint_command_never_fails(project, monkeypatch):
    path = draft(project, "I am passionate about Acme Corp, a tapestry.", doc_type="cover_letter")
    monkeypatch.chdir(project)
    result = runner.invoke(app, ["lint", str(path.parent)])
    assert result.exit_code == 0
    assert "style_crutch" in result.output


# Voice


def own_text(sentence: str = "Yo escribo frases sencillas sobre mi trabajo en sistemas de peaje", count: int = 60) -> str:
    return "\n\n".join(f"{sentence} número {n}, con más detalle del que parece — como siempre." for n in range(count))


def test_voice_is_written_and_loaded(project):
    source = project / "mine.md"
    source.write_text(own_text(), encoding="utf-8")
    path, metrics = write_voice(project, "es", [source])
    assert path == project / "resources" / "voice.md"
    assert metrics["sentence_mean"] > 10
    assert metrics["dashes_per_1000_words"] > 0
    assert load_voice(project, "es")["words"] == metrics["words"]
    assert load_voice(project, "en") is None


def test_voice_keeps_other_languages(project):
    source = project / "mine.md"
    source.write_text(own_text(), encoding="utf-8")
    write_voice(project, "es", [source])
    write_voice(project, "en", [source])
    assert load_voice(project, "es") and load_voice(project, "en")


def test_voice_counts_a_repeated_sentence_once():
    sentence = "Yo escribo frases sencillas sobre mi trabajo."
    assert measure(f"{sentence} {sentence}\n\n{sentence}", "es")["words"] == len(sentence.split())


def test_voice_refuses_too_little_text(project):
    source = project / "mine.md"
    source.write_text("Muy poco texto aquí.", encoding="utf-8")
    with pytest.raises(VoiceError, match="at least 300"):
        write_voice(project, "es", [source])
    assert not (project / "resources" / "voice.md").exists()


def test_voice_command_reports_a_missing_source(project, monkeypatch):
    monkeypatch.chdir(project)
    result = runner.invoke(app, ["voice", "absent.md", "--lang", "es"])
    assert result.exit_code == 1
    assert "Source not found" in result.output


def test_voice_calibrates_the_dash_limit(project):
    body = "Acme Corp — y Acme Corp — con guiones en una frase bastante larga que sigue."
    path = draft(project, body, doc_type="cover_letter", language="es")
    assert "style_dash_density" in warned(lint(project, path))

    source = project / "mine.md"
    source.write_text("\n\n".join(f"Uno — dos — tres — cuatro — cinco — seis, frase número {n}." for n in range(60)), encoding="utf-8")
    write_voice(project, "es", [source])
    assert "style_dash_density" not in warned(lint(project, path))


def test_voice_flags_sentences_unlike_the_writer(project):
    source = project / "mine.md"
    source.write_text("\n\n".join(f"Frase corta aquí, la número {n}." for n in range(90)), encoding="utf-8")
    write_voice(project, "es", [source])
    long_sentence = "Acme Corp construye sistemas muy grandes con muchas personas repartidas por toda Europa cada día, frase {}."
    body = " ".join(long_sentence.format(n) for n in range(7))
    assert "style_sentence_length" in warned(lint(project, draft(project, body, doc_type="cover_letter", language="es")))
