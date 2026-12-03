"""Tests for release provenance manifest generation and verification (Platform B)."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from docforge.cli import app
from docforge.ingest.extractors import compute_file_sha256
from docforge.provenance import (
    collect_inputs,
    verify_release,
    write_release_manifest,
)
from docforge.publish.manager import ReleaseManager
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pptx_renderer import PptxRenderer

from support import builtin_templates

runner = CliRunner()
REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()


@pytest.fixture
def sample_project(tmp_path: Path, monkeypatch) -> Path:
    """A clean DocForge project root with templates, resources and a curriculum draft."""
    root = tmp_path / "project"
    root.mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    (root / "profiles").mkdir()
    (root / "published").mkdir()
    (root / "resources" / "curriculum").mkdir(parents=True)

    # Hand-written profile
    profile_content = (
        "# Profile\n\n"
        "## Summary\nExperienced Cloud Architect.\n\n"
        "## Experience\nAcme Corp: January 2020 - Present\n"
    )
    (root / "resources" / "curriculum" / "profile.md").write_text(profile_content, encoding="utf-8")

    # Workspace offer and draft
    app_dir = root / "workspace" / "curriculum" / "acme-cloud"
    app_dir.mkdir(parents=True)
    (app_dir / "offer.md").write_text("# Acme Cloud Senior Architect\nRequirements: Cloud.\n", encoding="utf-8")

    # Local diagram image
    img = Image.new("RGB", (40, 40), color="blue")
    img.save(app_dir / "diagram.png")

    draft_content = (
        "---\n"
        "title: Jane Doe\n"
        "doc_type: curriculum\n"
        "language: en\n"
        "template: modern\n"
        "target_company: Acme Corp\n"
        "target_role: Architect\n"
        "date: '2026-01-01'\n"
        "contact:\n"
        "  email: jane.doe@example.com\n"
        "  phone: '+34 600 000 000'\n"
        "---\n\n"
        "## Experience\n\n"
        "### Acme Corp | Architect\n\n"
        "January 2020 - Present\n\n"
        "Cloud architectures and migrations across Europe.\n\n"
        "![System Architecture](diagram.png)\n"
    )
    (app_dir / "draft.md").write_text(draft_content, encoding="utf-8")

    monkeypatch.chdir(root)
    return root


def test_reproducible_docx_bytes():
    """Building the same draft twice in two separate directories gives byte-identical DOCX."""
    draft_src = REPO_ROOT / "tests" / "fixtures" / "applications" / "curriculum" / "draft.md"
    assert draft_src.is_file()

    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        p1 = Path(d1) / "draft.md"
        p2 = Path(d2) / "draft.md"
        shutil.copy2(draft_src, p1)
        shutil.copy2(draft_src, p2)

        ir1 = parse_draft_markdown(p1)
        ir2 = parse_draft_markdown(p2)

        docx_r = DocxRenderer()
        out1 = Path(d1) / "draft.docx"
        out2 = Path(d2) / "draft.docx"
        res1 = docx_r.render(ir1, out1, TEMPLATES)
        res2 = docx_r.render(ir2, out2, TEMPLATES)
        assert res1.success and res2.success
        assert out1.read_bytes() == out2.read_bytes()


def test_reproducible_pptx_bytes():
    """Building the same deck twice in two separate directories gives byte-identical PPTX."""
    deck_md = (
        "---\n"
        "title: Architecture Review\n"
        "doc_type: presentation\n"
        "topic: Cloud Services\n"
        "date: '2026-01-01'\n"
        "---\n\n"
        "# Executive Summary\n\n"
        "Core findings and strategic directions.\n\n"
        "- Modern distributed architecture\n"
        "- Automated pipeline deployment\n"
    )

    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        p1 = Path(d1) / "draft.md"
        p2 = Path(d2) / "draft.md"
        p1.write_text(deck_md, encoding="utf-8")
        p2.write_text(deck_md, encoding="utf-8")

        ir1 = parse_draft_markdown(p1)
        ir2 = parse_draft_markdown(p2)

        pptx_r = PptxRenderer()
        out1 = Path(d1) / "deck.pptx"
        out2 = Path(d2) / "deck.pptx"
        res1 = pptx_r.render(ir1, out1, TEMPLATES)
        res2 = pptx_r.render(ir2, out2, TEMPLATES)
        assert res1.success and res2.success
        assert out1.read_bytes() == out2.read_bytes()


def test_collect_inputs_includes_images_and_templates(sample_project: Path):
    """collect_inputs returns relative Path keys including draft, images, and templates."""
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    ir = parse_draft_markdown(draft_path, root=sample_project)

    inputs = collect_inputs(draft_path, ir)
    assert isinstance(inputs, dict)

    # All keys must be Path objects and relative
    for p in inputs.keys():
        assert isinstance(p, Path)
        assert not p.is_absolute()
        assert len(inputs[p]) == 64  # valid SHA-256 hex string

    rel_draft = draft_path.relative_to(sample_project)
    rel_img = Path("workspace/curriculum/acme-cloud/diagram.png")
    rel_profile = Path("resources/curriculum/profile.md")
    rel_offer = Path("workspace/curriculum/acme-cloud/offer.md")
    rel_template = Path("templates/curriculum/modern.html")

    assert rel_draft in inputs
    assert rel_img in inputs
    assert rel_profile in inputs
    assert rel_offer in inputs
    assert rel_template in inputs


def test_manifest_fields_hashes_and_relative_paths(sample_project: Path):
    """Publishing creates manifest.json with schema 1, hashes, and relative paths."""
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    # Build formats first so artifacts exist
    build_res = runner.invoke(app, ["build", str(draft_path.parent)])
    assert build_res.exit_code == 0, build_res.output

    manager = ReleaseManager(base_dir=sample_project)
    release_dir = manager.publish_release(draft_path, force=True)
    assert release_dir.is_dir()

    manifest_path = release_dir / "manifest.json"
    assert manifest_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema"] == 1
    assert "version" in manifest["docforge"]
    assert "git_commit" in manifest["docforge"]
    assert "python" in manifest
    assert "published_at" in manifest

    # Profile
    assert manifest["profile"]["name"] == "curriculum"
    assert len(manifest["profile"]["sha256"]) == 64

    # Template
    assert manifest["template"]["name"] == "modern"
    assert isinstance(manifest["template"]["files"], dict)
    for tpl_path, tpl_sha in manifest["template"]["files"].items():
        assert not Path(tpl_path).is_absolute()
        assert len(tpl_sha) == 64

    # Inputs: relative paths and sha256
    assert isinstance(manifest["inputs"], dict)
    assert "workspace/curriculum/acme-cloud/draft.md" in manifest["inputs"]
    assert "workspace/curriculum/acme-cloud/diagram.png" in manifest["inputs"]
    for in_path, in_sha in manifest["inputs"].items():
        assert not Path(in_path).is_absolute()
        assert len(in_sha) == 64

    # Outputs: compiled artifacts (docx, pdf)
    assert isinstance(manifest["outputs"], dict)
    assert len(manifest["outputs"]) >= 2
    for out_name, out_info in manifest["outputs"].items():
        assert out_name.endswith((".docx", ".pdf"))
        assert len(out_info["sha256"]) == 64
        assert isinstance(out_info["bytes"], int)
        assert out_info["bytes"] > 0


def test_verify_fresh_release_identical(sample_project: Path):
    """docforge verify reports identical for artifacts on a fresh release."""
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    build_res = runner.invoke(app, ["build", str(draft_path.parent)])
    assert build_res.exit_code == 0

    manager = ReleaseManager(base_dir=sample_project)
    release_dir = manager.publish_release(draft_path, force=True)

    # Programmatic verify
    result = verify_release(release_dir, root=sample_project)
    assert result.has_manifest is True
    assert result.is_valid is True
    assert len(result.artifacts) >= 2
    assert all(a.status == "identical" for a in result.artifacts)

    # CLI verify by directory
    cli_res = runner.invoke(app, ["verify", str(release_dir)])
    assert cli_res.exit_code == 0, cli_res.output
    assert "identical" in cli_res.output

    # CLI verify by slug
    slug_res = runner.invoke(app, ["verify", "acme-cloud"])
    assert slug_res.exit_code == 0, slug_res.output
    assert "identical" in slug_res.output


def test_verify_tampered_artifact_different(sample_project: Path, tmp_path: Path):
    """Tampering with a published artifact causes verify to report different with exit 1."""
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    build_res = runner.invoke(app, ["build", str(draft_path.parent)])
    assert build_res.exit_code == 0

    manager = ReleaseManager(base_dir=sample_project)
    release_dir = manager.publish_release(draft_path, force=True)

    # Copy release to a temporary copy to tamper without modifying original
    tampered_copy = tmp_path / "tampered_release"
    shutil.copytree(release_dir, tampered_copy)

    # Tamper with the published docx
    docx_files = list(tampered_copy.glob("*.docx"))
    assert docx_files
    docx_file = docx_files[0]
    with open(docx_file, "ab") as f:
        f.write(b"TAMPERED_DATA")

    # Programmatic verify
    result = verify_release(tampered_copy, root=sample_project)
    assert result.has_manifest is True
    assert result.is_valid is False
    tampered_art = next(a for a in result.artifacts if a.name == docx_file.name)
    assert tampered_art.status == "different"

    # CLI verify
    cli_res = runner.invoke(app, ["verify", str(tampered_copy)])
    assert cli_res.exit_code == 1
    assert "different" in cli_res.output


def test_verify_legacy_release_no_manifest(sample_project: Path):
    """Releases without manifest.json report 'no manifest' with exit code 0."""
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    build_res = runner.invoke(app, ["build", str(draft_path.parent)])
    assert build_res.exit_code == 0

    manager = ReleaseManager(base_dir=sample_project)
    release_dir = manager.publish_release(draft_path, force=True)

    # Remove manifest to simulate legacy release
    manifest_path = release_dir / "manifest.json"
    assert manifest_path.is_file()
    manifest_path.unlink()

    # Programmatic verify
    result = verify_release(release_dir, root=sample_project)
    assert result.has_manifest is False
    assert result.is_valid is True

    # CLI verify
    cli_res = runner.invoke(app, ["verify", str(release_dir)])
    assert cli_res.exit_code == 0, cli_res.output
    assert "no manifest" in cli_res.output


def test_verify_never_writes_into_published(sample_project: Path):
    """docforge verify never writes into or modifies the published release directory."""
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    build_res = runner.invoke(app, ["build", str(draft_path.parent)])
    assert build_res.exit_code == 0

    manager = ReleaseManager(base_dir=sample_project)
    release_dir = manager.publish_release(draft_path, force=True)

    # Snapshot before verify
    before_state = {
        p.name: (compute_file_sha256(p), p.stat().st_size, p.stat().st_mtime_ns)
        for p in release_dir.iterdir()
    }

    # Run verification multiple times
    result = verify_release(release_dir, root=sample_project)
    assert result.is_valid is True

    cli_res = runner.invoke(app, ["verify", str(release_dir)])
    assert cli_res.exit_code == 0

    # Snapshot after verify
    after_state = {
        p.name: (compute_file_sha256(p), p.stat().st_size, p.stat().st_mtime_ns)
        for p in release_dir.iterdir()
    }

    # Assert exact identity: no files added, deleted, or modified
    assert before_state == after_state


def test_data_bound_release_is_self_contained_and_verifies(sample_project: Path):
    """Data files go into the manifest and the release, so verify can rebuild."""
    folder = sample_project / "workspace" / "generic" / "budget"
    (folder / "data").mkdir(parents=True)
    (folder / "data" / "costs.csv").write_text("item,amount\nDiscovery,12000\nMigration,30000\n", encoding="utf-8")
    draft_path = folder / "draft.md"
    draft_path.write_text(
        "---\ntitle: Budget\ndoc_type: generic\nlanguage: en\ndate: '2026-01-01'\n"
        "data:\n  costs: data/costs.csv\n---\n\n# Budget\n\n"
        "The total is {{ costs | sum('amount') | money('EUR') }}.\n\n"
        "<!-- table: costs total=\"amount\" -->\n\n"
        + "This fictitious budget explains each package in enough detail for a text layer. " * 3
        + "\n",
        encoding="utf-8",
    )
    assert runner.invoke(app, ["build", str(folder)]).exit_code == 0

    release_dir = ReleaseManager(base_dir=sample_project).publish_release(draft_path, force=True)

    manifest = json.loads((release_dir / "manifest.json").read_text(encoding="utf-8"))
    assert "workspace/generic/budget/data/costs.csv" in manifest["inputs"]
    assert (release_dir / "data" / "costs.csv").read_bytes() == (folder / "data" / "costs.csv").read_bytes()
    result = verify_release(release_dir, root=sample_project)
    assert result.is_valid, [(a.name, a.status, a.details) for a in result.artifacts]


def test_curriculum_release_keeps_its_image_but_not_the_offer(sample_project: Path):
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    assert runner.invoke(app, ["build", str(draft_path.parent)]).exit_code == 0
    release_dir = ReleaseManager(base_dir=sample_project).publish_release(draft_path, force=True)
    assert (release_dir / "diagram.png").is_file()
    assert not (release_dir / "offer.md").exists()


def test_collect_inputs_includes_the_project_brand(sample_project: Path):
    brand = sample_project / "resources" / "brand" / "tokens.json"
    brand.parent.mkdir(parents=True)
    brand.write_text('{"color": {"accent": {"light": "#0B5D5F", "print": "#0B5D5F"}}}', encoding="utf-8")
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    assert Path("resources/brand/tokens.json") in collect_inputs(draft_path)


def _published_release(sample_project: Path) -> Path:
    draft_path = sample_project / "workspace" / "curriculum" / "acme-cloud" / "draft.md"
    assert runner.invoke(app, ["build", str(draft_path.parent)]).exit_code == 0
    return ReleaseManager(base_dir=sample_project).publish_release(draft_path, force=True)


def test_publish_writes_sorted_sha256sums_that_sha256sum_accepts(sample_project: Path):
    """Every release gets a sorted sha256sum list that the system tool accepts."""
    release_dir = _published_release(sample_project)
    sums = release_dir / "SHA256SUMS.txt"
    assert sums.is_file()

    lines = [line for line in sums.read_text(encoding="utf-8").splitlines() if line]
    assert lines
    relative = [line.split("  ", 1)[1] for line in lines]
    assert "SHA256SUMS.txt" not in relative
    assert relative == sorted(relative)
    for line in lines:
        digest, name = line.split("  ", 1)
        assert len(digest) == 64
        assert not Path(name).is_absolute()
        assert (release_dir / name).is_file()
    assert "manifest.json" in relative
    assert "draft.md" in relative
    assert any(name.endswith(".docx") for name in relative)

    if shutil.which("sha256sum"):
        checked = subprocess.run(
            ["sha256sum", "-c", "SHA256SUMS.txt"],
            cwd=release_dir,
            capture_output=True,
            text=True,
        )
        assert checked.returncode == 0, checked.stderr


def test_verify_reports_checksum_mismatch_as_different(sample_project: Path):
    release_dir = _published_release(sample_project)
    target = next(release_dir.glob("*.docx"))
    target.write_bytes(target.read_bytes() + b"TAMPERED")

    result = verify_release(release_dir, root=sample_project)

    assert result.is_valid is False
    check = next(item for item in result.checksums if item.name == target.name)
    assert check.status == "different"
    cli_res = runner.invoke(app, ["verify", str(release_dir)])
    assert cli_res.exit_code == 1
    assert "different" in cli_res.output


def test_verify_reports_missing_checksum_entry_as_missing(sample_project: Path):
    release_dir = _published_release(sample_project)
    target = next(release_dir.glob("*.docx"))
    target.unlink()

    result = verify_release(release_dir, root=sample_project)

    check = next(item for item in result.checksums if item.name == target.name)
    assert check.status == "missing"
    assert result.is_valid is False


def test_verify_flags_a_file_missing_from_the_checksum_list(sample_project: Path):
    release_dir = _published_release(sample_project)
    (release_dir / "extra.txt").write_text("fictional extra file\n", encoding="utf-8")

    result = verify_release(release_dir, root=sample_project)

    check = next(item for item in result.checksums if item.name == "extra.txt")
    assert check.status == "different"
    assert result.is_valid is False


def test_verify_skips_checksums_for_legacy_release(sample_project: Path):
    release_dir = _published_release(sample_project)
    (release_dir / "SHA256SUMS.txt").unlink()

    result = verify_release(release_dir, root=sample_project)

    assert result.checksums == []
    assert result.is_valid is True
    assert runner.invoke(app, ["verify", str(release_dir)]).exit_code == 0


def test_verify_human_output_has_no_checksum_noise(sample_project: Path):
    release_dir = _published_release(sample_project)
    manifest = json.loads((release_dir / "manifest.json").read_text(encoding="utf-8"))

    output = runner.invoke(app, ["verify", str(release_dir)]).output

    assert "SHA256SUMS" not in output
    lines = [line for line in output.splitlines() if line.strip()]
    assert len(lines) == 1 + len(manifest["outputs"])
