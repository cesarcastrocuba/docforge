"""Column widths, landscape tables and page breaks of printed tables."""

from __future__ import annotations

import pytest
from lxml import html as lxml_html

from docforge.renderers.base import wants_list
from docforge.tables import (
    DENSE_CLASS,
    LONGEST_WORD,
    SMALL_TYPE,
    SPLIT_CLASS,
    TABLE_CLASS,
    column_shares,
    lay_out_tables,
)

PORTRAIT = 482.0
LANDSCAPE = 729.0
SENTENCE = "A person has to look at the change before it can reach the running service. "


def table(header, *rows, attributes: str = "") -> str:
    head = "".join(f"<th>{cell}</th>" for cell in header)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<table{attributes}><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def threats(rows: int = 6) -> str:
    header = ["ID", "Element", "STRIDE", "Threat", "Likelihood", "Impact", "Risk", "Mitigation",
              "Status", "Residual"]
    row = ["T-01", "Company proxy", "I", SENTENCE, "Medium", "High", "High", SENTENCE * 2,
           "Mitigated", "Medium"]
    return table(header, *[row] * rows)


def parsed(markup: str):
    return lxml_html.fragment_fromstring(markup, create_parent="div")


def test_the_width_goes_where_the_text_is():
    shares = column_shares(parsed(table(["Class", "Condition"], ["1", SENTENCE * 3]))[0], PORTRAIT)
    assert sum(shares) == pytest.approx(1)
    assert shares[0] < 0.2 < 0.8 < shares[1]


def test_every_column_keeps_its_longest_word():
    markup = table(["Name", "Text"], ["disableBypass", SENTENCE * 20])
    shares = column_shares(parsed(markup)[0], PORTRAIT)
    assert shares[0] * PORTRAIT > len("disableBypass") * 4.3


def test_an_endless_word_does_not_take_the_table():
    markup = table(["Address", "Text"], ["x" * 400, SENTENCE * 4])
    shares = column_shares(parsed(markup)[0], PORTRAIT)
    assert shares[0] >= LONGEST_WORD * 4.3 / PORTRAIT
    assert shares[1] > 0.15


def test_a_long_name_in_code_breaks_between_its_parts():
    name = "<code>ordering.attempts.review_threshold</code>"
    result = lay_out_tables(table(["Parameter", "Effect"], [name, SENTENCE * 3]), PORTRAIT)
    parts = [part.text for part in parsed(result).iter("span")]
    assert parts == ["ordering.", "attempts.", "review_", "threshold"]
    assert parsed(result).find(".//code").text_content() == "ordering.attempts.review_threshold"
    short = table(["Parameter", "Effect"], ["<code>order.id</code>", SENTENCE * 3])
    assert "<span" not in lay_out_tables(short, PORTRAIT)


def test_word_columns_fit_a_whole_name_in_code():
    name = "ordering.attempts.review_threshold"
    markup = table(["Parameter", "Effect"], [f"<code>{name}</code>", SENTENCE * 3])
    parts = column_shares(parsed(markup)[0], PORTRAIT)
    whole = column_shares(parsed(markup)[0], PORTRAIT, whole_names=True)
    assert whole[0] > parts[0]
    assert whole[0] * PORTRAIT > len(name) * 4.3


def test_merged_cells_are_left_alone():
    markup = '<table><tr><td colspan="2">a</td></tr><tr><td>b</td><td>c</td></tr></table>'
    assert column_shares(parsed(markup)[0], PORTRAIT) is None
    assert "colgroup" not in lay_out_tables(markup, PORTRAIT)


def test_a_table_that_fits_keeps_its_own_widths():
    markup = table(["A", "B"], ["one", "two"])
    assert "colgroup" not in lay_out_tables(markup, PORTRAIT)


def test_a_wrapping_table_gets_widths_after_its_caption():
    markup = table(["A", "B"], ["one", SENTENCE * 3]).replace("<table>", "<table><caption>C</caption>")
    result = parsed(lay_out_tables(markup, PORTRAIT))[0]
    assert [child.tag for child in result][:2] == ["caption", "colgroup"]
    assert TABLE_CLASS in result.get("class")
    assert SPLIT_CLASS not in result.get("class")


def test_a_long_table_may_be_split():
    markup = table(["A", "B"], *[["one", "two"]] * 40)
    assert SPLIT_CLASS in lay_out_tables(markup, PORTRAIT)


def test_a_table_too_wide_for_the_page_is_turned_with_its_heading():
    markup = "<p>Before.</p><h2>Threats</h2><p>The ratings use three levels.</p>" + threats()
    result = parsed(lay_out_tables(markup, PORTRAIT, LANDSCAPE))
    block = result.find("div")
    assert block.get("class") == "landscape-block"
    assert [child.tag for child in block] == ["h2", "p", "table"]
    assert DENSE_CLASS in block.find("table").get("class")
    # Without a landscape page, the table stays where it is.
    assert parsed(lay_out_tables(markup, PORTRAIT)).find("div") is None


def test_html_and_text_resolve_references_as_markdown_does():
    from types import SimpleNamespace

    from docforge.renderers.text_exports import numbered_html
    from docforge.renderers.txt_renderer import plain_body

    draft = (
        "# Flow {#sec-flow}\n\nSee @fig-dfd, @tbl-hosts, @sec-flow and @tbl-none.\n\n"
        "```diagram\ntype: steps\nid: fig-dfd\ntitle: Three steps\nitems:\n"
        "  - {label: Save}\n  - {label: Update}\n```\n\n"
        "| Host | Use |\n| --- | --- |\n| a | b |\n\n: Allowed hosts {#tbl-hosts}\n"
    )
    fm = SimpleNamespace(language="en", diagram_style=None, icon_theme=None)
    page = numbered_html(draft, fm)
    assert '<a href="#fig-dfd">Figure 1</a>' in page
    assert '<a href="#tbl-hosts">Table 1</a>' in page
    assert '<a href="#sec-flow">Flow</a>' in page
    assert "@tbl-none" in page  # a reference to nothing stays as written
    assert 'id="fig-dfd"' in page and 'id="tbl-hosts"' in page and 'id="sec-flow"' in page
    assert "<figcaption>Figure 1. " in page
    text = plain_body(draft, fm)
    assert "See Figure 1, Table 1, Flow and @tbl-none." in text
    assert "Table 1. Allowed hosts" in text and "{#" not in text


def test_word_page_numbers_start_after_every_list():
    from docforge.longdoc.models import CaptionItem, HeadingItem
    from docforge.renderers.docx_renderer import DocxRenderer

    heading = HeadingItem(level=1, title="1. Scope", number="1.", anchor="sec-scope")
    caption = CaptionItem("tbl-a", "tbl", "1", "Table 1", "Hosts", "tbl-a")
    entries = [(None, heading, None), (None, caption, None)]
    pages = [
        "Cover",
        "Table of Contents\n1. Scope",
        "List of Tables\nTable 1: Hosts",
        "Table 9: the list goes on",
        "1. Scope\nThe scope.",
        "Table 1: Hosts",
    ]
    renderer = DocxRenderer()
    start = renderer._first_body_page(pages, entries, False)
    assert start == 4
    assert renderer._find_toc_page(caption, pages, start) == 6


def test_the_threat_table_names_elements_as_the_diagram_does():
    from docforge.packs.security.threat_model import _dataflow_labels, threat_table

    draft = (
        "```diagram\ntype: dataflow\nid: fig-dfd\ntitle: Flow\nelements:\n"
        "  - {id: staff, kind: external, label: Employee, at: [0, 0]}\n"
        "  - {id: agent, kind: process, label: 1. Agent, at: [0, 1]}\n"
        "relations:\n  - {from: staff, to: agent, label: task}\n"
        "  - {from: agent, to: staff, label: result}\n```\n"
    )
    labels = _dataflow_labels(draft)
    assert labels == {"staff": "Employee", "agent": "1. Agent"}
    row = {"id": "T-01", "element": "agent", "stride": "T", "title": "x", "likelihood": "low",
           "impact": "low"}
    assert "| 1. Agent |" in threat_table([row], "en", labels)
    assert "| agent |" in threat_table([row], "en")


def test_a_short_table_whose_words_fit_is_not_turned():
    header = ["Baseline", *["Service with an owner and a risk tier"] * 6, "Eliminated"]
    markup = table(header, ["Shared runners", *[""] * 6, "Correctly eliminated"])
    assert parsed(lay_out_tables(markup, PORTRAIT, LANDSCAPE)).find("div") is None


def test_a_short_table_with_slightly_wide_words_gets_smaller_type():
    header = ["Baseline", *["Requirements"] * 5, "Impact", "Eliminated"]
    markup = table(header, ["Shared runners", *["Develop now"] * 6, "Correctly eliminated"])
    result = parsed(lay_out_tables(markup, PORTRAIT, LANDSCAPE))
    assert result.find("div") is None
    assert result.find("table").get("style") == f"font-size: {8 * SMALL_TYPE:.2f}pt"


def test_the_draft_decides_about_its_lists():
    assert wants_list(None, True) and wants_list(True, False)
    assert not wants_list(False, True) and not wants_list(None, False)


def _printed(folder, layout: str):
    """A document of a project whose profile asks for ``layout``: its PDF pages and Word file."""
    import docx
    import pypdf
    from support import builtin_templates

    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.docx_renderer import DocxRenderer
    from docforge.renderers.pdf_renderer import PdfRenderer

    (folder / "profiles").mkdir(parents=True)
    profile = "" if layout == "default" else f"table_layout: {layout}\n"
    (folder / "profiles" / "generic.yaml").write_text(
        profile + "section_numbering: true\n", encoding="utf-8"
    )
    (folder / "workspace").mkdir()
    rows = [[f"Column {letter}" for letter in "ABCDEFGHIJ"], ["---"] * 10]
    rows += [["Medium", SENTENCE] * 5] * 6
    wide = "\n".join(f"| {' | '.join(row)} |" for row in rows)
    two = f"| Class | Condition |\n| --- | --- |\n| 1 | {SENTENCE * 4} |"
    draft = folder / "workspace" / "draft.md"
    draft.write_text(
        "---\ntitle: Tables\ndoc_type: generic\nlanguage: en\n---\n\n"
        f"## Two\n\n{two}\n\n## Wide\n\n{wide}\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    for renderer, name in ((PdfRenderer(), "draft.pdf"), (DocxRenderer(), "draft.docx")):
        result = renderer.render(ir, folder / name, builtin_templates())
        assert result.success, result.error_message
    return pypdf.PdfReader(folder / "draft.pdf").pages, docx.Document(folder / "draft.docx")


def test_a_profile_may_leave_its_tables_as_the_template_sets_them(tmp_path):
    fitted, fitted_word = _printed(tmp_path / "a", "default")
    left, left_word = _printed(tmp_path / "b", "template")

    def turned(pages) -> int:
        return sum(page.mediabox.width > page.mediabox.height for page in pages)

    def widths(document) -> set:
        return {column.width for column in document.tables[0].columns}

    assert turned(fitted) and not turned(left)
    assert len(fitted_word.sections) > len(left_word.sections)
    assert (len(widths(fitted_word)), len(widths(left_word))) == (2, 1)


def test_an_unknown_table_layout_is_refused(tmp_path):
    from docforge.profiles import ProfileError, load_profiles

    (tmp_path / "profiles").mkdir()
    (tmp_path / "profiles" / "generic.yaml").write_text("table_layout: wide\n", encoding="utf-8")
    with pytest.raises(ProfileError, match="table_layout"):
        load_profiles(tmp_path)
