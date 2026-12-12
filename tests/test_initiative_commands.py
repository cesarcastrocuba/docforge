"""The ``docforge initiative`` commands, JSON envelopes and human output."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from initiative_support import ASSUMPTIONS, SLUG, ensure_built_members
from typer.testing import CliRunner

from docforge.cli import app

runner = CliRunner()


@pytest.fixture(scope="session")
def built_members(tmp_path_factory):
    return ensure_built_members(tmp_path_factory)


@pytest.fixture
def project(tmp_path: Path, monkeypatch, built_members: Path) -> Path:
    shutil.copytree(built_members, tmp_path, dirs_exist_ok=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def invoke(*args: str) -> tuple[dict, int]:
    output = runner.invoke(app, [str(argument) for argument in args] + ["--json"])
    assert output.exception is None or isinstance(output.exception, SystemExit), (
        output.exception
    )
    value = json.loads(output.stdout)
    assert set(value) == {"command", "ok", "data", "problems", "artifacts"}
    assert output.exit_code == (0 if value["ok"] else 1)
    for problem in value["problems"]:
        assert set(problem) == {"code", "severity", "message", "file", "line", "ids"}
    for artifact in value["artifacts"]:
        assert not Path(artifact).is_absolute()
    return value, output.exit_code


def test_every_initiative_command_emits_json(project: Path):
    value, _ = invoke(
        "initiative",
        "new",
        SLUG,
        "--title",
        "Order service platform move",
        "--owner",
        "A. Architect",
        "--date",
        "2026-11-26",
        "--from",
        "workspace/adr/0001-keep-the-broker",
    )
    assert value["command"] == "initiative new"
    assert value["data"]["version"] == "0.1.0"
    assert len(value["data"]["members"]) == 1
    assumptions = project / "workspace" / "initiative" / SLUG / "assumptions.yaml"
    assumptions.write_text(
        ASSUMPTIONS.replace("ADR-0002", "ADR-0001"), encoding="utf-8"
    )

    value, _ = invoke("initiative", "status", SLUG)
    assert value["command"] == "initiative status"
    assert len(value["data"]["members"]) == 1
    assert value["data"]["assumptions"]["corrected"] == 1
    assert value["data"]["members"][0]["build"] == "fresh"

    value, _ = invoke("initiative", "build", SLUG)
    assert value["command"] == "initiative build"
    assert value["ok"], value["problems"]
    assert value["artifacts"]

    value, _ = invoke("initiative", "validate", SLUG)
    assert value["command"] == "initiative validate"
    assert value["ok"], value["problems"]
    assert value["data"]["checks"] == [
        "manifest",
        "assumptions",
        "members",
        "consistency",
    ]

    value, _ = invoke(
        "initiative", "bump", SLUG, "--minor", "-m", "Fictional review", "--date", "2026-12-02"
    )
    assert value["command"] == "initiative bump"
    assert value["data"]["from"] == "0.1.0"
    assert value["data"]["to"] == "0.2.0"

    value, _ = invoke("initiative", "publish", SLUG)
    assert value["command"] == "initiative publish"
    assert value["data"]["release"] == "v1"
    release = project / value["data"]["directory"]
    assert (release / "initiative.json").is_file()
    assert (release / "order-move.pdf").is_file()


def test_status_human_output_lists_the_package(project: Path, monkeypatch):
    result = runner.invoke(
        app,
        [
            "initiative",
            "new",
            SLUG,
            "--title",
            "Order service platform move",
            "--date",
            "2026-11-26",
            "--from",
            "workspace/sad/order-move",
        ],
    )
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["initiative", "status", SLUG])
    assert result.exit_code == 0, result.output
    assert "Order service platform move" in result.output
    assert "Initiative Members" in result.output
    assert "Assumptions:" in result.output


def test_a_missing_initiative_is_a_coded_error(project: Path):
    value, exit_code = invoke("initiative", "status", "absent")
    assert exit_code == 1
    assert not value["ok"]
    assert value["problems"][0]["code"] == "initiative_not_found"
    assert value["data"] == {}


def test_bump_requires_exactly_one_part(project: Path):
    invoke(
        "initiative",
        "new",
        SLUG,
        "--title",
        "Order service platform move",
        "--date",
        "2026-11-26",
    )
    value, exit_code = invoke(
        "initiative", "bump", SLUG, "--minor", "--patch", "-m", "Two parts"
    )
    assert exit_code == 1
    assert value["problems"][0]["code"] == "initiative_bump_option"
