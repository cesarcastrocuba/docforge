"""Domain packs: registry, discovery order, merged frontmatter and byte identity."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge import api
from docforge.cli import app
from docforge.packs import (
    PackError,
    clear_cache,
    doc_types,
    frontmatter_model,
    load_packs,
    pack_for,
)
from docforge.renderers.base import DraftError, parse_draft_markdown

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "packs"
EXAMPLE_PACK = FIXTURES / "example_pack"
BASELINE = json.loads((FIXTURES / "baseline.json").read_text(encoding="utf-8"))["fixtures"]
runner = CliRunner()


@pytest.fixture(autouse=True)
def _fresh_pack_modules():
    clear_cache()
    yield
    clear_cache()


def write_pack(directory: Path, name: str, doc_types_list: list[str]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pack.yaml").write_text(
        yaml.safe_dump(
            {
                "name": name,
                "version": "0.1.0",
                "description": f"Pack {name}",
                "doc_types": doc_types_list,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return directory


def write_draft(root: Path, doc_type: str, **frontmatter) -> Path:
    folder = root / "workspace" / doc_type / "case"
    folder.mkdir(parents=True, exist_ok=True)
    data = {"title": "Example", "doc_type": doc_type, "language": "en", **frontmatter}
    path = folder / "draft.md"
    path.write_text(
        "---\n" + yaml.safe_dump(data, sort_keys=False) + "---\n\n# Body\n\nText.\n",
        encoding="utf-8",
    )
    return path


def baseline_module():
    spec = importlib.util.spec_from_file_location(
        "generate_pack_baseline", REPO_ROOT / "scripts" / "generate_pack_baseline.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Registry


def test_builtin_packs_declare_the_document_types():
    packs = {pack.name: pack for pack in load_packs()}
    assert sorted(packs) == ["ai", "architecture", "curriculum", "generic", "learning", "presentation", "proposal", "security"]
    assert packs["curriculum"].doc_types == ("curriculum", "cover_letter")
    assert packs["presentation"].doc_types == ("presentation",)
    assert packs["proposal"].doc_types == ("proposal",)
    assert packs["generic"].doc_types == ("generic",)
    assert set(packs["architecture"].doc_types) >= {"adr", "sad"}
    assert all(pack.source == "built-in" for pack in packs.values())
    assert pack_for("cover_letter").name == "curriculum"
    assert set(doc_types()) >= {"adr", "cover_letter", "curriculum", "generic", "presentation", "proposal", "sad"}


def test_a_project_pack_shadows_a_builtin_doc_type(tmp_path):
    write_pack(tmp_path / "packs" / "curriculum", "curriculum", ["curriculum"])

    chosen = pack_for("curriculum", tmp_path)

    assert chosen.source == "project"
    assert chosen.root == (tmp_path / "packs" / "curriculum").resolve()


class FakeEntryPoint:
    def __init__(self, name, loader, value="memo_pack:pack_directory"):
        self.name = name
        self._loader = loader
        self.value = value

    def load(self):
        return self._loader()


def test_an_installed_entry_point_pack_is_discovered(tmp_path, monkeypatch):
    pack_dir = write_pack(tmp_path / "vendor" / "memo", "memo", ["memo"])
    monkeypatch.setattr(
        "docforge.plugins.metadata.entry_points",
        lambda: {"docforge.packs": [FakeEntryPoint("memo", lambda: pack_dir)]},
    )

    packs = load_packs()

    assert [(pack.name, pack.source) for pack in packs if pack.name == "memo"] == [
        ("memo", "entry-point")
    ]
    assert pack_for("memo").source == "entry-point"


def test_a_duplicate_doc_type_in_one_source_names_both_packs(tmp_path):
    write_pack(tmp_path / "packs" / "one", "one", ["memo"])
    write_pack(tmp_path / "packs" / "two", "two", ["memo"])

    with pytest.raises(PackError, match="Duplicate doc_type 'memo'.*'one'.*'two'"):
        load_packs(tmp_path)


# Merged frontmatter


def test_a_moved_field_is_accepted_only_for_its_doc_type(tmp_path):
    curriculum = write_draft(
        tmp_path, "curriculum", target_company="Acme", evidence_allow=["Arquitecto"]
    )
    cv = parse_draft_markdown(curriculum, root=tmp_path)
    assert cv.frontmatter.target_company == "Acme"
    assert cv.frontmatter.evidence_allow == ["Arquitecto"]

    proposal = write_draft(
        tmp_path,
        "proposal",
        client="Acme",
        reference="PROP-1",
        date="2026-11-08",
        valid_until="2026-12-08",
    )
    quote = parse_draft_markdown(proposal, root=tmp_path)
    assert quote.frontmatter.client == "Acme"
    assert quote.frontmatter.valid_until == "2026-12-08"

    with pytest.raises(DraftError, match="unknown field 'target_company'"):
        parse_draft_markdown(
            write_draft(
                tmp_path,
                "proposal",
                client="Acme",
                reference="PROP-1",
                date="2026-11-08",
                valid_until="2026-12-08",
                target_company="Acme",
            ),
            root=tmp_path,
        )
    with pytest.raises(DraftError, match="unknown field 'client'"):
        parse_draft_markdown(write_draft(tmp_path, "curriculum", client="Acme"), root=tmp_path)


def test_the_merged_model_keeps_generic_fields_and_pack_fields(tmp_path):
    model = frontmatter_model("proposal", tmp_path)

    assert {"title", "date", "contact", "client", "valid_until"} <= set(model.model_fields)
    assert "target_company" not in model.model_fields
    assert "target_company" in frontmatter_model("curriculum", tmp_path).model_fields


def test_unquoted_yaml_dates_are_accepted_for_a_proposal(tmp_path):
    folder = tmp_path / "workspace" / "proposal" / "dates"
    folder.mkdir(parents=True)
    draft = folder / "draft.md"
    draft.write_text(
        "---\n"
        "title: Quote\n"
        "doc_type: proposal\n"
        "client: Acme\n"
        "reference: P-1\n"
        "date: 2026-11-08\n"
        "valid_until: 2026-12-08\n"
        "---\n\n# Scope\n\nText.\n",
        encoding="utf-8",
    )

    ir = parse_draft_markdown(draft, root=tmp_path)

    assert ir.frontmatter.date == "2026-11-08"
    assert ir.frontmatter.valid_until == "2026-12-08"


# CLI and API


def test_packs_json_lists_versions_doc_types_and_source():
    result = runner.invoke(app, ["packs", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["command"] == "packs" and payload["ok"] is True
    entries = {entry["name"]: entry for entry in payload["data"]["packs"]}
    assert entries["proposal"]["version"] == "1.0.0"
    assert entries["proposal"]["doc_types"] == ["proposal"]
    assert entries["proposal"]["source"] == "built-in"


def test_packs_show_json_prints_the_pack_files():
    result = runner.invoke(app, ["packs", "show", "proposal", "--json"])

    assert result.exit_code == 0, result.output
    files = json.loads(result.output)["data"]["packs"][0]["files"]
    assert "pack.yaml" in files
    assert "profiles/proposal.yaml" in files
    assert "templates/proposal/modern.html" in files
    assert "templates/proposal/base.docx" in files


def test_packs_human_output_lists_every_pack():
    result = runner.invoke(app, ["packs"])

    assert result.exit_code == 0, result.output
    for name in ("architecture", "curriculum", "generic", "presentation", "proposal"):
        assert name in result.output
    assert "built-in" in result.output


def test_api_packs_returns_the_same_registry():
    result = api.packs()

    assert result.ok
    assert {entry["name"] for entry in result.context["packs"]} == {
        "ai",
        "architecture",
        "curriculum",
        "generic",
        "learning",
        "presentation",
        "proposal",
        "security",
    }


# A third-party domain with no core edits


def test_the_example_memo_pack_builds_docx_and_pdf(tmp_path):
    project = tmp_path / "project"
    (project / "workspace").mkdir(parents=True)
    shutil.copytree(EXAMPLE_PACK, project / "packs" / "memo")
    draft = write_draft(project, "memo", subtitle="A note")

    result = runner.invoke(app, ["build", str(draft.parent)])

    assert result.exit_code == 0, result.output
    assert (draft.parent / "draft.docx").is_file()
    assert (draft.parent / "draft.pdf").is_file()
    memo = pack_for("memo", project)
    assert memo.source == "project" and memo.name == "memo"


def test_the_example_memo_pack_is_listed_for_the_project(tmp_path):
    project = tmp_path / "project"
    (project / "workspace").mkdir(parents=True)
    shutil.copytree(EXAMPLE_PACK, project / "packs" / "memo")

    packs = load_packs(project)

    assert any(pack.name == "memo" and pack.source == "project" for pack in packs)
    assert "memo" in doc_types(project)


# Byte-identical output


@pytest.mark.parametrize("name", sorted(BASELINE))
def test_rebuilding_a_fixture_matches_the_baseline(name, tmp_path):
    module = baseline_module()
    project = tmp_path / "project"
    (project / "workspace").mkdir(parents=True)
    module.install_project_templates(project)

    built = module.build_fixture(project, name, FIXTURES / name / "draft.md")

    assert built["formats"] == BASELINE[name]["formats"]
