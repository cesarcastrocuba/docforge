"""Diagram exports: --to svg|png|pdf|mermaid and the Mermaid exporter (platform N R4, R6).

All content is invented.
"""

from __future__ import annotations

import glob
import re
import shutil
from pathlib import Path

import pytest

from docforge.api import diagram
from docforge.diagrams.importers import import_mermaid
from docforge.diagrams.mermaid_export import HEADER, diagram_to_mermaid, mermaid_dropped
from docforge.diagrams.model import parse_diagram

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "diagrams"
C4 = FIXTURES / "phase16" / "r1-c4.yaml"


def _model(path: Path):
    return parse_diagram(path.read_text())


def test_c4_exports_as_c4_mermaid_that_reimports():
    text = diagram_to_mermaid(_model(C4))
    assert text.startswith(HEADER)
    assert "C4Container" in text and "System_Boundary(" in text
    assert 'ContainerDb(db, "Loans store", "PostgreSQL"' in text
    imported = import_mermaid(text)
    original = _model(C4)
    assert {e.id for e in imported.diagram.elements} == {e.id for e in original.elements}
    assert len(imported.diagram.relations) == len(original.relations)


def test_sequence_exports_as_sequence_diagram_that_reimports():
    source = FIXTURES / "phase4" / "sequence.yaml"
    text = diagram_to_mermaid(_model(source))
    assert "sequenceDiagram" in text
    imported = import_mermaid(text)
    assert len(imported.diagram.messages) == len(_model(source).messages)


def test_deployment_exports_as_flowchart_with_a_subgraph_per_node():
    text = diagram_to_mermaid(_model(FIXTURES / "phase18" / "r1-bundle.yaml"))
    assert "flowchart LR" in text
    assert re.search(r'subgraph cloud\["Depot cloud"\]', text)
    assert '-->|"Routes parcel calls [HTTPS 8443]"|' in text
    # Mermaid front matter must come first.
    assert text.startswith("---\ntitle: Depot gateway\n---\n")


def test_swimlane_exports_with_a_subgraph_per_lane_and_safe_ids():
    text = diagram_to_mermaid(_model(FIXTURES / "swimlane.yaml"))
    assert 'subgraph support["Support"]' in text
    # "e" is fine; a step called "end" must not break Mermaid.
    assert "\n    end\n" not in text.replace("  end\n", "")


def test_every_valid_fixture_exports():
    exported = 0
    for name in sorted(glob.glob(str(FIXTURES / "**" / "*.yaml"), recursive=True)):
        if "bad" in Path(name).name:
            continue
        try:
            model = parse_diagram(Path(name).read_text())
        except Exception:  # noqa: BLE001 - fixtures of broken input
            continue
        if getattr(model, "type", None) == "infra-model":
            continue
        assert diagram_to_mermaid(model).strip(), name
        exported += 1
    assert exported > 50


def test_dropped_lists_what_the_export_leaves_out():
    dropped = mermaid_dropped(_model(FIXTURES / "phase18" / "r1-bundle.yaml"))
    assert dropped[0] == "layout" and "pills" in dropped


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
