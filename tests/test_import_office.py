"""R8: Word, HTML and PowerPoint as DocForge drafts."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from docx.oxml import parse_xml
from docx.shared import Inches
from pptx import Presentation
from pptx.util import Inches as PptInches

from docforge import api
from test_import_markdown import PNG, project  # noqa: F401  (fixture)

W_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(path: Path, image: Path) -> Path:
    document = Document()
    document.core_properties.title = ""
    document.add_paragraph("Invented bakery platform", style="Title")
    document.add_heading("Introduction and Goals", level=1)
    paragraph = document.add_paragraph("The bakery takes ")
    paragraph.add_run("orders").bold = True
    paragraph.add_run(" online.")
    # A tracked insertion and a deletion, as Word writes them.
    paragraph._p.append(parse_xml(f'<w:ins {W_NS} w:id="1" w:author="A"><w:r><w:t xml:space="preserve"> Daily.</w:t></w:r></w:ins>'))
    paragraph._p.append(parse_xml(f'<w:del {W_NS} w:id="2" w:author="A"><w:r><w:delText>Weekly.</w:delText></w:r></w:del>'))
    document.add_paragraph("Bread", style="List Bullet")
    document.add_paragraph("Cakes", style="List Bullet")
    document.add_paragraph("First step", style="List Number")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Goal", "Measure"
    table.cell(1, 0).text, table.cell(1, 1).text = "Fresh bread", "Before 7:00"
    document.add_heading("Constraints", level=1)
    document.add_picture(str(image), width=Inches(1))
    comment_target = document.add_paragraph("Ovens close at 22:00.")
    document.add_comment(comment_target.runs, text="Check the hour", author="A")
    document.save(path)
    return path


def test_a_word_sad_keeps_its_structure(project: Path, tmp_path: Path):  # noqa: F811
    (tmp_path / "oven.png").write_bytes(PNG)
    source = make_docx(tmp_path / "bakery-sad.docx", tmp_path / "oven.png")
    res = api.import_document(source, doc_type="sad")
    assert res.ok, res.problems
    draft = project / res.data["draft"]
    text = draft.read_text(encoding="utf-8")
    assert "title: Invented bakery platform" in text
    assert "# Introduction and Goals" in text
    assert "The bakery takes **orders** online. Daily." in text
    assert "Weekly" not in text
    assert "- Bread\n- Cakes" in text and "1. First step" in text
    assert "| Fresh bread | Before 7:00 |" in text
    assert "![](draft_files/image1.png)" in text
    assert (draft.parent / "draft_files" / "image1.png").read_bytes() == PNG
    notes = {p.code: p.message for p in res.problems}
    assert notes["import_tracked_changes"].startswith("1 insertion(s) kept and 1 deletion(s) dropped")
    assert notes["import_comments"] == "1 comment(s) dropped"
    assert "Check the hour" not in text
    # arc42 sections the document lacks are added to fill, not invented.
    assert "Context and Scope" in " ".join(res.data["added_sections"])


HTML = """<!doctype html><html><head><title>Invented wiki: bakery</title>
<style>body{color:red}</style><script>alert(1)</script></head>
<body><nav><a href="/">Home</a></nav>
<main>
<h1>Bakery ovens</h1>
<p>Ovens run <strong>two</strong> shifts. See <a href="https://example.com/ovens">the guide</a>.</p>
<ul><li>Morning</li><li>Evening<ul><li>Late</li></ul></li></ul>
<table><tr><th>Oven</th><th>Hours</th></tr><tr><td>North</td><td>6-14</td></tr></table>
<pre><code>start --oven north</code></pre>
<img src="oven.png" alt="North oven"><img src="https://example.com/x.png" alt="remote">
<img src="../outside.png" alt="outside">
</main><footer>Invented footer</footer></body></html>"""


def test_an_html_page_gives_its_main_content(project: Path, tmp_path: Path):  # noqa: F811
    (tmp_path / "page").mkdir()
    (tmp_path / "page" / "oven.png").write_bytes(PNG)
    (tmp_path / "outside.png").write_bytes(PNG)
    source = tmp_path / "page" / "ovens.html"
    source.write_text(HTML, encoding="utf-8")
    res = api.import_document(source, doc_type="generic")
    text = (project / res.data["draft"]).read_text(encoding="utf-8")
    assert "title: 'Invented wiki: bakery'" in text or 'title: "Invented wiki: bakery"' in text
    assert "# Bakery ovens" in text
    assert "Ovens run **two** shifts. See [the guide](https://example.com/ovens)." in text
    assert "- Morning\n- Evening\n  - Late" in text
    assert "| North | 6-14 |" in text
    assert "```\nstart --oven north\n```" in text
    assert "![North oven](draft_files/oven.png)" in text
    for absent in ("alert(1)", "color:red", "Home", "Invented footer"):
        assert absent not in text
    codes = [p.code for p in res.problems]
    assert "import_remote_image" in codes and "import_missing_image" in codes  # outside its folder


def make_pptx(path: Path, image: Path) -> Path:
    deck = Presentation()
    title = deck.slides.add_slide(deck.slide_layouts[0])
    title.shapes.title.text = "Invented bakery review"
    title.placeholders[1].text = "Ovens and orders"
    section = deck.slides.add_slide(deck.slide_layouts[2])
    section.shapes.title.text = "Part one"
    content = deck.slides.add_slide(deck.slide_layouts[1])
    content.shapes.title.text = "Orders double at weekends"
    body = content.placeholders[1].text_frame
    body.text = "Saturday peak"
    sub = body.add_paragraph()
    sub.text = "Mostly bread"
    sub.level = 1
    content.notes_slide.notes_text_frame.text = "Say where the numbers come from."
    picture = deck.slides.add_slide(deck.slide_layouts[5])
    picture.shapes.title.text = "The north oven"
    picture.shapes.add_picture(str(image), PptInches(1), PptInches(2))
    rows = picture.shapes.add_table(2, 2, PptInches(4), PptInches(2), PptInches(3), PptInches(1)).table
    rows.cell(0, 0).text, rows.cell(0, 1).text = "Oven", "Hours"
    rows.cell(1, 0).text, rows.cell(1, 1).text = "North", "6-14"
    deck.save(path)
    return path


def test_a_powerpoint_deck_becomes_a_deck_draft(project: Path, tmp_path: Path):  # noqa: F811
    (tmp_path / "oven.png").write_bytes(PNG)
    source = make_pptx(tmp_path / "review.pptx", tmp_path / "oven.png")
    res = api.import_document(source, doc_type="presentation")
    assert res.ok, res.problems
    text = (project / res.data["draft"]).read_text(encoding="utf-8")
    body = text.split("---\n", 2)[2]
    slides = body.split("\n---\n")
    assert len(slides) == 4
    assert "<!-- layout: title -->\n\n# Invented bakery review" in slides[0]
    assert "Ovens and orders" in slides[0]
    assert "<!-- layout: section -->" in slides[1]
    assert "- Saturday peak\n  - Mostly bread" in slides[2]
    assert "Note:\nSay where the numbers come from." in slides[2]
    assert "![Picture" in slides[3] and "draft_files/slide-4.png" in slides[3]
    assert "| North | 6-14 |" in slides[3]


def test_a_powerpoint_file_needs_the_presentation_type(project: Path, tmp_path: Path):  # noqa: F811
    (tmp_path / "oven.png").write_bytes(PNG)
    source = make_pptx(tmp_path / "review.pptx", tmp_path / "oven.png")
    with pytest.raises(api.DocforgeError, match="--type presentation"):
        api.import_document(source, doc_type="adr")
