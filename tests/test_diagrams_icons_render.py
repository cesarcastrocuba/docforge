"""Phase 10d: icons in C4 shapes, themes, D2 and the three emitters."""

from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path

import pytest
import yaml

from docforge.diagrams import build_scene, parse_diagram, scene_to_svg
from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.icons import catalog
from docforge.diagrams.icons.theme import (
    icon_url_id,
    resolve_diagram_icons,
    theme_match,
)
from docforge.diagrams.importers import import_d2
from docforge.diagrams.layout import (
    ICON_BOX_SIZE,
    ICON_ROW_EXTRA,
    box_text_center,
    frame_label_rect,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

# A 1x1 transparent PNG: enough for python-pptx to read the fallback's size.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)

ALPHA_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    b'<defs><linearGradient id="paint"><stop offset="0" stop-color="#4477aa"/>'
    b'</linearGradient></defs><rect id="body" width="24" height="24" '
    b'fill="url(#paint)"/></svg>'
)
BETA_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 16">'
    b'<defs><linearGradient id="paint"><stop offset="0" stop-color="#aa4477"/>'
    b'</linearGradient></defs><rect id="body" width="32" height="16" '
    b'fill="url(#paint)"/></svg>'
)


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """A synthetic pack, a temporary cache and the two icons it indexes."""
    packs = tmp_path / "packs"
    pack = packs / "demo"
    (pack / "svg").mkdir(parents=True)
    (pack / "svg" / "alpha.svg").write_bytes(ALPHA_SVG)
    (pack / "pack.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "demo",
                "title": "Demo icons",
                "release": "1.0",
                "source_url": "",
                "archive": "zip",
                "archive_layout": "demo/<name>.svg",
                "terms": "Synthetic artwork written for this test suite.",
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (pack / "index.yaml").write_text(
        yaml.safe_dump(
            {
                "pack": "demo",
                "release": "1.0",
                "icons": [
                    {
                        "id": "demo/alpha",
                        "file": "demo/alpha.svg",
                        "title": "Alpha Service",
                        "aliases": ["alpha"],
                        "technologies": ["Kubernetes"],
                    },
                    {
                        "id": "demo/beta",
                        "file": "demo/Beta-Service.svg",
                        "title": "Beta Service",
                        "aliases": ["beta", "beta service"],
                        "technologies": ["PostgreSQL"],
                    },
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (pack / "SOURCE.md").write_text("# Synthetic demo icons\n", encoding="utf-8")
    cache = tmp_path / "cache"
    release = cache / "demo" / "1.0"
    release.mkdir(parents=True)
    (release / "alpha.svg").write_bytes(ALPHA_SVG)
    (release / "alpha@2x.png").write_bytes(PNG)
    (release / "beta.svg").write_bytes(BETA_SVG)
    (release / "beta@2x.png").write_bytes(PNG)
    (release / "manifest.json").write_text(
        json.dumps({"release": "1.0", "icons": {}}), encoding="utf-8"
    )
    monkeypatch.setattr(catalog, "PACKS_DIR", packs)
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(cache))
    catalog.clear_caches()
    yield type("Demo", (), {"packs": packs, "cache": cache, "tmp": tmp_path})
    catalog.clear_caches()


def container(icon: str = "demo/alpha", theme: str = "") -> str:
    theme_line = f"icon_theme: {theme}\n" if theme else ""
    return f"""
type: c4-container
title: Orders
{theme_line}elements:
  - {{id: api, kind: container, label: API, technology: Kubernetes, at: [0, 0], icon: "{icon}"}}
  - {{id: db, kind: database, label: DB, technology: SQL, at: [1, 0]}}
  - {{id: web, kind: container, label: Web, technology: Node, at: [0, 1]}}
relations:
  - {{from: web, to: api, label: Calls, technology: HTTPS}}
  - {{from: api, to: db, label: Reads, technology: SQL}}
"""


# 1. Scene geometry


def test_the_icon_box_sits_above_the_label_and_grows_the_whole_row(demo):
    scene = build_scene(parse_diagram(container()), caption=False)
    api, db, web = scene.boxes
    assert api.icon is not None
    assert db.icon is None and web.icon is None
    assert (api.h, db.h, web.h) == (128.0, 100.0, 128.0)
    assert api.icon.width == api.icon.height == ICON_BOX_SIZE
    assert api.icon.x == api.x + (api.w - ICON_BOX_SIZE) / 2
    assert api.icon.y >= api.y
    # The label block starts below the icon, never on top of it.
    assert api.icon.y + api.icon.height <= db.y
    assert ICON_ROW_EXTRA == 28.0


def test_the_icon_and_label_are_centred_as_one_unit(demo):
    scene = build_scene(parse_diagram(container()), caption=False)
    box = scene.boxes[0]
    block = sum(line.size * 1.25 for line in box.text)
    centre = box_text_center(box, block)
    text_top = centre - block / 2
    icon_box_top = box.icon.y - (box.icon.box_height - box.icon.height) / 2
    assert icon_box_top + box.icon.box_height + 4.0 == text_top
    unit_top = icon_box_top
    unit_bottom = text_top + block
    assert (unit_top + unit_bottom) / 2 == box.y + box.h / 2


def test_a_wide_icon_keeps_its_aspect_ratio(demo):
    scene = build_scene(parse_diagram(container(icon="demo/beta")), caption=False)
    icon = scene.boxes[0].icon
    assert (icon.width, icon.height) == (24.0, 12.0)
    assert (icon.box_width, icon.box_height) == (24.0, 24.0)


def test_classic_icons_get_a_white_tile_and_outline_icons_do_not(demo):
    classic = build_scene(parse_diagram(container()), caption=False)
    assert classic.icons[0].tile is True
    assert 'rx="3" ry="3" fill="#FFFFFF"' in scene_to_svg(classic)

    source = container().replace("type: c4-container", "type: c4-container\nstyle: outline")
    outline = build_scene(parse_diagram(source), caption=False)
    assert outline.icons[0].tile is False
    assert 'rx="3" ry="3" fill="#FFFFFF"' not in scene_to_svg(outline)


def test_no_icon_keeps_the_phase_one_geometry(demo):
    scene = build_scene(parse_diagram(container(icon="none")), caption=False)
    assert scene.icons == []
    assert scene.boxes[0].h == 100.0


def test_a_boundary_icon_sits_left_of_the_header_label(demo):
    source = """
type: c4-container
elements:
  - {id: api, kind: container, label: API, technology: Go, at: [0, 0]}
boundaries:
  - {id: platform, label: Platform, contains: [api], icon: demo/alpha}
"""
    scene = build_scene(parse_diagram(source), caption=False)
    frame = scene.frames[0]
    icon = frame.icon
    assert icon is not None
    assert icon.box_width == icon.box_height == 16.0
    rect = frame_label_rect(frame)
    assert icon.x + icon.box_width <= rect[0] + 2.0
    assert icon.y == rect[1] + 1.0
    assert scene.icons == [icon]


# 2. Themes


def test_theme_matches_technologies_then_the_longest_alias(demo):
    assert theme_match("Kubernetes", ["demo"]) == "demo/alpha"
    assert theme_match("kubernetes", ["demo"]) == "demo/alpha"
    assert theme_match("Managed Beta Service Cluster", ["demo"]) == "demo/beta"
    assert theme_match("PostgreSQL", ["demo"]) == "demo/beta"
    assert theme_match("Nothing familiar", ["demo"]) is None


def test_an_explicit_icon_wins_and_none_opts_out(demo):
    explicit = parse_diagram(container(icon="demo/beta", theme="demo"))
    assert resolve_diagram_icons(explicit).elements["api"].id == "demo/beta"

    opted_out = parse_diagram(container(icon="none", theme="demo"))
    assert "api" not in resolve_diagram_icons(opted_out).elements


def test_a_theme_pack_that_is_not_installed_renders_without_the_icon(demo):
    (demo.cache / "demo" / "1.0" / "alpha.svg").unlink()
    scene = build_scene(parse_diagram(container()), caption=False)
    assert scene.icons == []


# 3. SVG


def test_svg_inlines_each_icon_with_unique_ids(demo):
    source = """
type: c4-container
elements:
  - {id: a, kind: container, label: A, technology: Go, at: [0, 0], icon: demo/alpha}
  - {id: b, kind: container, label: B, technology: Go, at: [0, 1], icon: demo/alpha}
"""
    svg = scene_to_svg(build_scene(parse_diagram(source), caption=False))
    assert svg.count("<svg") == 4  # the document, two occurrences and the legend
    assert 'id="icon1-paint"' in svg
    assert 'id="icon2-paint"' in svg
    assert 'fill="url(#icon1-paint)"' in svg
    assert 'fill="url(#icon2-paint)"' in svg
    assert 'preserveAspectRatio="xMidYMid meet"' in svg
    assert 'viewBox="0 0 24 24"' in svg


def test_an_inlined_icon_is_sized_in_the_diagram_user_units(demo):
    # The document's viewBox maps one user unit to one point. A nested <svg>
    # sized in "pt" is scaled by 4/3 again and spills over its label.
    import re

    scene = build_scene(parse_diagram(container()), caption=False)
    icon = scene.icons[0]
    svg = scene_to_svg(scene)
    nested = re.search(r'<svg [^>]*aria-label="[^"]*"[^>]*>', svg).group(0)
    width = re.search(r' width="([^"]*)"', nested).group(1)
    height = re.search(r' height="([^"]*)"', nested).group(1)
    assert float(width) == pytest.approx(icon.width)
    assert float(height) == pytest.approx(icon.height)


def test_the_legend_gets_an_icons_row_in_first_use_order(demo):
    source = container(icon="demo/beta").replace(
        "technology: SQL, at: [1, 0]}", "technology: SQL, at: [1, 0], icon: demo/alpha}"
    )
    svg = scene_to_svg(build_scene(parse_diagram(source), caption=False))
    assert ">Icons:<" in svg
    assert svg.index(">Beta Service<") < svg.index(">Alpha Service<")
    legend = build_scene(parse_diagram(source), caption=False).legend
    heading = next(item for item in legend.items if item.label == "Icons:")
    assert heading.line is None and heading.swatch is None and heading.icon is None
    assert any(item.icon is not None for item in legend.items if item.label != "Icons:")


# 4. DOCX and PPTX


def _docx_bytes(scene) -> bytes:
    import docx

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 400.0)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _pptx_bytes(scene) -> bytes:
    from pptx import Presentation
    from pptx.util import Emu

    from docforge.diagrams.pptx import draw_scene_on_slide

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    region = (
        0,
        0,
        Emu(int(scene.width * 12700)),
        Emu(int(scene.height * 12700)),
    )
    draw_scene_on_slide(slide, scene, region)
    buffer = io.BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def test_docx_embeds_the_svg_with_its_png_fallback(demo):
    scene = build_scene(parse_diagram(container()), caption=False)
    data = _docx_bytes(scene)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        media = [name for name in archive.namelist() if name.startswith("word/media/")]
        assert any(name.endswith(".svg") for name in media)
        assert any(name.endswith(".png") for name in media)
        assert all("icon-" in name for name in media)
        xml = archive.read("word/document.xml").decode()
    assert "asvg:svgBlip" in xml
    assert 'r:embed="' in xml


def test_docx_shape_guides_are_whole_numbers_so_word_opens_the_file(demo):
    # Word refuses the whole document for a fractional guide such as "val 0.1",
    # though the schema validator and LibreOffice accept it.
    import re

    scene = build_scene(parse_diagram(container()), caption=False)
    assert scene.icons[0].tile is True
    with zipfile.ZipFile(io.BytesIO(_docx_bytes(scene))) as archive:
        xml = archive.read("word/document.xml").decode()
    guides = re.findall(r'fmla="val ([^"]*)"', xml)
    assert guides
    assert all(re.fullmatch(r"-?\d+", value) for value in guides), guides


def test_pptx_embeds_the_svg_with_its_png_fallback(demo):
    scene = build_scene(parse_diagram(container()), caption=False)
    data = _pptx_bytes(scene)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        media = [name for name in archive.namelist() if name.startswith("ppt/media/")]
        assert any(name.endswith(".svg") for name in media)
        assert any(name.endswith(".png") for name in media)
        xml = archive.read("ppt/slides/slide1.xml").decode()
    assert "asvg:svgBlip" in xml
    assert "noChangeAspect" in xml


def test_docx_and_pptx_use_the_fitted_extent_for_a_wide_icon(demo):
    scene = build_scene(
        parse_diagram(
            "type: c4-container\n"
            "elements:\n"
            "  - {id: a, kind: container, label: A, technology: Go, "
            "at: [0, 0], icon: demo/beta}\n"
        ),
        caption=False,
    )
    assert (scene.boxes[0].icon.width, scene.boxes[0].icon.height) == (24.0, 12.0)
    with zipfile.ZipFile(io.BytesIO(_docx_bytes(scene))) as archive:
        xml = archive.read("word/document.xml").decode()
    assert 'cx="304800" cy="152400"' in xml
    with zipfile.ZipFile(io.BytesIO(_pptx_bytes(scene))) as archive:
        xml = archive.read("ppt/slides/slide1.xml").decode()
    assert 'cx="304800" cy="152400"' in xml


def test_without_a_png_fallback_word_and_powerpoint_skip_the_icon(demo):
    (demo.cache / "demo" / "1.0" / "alpha@2x.png").unlink()
    scene = build_scene(parse_diagram(container()), caption=False)
    assert any("no PNG fallback" in warning for warning in scene.warnings)
    with zipfile.ZipFile(io.BytesIO(_docx_bytes(scene))) as archive:
        assert "svgBlip" not in archive.read("word/document.xml").decode()
    with zipfile.ZipFile(io.BytesIO(_pptx_bytes(scene))) as archive:
        assert "svgBlip" not in archive.read("ppt/slides/slide1.xml").decode()


def _zip_payload(data: bytes) -> dict:
    """Every package member's bytes, ignoring the zip container's timestamps."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_two_builds_with_the_same_icons_are_byte_identical(demo):
    scene = build_scene(parse_diagram(container()), caption=False)
    assert scene_to_svg(scene) == scene_to_svg(
        build_scene(parse_diagram(container()), caption=False)
    )
    assert _zip_payload(_docx_bytes(scene)) == _zip_payload(_docx_bytes(scene))
    assert _zip_payload(_pptx_bytes(scene)) == _zip_payload(_pptx_bytes(scene))


# 5. D2


def test_d2_maps_recognised_icon_urls_by_file_name(demo):
    assert (
        icon_url_id("https://example.com/aws/Arch_Alpha_64.svg") == "demo/alpha"
    )
    assert icon_url_id("https://cdn.example.com/demo/alpha.png") == "demo/alpha"
    imported = import_d2("a: A\na.icon: https://cdn.example.com/demo/alpha.png\n")
    assert imported.diagram.elements[0].icon == "demo/alpha"
    assert imported.notes == ()


def test_d2_warns_with_the_line_number_when_it_cannot_map_an_icon(demo):
    imported = import_d2("a: A\na.icon: https://example.com/unknown.svg\n")
    assert imported.diagram.elements[0].icon is None
    assert imported.notes == (
        "line 2: could not map icon URL 'https://example.com/unknown.svg' on "
        "'a' to a pack id; ignored",
    )


def test_print_layout_freezes_the_icon_a_frontmatter_theme_resolved(demo, tmp_path):
    from docforge import api

    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Theme probe\n"
        "doc_type: generic\n"
        "icon_theme: demo\n"
        "---\n\n"
        "```diagram\n"
        "type: c4-container\n"
        "elements:\n"
        "  - {id: api, kind: container, label: API, technology: Kubernetes}\n"
        "```\n",
        encoding="utf-8",
    )
    result = api.diagram(draft, print_layout=True)
    assert result.ok
    assert "icon: demo/alpha" in result.data["layouts"][0]

