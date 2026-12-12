"""Markdown, Quarto and HTML exports (platform N R1–R3). All content is invented."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from docforge.api import build

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
TEMPLATES = ROOT / "templates"


def _copy(tmp_path: Path, source: Path) -> Path:
    target = tmp_path / source.name
    shutil.copytree(source, target)
    return target


@pytest.fixture
def adr(tmp_path):
    folder = _copy(tmp_path, FIXTURES / "exchange" / "orders-adr")
    result = build(folder, "md,qmd,html", template_dir=TEMPLATES)
    assert result.ok, result.problems
    return folder


@pytest.fixture
def deck(tmp_path):
    folder = _copy(tmp_path, FIXTURES / "decks" / "phase11")
    result = build(folder, "md,qmd,html", template_dir=TEMPLATES)
    assert result.ok, result.problems
    return folder


def _headings_spaced(text: str) -> bool:
    lines = text.splitlines()
    fenced = False
    for number, line in enumerate(lines):
        if line.startswith("```"):
            fenced = not fenced
        if fenced or not re.match(r"^#{1,6}\s", line):
            continue
        if number and lines[number - 1].strip():
            return False
        if number + 1 < len(lines) and lines[number + 1].strip():
            return False
    return True


def test_markdown_export_never_overwrites_the_draft(adr):
    source = (FIXTURES / "exchange" / "orders-adr" / "draft.md").read_text()
    assert (adr / "draft.md").read_text() == source
    assert (adr / "md" / "draft.md").is_file()


def test_markdown_has_its_figure_as_an_svg_file_with_alt_text_and_caption(adr):
    text = (adr / "md" / "draft.md").read_text()
    assert (adr / "md" / "draft_files" / "diagram-1.svg").read_text().startswith("<svg")
    assert "![The ordering app puts each order on a queue" in text
    assert "](draft_files/diagram-1.svg)" in text
    assert "Figure 1. Container diagram: Orders with a queue" in text
    assert "```diagram" not in text and "<!--" not in text


def test_markdown_keeps_only_the_portable_front_matter(adr):
    header = (adr / "md" / "draft.md").read_text().split("---")[1]
    assert 'title: "Use a queue between ordering and kitchen"' in header
    assert 'author: "Bakery platform team"' in header
    assert "template" not in header and "doc_type" not in header


def test_markdown_is_lint_clean(adr, deck):
    for folder in (adr, deck):
        text = (folder / "md" / "draft.md").read_text()
        assert _headings_spaced(text)
        assert "\n\n\n" not in text
        assert text.endswith("\n") and not text.endswith("\n\n")
        # No line made only of emphasis: linters read it as a fake heading.
        assert not re.search(r"^\*[^*\n]+\*$", text, re.MULTILINE)
        assert "| --- |" in (adr / "md" / "draft.md").read_text()


def test_quarto_figure_has_an_id_and_alt_text(adr):
    text = (adr / "qmd" / "draft.qmd").read_text()
    assert re.search(
        r'!\[Container diagram: Orders with a queue\]\(draft_files/diagram-1\.svg\)'
        r'\{#fig-orders-flow fig-alt="The ordering app puts each order on a queue',
        text,
    )
    assert 'lang: "en"' in text.split("---")[1]
    assert "::: {.panel-tabset" not in text
    assert "::: {.panel-tabset" not in (adr / "md" / "draft.md").read_text()
    assert "panel-tabset" not in (adr / "draft.html").read_text()


def test_a_deck_becomes_one_document_with_notes_under_each_slide(deck):
    text = (deck / "md" / "draft.md").read_text()
    assert "## 1 · Where we start" in text
    # GitHub folds the notes under the slide; an alert would only show on one line of its own.
    assert "<details>\n<summary>Speaker notes</summary>" in text and "[!NOTE]" not in text
    assert "<!-- layout" not in text and "Note:" not in text and "Kicker:" not in text
    assert "{.highlight" not in text
    quarto = (deck / "qmd" / "draft.qmd").read_text()
    assert '::: {.callout-note collapse="true" title="Speaker notes"}' in quarto
    assert "Kicker:" not in quarto


def test_html_is_one_self_contained_accessible_page(adr):
    page = (adr / "draft.html").read_text()
    assert page.startswith("<!doctype html>")
    assert '<html lang="en">' in page
    assert page.count("<svg") == 1 and 'role="img"' in page
    assert "<title>" in page and "<desc>" in page
    # Nothing loaded from outside the file.
    assert not re.search(r'(src|href)="(https?:)?//', page)
    assert "@import" not in page
    # No tool traces.
    assert "docforge" not in page.lower() and "generator" not in page.lower()
    levels = [int(level) for level in re.findall(r"<h([1-6])", page)]
    assert levels[0] == 1 and all(b - a <= 1 for a, b in zip(levels, levels[1:], strict=False))


def test_html_has_a_table_of_contents_above_three_headings(deck, adr):
    assert '<nav class="toc"' in (deck / "draft.html").read_text()
    assert '<nav class="toc"' in (adr / "draft.html").read_text()


def test_html_text_reaches_aa_in_both_themes(adr):
    from diagramforge.contrast import ratio

    page = (adr / "draft.html").read_text()
    light = dict(re.findall(r"--(\w+): (#[0-9A-Fa-f]{6});", page.split("@media")[0]))
    dark = dict(re.findall(r"--(\w+): (#[0-9A-Fa-f]{6});", page.split("@media")[1].split("}")[0]))
    for theme in (light, dark):
        for role in ("text", "muted", "heading", "accent"):
            assert ratio(theme[role], theme["canvas"]) >= 4.5, (role, theme)


def test_existing_formats_still_build(tmp_path):
    folder = _copy(tmp_path, FIXTURES / "exchange" / "orders-adr")
    result = build(folder, "txt,md", template_dir=TEMPLATES)
    assert result.ok
    assert (folder / "draft.txt").is_file()


def test_markdown_can_carry_mermaid_instead_of_or_beside_the_svg(tmp_path):
    for mode, svg, mermaid in (("mermaid", False, True), ("both", True, True)):
        folder = _copy(tmp_path / mode, FIXTURES / "exchange" / "orders-adr")
        assert build(folder, "md", template_dir=TEMPLATES, diagrams=mode).ok
        text = (folder / "md" / "draft.md").read_text()
        assert ("](draft_files/diagram-1.svg)" in text) == svg
        assert ("```mermaid\n" in text) == mermaid
        assert "Figure 1. Container diagram: Orders with a queue" in text


def test_no_notes_leaves_speaker_notes_out(tmp_path):
    folder = _copy(tmp_path, FIXTURES / "decks" / "phase11")
    assert build(folder, "md,html", template_dir=TEMPLATES, notes=False).ok
    assert "Speaker notes" not in (folder / "md" / "draft.md").read_text()
    assert "Notes</strong>" not in (folder / "draft.html").read_text()


def test_the_title_is_printed_once_in_each_export(adr, deck):
    title = "Use a queue between ordering and kitchen"
    assert (adr / "md" / "draft.md").read_text().count(f"# {title}") == 1
    assert f"# {title}" not in (adr / "qmd" / "draft.qmd").read_text()
    deck_title = "Parcel tracking platform: moving the event pipeline"
    md = (deck / "md" / "draft.md").read_text()
    assert md.count(f"# {deck_title}") == 1 and f"## {deck_title}" not in md
    assert f"# {deck_title}" not in (deck / "qmd" / "draft.qmd").read_text()
    assert (deck / "draft.html").read_text().count(f">{deck_title}</h") == 1


def test_markdown_table_captions_read_as_github_markdown():
    from docforge.renderers.text_exports import table_captions

    text = (
        "As @tbl-utility-tree shows.\n\n"
        "| Attribute | Scenario |\n| --- | --- |\n| Latency | p99 under 300 ms |\n\n"
        ": Utility tree {#tbl-utility-tree}\n\n"
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
        "Table: Table 9: Second one\n\n"
        "```text\n@tbl-utility-tree stays in code\n: not a caption\n```\n"
    )
    out = table_captions(text)
    assert "{#tbl" not in out and "\n: Utility" not in out
    assert '<a id="tbl-utility-tree"></a>**Table 1.** Utility tree\n\n| Attribute |' in out
    assert "**Table 2.** Second one\n\n| A | B |" in out
    assert out.startswith("As [Table 1](#tbl-utility-tree) shows.")
    assert "@tbl-utility-tree stays in code\n: not a caption" in out


def test_spanish_table_captions_say_tabla():
    from docforge.renderers.text_exports import table_captions

    out = table_captions("| A |\n| --- |\n| 1 |\n\n: Riesgos {#tbl-riesgos}\n", "es")
    assert '<a id="tbl-riesgos"></a>**Tabla 1.** Riesgos' in out
