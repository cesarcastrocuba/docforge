"""The deck viewer: ``docforge build --formats viewer`` (DesignForge viewer, DF-DEC-007)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pypdf
import pytest
from designforge import viewer
from support import builtin_templates

from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.registry import RendererRegistry
from docforge.renderers.viewer_renderer import (
    ViewerRenderer,
    deck_items,
    viewer_manifest,
)

TEMPLATES = builtin_templates()
REPO_ROOT = Path(__file__).resolve().parents[1]
DECK = (
    "---\n"
    "title: 'Viewer review'\n"
    "doc_type: 'presentation'\n"
    "language: 'en'\n"
    "template: 'modern'\n"
    "---\n\n"
    "<!-- layout: title -->\n"
    "# Viewer review\n\n"
    "A deck in the browser\n\n"
    "---\n\n"
    "## The browser shows the PowerPoint slides\n\n"
    "- Pictures come from the PDF of the same PPTX\n"
    "- Words come from the draft\n\n"
    "Note: Say why the pictures and the words agree.\n\n"
    "---\n\n"
    "<!-- layout: closing -->\n"
    "# Questions\n"
)
NEEDS_TOOLS = pytest.mark.skipif(
    shutil.which("soffice") is None or shutil.which("pdftoppm") is None,
    reason="LibreOffice and poppler are required to draw the slides",
)


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "project"
    for name in ("workspace", "published", "resources"):
        (root / name).mkdir(parents=True)
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    return root


def place(project: Path, text: str, kind: str = "presentation") -> Path:
    directory = project / "workspace" / kind / "sample"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(text, encoding="utf-8")
    return draft


def test_viewer_is_a_builtin_format():
    assert "viewer" in RendererRegistry(load_plugins=False).supported_formats()


def test_deck_items_carry_titles_words_and_notes(project: Path):
    ir = parse_draft_markdown(place(project, DECK), root=project)
    items = deck_items(ir)
    assert len(items) == 3
    second = items[1]
    assert second["title"] == "The browser shows the PowerPoint slides"
    assert "Pictures come from the PDF of the same PPTX" in second["text"]
    assert second["notes"] == "Say why the pictures and the words agree."


def test_manifest_is_valid_and_points_at_the_pictures(project: Path, tmp_path: Path):
    ir = parse_draft_markdown(place(project, DECK), root=project)
    out = tmp_path / "draft.viewer"
    pictures = []
    for number in (1, 2, 3):
        picture = out / "slides" / f"slide-0{number}.png"
        picture.parent.mkdir(parents=True, exist_ok=True)
        # A PNG header is all the manifest reads: 1600 x 900.
        picture.write_bytes(
            b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (1600).to_bytes(4, "big") + (900).to_bytes(4, "big")
        )
        pictures.append(picture)
    manifest = viewer_manifest(
        ir, pictures, out, [{"href": "../draft.pdf", "format": "pdf", "label": "PDF"}]
    )
    assert viewer.manifest_problems(manifest) == []
    assert manifest["aspect"] == "16:9"
    assert [item["image"] for item in manifest["items"]] == [
        "slides/slide-01.png",
        "slides/slide-02.png",
        "slides/slide-03.png",
    ]
    assert manifest["items"][1]["notes"] == "Say why the pictures and the words agree."


NEEDS_POPPLER = pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="poppler draws the pages")


@NEEDS_POPPLER
def test_a_document_that_is_not_a_deck_is_shown_page_by_page(tmp_path: Path):
    adr = REPO_ROOT / "examples" / "architecture" / "adr" / "0001-use-postgresql" / "draft.md"
    ir = parse_draft_markdown(adr, root=REPO_ROOT)
    pdf = tmp_path / "draft.pdf"
    from docforge.renderers.pdf_renderer import PdfRenderer

    assert PdfRenderer().render(ir, pdf, REPO_ROOT / "templates").success
    renderer = ViewerRenderer()
    renderer.source_pdf = pdf
    result = renderer.render(ir, tmp_path / "draft.viewer", REPO_ROOT / "templates")
    assert result.success, result.error_message
    folder = tmp_path / "draft.viewer"
    manifest = json.loads((folder / "viewer.json").read_text(encoding="utf-8"))
    assert viewer.manifest_problems(manifest) == []
    assert manifest["mode"] == "pages"
    pages = len(pypdf.PdfReader(str(pdf)).pages)
    assert result.page_count == len(manifest["items"]) == pages
    first = manifest["items"][0]
    assert first["image"] == "pages/page-01.png" and (folder / first["image"]).is_file()
    assert first["title"] == "Page 1"
    assert "PostgreSQL" in first["text"]
    assert [d["format"] for d in manifest["downloads"]] == ["pdf"]


@NEEDS_TOOLS
def test_build_writes_one_picture_per_pdf_page(project: Path):
    from docforge import api

    draft = place(project, DECK)
    # The viewer is listed first: the registry still builds it after the PDF.
    built = api.build(draft.parent, formats=["viewer", "pptx", "pdf"])
    assert built.ok, built.problems
    folder = draft.parent / "draft.viewer"
    pages = len(pypdf.PdfReader(str(draft.parent / "draft.pdf")).pages)
    manifest = json.loads((folder / "viewer.json").read_text(encoding="utf-8"))
    assert viewer.manifest_problems(manifest) == []
    assert len(manifest["items"]) == pages == 3
    for item in manifest["items"]:
        assert (folder / item["image"]).is_file()
    assert [d["format"] for d in manifest["downloads"]] == ["pptx", "pdf"]
    page = (folder / "index.html").read_text(encoding="utf-8")
    assert "site-viewer" in page and "viewer.js" in page
