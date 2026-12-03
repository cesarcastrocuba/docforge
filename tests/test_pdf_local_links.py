"""A PDF never carries a link into the machine that built it.

An empty link ``[text](#)`` or a relative path was resolved by WeasyPrint
against the template folder and written as ``file:///home/...``: the local
path ended up in a document meant to be sent.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from docforge.renderers.pdf_renderer import without_local_links

ROOT = Path(__file__).resolve().parents[1]
ADR = ROOT / "examples" / "architecture" / "adr" / "0001-use-postgresql"


def test_only_external_links_and_anchors_keep_their_target():
    html = (
        '<a href="#">empty</a> <a href="../sad.md">relative</a> <a href="file:///etc">file</a> '
        '<a class="x" href="https://example.org">web</a> <a href="#decision">anchor</a> '
        "<a href='mailto:team@example.org'>mail</a>"
    )

    out = without_local_links(html)

    assert "<a>empty</a>" in out and "<a>relative</a>" in out and "<a>file</a>" in out
    assert 'href="https://example.org"' in out and 'href="#decision"' in out
    assert "href='mailto:team@example.org'" in out


def test_the_adr_example_pdf_has_no_local_path(tmp_path):
    from docforge.api import build

    project = tmp_path / "project"
    (project / "workspace").mkdir(parents=True)
    target = project / "adr"
    shutil.copytree(ADR, target)
    assert "](#)" in (target / "draft.md").read_text(encoding="utf-8")  # the case being fixed

    result = build(target, formats="pdf")

    assert result.ok
    pdf = (target / "draft.pdf").read_bytes()
    assert b"file:" not in pdf and b"file\\072" not in pdf
    assert str(Path.home()).encode() not in pdf
