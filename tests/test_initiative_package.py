"""Status, build and validation of an initiative, on an invented package."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from initiative_support import (
    SLUG,
    ensure_built_members,
    initiative_from_members,
    make_initiative,
)

from docforge.initiative import (
    build_initiative,
    load_initiative,
    status_initiative,
    validate_initiative,
)


@pytest.fixture(scope="session")
def built_members(tmp_path_factory):
    return ensure_built_members(tmp_path_factory)


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    make_initiative(tmp_path)
    return tmp_path


@pytest.fixture
def built_project(tmp_path: Path, monkeypatch, built_members: Path) -> Path:
    shutil.copytree(built_members, tmp_path, dirs_exist_ok=True)
    monkeypatch.chdir(tmp_path)
    initiative_from_members(tmp_path)
    return tmp_path


def consistency_codes(report) -> set[str]:
    return {
        issue.code for issue in report.issues if issue.code.startswith("initiative_")
    }


def test_status_reports_members_before_a_build(project: Path):
    report = status_initiative(project, SLUG)
    assert [item.member.doc_type for item in report.members] == [
        "presentation",
        "sad",
        "adr",
        "adr",
    ]
    assert all(item.build == "missing" for item in report.members)
    assert all(item.validate == "error" for item in report.members)
    assert report.assumptions == {
        "assumed": 1,
        "confirmed": 1,
        "corrected": 1,
        "retired": 0,
    }
    assert not report.issues


def test_build_builds_every_member_in_order(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    members = ["workspace/sad/order-move", "workspace/adr/0001-keep-the-broker"]
    make_initiative(tmp_path, members)
    report = build_initiative(tmp_path, SLUG)
    assert report.ok
    assert [entry["path"] for entry in report.results] == members
    for member in report.initiative.members:
        assert member.draft is not None
        assert (member.draft.parent / f"{member.draft.stem}.pdf").is_file()
    assert status_initiative(tmp_path, SLUG).members[0].build == "fresh"


def test_validate_is_quiet_after_a_build(built_project: Path):
    report = validate_initiative(built_project, SLUG)
    assert report.ok
    assert consistency_codes(report) == set()


def test_version_mismatch_and_status_ahead_warn(built_project: Path):
    sad = built_project / "workspace" / "sad" / "order-move" / "draft.md"
    sad.write_text(
        sad.read_text(encoding="utf-8")
        .replace("version: 0.1.0", "version: 9.9.9")
        .replace("status: draft", "status: approved"),
        encoding="utf-8",
    )
    from docforge import api

    assert api.build(sad).ok
    report = validate_initiative(built_project, SLUG)
    codes = consistency_codes(report)
    assert "initiative_member_version_mismatch" in codes
    assert "initiative_member_status_ahead" in codes
    assert report.ok  # warnings never block


def test_a_stale_member_build_warns(built_project: Path):
    adr = built_project / "workspace" / "adr" / "0001-keep-the-broker" / "draft.md"
    adr.write_text(adr.read_text(encoding="utf-8") + "\nA later fictional change.\n", encoding="utf-8")
    report = validate_initiative(built_project, SLUG)
    assert "initiative_member_stale" in consistency_codes(report)


def test_a_correction_needs_a_changed_adr(built_project: Path):
    assumptions = built_project / "workspace" / "initiative" / SLUG / "assumptions.yaml"
    assumptions.write_text(
        assumptions.read_text(encoding="utf-8").replace(
            "date: 2026-11-20\n  correction", "date: 2026-12-01\n  correction"
        ),
        encoding="utf-8",
    )
    report = validate_initiative(built_project, SLUG)
    messages = [
        issue.message
        for issue in report.issues
        if issue.code == "initiative_assumption_correction_unreflected"
    ]
    assert messages
    assert "A-03" in messages[0]
    assert "workspace/adr/0002-runtime-choice" in messages[0]


def test_a_missing_manifest_is_an_operational_error(tmp_path: Path):
    from docforge.initiative import InitiativeError

    with pytest.raises(InitiativeError) as error:
        load_initiative(tmp_path, "absent")
    assert error.value.code == "initiative_not_found"
