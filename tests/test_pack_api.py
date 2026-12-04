"""Pack API 1 (docs/packs/pack-api.md), exercised by the test suite's example pack.

The memo pack is a stand-in for a third-party pack: it is copied into a
project's packs/ folder or exposed through an entry point, never imported by
name, and the core reaches its declarations and hooks only through the API.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from docforge.data_check import known_columns
from docforge.initiative.manifest import known_record_ids, resolve_affects
from docforge.packs import (
    PackError,
    clear_cache,
    families,
    family_of,
    load_packs,
    pack_for,
    record_prefixes,
    site_order,
    type_purpose,
)
from docforge.scaffold import create_document_scaffold

EXAMPLE_PACK = Path(__file__).parent / "fixtures" / "packs" / "example_pack"

HOOKS = '''
def data_columns(doc_type):
    return {"amount", "owner"} if doc_type == "memo" else None


def known_record_ids(doc_type, root, base):
    return {7}


def scaffold_defaults(doc_type, slug, company, role, language):
    return {"title": f"Memo: {slug}", "frontmatter": {"subtitle": "Internal note"}}


def import_scaffold(doc_type, root, slug, topic, language):
    from docforge.scaffold import create_document_scaffold

    created = create_document_scaffold(root, slug, doc_type, language=language)
    note = created[0].parent / "imported-from.txt"
    note.write_text(topic, encoding="utf-8")
    return created + [note]
'''


@pytest.fixture(autouse=True)
def _fresh_pack_modules():
    clear_cache()
    yield
    clear_cache()


def _external_pack(target: Path, **manifest) -> Path:
    shutil.copytree(EXAMPLE_PACK, target)
    data = yaml.safe_load((target / "pack.yaml").read_text(encoding="utf-8"))
    data.update(
        {
            "pack_api": 1,
            "numbered": {"memo": {"field": "memo_id", "prefix": "MEMO"}},
            "family": {"id": "notes", "title": "Notes", "repositories": True},
            "site": {"order": ["memo"]},
            "purposes": {"memo": "A short internal note."},
        }
    )
    data.update(manifest)
    (target / "pack.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    (target / "hooks.py").write_text(HOOKS, encoding="utf-8")
    return target


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "workspace").mkdir()
    _external_pack(tmp_path / "packs" / "memo")
    return tmp_path


def test_a_project_pack_declares_its_family_order_purpose_and_prefix(project):
    assert pack_for("memo", project).pack_api == 1
    assert families(project)["notes"].title == "Notes"
    assert family_of("memo", project).repositories is True
    assert "memo" in site_order(project)
    assert type_purpose("memo", project) == "A short internal note."
    assert record_prefixes(project)["MEMO"] == "memo"


def test_data_check_asks_the_pack_hook(project):
    assert known_columns("memo", project) == {"amount", "owner"}


def test_initiatives_resolve_the_pack_prefix_and_ask_its_registry(project):
    initiative = SimpleNamespace(root=project, members=[])
    assert known_record_ids(initiative, "memo") == {7}
    assert resolve_affects(initiative, "MEMO-0007") == (None, None)
    member, error = resolve_affects(initiative, "memo-0099")
    assert member is None
    assert error == "assumption affects unknown MEMO: memo-0099"


def test_a_new_draft_starts_from_the_pack_defaults(project):
    created = create_document_scaffold(project, "first", "memo")
    assert created[0].parent.name == "0001-first"
    assert created[0].read_text(encoding="utf-8").splitlines()[:6] == [
        "---",
        "title: 'Memo: first'",
        "doc_type: memo",
        "language: en",
        "template: modern",
        "subtitle: Internal note",
    ]


def test_an_import_starts_from_the_pack_scaffold(project, tmp_path):
    from docforge.importing import import_document

    source = tmp_path / "notes.md"
    source.write_text("# Quarterly budget\n\nThe text.\n", encoding="utf-8")
    import_document(source, "memo", project)
    note = next(project.glob("workspace/memo/*/imported-from.txt"))
    assert note.read_text(encoding="utf-8") == "Quarterly budget"


class FakeEntryPoint:
    name = "memo"
    value = "memo_pack:pack_directory"

    def __init__(self, directory: Path):
        self._directory = directory

    def load(self):
        return lambda: self._directory


def test_an_installed_pack_reaches_the_same_hooks(tmp_path, monkeypatch):
    directory = _external_pack(tmp_path / "vendor" / "memo")
    monkeypatch.setattr(
        "docforge.plugins.metadata.entry_points",
        lambda: {"docforge.packs": [FakeEntryPoint(directory)]},
    )
    assert pack_for("memo").source == "entry-point"
    assert known_columns("memo") == {"amount", "owner"}
    assert "notes" in families()
    assert record_prefixes()["MEMO"] == "memo"


def test_a_pack_for_a_newer_api_fails_with_both_versions(tmp_path):
    _external_pack(tmp_path / "packs" / "memo", pack_api=2)
    with pytest.raises(PackError, match="needs pack API 2; this DocForge reads pack API 1"):
        load_packs(tmp_path)


def test_a_declaration_may_only_name_the_pack_own_types(tmp_path):
    _external_pack(tmp_path / "packs" / "memo", site={"order": ["memo", "adr"]})
    with pytest.raises(PackError, match="site.order names doc types not in doc_types: adr"):
        load_packs(tmp_path)
