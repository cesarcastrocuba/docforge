"""validate names the draft file line of a diagram, not the body line."""

from __future__ import annotations

from types import SimpleNamespace

from docforge.diagrams.model import find_diagram_blocks
from docforge.validate.checker import _draft_lines

BLOCK = "```diagram\ntype: c4-container\nelements:\n  - {id: a, kind: container, label: A, at: [0, 0]}\n```\n"


def test_the_line_is_the_one_in_the_draft_file(tmp_path):
    draft = tmp_path / "draft.md"
    front = "---\ntitle: T\nlanguage: en\n---\n"
    draft.write_text(front + "\n# T\n\n<!-- adr-index -->\n\n" + BLOCK, encoding="utf-8")
    # The body the checker sees: the marker expanded to a three-line table.
    body = "\n# T\n\n| a |\n|---|\n| b |\n\n" + BLOCK
    blocks = find_diagram_blocks(body)
    ir = SimpleNamespace(source_file=draft, body_line_offset=4)
    lines = _draft_lines(ir, blocks)
    expected = draft.read_text(encoding="utf-8").splitlines().index("```diagram") + 1
    assert lines[0] == expected
    assert blocks[0].line != expected


def test_without_a_file_the_body_line_gets_the_frontmatter_offset():
    blocks = find_diagram_blocks("\n" + BLOCK)
    ir = SimpleNamespace(source_file=None, body_line_offset=4)
    assert _draft_lines(ir, blocks) == {0: blocks[0].line + 4}
