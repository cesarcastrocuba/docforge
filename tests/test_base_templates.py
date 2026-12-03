"""Each base template has one copy, inside its pack, and its script rebuilds it exactly."""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PACKAGED = REPO / "src" / "docforge" / "packs"
BASES = {
    "proposal/base.docx": PACKAGED / "proposal" / "templates" / "proposal" / "base.docx",
    "presentation/base.pptx": PACKAGED / "presentation" / "templates" / "presentation" / "base.pptx",
}


def _load(script: str):
    spec = importlib.util.spec_from_file_location(script, REPO / "scripts" / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("relative", sorted(BASES))
def test_base_template_has_a_single_copy(relative):
    assert BASES[relative].is_file()
    # No second copy in a project template tree or beside the old profiles module.
    assert not (REPO / "templates" / relative).exists()
    assert not (REPO / "src" / "docforge" / "templates" / relative).exists()


def test_proposal_template_is_reproducible(tmp_path):
    output = _load("generate_proposal_template").create_base_docx(tmp_path / "base.docx")
    assert output.read_bytes() == BASES["proposal/base.docx"].read_bytes()


def test_presentation_template_is_reproducible(tmp_path):
    _load("generate_presentation_template").generate_base_presentation(tmp_path / "base.pptx")
    assert (tmp_path / "base.pptx").read_bytes() == BASES["presentation/base.pptx"].read_bytes()


def test_project_copy_overrides_the_packaged_one(tmp_path):
    from docforge.profiles import resolve_base_docx

    own = tmp_path / "templates" / "proposal" / "base.docx"
    own.parent.mkdir(parents=True)
    own.write_bytes(b"custom")
    assert resolve_base_docx("templates/proposal/base.docx", tmp_path) == own.resolve()
    assert resolve_base_docx("templates/proposal/base.docx", tmp_path / "elsewhere") == BASES[
        "proposal/base.docx"
    ].resolve()
