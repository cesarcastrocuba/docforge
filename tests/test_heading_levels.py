"""docforge validate warns when a draft's headings skip a level (owner review, 2026-12-06)."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.cli import app

runner = CliRunner()
HEAD = '---\ntitle: "Outline"\ndoc_type: "generic"\ntemplate: "modern"\nlanguage: "en"\ndate: "2026-12-06"\n---\n\n'


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "workspace").mkdir()
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _validate(project: Path, body: str) -> str:
    folder = project / "workspace" / "outline"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "draft.md").write_text(HEAD + body, encoding="utf-8")
    runner.invoke(app, ["build", str(folder), "--formats", "html"])
    return runner.invoke(app, ["validate", str(folder), "--json"]).output


def test_a_skipped_level_is_reported_with_its_line(project):
    output = _validate(project, "# Scope\n\nText.\n\n### Detail\n\nText.\n")
    assert "heading_level_skip" in output and "### Detail" in output


def test_a_sound_outline_and_fenced_hashes_pass(project):
    body = "## Profile\n\nText.\n\n### Detail\n\n```md\n#### not a heading\n```\n\n# Next\n\n## Sub\n"
    assert "heading_level_skip" not in _validate(project, body)
