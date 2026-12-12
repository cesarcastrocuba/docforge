"""docforge.lock pins one exact DocForge, as the handbooks pin their toolkit."""

from __future__ import annotations

from typer.testing import CliRunner

from docforge.cli import app
from docforge.lock import (
    installed_version,
    lock_problems,
    lock_text,
    pin_lock,
    read_lock,
)

SOURCE = "git+https://example.org/docforge"
SHA = "1b13cf321a15efd18ae80182e4185727611d3b33"


def _lock(tmp_path, ref, version=None):
    (tmp_path / "docforge.lock").write_text(lock_text(version or installed_version(), SOURCE, ref, "v0.1.0"))
    return tmp_path


def test_a_full_sha_of_the_installed_version_passes(tmp_path):
    assert lock_problems(_lock(tmp_path, SHA)) == []
    assert f"# DocForge tag v0.1.0 at {SHA}." in (tmp_path / "docforge.lock").read_text()


def test_a_branch_is_refused(tmp_path):
    problems = lock_problems(_lock(tmp_path, "main"))
    assert any("is a branch" in problem for problem in problems)


def test_a_version_other_than_the_installed_one_is_refused(tmp_path):
    problems = lock_problems(_lock(tmp_path, SHA, version="9.9.9"))
    assert any("9.9.9" in problem and "installed" in problem for problem in problems)


def test_a_missing_lock_is_refused(tmp_path):
    assert lock_problems(tmp_path)[0].endswith("must pin the DocForge it builds with")


def test_pin_writes_the_tag_version_and_its_sha(tmp_path):
    _lock(tmp_path, "main")
    pin_lock(tmp_path, "v0.2.0", sha=SHA)
    assert read_lock(tmp_path / "docforge.lock") == {"version": "0.2.0", "source": SOURCE, "ref": SHA}


def test_the_cli_check_fails_on_a_branch(tmp_path):
    result = CliRunner().invoke(app, ["lock", "check", str(_lock(tmp_path, "main"))])
    assert result.exit_code == 1
