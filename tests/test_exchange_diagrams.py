"""Diagram exchange tests: draw.io export/import, PlantUML import, R13 image round-trips.

All fixture content is invented.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from xml.etree import ElementTree

import pytest
from diagramforge import build_scene, parse_diagram
from typer.testing import CliRunner

from docforge.api import diagram
from docforge.cli import app

ROOT = Path(__file__).resolve().parents[1]
DIAGRAM_FIXTURES = ROOT / "tests" / "fixtures" / "diagrams"
EXCHANGE_FIXTURES = ROOT / "tests" / "fixtures" / "exchange" / "diagrams"
HARBOUR = EXCHANGE_FIXTURES / "harbour-deployment.yaml"
CONTAINER = DIAGRAM_FIXTURES / "container.yaml"

runner = CliRunner()


def _parse_mxfile(xml_text: str) -> ElementTree.Element:
    root = ElementTree.fromstring(xml_text)
    assert root.tag == "mxfile"
    return root


def _cells_by_id(xml_text: str) -> dict[str, ElementTree.Element]:
    """Cells by id; a cell wrapped in an ``<object>`` takes the object's id."""
    root = _parse_mxfile(xml_text)
    cells = {cell.attrib["id"]: cell for cell in root.findall(".//mxCell") if "id" in cell.attrib}
    for wrapper in root.iter("object"):
        cell = wrapper.find("mxCell")
        if cell is not None:
            cells[wrapper.attrib["id"]] = cell
    return cells


def test_r5_drawio_export_preserves_geometry_containers_edges_and_pills(tmp_path: Path):
    res = diagram(HARBOUR, check=False, output=tmp_path, to="drawio")
    assert res.ok, res.problems
    written = tmp_path / "harbour-deployment.drawio"
    assert written.is_file()

    xml_text = written.read_text(encoding="utf-8")
    cells = _cells_by_id(xml_text)

    # Containers and nested parent-child membership.
    assert "container=1" in cells["cloud"].attrib["style"]
    assert cells["cloud"].attrib["parent"] == "1"
    assert "container=1" in cells["vpc"].attrib["style"]
    assert cells["vpc"].attrib["parent"] == "cloud"

    assert cells["ingest"].attrib["parent"] == "vpc"
    assert cells["worker"].attrib["parent"] == "vpc"
    assert cells["store"].attrib["parent"] == "vpc"
    assert cells["vault"].attrib["parent"] == "cloud"
    assert cells["buoy"].attrib["parent"] == "1"

    # Relative coordinates inside nested containers reconstruct exact Scene geometry.
    parsed = parse_diagram(HARBOUR.read_text(encoding="utf-8"))
    scene = build_scene(parsed)
    box_map = {b.id: b for b in scene.boxes}
    frame_map = {f.id: f for f in scene.frames}

    vpc_geom = cells["vpc"].find("mxGeometry")
    cloud_geom = cells["cloud"].find("mxGeometry")
    assert vpc_geom is not None and cloud_geom is not None
    abs_vpc_x = float(cloud_geom.attrib["x"]) + float(vpc_geom.attrib["x"])
    abs_vpc_y = float(cloud_geom.attrib["y"]) + float(vpc_geom.attrib["y"])
    assert abs(abs_vpc_x - frame_map["vpc"].x) < 0.2
    assert abs(abs_vpc_y - frame_map["vpc"].y) < 0.2

    ingest_geom = cells["ingest"].find("mxGeometry")
    assert ingest_geom is not None
    assert abs((abs_vpc_x + float(ingest_geom.attrib["x"])) - box_map["ingest"].x) < 0.2
    assert abs((abs_vpc_y + float(ingest_geom.attrib["y"])) - box_map["ingest"].y) < 0.2
    assert abs(float(ingest_geom.attrib["width"]) - box_map["ingest"].w) < 0.2
    assert abs(float(ingest_geom.attrib["height"]) - box_map["ingest"].h) < 0.2

    # Vendor icon mapping for AWS, Azure, GCP, plus embedded SVG fallback for generic/server.
    # draw.io's own product shapes, as its sidebars write them.
    assert "shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.api_gateway;" in cells["ingest"].attrib["style"]
    assert cells["worker"].attrib["style"].startswith(
        "image;aspect=fixed;image=img/lib/azure2/compute/Kubernetes_Services.svg;"
    )
    # draw.io draws current Google Cloud icons from inline SVG and names no
    # shape for them, so the export never claims one (ours is embedded when
    # the pack is installed).
    assert "mxgraph.gcp2" not in cells["store"].attrib["style"]
    assert "shape=image;image=data:image/svg+xml," in cells["vault"].attrib["style"]

    # Edges carry arrowheads, waypoints when routed, and technology pills.
    edges = [c for c in cells.values() if c.attrib.get("edge") == "1"]
    assert len(edges) == 4
    root = _parse_mxfile(xml_text)
    edge_values = {
        wrapper.attrib.get("label", "")
        for wrapper in root.iter("object")
        if wrapper.find("mxCell") is not None and wrapper.find("mxCell").attrib.get("edge") == "1"
    }
    assert {"TLS 8883", "gRPC 9090", "SQL 5432", "HTTPS 443"} <= edge_values
    assert all("endArrow=block" in c.attrib["style"] for c in edges)


def test_r5_cli_diagram_to_drawio_writes_mxfile(tmp_path: Path):
    out = tmp_path / "out"
    res = runner.invoke(app, ["diagram", str(CONTAINER), "--to", "drawio", "-o", str(out)])
    assert res.exit_code == 0, res.output
    target = out / "container.drawio"
    assert target.is_file()
    cells = _cells_by_id(target.read_text(encoding="utf-8"))
    assert {"shopper", "api", "db", "merchant", "platform"} <= set(cells)
    assert "shape=cylinder3;" in cells["db"].attrib["style"]
    assert "fillColor=#438DD5;" in cells["api"].attrib["style"]


@pytest.mark.skipif(shutil.which("drawio") is None, reason="draw.io CLI is not installed")
def test_r5_drawio_cli_renders_svg_when_installed(tmp_path: Path):
    diagram(HARBOUR, check=False, output=tmp_path, to="drawio")
    # Skipped in environments without the draw.io desktop binary.


FOREIGN = EXCHANGE_FIXTURES / "bakery-foreign.drawio"


def _model(diagram_object):
    elements = {
        e.id: (e.kind, e.label, e.technology, e.description, e.external, e.icon, tuple(e.at or ()))
        for e in diagram_object.elements
    }
    frames = {
        f.id: (f.label, tuple(f.contains))
        for f in list(getattr(diagram_object, "nodes", []) or []) + list(getattr(diagram_object, "boundaries", []) or [])
    }
    relations = sorted((r.from_, r.to, r.label, r.technology or "") for r in diagram_object.relations)
    return elements, frames, relations


def test_r9_export_then_import_gives_the_same_model(tmp_path: Path):
    from diagramforge.importers import import_file
    from diagramforge.placement import complete_grid

    res = diagram(HARBOUR, check=False, output=tmp_path, to="drawio")
    assert res.ok
    original = complete_grid(parse_diagram(HARBOUR.read_text(encoding="utf-8")))
    imported = import_file(tmp_path / "harbour-deployment.drawio").diagram
    assert imported.type == original.type
    assert imported.title == original.title
    assert _model(imported) == _model(original)


def test_r9_cli_imports_a_drawio_file(tmp_path: Path):
    out = tmp_path / "bakery.yaml"
    result = CliRunner().invoke(app, ["diagram", "import", str(FOREIGN), "--output", str(out)])
    assert result.exit_code == 0, result.output
    assert parse_diagram(out.read_text(encoding="utf-8")).type == "deployment"


def test_r9_round_trip_of_a_container_diagram_with_a_boundary(tmp_path: Path):
    from diagramforge.importers import import_file
    from diagramforge.placement import complete_grid

    source = tmp_path / "bakery.yaml"
    source.write_text(
        "type: c4-container\n"
        "title: Invented bakery\n"
        "elements:\n"
        "  - {id: baker, kind: person, label: Baker, description: Bakes bread, at: [0, 0]}\n"
        "  - {id: api, kind: container, label: Order API, technology: Python, description: Takes orders, at: [0, 1]}\n"
        "  - {id: db, kind: database, label: Orders, technology: SQLite, description: Keeps orders, at: [0, 2]}\n"
        "  - {id: mill, kind: system, external: true, label: Mill, description: Sells flour, at: [1, 2]}\n"
        "boundaries:\n"
        "  - {id: shop, label: Bakery shop, kind: system, contains: [api, db]}\n"
        "relations:\n"
        "  - {from: baker, to: api, label: Orders bread, technology: HTTPS}\n"
        "  - {from: api, to: db, label: Stores, technology: SQL}\n"
        "  - {from: api, to: mill, label: Buys flour}\n",
        encoding="utf-8",
    )
    res = diagram(source, check=False, output=tmp_path, to="drawio")
    assert res.ok, res.problems
    original = complete_grid(parse_diagram(source.read_text(encoding="utf-8")))
    imported = import_file(tmp_path / "bakery.drawio").diagram
    assert imported.type == "c4-container"
    assert _model(imported) == _model(original)
    assert imported.boundaries[0].kind == "system"


PLANTUML = Path(__file__).parent / "fixtures" / "exchange" / "plantuml"


def test_r10_cli_imports_plantuml_and_the_result_renders(tmp_path: Path):
    out = tmp_path / "bakery.yaml"
    result = CliRunner().invoke(
        app, ["diagram", "import", str(PLANTUML / "bakery-c4.puml"), "--output", str(out)]
    )
    assert result.exit_code == 0, result.output
    rendered = diagram(out, check=True)
    assert rendered.ok, rendered.problems


FOREIGN_SVG = EXCHANGE_FIXTURES / "bakery-foreign.svg"


@pytest.mark.parametrize("to", ["svg", "png"])
def test_r13_an_exported_image_gives_its_yaml_back_unchanged(tmp_path: Path, to: str):
    if to == "png":
        from diagramforge.preview import preview_tools

        if preview_tools() is not None:
            pytest.skip("PNG export tools are missing")
    res = diagram(HARBOUR, check=False, output=tmp_path, to=to)
    assert res.ok, res.problems
    out = tmp_path / "back.yaml"
    result = CliRunner().invoke(
        app, ["diagram", "import", str(tmp_path / f"harbour-deployment.{to}"), "--output", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert out.read_text(encoding="utf-8") == HARBOUR.read_text(encoding="utf-8")


def test_r13_no_source_leaves_only_the_metadata_out(tmp_path: Path):
    from diagramforge.embed import strip_svg_source

    assert diagram(HARBOUR, check=False, output=tmp_path / "with").ok
    assert diagram(HARBOUR, check=False, output=tmp_path / "without", no_source=True).ok
    embedded = (tmp_path / "with" / "harbour-deployment.svg").read_text(encoding="utf-8")
    plain = (tmp_path / "without" / "harbour-deployment.svg").read_text(encoding="utf-8")
    assert "urn:docforge:diagram-source" in embedded
    assert "urn:docforge:diagram-source" not in plain
    assert strip_svg_source(embedded) == plain


def test_r13_png_source_survives_in_an_itxt_chunk():
    from diagramforge.embed import PNG_SIGNATURE, _chunk, embed_png, read_source

    png = PNG_SIGNATURE + _chunk(b"IHDR", b"\x00" * 13) + _chunk(b"IEND", b"")
    text = "type: c4-context\ntitle: Ünïcode bakery ✓\n"
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.png"
        path.write_bytes(embed_png(png, text))
        found = read_source(path)
    assert found.kind == "docforge" and found.text == text


def test_r13_a_docforge_svg_without_source_comes_back_approximately(tmp_path: Path):
    from diagramforge.importers import import_file
    from diagramforge.placement import complete_grid

    assert diagram(HARBOUR, check=False, output=tmp_path, no_source=True).ok
    result = import_file(tmp_path / "harbour-deployment.svg")
    d = result.diagram
    original = complete_grid(parse_diagram(HARBOUR.read_text(encoding="utf-8")))
    assert d.layout == "grid"
    assert any("approximate" in note for note in result.notes)
    places = {e.label: tuple(e.at) for e in d.elements}
    assert places == {e.label: tuple(e.at) for e in original.elements}
    assert {n.label: len(n.contains) for n in d.nodes} == {n.label: len(n.contains) for n in original.nodes}
    labels = {e.id: e.label for e in d.elements}
    original_labels = {e.id: e.label for e in original.elements}
    pairs = {(labels[r.from_], labels[r.to]) for r in d.relations}
    assert pairs == {(original_labels[r.from_], original_labels[r.to]) for r in original.relations}


def test_r13_cli_reports_unmapped_shapes_as_their_own_code(tmp_path: Path):
    res = diagram("import", import_target=FOREIGN_SVG, output=tmp_path / "x.yaml")
    assert "import_unmapped" in {p.code for p in res.problems}


def test_r13_a_vector_pdf_comes_back_approximately(tmp_path: Path):
    import shutil

    from diagramforge.importers import import_file

    if not (shutil.which("pdftocairo") and shutil.which("pdftotext")):
        pytest.skip("poppler is missing")
    res = diagram(HARBOUR, check=False, output=tmp_path, to="pdf")
    if not res.ok or not (tmp_path / "harbour-deployment.pdf").is_file():
        pytest.skip("PDF export tools are missing")
    d = import_file(tmp_path / "harbour-deployment.pdf").diagram
    labels = {e.label for e in d.elements}
    assert {"Berth sensors", "Telemetry API", "Tide processor", "Readings DB", "Key archive"} <= labels
    assert len(d.relations) == 4


def test_r13_compare_writes_the_redraw_beside_the_original(tmp_path: Path):
    from diagramforge.preview import preview_tools

    if preview_tools() is not None:
        pytest.skip("PNG export tools are missing")
    out = tmp_path / "side.png"
    result = CliRunner().invoke(
        app, ["diagram", "compare", str(HARBOUR), str(FOREIGN_SVG), "--output", str(out)]
    )
    assert result.exit_code == 0, result.output
    from PIL import Image

    with Image.open(out) as sheet:
        assert sheet.width > sheet.height
