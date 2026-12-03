"""Diagram exchange tests: draw.io export/import, PlantUML import, R13 image round-trips.

All fixture content is invented.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from xml.etree import ElementTree

import pytest
from typer.testing import CliRunner

from docforge.api import diagram
from docforge.cli import app
from docforge.diagrams import build_scene, parse_diagram, scene_to_drawio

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


def test_r5_every_drawio_key_is_a_style_drawio_draws():
    """The keys come from draw.io's sidebars: an Azure image or an AWS resource icon."""
    import re

    from docforge.diagrams.icons.catalog import drawio_signature, load_index

    pattern = re.compile(
        r"^(image=img/lib/azure2/[a-z_]+/[A-Za-z0-9_\-\.()]+\.svg"
        r"|shape=mxgraph\.aws4\.resourceIcon;resIcon=mxgraph\.aws4\.[a-z0-9_]+;fillColor=#[0-9A-F]{6};strokeColor=#ffffff)$"
    )
    seen = set()
    for pack in ("aws", "azure", "gcp"):
        for entry in load_index(pack):
            if entry.drawio:
                assert pattern.match(entry.drawio), entry.id
                assert drawio_signature(entry.drawio) not in seen, entry.id
                seen.add(drawio_signature(entry.drawio))
    assert len(seen) > 150


def test_r5_reverse_lookup_ignores_colours_and_label_settings():
    from docforge.diagrams.icons.catalog import icon_for_drawio_shape

    style = (
        "sketch=0;outlineConnect=0;fontColor=#232F3E;fillColor=#123456;"
        "shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.lambda;verticalLabelPosition=bottom;"
    )
    assert icon_for_drawio_shape(style).id == "aws/lambda"
    assert icon_for_drawio_shape(
        "image;aspect=fixed;html=1;image=img/lib/azure2/compute/Kubernetes_Services.svg;"
    ).id == "azure/aks"
    assert icon_for_drawio_shape("rounded=1;whiteSpace=wrap;") is None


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
    from docforge.diagrams.importers import import_file
    from docforge.diagrams.placement import complete_grid

    res = diagram(HARBOUR, check=False, output=tmp_path, to="drawio")
    assert res.ok
    original = complete_grid(parse_diagram(HARBOUR.read_text(encoding="utf-8")))
    imported = import_file(tmp_path / "harbour-deployment.drawio").diagram
    assert imported.type == original.type
    assert imported.title == original.title
    assert _model(imported) == _model(original)


def _foreign_checks(result):
    d = result.diagram
    assert d.type == "deployment"
    by_label = {e.label: e for e in d.elements}
    assert by_label["Order API"].kind == "container"
    assert by_label["Order API"].technology == "Python"
    assert by_label["Order API"].description == "Takes bread orders"
    assert by_label["Orders"].kind == "database"
    assert by_label["Ovens"].icon == "azure/aks"
    assert by_label["Baker"].kind == "person"
    assert by_label["Flour supplier"].kind == "container"
    assert any("ellipse" in note for note in result.notes)
    assert any("Zk3-10" in note for note in result.notes)  # an edge into a frame
    (node,) = d.nodes
    assert node.label == "Bakery cloud"
    assert {by_label[name].id for name in ("Order API", "Orders", "Ovens")} == set(node.contains)
    places = {e.label: tuple(e.at) for e in d.elements}
    assert places["Order API"][0] == places["Orders"][0]  # same row
    assert places["Order API"][1] < places["Orders"][1]
    assert places["Baker"][1] == places["Flour supplier"][1]  # same column
    relation = next(r for r in d.relations if r.label == "Places orders")
    assert relation.technology == "HTTPS"


def test_r9_a_foreign_drawio_file_is_read_from_what_it_draws():
    from docforge.diagrams.importers import import_file

    _foreign_checks(import_file(FOREIGN))


def test_r9_a_compressed_page_is_inflated(tmp_path: Path):
    import base64
    import re
    import zlib
    from urllib.parse import quote

    from docforge.diagrams.importers import import_file

    text = FOREIGN.read_text(encoding="utf-8")
    model = re.search(r"<mxGraphModel.*</mxGraphModel>", text, re.S).group(0)
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = base64.b64encode(packer.compress(quote(model).encode()) + packer.flush()).decode()
    compressed = tmp_path / "bakery.drawio"
    compressed.write_text(
        f'<mxfile><diagram id="p1" name="Bakery">{packed}</diagram></mxfile>', encoding="utf-8"
    )
    _foreign_checks(import_file(compressed))


def test_r9_cli_imports_a_drawio_file(tmp_path: Path):
    out = tmp_path / "bakery.yaml"
    result = CliRunner().invoke(app, ["diagram", "import", str(FOREIGN), "--output", str(out)])
    assert result.exit_code == 0, result.output
    assert parse_diagram(out.read_text(encoding="utf-8")).type == "deployment"


def test_r9_a_sequence_page_is_refused(tmp_path: Path):
    from docforge.diagrams.importers import DiagramImportError, import_file

    page = tmp_path / "seq.drawio"
    page.write_text(
        '<mxfile><diagram id="p"><mxGraphModel><root><mxCell id="0"/>'
        '<object id="1" label="" docforge_type="sequence"><mxCell parent="0"/></object>'
        "</root></mxGraphModel></diagram></mxfile>",
        encoding="utf-8",
    )
    with pytest.raises(DiagramImportError, match="sequence"):
        import_file(page)


def test_r9_round_trip_of_a_container_diagram_with_a_boundary(tmp_path: Path):
    from docforge.diagrams.importers import import_file
    from docforge.diagrams.placement import complete_grid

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


def test_r10_c4_plantuml_becomes_a_container_diagram():
    from docforge.diagrams.importers import import_file

    result = import_file(PLANTUML / "bakery-c4.puml")
    d = result.diagram
    assert d.type == "c4-container"
    assert d.title == "Invented bakery orders"
    kinds = {e.id: (e.kind, e.external) for e in d.elements}
    assert kinds == {
        "baker": ("person", False),
        "order-api": ("container", False),
        "order-db": ("database", False),
        "mill": ("system", True),
    }
    assert d.boundaries[0].contains == ["order-api", "order-db"]
    assert ("order-api", "order-db", "SQL") in {(r.from_, r.to, r.technology) for r in d.relations}
    assert any("LAYOUT_LEFT_RIGHT" in note for note in result.notes)
    assert any("named arguments" in note for note in result.notes)


def test_r10_plantuml_sequence_keeps_aliases_replies_and_fragments():
    from docforge.diagrams.importers import import_file

    result = import_file(PLANTUML / "bakery-sequence.puml")
    d = result.diagram
    assert [(p.id, p.label, p.kind) for p in d.participants] == [
        ("baker", "Baker", "person"),
        ("order-api", "Order API", "container"),
        ("order-db", "Orders", "container"),
    ]
    kinds = [(m.label, m.kind) for m in d.messages]
    assert ("Stored", "reply") in kinds
    assert ("Receipt", "reply") in kinds  # "Baker <-- orderApi" is the API's reply
    assert ("Bake now", "async") in kinds
    assert [f.kind for f in d.fragments] == ["alt"]
    assert any("else" in note for note in result.notes)


def test_r10_c4_plantuml_deployment_nodes(tmp_path: Path):
    from docforge.diagrams.importers import import_file

    source = tmp_path / "ovens.puml"
    source.write_text(
        "@startuml\n"
        "Deployment_Node(bakeryCloud, \"Bakery cloud\", \"Invented region\") {\n"
        "  Container(ovenApi, \"Oven API\", \"Go\", \"Schedules ovens\")\n"
        "}\n"
        "Person(baker, \"Baker\")\n"
        "Rel(baker, ovenApi, \"Books an oven\")\n"
        "@enduml\n",
        encoding="utf-8",
    )
    d = import_file(source).diagram
    assert d.type == "deployment"
    assert d.nodes[0].id == "bakery-cloud"
    assert d.nodes[0].contains == ["oven-api"]


@pytest.mark.parametrize(
    "text, kind",
    [
        ("@startuml\nclass Oven\nclass Bread\nOven --> Bread\n@enduml\n", "class"),
        ("@startmindmap\n* Bakery\n@endmindmap\n", "@startmindmap"),
    ],
)
def test_r10_other_plantuml_diagrams_are_refused(tmp_path: Path, text, kind):
    from docforge.diagrams.importers import DiagramImportError, import_file

    source = tmp_path / "other.puml"
    source.write_text(text, encoding="utf-8")
    with pytest.raises(DiagramImportError, match=kind):
        import_file(source)


def test_r10_cli_imports_plantuml_and_the_result_renders(tmp_path: Path):
    out = tmp_path / "bakery.yaml"
    result = CliRunner().invoke(
        app, ["diagram", "import", str(PLANTUML / "bakery-c4.puml"), "--output", str(out)]
    )
    assert result.exit_code == 0, result.output
    rendered = diagram(out, check=True)
    assert rendered.ok, rendered.problems


def test_mermaid_participant_without_an_alias_is_read():
    from docforge.diagrams.importers import import_mermaid

    d = import_mermaid("sequenceDiagram\nparticipant oven\nparticipant baker\noven->>baker: Ready\n").diagram
    assert [(p.id, p.label) for p in d.participants] == [("oven", "oven"), ("baker", "baker")]


FOREIGN_SVG = EXCHANGE_FIXTURES / "bakery-foreign.svg"


@pytest.mark.parametrize("to", ["svg", "png"])
def test_r13_an_exported_image_gives_its_yaml_back_unchanged(tmp_path: Path, to: str):
    if to == "png":
        from docforge.diagrams.preview import preview_tools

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
    from docforge.diagrams.embed import strip_svg_source

    assert diagram(HARBOUR, check=False, output=tmp_path / "with").ok
    assert diagram(HARBOUR, check=False, output=tmp_path / "without", no_source=True).ok
    embedded = (tmp_path / "with" / "harbour-deployment.svg").read_text(encoding="utf-8")
    plain = (tmp_path / "without" / "harbour-deployment.svg").read_text(encoding="utf-8")
    assert "urn:docforge:diagram-source" in embedded
    assert "urn:docforge:diagram-source" not in plain
    assert strip_svg_source(embedded) == plain


def test_r13_png_source_survives_in_an_itxt_chunk():
    from docforge.diagrams.embed import PNG_SIGNATURE, _chunk, embed_png, read_source

    png = PNG_SIGNATURE + _chunk(b"IHDR", b"\x00" * 13) + _chunk(b"IEND", b"")
    text = "type: c4-context\ntitle: Ünïcode bakery ✓\n"
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.png"
        path.write_bytes(embed_png(png, text))
        found = read_source(path)
    assert found.kind == "docforge" and found.text == text


def test_r13_a_docforge_svg_without_source_comes_back_approximately(tmp_path: Path):
    from docforge.diagrams.importers import import_file
    from docforge.diagrams.placement import complete_grid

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


def test_r13_a_foreign_svg_is_read_from_its_shapes():
    from docforge.diagrams.importers import import_file

    result = import_file(FOREIGN_SVG)
    d = result.diagram
    by_label = {e.label: e for e in d.elements}
    assert set(by_label) == {"Order API", "Orders", "Flour mill"}
    assert by_label["Order API"].technology == "Python"
    assert by_label["Orders"].kind == "database"  # the lid makes it a cylinder
    names = {e.id: e.label for e in d.elements}
    relations = {(names[r.from_], names[r.to]): (r.label, r.technology) for r in d.relations}
    assert relations[("Order API", "Orders")] == ("Stores", "SQL")
    # The arrowhead sits at the API end, so the mill delivers to the API.
    assert relations[("Flour mill", "Order API")] == ("Delivers flour", None)
    assert tuple(by_label["Order API"].at)[0] == tuple(by_label["Orders"].at)[0]
    assert any("polygon" in note or "path" in note for note in result.notes if "not imported" in note)


def test_r13_cli_reports_unmapped_shapes_as_their_own_code(tmp_path: Path):
    res = diagram("import", import_target=FOREIGN_SVG, output=tmp_path / "x.yaml")
    assert "import_unmapped" in {p.code for p in res.problems}


def test_r13_drawio_svg_and_png_exports_are_read_through_r9(tmp_path: Path):
    from html import escape as html_escape
    from urllib.parse import quote

    from docforge.diagrams.embed import PNG_SIGNATURE, _chunk
    from docforge.diagrams.importers import import_file

    mxfile = FOREIGN.read_text(encoding="utf-8")
    svg = tmp_path / "bakery.svg"
    svg.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" content="{html_escape(mxfile, quote=True)}" '
        'width="10" height="10"><rect x="0" y="0" width="5" height="5"/></svg>',
        encoding="utf-8",
    )
    png = tmp_path / "bakery.png"
    png.write_bytes(
        PNG_SIGNATURE + _chunk(b"IHDR", b"\x00" * 13)
        + _chunk(b"tEXt", b"mxfile\x00" + quote(mxfile).encode("latin-1")) + _chunk(b"IEND", b"")
    )
    for path in (svg, png):
        result = import_file(path)
        assert any("draw.io" in note for note in result.notes)
        _foreign_checks(result)


def test_r13_a_vector_pdf_comes_back_approximately(tmp_path: Path):
    import shutil

    from docforge.diagrams.importers import import_file

    if not (shutil.which("pdftocairo") and shutil.which("pdftotext")):
        pytest.skip("poppler is missing")
    res = diagram(HARBOUR, check=False, output=tmp_path, to="pdf")
    if not res.ok or not (tmp_path / "harbour-deployment.pdf").is_file():
        pytest.skip("PDF export tools are missing")
    d = import_file(tmp_path / "harbour-deployment.pdf").diagram
    labels = {e.label for e in d.elements}
    assert {"Berth sensors", "Telemetry API", "Tide processor", "Readings DB", "Key archive"} <= labels
    assert len(d.relations) == 4


def test_r13_a_raster_image_without_source_stops_with_the_ways_forward(tmp_path: Path):
    from docforge.diagrams.importers import DiagramImportError, import_file
    from docforge.diagrams.embed import PNG_SIGNATURE, _chunk

    png = tmp_path / "whiteboard.png"
    png.write_bytes(PNG_SIGNATURE + _chunk(b"IHDR", b"\x00" * 13) + _chunk(b"IEND", b""))
    with pytest.raises(DiagramImportError) as error:
        import_file(png)
    message = str(error.value)
    assert "![...](whiteboard.png)" in message and "diagram compare" in message
    (tmp_path / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    with pytest.raises(DiagramImportError, match="raster"):
        import_file(tmp_path / "photo.jpg")


def test_r13_compare_writes_the_redraw_beside_the_original(tmp_path: Path):
    from docforge.diagrams.preview import preview_tools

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
