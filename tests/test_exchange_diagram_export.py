"""Diagram exports: --to svg|png|pdf|mermaid and the Mermaid exporter (platform N R4, R6).

All content is invented.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from diagramforge.mermaid_export import HEADER

from docforge.api import diagram

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "diagrams"
C4 = FIXTURES / "phase16" / "r1-c4.yaml"


@pytest.mark.parametrize("target, suffix, magic", [
    ("svg", ".svg", b"<svg"),
    ("pdf", ".pdf", b"%PDF"),
    ("png", ".png", b"\x89PNG"),
    ("mermaid", ".mmd", HEADER.encode()),
])
def test_diagram_to_writes_each_format(tmp_path, target, suffix, magic):
    if target in ("pdf", "png") and shutil.which("pdftoppm") is None:
        pytest.skip("Poppler is not installed")
    result = diagram(C4, check=False, output=tmp_path, to=target)
    written = tmp_path / f"r1-c4{suffix}"
    assert written.read_bytes().startswith(magic)
    lossy = [p for p in result.problems if p.code == "diagram_export_lossy"]
    assert bool(lossy) == (target == "mermaid")


def test_png_width_is_honoured(tmp_path):
    if shutil.which("pdftoppm") is None:
        pytest.skip("Poppler is not installed")
    diagram(C4, check=False, output=tmp_path, to="png", width=800)
    header = (tmp_path / "r1-c4.png").read_bytes()[16:24]
    assert int.from_bytes(header[:4], "big") == 800


def test_unknown_format_is_refused(tmp_path):
    from docforge.api import DocforgeError

    with pytest.raises(DocforgeError):
        diagram(C4, check=False, output=tmp_path, to="gif")


def test_a_figure_pdf_is_reproducible_and_carries_no_tool_name(tmp_path):
    if shutil.which("pdftoppm") is None:
        pytest.skip("Poppler is not installed")
    from pypdf import PdfReader

    diagram(C4, check=False, output=tmp_path / "a", to="pdf")
    diagram(C4, check=False, output=tmp_path / "b", to="pdf")
    first = (tmp_path / "a" / "r1-c4.pdf").read_bytes()
    assert first == (tmp_path / "b" / "r1-c4.pdf").read_bytes()
    metadata = PdfReader(tmp_path / "a" / "r1-c4.pdf").metadata
    assert "/Producer" not in metadata and "/Creator" not in metadata
    assert b"WeasyPrint" not in first
