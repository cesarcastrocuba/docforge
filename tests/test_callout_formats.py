"""Callouts in every output format: HTML/PDF, Word, PowerPoint and the text exports."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.callouts import expand_callouts, to_quarto
from docforge.cli import app
from docforge.design import callout_css
from docforge.design.handbook import CALLOUT_KINDS, callout_tokens
from docforge.renderers.base import markdown_to_html

runner = CliRunner()

BODY = textwrap.dedent(
    """\
    # Six kinds

    > [!NOTE]
    > Context for the reader.

    > [!TIP] Faster builds
    > Build one folder at a time.
    >
    > - first
    > - second

    > [!IMPORTANT]
    > Do not miss this.

    > [!WARNING]
    > This step can go wrong.

    > [!CAUTION]
    > This step can lose data.

    > [!REVIEW]
    > Who owns this?

    > A plain quote stays a quote.
    """
)

DOCUMENT = (
    '---\ntitle: "Callouts"\ndoc_type: "generic"\ntemplate: "modern"\nlanguage: "en"\n'
    'date: "2026-12-04"\n---\n\n' + BODY
)

DECK = textwrap.dedent(
    """\
    ---
    title: "Callouts on slides"
    author: "DocForge"
    doc_type: "presentation"
    language: "en"
    template: "modern"
    date: "2026-12-04"
    ---

    <!-- layout: title -->
    # Callouts on slides

    ---

    <!-- layout: content -->
    # A callout reads as part of the slide's text

    The evening job sends each shop its list.

    > [!WARNING]
    > The job had no time limit,
    > so nobody was alerted.

    ---

    <!-- layout: closing -->
    # Questions
    """
)


def _hex(value: str) -> str:
    return value.lstrip("#").upper()


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "workspace").mkdir()
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _draft(project: Path, name: str, text: str) -> Path:
    folder = project / "workspace" / name
    folder.mkdir(parents=True)
    (folder / "draft.md").write_text(text, encoding="utf-8")
    return folder


def test_each_kind_becomes_a_titled_blockquote_and_a_plain_quote_stays():
    html = markdown_to_html(BODY)
    for kind in CALLOUT_KINDS:
        assert f'<blockquote class="callout callout-{kind}">' in html
    assert '<p class="callout-title">Faster builds</p>' in html
    assert '<p class="callout-title">Review</p>' in html
    assert "<li>second</li>" in html
    assert "<blockquote>\n<p>A plain quote stays a quote.</p>" in html
    assert "[!" not in html


def test_markers_inside_code_fences_and_unknown_kinds_are_left_alone():
    text = "```\n> [!NOTE]\n```\n\n> [!DANGER]\n> stays a quote\n"
    assert expand_callouts(text) == text


def test_the_print_sheet_has_every_kind_in_its_token_colours():
    css = callout_css()
    for kind, colours in callout_tokens().items():
        assert f"blockquote.callout-{kind} {{ border-left-color: {colours['accent']['print']}; " in css
        assert colours["tint"]["print"] in css


def test_quarto_export_uses_quarto_callouts_and_the_review_class():
    qmd = to_quarto(BODY)
    assert '::: {.callout-tip title="Faster builds"}' in qmd
    assert '::: {.callout-caution title="Caution"}' in qmd
    assert '::: {.callout-note .review title="Review"}' in qmd
    assert "> A plain quote stays a quote." in qmd


def test_word_boxes_each_callout_in_its_colours(project):
    from docx import Document
    from docx.oxml.ns import qn

    folder = _draft(project, "callouts", DOCUMENT)
    result = runner.invoke(app, ["build", str(folder), "--formats", "docx"])
    assert result.exit_code == 0, result.output
    document = Document(str(folder / "draft.docx"))
    fills = {
        shade.get(qn("w:fill")).upper()
        for paragraph in document.paragraphs
        for shade in paragraph._p.iter(qn("w:shd"))
    }
    lefts = {
        left.get(qn("w:color")).upper()
        for paragraph in document.paragraphs
        for left in paragraph._p.iter(qn("w:left"))
        if left.get(qn("w:color"))
    }
    for colours in callout_tokens().values():
        assert _hex(colours["tint"]["print"]) in fills
        assert _hex(colours["accent"]["print"]) in lefts
    title = next(p for p in document.paragraphs if p.text == "Faster builds")
    assert title.runs[0].font.bold
    assert str(title.runs[0].font.color.rgb) == _hex(callout_tokens()["tip"]["accent"]["print"])


def test_a_deck_callout_opens_with_its_title_in_the_accent(project):
    from pptx import Presentation

    folder = _draft(project, "deck", DECK)
    result = runner.invoke(app, ["build", str(folder), "--formats", "pptx"])
    assert result.exit_code == 0, result.output
    deck = Presentation(str(folder / "draft.pptx"))
    runs = [
        run
        for shape in deck.slides[1].shapes
        if shape.has_text_frame
        for paragraph in shape.text_frame.paragraphs
        for run in paragraph.runs
    ]
    title = next(run for run in runs if run.text == "Warning")
    assert title.font.bold
    assert str(title.font.color.rgb) == _hex(callout_tokens()["warning"]["accent"]["print"])
    text = " ".join(run.text for run in runs)
    assert "The job had no time limit, so nobody was alerted." in text and "[!" not in text


def test_validate_warns_about_an_unknown_marker(project):
    folder = _draft(project, "unknown", DOCUMENT.replace("[!NOTE]", "[!DANGER]"))
    runner.invoke(app, ["build", str(folder), "--formats", "html"])
    result = runner.invoke(app, ["validate", str(folder), "--json"])
    assert "callout_unknown" in result.output and "DANGER" in result.output
