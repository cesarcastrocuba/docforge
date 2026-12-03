"""Schema and consistency rules for initiative packages, on invented content."""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.initiative import (
    InitiativeError,
    bump_initiative,
    load_initiative,
    validate_initiative,
)
from docforge.initiative.versions import (
    bump_version,
    parse_version,
    set_frontmatter_version,
    status_rank,
)
from initiative_support import ASSUMPTIONS, SLUG, make_initiative, make_members


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    make_initiative(tmp_path)
    return tmp_path


def codes(report) -> set[str]:
    return {issue.code for issue in report.issues}


def test_manifest_schema_names_the_file_and_field(tmp_path: Path):
    directory = tmp_path / "workspace" / "initiative" / "broken"
    directory.mkdir(parents=True)
    (directory / "initiative.yaml").write_text(
        "title: ''\nversion: '1'\nstatus: done\nowner: A. Architect\ndate: 2026-11-26\nmembers: []\n",
        encoding="utf-8",
    )
    report = validate_initiative(tmp_path, "broken")
    manifest_errors = [
        issue
        for issue in report.issues
        if issue.code == "initiative_manifest_invalid"
    ]
    assert manifest_errors
    messages = " ".join(issue.message for issue in manifest_errors)
    assert "initiative.yaml" in messages
    assert "title" in messages
    assert "version" in messages
    assert "status" in messages
    assert "members" in messages
    assert not report.ok


def test_assumptions_schema_requires_source_and_correction(project: Path):
    path = project / "workspace" / "initiative" / SLUG / "assumptions.yaml"
    path.write_text(
        """\
- id: A-01
  statement: A confirmed assumption without a source.
  status: confirmed
  owner: A. Architect
  date: 2026-11-20
- id: A-02
  statement: A correction without its replacement.
  status: corrected
  owner: A. Architect
  source: Fictional review
  date: 2026-11-20
""",
        encoding="utf-8",
    )
    report = validate_initiative(project, SLUG)
    messages = " ".join(
        issue.message
        for issue in report.issues
        if issue.code == "initiative_assumptions_invalid"
    )
    assert "source" in messages
    assert "correction" in messages
    assert not report.ok


def test_duplicate_assumption_ids_are_an_error(project: Path):
    path = project / "workspace" / "initiative" / SLUG / "assumptions.yaml"
    path.write_text(
        ASSUMPTIONS
        + "- id: A-01\n  statement: Duplicated.\n  status: assumed\n  owner: A. Architect\n  date: 2026-11-20\n",
        encoding="utf-8",
    )
    report = validate_initiative(project, SLUG)
    assert "duplicate assumption id" in " ".join(
        issue.message for issue in report.issues
    )


def test_unknown_affects_references_are_errors(project: Path):
    path = project / "workspace" / "initiative" / SLUG / "assumptions.yaml"
    path.write_text(
        ASSUMPTIONS.replace("ADR-0002", "ADR-0099").replace(
            "workspace/sad/order-move", "workspace/sad/missing"
        )
        + """\
- id: A-04
  statement: Points at a path that is not a member.
  status: confirmed
  owner: A. Architect
  source: Fictional review
  date: 2026-11-20
  affects:
    - workspace/sad/missing
""",
        encoding="utf-8",
    )
    report = validate_initiative(project, SLUG)
    messages = [
        issue.message
        for issue in report.issues
        if issue.code == "initiative_assumption_affects_unknown"
    ]
    assert any("ADR-0099" in message for message in messages)
    assert any("workspace/sad/missing" in message for message in messages)


def test_a_member_that_is_not_a_draft_is_an_error(project: Path):
    manifest = project / "workspace" / "initiative" / SLUG / "initiative.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace(
            "path: workspace/sad/order-move", "path: workspace/sad/nowhere"
        ),
        encoding="utf-8",
    )
    report = validate_initiative(project, SLUG)
    messages = " ".join(
        issue.message
        for issue in report.issues
        if issue.code == "initiative_member_not_buildable"
    )
    assert "workspace/sad/nowhere" in messages


def test_a_duplicate_member_is_an_error(project: Path):
    manifest = project / "workspace" / "initiative" / SLUG / "initiative.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace(
            "- path: workspace/presentation/order-move",
            "- path: workspace/presentation/order-move\n- path: workspace/sad/order-move",
            1,
        ),
        encoding="utf-8",
    )
    report = validate_initiative(project, SLUG)
    assert "initiative_member_duplicate" in codes(report)


def test_version_bumps_follow_semver():
    assert bump_version("0.1.0", "patch") == "0.1.1"
    assert bump_version("0.1.0", "minor") == "0.2.0"
    assert bump_version("0.1.0", "major") == "1.0.0"
    assert parse_version("1.2.3") == (1, 2, 3)
    with pytest.raises(InitiativeError):
        parse_version("1.2")
    with pytest.raises(InitiativeError):
        bump_version("1.2.3", "huge")


def test_set_frontmatter_version_preserves_quotes_and_inserts_when_missing():
    original = '---\ntitle: "Example"\ndoc_type: sad\nversion: "1.0.0"\n---\n\nBody\n'
    assert 'version: "0.2.0"' in set_frontmatter_version(original, "0.2.0")
    without = "---\ntitle: Example\ndoc_type: sad\n---\n\nBody\n"
    updated = set_frontmatter_version(without, "0.3.0")
    assert 'doc_type: sad\nversion: "0.3.0"' in updated
    assert updated.endswith("Body\n")


def test_status_rank_understands_each_lifecycle():
    assert status_rank("draft") == status_rank("proposed") == 0
    assert status_rank("review") == 1
    assert status_rank("approved") == status_rank("accepted") == 2
    assert status_rank(None) is None


def test_annex_summary_is_translated_and_has_no_duplicate_heading(project: Path):
    from docforge.initiative.assumptions import render_assumptions_markdown

    initiative = load_initiative(project, SLUG)
    english = render_assumptions_markdown(initiative)
    assert "3 assumptions: 1 assumed, 1 confirmed, 1 corrected" in english
    assert "# Assumptions register" not in english
    assert "<colgroup>" in english
    initiative.raw["language"] = "es"
    spanish = render_assumptions_markdown(initiative)
    assert "3 supuestos: 1 supuesto, 1 confirmado, 1 corregido" in spanish
    assert "Registro de supuestos" in spanish
    assert "# Registro de supuestos" not in spanish


def test_new_refuses_duplicate_members(tmp_path: Path):
    from docforge.initiative import create_initiative

    (tmp_path / "workspace").mkdir()
    make_members(tmp_path)
    with pytest.raises(InitiativeError) as error:
        create_initiative(
            tmp_path,
            "duplicates",
            title="Fictional duplicates",
            owner="A. Architect",
            date="2026-11-26",
            member_paths=[
                "workspace/sad/order-move",
                "workspace/sad/order-move",
            ],
        )
    assert error.value.code == "initiative_member_duplicate"


def test_bump_refuses_a_package_with_schema_errors(project: Path):
    manifest = project / "workspace" / "initiative" / SLUG / "initiative.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace("version: 0.1.0", "version: one"),
        encoding="utf-8",
    )
    with pytest.raises(InitiativeError) as error:
        bump_initiative(project, SLUG, part="minor", message="No", date="2026-12-02")
    assert error.value.code == "initiative_invalid"


def test_bump_reports_changed_members_and_assumptions(project: Path):
    path = project / "workspace" / "initiative" / SLUG / "assumptions.yaml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "status: assumed", "status: confirmed"
        ).replace(
            "owner: A. Architect\n  date: 2026-11-20",
            "owner: A. Architect\n  source: Fictional meeting\n  date: 2026-11-20",
        ),
        encoding="utf-8",
    )
    adr = project / "workspace" / "adr" / "0001-keep-the-broker" / "draft.md"
    adr.write_text(adr.read_text(encoding="utf-8") + "\nAn invented addendum.\n", encoding="utf-8")

    result = bump_initiative(
        project, SLUG, part="minor", message="Fictional review outcome", date="2026-12-02"
    )
    assert result["from"] == "0.1.0"
    assert result["to"] == "0.2.0"
    assert "workspace/adr/0001-keep-the-broker" in result["members"]
    assert any("A-01" in entry for entry in result["assumptions"])

    changelog = (
        project / "workspace" / "initiative" / SLUG / "CHANGELOG.md"
    ).read_text(encoding="utf-8")
    assert "## 0.2.0 - 2026-12-02" in changelog
    assert "Fictional review outcome" in changelog
    assert "workspace/adr/0001-keep-the-broker" in changelog

    reloaded = load_initiative(project, SLUG)
    assert reloaded.version == "0.2.0"
    sad = project / "workspace" / "sad" / "order-move" / "draft.md"
    assert "version: 0.2.0" in sad.read_text(encoding="utf-8")
    deck = project / "workspace" / "presentation" / "order-move" / "draft.md"
    assert "version:" not in deck.read_text(encoding="utf-8").split("---")[1]
