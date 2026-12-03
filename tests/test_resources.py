"""Tests for resource profiles, stable manifests, and lightweight workspace artifacts."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from pypdf import PdfWriter
from typer.testing import CliRunner

from docforge.cli import app
from docforge.ingest.engine import ingest_domain
from docforge.ingest.extractors import compute_file_sha256
from docforge.models.document import ValidationReport
from docforge.renderers.base import parse_draft_markdown
from docforge.validate.checker import DocumentValidator

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def make_project(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "project"
    raw = root / "resources" / "curriculum" / "raw"
    raw.mkdir(parents=True)
    return root, raw


def write_profile(root: Path, sources: dict[str, str]) -> Path:
    profile = root / "resources" / "curriculum" / "profile.md"
    profile.write_text(
        "---\n" + yaml.safe_dump({"sources": sources}, sort_keys=False) + "---\n",
        encoding="utf-8",
    )
    return profile


def run_ingest(root: Path, monkeypatch, *extra: str):
    monkeypatch.chdir(root)
    return runner.invoke(app, ["ingest", "--domain", "curriculum", *extra])


# Profile drift


def test_ingest_warns_about_changed_sources(tmp_path, monkeypatch):
    root, raw = make_project(tmp_path)
    source = raw / "perfil.txt"
    source.write_text("Version one", encoding="utf-8")
    ingest_domain("curriculum", base_dir=root)
    write_profile(root, {source.relative_to(root).as_posix(): compute_file_sha256(source)})

    source.write_text("Version two with more content", encoding="utf-8")
    result = run_ingest(root, monkeypatch)

    assert result.exit_code == 0, result.output
    assert "Warning" in result.output
    assert "changed" in result.output
    assert "perfil.txt" in result.output
    assert "Traceback" not in result.output


def test_ingest_warns_about_new_sources(tmp_path, monkeypatch):
    root, raw = make_project(tmp_path)
    known = raw / "known.txt"
    known.write_text("Known", encoding="utf-8")
    ingest_domain("curriculum", base_dir=root)
    write_profile(root, {known.relative_to(root).as_posix(): compute_file_sha256(known)})

    added = raw / "added.txt"
    added.write_text("A new source", encoding="utf-8")
    result = run_ingest(root, monkeypatch)

    assert result.exit_code == 0, result.output
    assert "new" in result.output
    assert "added.txt" in result.output


def test_ingest_warns_about_disappeared_sources(tmp_path, monkeypatch):
    root, raw = make_project(tmp_path)
    known = raw / "known.txt"
    known.write_text("Known", encoding="utf-8")
    ingest_domain("curriculum", base_dir=root)
    write_profile(
        root,
        {
            known.relative_to(root).as_posix(): compute_file_sha256(known),
            "resources/curriculum/raw/removed.txt": "0" * 64,
        },
    )

    result = run_ingest(root, monkeypatch)

    assert result.exit_code == 0, result.output
    assert "disappeared" in result.output
    assert "removed.txt" in result.output


def test_ingest_does_not_warn_without_a_profile(tmp_path, monkeypatch):
    root, raw = make_project(tmp_path)
    (raw / "perfil.txt").write_text("No profile yet", encoding="utf-8")

    result = run_ingest(root, monkeypatch)

    assert result.exit_code == 0, result.output
    assert "profile.md" not in result.output
    assert "Warning" not in result.output


@pytest.mark.parametrize(
    "content, expected",
    [
        ("no frontmatter here", "frontmatter"),
        ("---\nsources: not-a-map\n---\n", "sources"),
        ("---\nsources: [unclosed\n---\n", "YAML"),
    ],
)
def test_ingest_warns_about_an_invalid_profile_without_failing(
    tmp_path, monkeypatch, content, expected
):
    root, raw = make_project(tmp_path)
    (raw / "perfil.txt").write_text("Content", encoding="utf-8")
    ingest_domain("curriculum", base_dir=root)
    profile = root / "resources" / "curriculum" / "profile.md"
    profile.write_text(content, encoding="utf-8")

    result = run_ingest(root, monkeypatch)

    assert result.exit_code == 0, result.output
    assert "Warning" in result.output
    assert "profile.md" in result.output
    assert expected in result.output
    assert "Traceback" not in result.output


# Stable manifest and force


def test_manifest_is_byte_identical_when_nothing_changes(tmp_path):
    root, raw = make_project(tmp_path)
    (raw / "perfil.txt").write_text("Version one", encoding="utf-8")

    first = ingest_domain("curriculum", base_dir=root)
    manifest_path = root / "resources" / "curriculum" / "normalized" / "manifest.json"
    first_bytes = manifest_path.read_bytes()
    old_timestamp = 1_000_000_000
    os.utime(manifest_path, (old_timestamp, old_timestamp))

    second = ingest_domain("curriculum", base_dir=root)

    assert manifest_path.read_bytes() == first_bytes
    assert int(manifest_path.stat().st_mtime) == old_timestamp
    assert second.last_updated_utc == first.last_updated_utc


def test_force_reextracts_sources_even_when_hashes_match(tmp_path):
    root, raw = make_project(tmp_path)
    (raw / "perfil.txt").write_text("Version one", encoding="utf-8")
    first = ingest_domain("curriculum", base_dir=root)

    normalized = root / "resources" / "curriculum" / "normalized" / "perfil.md"
    manifest = root / "resources" / "curriculum" / "normalized" / "manifest.json"
    old_timestamp = 1_000_000_000
    os.utime(normalized, (old_timestamp, old_timestamp))
    os.utime(manifest, (old_timestamp, old_timestamp))

    second = ingest_domain("curriculum", base_dir=root, force=True)

    assert int(normalized.stat().st_mtime) != old_timestamp
    assert int(manifest.stat().st_mtime) != old_timestamp
    assert second.last_updated_utc != first.last_updated_utc


def test_ingest_cli_accepts_force(tmp_path, monkeypatch):
    root, raw = make_project(tmp_path)
    (raw / "perfil.txt").write_text("Version one", encoding="utf-8")
    assert run_ingest(root, monkeypatch).exit_code == 0

    normalized = root / "resources" / "curriculum" / "normalized" / "perfil.md"
    old_timestamp = 1_000_000_000
    os.utime(normalized, (old_timestamp, old_timestamp))

    result = run_ingest(root, monkeypatch, "--force")

    assert result.exit_code == 0, result.output
    assert int(normalized.stat().st_mtime) != old_timestamp


# Preview resolution


def test_previews_are_generated_at_100_dpi(tmp_path, monkeypatch):
    pdf = tmp_path / "draft.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(pdf)
    draft = tmp_path / "draft.md"
    draft.write_text("---\ntitle: Jane Doe\ndoc_type: curriculum\n---\n\nBody text.\n", encoding="utf-8")
    ir = parse_draft_markdown(draft)

    captured = {}
    real_which = shutil.which
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/pdftoppm" if name == "pdftoppm" else real_which(name)
    )
    monkeypatch.setattr(subprocess, "run", lambda args, **kwargs: captured.setdefault("args", args))

    report = ValidationReport(target_path=draft, is_valid=True)
    DocumentValidator()._validate_pdf(pdf, ir, report, generate_previews=True)

    args = captured["args"]
    assert args[args.index("-r") + 1] == "100"


# Repository hygiene


def test_workspace_artifacts_are_gitignored():
    patterns = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        "workspace/**/*.pdf",
        "workspace/**/*.docx",
        "workspace/**/previews/",
        "workspace/**/.build.json",
    ):
        assert pattern in patterns


def test_devcontainer_no_longer_installs_qpdf():
    dockerfile = (REPO_ROOT / ".devcontainer" / "Dockerfile").read_text(encoding="utf-8")
    assert "qpdf" not in dockerfile
    assert "libreoffice-writer-nogui" in dockerfile
