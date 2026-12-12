"""API and JSON contracts using only disposable, fictional projects."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge import api
from docforge.cli import app
from docforge.models.document import ValidationIssue, ValidationReport
from docforge.publish.manager import ReleaseManager
from docforge.validate.checker import DocumentValidator

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
runner = CliRunner()


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    from support import copy_builtin_templates

    copy_builtin_templates(root / "templates")
    texts = []
    for domain in ("curriculum", "cover_letter"):
        source = FIXTURES / "applications" / domain / "draft.md"
        draft = root / "workspace" / domain / "acme" / "draft.md"
        draft.parent.mkdir(parents=True)
        draft.write_text(source.read_text(), encoding="utf-8")
        texts.append(source.read_text())
    profile = root / "resources" / "curriculum" / "profile.md"
    profile.parent.mkdir(parents=True)
    # Curate visible fixture words rather than raw emphasis markers.
    profile.write_text(
        "\n".join(texts).replace("*", "").replace("`", ""), encoding="utf-8"
    )
    cv = root / "workspace" / "curriculum" / "acme" / "draft.md"
    cv.with_name("offer.md").write_text(
        "# Requirements\n\n- Azure experience required\n- Python required\n",
        encoding="utf-8",
    )
    generic = root / "workspace" / "generic" / "example" / "draft.md"
    generic.parent.mkdir(parents=True)
    generic.write_text(
        "---\ntitle: Example report\ndoc_type: generic\nlanguage: en\n---\n\n## Findings\n\nThis fictional report describes an example document with enough content to check its readability and generated artifacts.\n",
        encoding="utf-8",
    )
    shutil.copy(FIXTURES / "diagrams" / "container.yaml", root / "diagram.yaml")
    for version, text in [
        ("v1", "Earlier fictional draft\n"),
        ("v2", "Updated fictional draft\n"),
    ]:
        published = root / "published" / "curriculum" / "acme" / version
        published.mkdir(parents=True)
        (published / "draft.md").write_text(text, encoding="utf-8")
    monkeypatch.chdir(root)
    monkeypatch.setattr(DocumentValidator, "_count_docx_pages", lambda *args: 1)
    return root


def invoke(*args):
    output = runner.invoke(app, [str(a) for a in args] + ["--json"])
    assert output.exception is None or isinstance(output.exception, SystemExit), (
        output.exception
    )
    value = json.loads(
        output.stdout
    )  # Reject prefixes, suffixes and multiple documents.
    assert set(value) == {"command", "ok", "data", "problems", "artifacts"}
    assert isinstance(value["data"], dict)
    assert isinstance(value["artifacts"], list)
    assert output.exit_code == (0 if value["ok"] else 1)
    assert not value["ok"] or not any(
        p["severity"] == "error" for p in value["problems"]
    )
    api.Result.model_validate(value)
    for problem in value["problems"]:
        assert problem["code"]
        assert set(problem) == {"code", "severity", "message", "file", "line", "ids"}
        if problem["file"]:
            assert not Path(problem["file"]).is_absolute()
    for artifact in value["artifacts"]:
        assert not Path(artifact).is_absolute()
    return value


@pytest.mark.parametrize(
    "args",
    [
        ("doctor",),
        ("status",),
        ("build", "workspace/generic/example", "-f", "txt"),
        ("validate", "workspace/curriculum/acme"),
        ("lint", "workspace/curriculum/acme"),
        ("ats-check", "workspace/curriculum/acme"),
        ("diagram", "diagram.yaml", "--check"),
        ("match", "acme"),
        ("publish", "workspace/curriculum/acme"),
        ("release", "missing"),
        ("track", "acme"),
        ("diff", "acme", "v1", "v2", "--domain", "curriculum"),
        ("verify", "acme", "--version", "v1", "--domain", "curriculum"),
        ("prep", "acme"),
    ],
)
def test_every_command_emits_one_envelope(project, args):
    assert invoke(*args)["command"] == args[0]


def test_failing_validate_has_coded_errors_and_files(project):
    draft = project / "workspace" / "generic" / "example" / "draft.md"
    draft.write_text(draft.read_text() + "\n[TODO]\n", encoding="utf-8")
    value = invoke("validate", draft)
    assert not value["ok"]
    assert any(
        p["code"] == "unresolved_placeholders"
        and p["severity"] == "error"
        and p["file"] == "workspace/generic/example/draft.md"
        for p in value["problems"]
    )
    assert "unresolved_placeholders" in value["data"]["checks"]


def test_build_validate_and_publish_success(project):
    built = invoke("build", "workspace/generic/example")
    assert built["ok"]
    assert built["data"]["formats"] == ["docx", "pdf"]
    assert built["data"]["pages"]["pdf"] == 1
    assert all((project / p).is_file() for p in built["artifacts"])
    checked = invoke("validate", "workspace/generic/example")
    assert checked["ok"]
    published = invoke("publish", "workspace/generic/example")
    assert published["ok"]
    assert published["data"]["version"] == "v1"
    assert (project / published["data"]["directory"]).is_dir()
    duplicate = invoke("publish", "workspace/generic/example")
    assert not duplicate["ok"]
    assert duplicate["problems"][0]["code"] == "publish_failed"


def test_release_success_is_atomic_and_lists_both_versions(project):
    value = invoke("release", "acme")
    assert value["ok"], value["problems"]
    assert len(value["data"]["releases"]) == 2
    assert {Path(r["directory"]).parts[1] for r in value["data"]["releases"]} == {
        "curriculum",
        "cover_letter",
    }
    assert all((project / p).is_file() for p in value["artifacts"])


def test_api_release_rolls_back_on_second_publish(project, monkeypatch, capsys):
    real = ReleaseManager.publish_release
    calls = []

    def flaky(self, *args, **kwargs):
        if calls:
            raise OSError("Fictional second publish failure")
        directory = real(self, *args, **kwargs)
        calls.append(directory)
        return directory

    monkeypatch.setattr(ReleaseManager, "publish_release", flaky)
    with pytest.raises(api.DocforgeError, match="rolled back") as error:
        api.release("acme")
    assert error.value.code == "release_rolled_back"
    assert not calls[0].exists()
    assert not (project / "published" / "cover_letter" / "acme").exists()
    assert capsys.readouterr().out == ""


def test_diagram_reports_geometry_and_only_render_writes_artifacts(project):
    checked = api.diagram("diagram.yaml")
    assert checked.ok and checked.artifacts == []
    assert checked.data["diagrams"][0] == {
        "index": 1,
        "type": "c4-container",
        "title": "Online shop payments platform",
        "orientation": "portrait",
    }
    value = invoke("diagram", "diagram.yaml")
    assert value["ok"] and value["artifacts"] == ["diagram.svg"]
    bad = project / "bad.yaml"
    shutil.copy(FIXTURES / "diagrams" / "bad-reference.yaml", bad)
    invalid = invoke("diagram", bad, "--check")
    assert not invalid["ok"]
    assert all(p["file"] == "bad.yaml" and p["line"] == 1 for p in invalid["problems"])


def test_diagram_import_and_layout_are_json_not_yaml(project):
    source = project / "flow.mmd"
    shutil.copy(FIXTURES / "diagrams" / "import" / "mermaid-flowchart.mmd", source)
    imported = invoke("diagram", "import", source, "--output", "imported.yaml")
    assert imported["ok"] and imported["artifacts"] == ["imported.yaml"]
    assert "type:" in imported["data"]["yaml"]
    laid_out = invoke("diagram", "imported.yaml", "--print-layout")
    assert laid_out["ok"] and laid_out["data"]["layouts"]


def test_track_read_and_write_and_diff(project):
    assert invoke("track", "acme")["data"]["history"] == []
    value = invoke(
        "track",
        "acme",
        "--sent",
        "v2",
        "--to",
        "Fictional recruiting",
        "--status",
        "sent",
        "--date",
        "2026-01-02",
    )
    assert value["ok"]
    assert value["artifacts"] == ["published/applications.yaml"]
    assert value["data"]["history"][0]["sent"] == "v2"
    diff = invoke("diff", "acme", "v1", "v2", "--domain", "curriculum")
    assert "-Earlier fictional draft\n" in diff["data"]["diff"]
    assert "+Updated fictional draft\n" in diff["data"]["diff"]


@pytest.mark.parametrize(
    "function,args",
    [
        ("build", ("workspace/generic/example", ["txt"])),
        ("validate", ("workspace/curriculum/acme",)),
        ("lint", ("workspace/curriculum/acme",)),
        ("ats_check", ("workspace/curriculum/acme",)),
        ("diagram", ("diagram.yaml",)),
        ("match", ("acme",)),
        ("status", ()),
        ("publish", ("workspace/curriculum/acme",)),
        ("doctor", ()),
        ("track", ("acme",)),
        ("diff", ("acme", "v1", "v2", "curriculum")),
        ("verify", ("acme", "v1", "curriculum")),
        ("prep", ("acme", False)),
    ],
)
def test_api_functions_return_models_without_printing(project, function, args, capsys):
    value = getattr(api, function)(*args)
    assert isinstance(value, api.Result)
    assert capsys.readouterr().out == ""


def test_api_import_does_not_import_cli(project):
    subprocess.run(
        [
            sys.executable,
            "-c",
            'import sys; from docforge import api; assert "docforge.cli" not in sys.modules; assert isinstance(api.status(), api.Result)',
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def test_api_operational_error_is_not_a_cli_exit(project, capsys):
    with pytest.raises(api.DocforgeError) as caught:
        api.build("missing.md")
    assert caught.value.code == "draft_not_found"
    assert capsys.readouterr().out == ""
    value = invoke("build", "missing.md")
    assert not value["ok"] and value["problems"][0]["code"] == "draft_not_found"


def test_library_stdout_cannot_corrupt_json(project, monkeypatch):
    original = api.check_environment

    def noisy():
        print("A noisy fictional plugin")
        return original()

    monkeypatch.setattr(api, "check_environment", noisy)
    assert invoke("doctor")["command"] == "doctor"


def test_usage_errors_still_exit_two(project):
    for args in (["build", "--json"], ["status", "--json", "--unknown"]):
        assert runner.invoke(app, args).exit_code == 2


def test_issue_mappers_preserve_codes_and_derive_legacy_names(project):
    report = ValidationReport(
        target_path=project / "draft.md",
        is_valid=False,
        issues=[
            ValidationIssue(
                level="error",
                rule="evidence_unsupported",
                message="Fictional unsupported claim",
            ),
            ValidationIssue(
                level="warning",
                rule="Legacy Check Name",
                message="Legacy example",
                details={"line": 7},
            ),
        ],
    )
    problems = api.validation_problems(report, project)
    assert [p.code for p in problems] == ["evidence_unsupported", "legacy_check_name"]
    assert [p.file for p in problems] == ["draft.md", "draft.md"]
    assert problems[1].line == 7
    first, second = api.Result(command="a", ok=True), api.Result(command="b", ok=True)
    first.artifacts.append("example.txt")
    assert second.artifacts == []


def test_match_statuses_keep_limits_unclaimable(project):
    profile = project / "resources" / "curriculum" / "profile.md"
    profile.write_text(
        profile.read_text()
        + "\n## Skills\n\nKotlin.\n\n## Limits\n\nNo EDI experience.\n\n## Por confirmar\n\nTerraform.\n",
        encoding="utf-8",
    )
    offer = project / "workspace" / "curriculum" / "acme" / "offer.md"
    offer.write_text(
        "# Requirements\n\n- PostgreSQL required\n- Kotlin required\n- EDI required\n- Terraform required\n",
        encoding="utf-8",
    )
    value = invoke("match", "acme")
    assert [r["status"] for r in value["data"]["requirements"]] == [
        "covered",
        "profile_only",
        "not_claimable",
        "absent",
    ]
    assert all(isinstance(r["terms"], list) for r in value["data"]["requirements"])


def test_status_groups_domains_and_reports_history(project):
    api.track("acme", sent="v2", to="Fictional recruiting", status="interview")
    value = invoke("status")
    item = next(a for a in value["data"]["applications"] if a["slug"] == "acme")
    assert item == {
        "slug": "acme",
        "latest": {"cover_letter": None, "curriculum": "v2"},
        "stale": True,
        "sent": "v2",
        "state": "interview",
    }
    draft = project / "workspace" / "curriculum" / "acme" / "draft.md"
    draft.write_text(
        "---\ntitle: Example\nunexpected: true\n---\nContent\n", encoding="utf-8"
    )
    invalid = invoke("status")
    assert not invalid["ok"]
    assert invalid["problems"][0]["code"] == "invalid_draft"


def test_doctor_missing_requirement_is_structured_error(project, monkeypatch):
    original = api.check_environment

    def missing():
        diagnostic = original()
        diagnostic["python_packages"]["fictional-package"] = {
            "installed": False,
            "error": "Fictional missing requirement",
        }
        diagnostic["status"] = "error"
        return diagnostic

    monkeypatch.setattr(api, "check_environment", missing)
    value = invoke("doctor")
    assert not value["ok"]
    assert any(
        p["code"] == "package_missing" and p["severity"] == "error"
        for p in value["problems"]
    )
    assert runner.invoke(app, ["doctor"]).exit_code == 0


def test_release_validation_failure_never_publishes(project):
    letter = project / "workspace" / "cover_letter" / "acme" / "draft.md"
    letter.write_text(letter.read_text() + "\n[TODO]\n", encoding="utf-8")
    value = invoke("release", "acme")
    assert not value["ok"]
    assert any(p["code"] == "unresolved_placeholders" for p in value["problems"])
    assert not (project / "published" / "curriculum" / "acme" / "v3").exists()
    assert not (project / "published" / "cover_letter").exists()


def test_empty_formats_option_keeps_profile_defaults(project):
    profiles = project / "profiles"
    profiles.mkdir()
    (profiles / "generic.yaml").write_text("default_formats: [txt]\n", encoding="utf-8")
    value = invoke("build", "workspace/generic/example", "--formats", "")
    assert value["ok"] and value["data"]["formats"] == ["txt"]
    assert "workspace/generic/example/draft.txt" in value["artifacts"]


def test_verify_json_reports_release_checksums(project):
    assert invoke("build", "workspace/generic/example")["ok"]
    published = invoke("publish", "workspace/generic/example")
    assert published["ok"]

    value = invoke("verify", "example", "--version", "v1", "--domain", "generic")

    assert value["ok"], value["problems"]
    assert value["data"]["release"] == "published/generic/example/v1"
    assert value["data"]["has_manifest"] is True
    assert value["data"]["artifacts"]
    assert all(item["status"] == "identical" for item in value["data"]["artifacts"])
    assert value["data"]["inputs"]
    assert all(item["status"] == "ok" for item in value["data"]["inputs"])


def test_verify_json_reports_a_different_artifact(project):
    assert invoke("build", "workspace/generic/example")["ok"]
    assert invoke("publish", "workspace/generic/example")["ok"]
    release_dir = project / "published" / "generic" / "example" / "v1"
    artifact = next(release_dir.glob("*.docx"))
    artifact.write_bytes(artifact.read_bytes() + b"TAMPERED")

    value = invoke("verify", "example", "--version", "v1", "--domain", "generic")

    assert not value["ok"]
    assert any(
        problem["code"] == "artifact_different" and problem["severity"] == "error"
        for problem in value["problems"]
    )
    different = [item for item in value["data"]["artifacts"] if item["name"] == artifact.name]
    assert different and different[0]["status"] == "different"


def test_verify_json_reports_a_changed_input_as_info(project):
    assert invoke("build", "workspace/generic/example")["ok"]
    assert invoke("publish", "workspace/generic/example")["ok"]
    draft = project / "workspace" / "generic" / "example" / "draft.md"
    draft.write_text(draft.read_text() + "\nA later fictional paragraph.\n", encoding="utf-8")

    value = invoke("verify", "example", "--version", "v1", "--domain", "generic")

    assert value["ok"]
    assert any(
        problem["code"] == "input_changed" and problem["severity"] == "info"
        for problem in value["problems"]
    )
    changed = [item for item in value["data"]["inputs"] if item["status"] == "changed"]
    assert changed and changed[0]["path"].endswith("workspace/generic/example/draft.md")
