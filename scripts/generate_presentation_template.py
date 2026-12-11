#!/usr/bin/env python3
"""Generate the sober, deterministic 16:9 base PowerPoint template for DocForge."""

import io
import re
import zipfile
from datetime import datetime
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches

FIXED_DATE = datetime(2026, 1, 1)
WIDTH = Inches(13.333)
HEIGHT = Inches(7.5)
from docforge.design import key_tokens  # noqa: E402

_TOKENS = key_tokens()  # templates stay in the key palette
NAVY = _TOKENS.color_value("heading").lstrip("#")
BLUE = _TOKENS.color_value("accent").lstrip("#")
FONT = _TOKENS.type.pptx_family
TITLE_SIZE = "3000"
BODY_SIZES = {1: "2000", 2: "1800", 3: "1600", 4: "1400", 5: "1400"}
MAX_LAYOUT_BODY_SIZE = 2000
MAX_LAYOUT_TITLE_SIZE = 3200
TITLE_TYPES = (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)


def _widen(shapes, ratio: float) -> None:
    """The stock layouts are 4:3: stretch whatever declares its own position."""
    for shape in shapes:
        transform = shape._element.spPr.find(qn("a:xfrm"))
        if transform is None:
            continue
        offset, extent = transform.find(qn("a:off")), transform.find(qn("a:ext"))
        offset.set("x", str(int(int(offset.get("x")) * ratio)))
        extent.set("cx", str(int(int(extent.get("cx")) * ratio)))


def _style_master(master) -> None:
    styles = master._element.find(qn("p:txStyles"))
    title_level = styles.find(qn("p:titleStyle")).find(qn("a:lvl1pPr"))
    title_level.set("algn", "l")
    run = title_level.find(qn("a:defRPr"))
    run.set("sz", TITLE_SIZE)
    run.set("b", "1")
    run.find(qn("a:solidFill")).find(qn("a:schemeClr")).set("val", "tx2")
    body = styles.find(qn("p:bodyStyle"))
    for level, size in BODY_SIZES.items():
        body.find(qn(f"a:lvl{level}pPr")).find(qn("a:defRPr")).set("sz", size)


def _style_layout(layout) -> None:
    for placeholder in layout.placeholders:
        limit = MAX_LAYOUT_TITLE_SIZE if placeholder.placeholder_format.type in TITLE_TYPES else MAX_LAYOUT_BODY_SIZE
        for level in placeholder._element.iter(*(qn(f"a:lvl{n}pPr") for n in range(1, 10))):
            if level.get("algn") == "ctr":
                level.set("algn", "l")
        for run in placeholder._element.iter(qn("a:defRPr")):
            if "cap" in run.attrib:
                del run.attrib["cap"]
            if run.get("sz") and int(run.get("sz")) > limit:
                run.set("sz", str(limit))


def _arrange_picture_layout(prs) -> None:
    """Keep the title on top, as in every other layout, with the caption under the picture."""
    layout = next(item for item in prs.slide_layouts if item.name == "Picture with Caption")
    master_title = next(p for p in prs.slide_master.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.TITLE)
    master_body = next(p for p in prs.slide_master.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.BODY)
    caption_height = Inches(0.6)
    for placeholder in layout.placeholders:
        kind = placeholder.placeholder_format.type
        if kind == PP_PLACEHOLDER.TITLE:
            placeholder.left, placeholder.top = master_title.left, master_title.top
            placeholder.width, placeholder.height = master_title.width, master_title.height
            placeholder._element.txBody.find(qn("a:bodyPr")).attrib.pop("anchor", None)
            for run in placeholder._element.iter(qn("a:defRPr")):
                run.attrib.pop("sz", None)
                run.attrib.pop("b", None)
        elif kind == PP_PLACEHOLDER.PICTURE:
            placeholder.left, placeholder.top = master_body.left, master_body.top
            placeholder.width, placeholder.height = master_body.width, master_body.height - caption_height
        elif kind == PP_PLACEHOLDER.BODY:
            placeholder.left, placeholder.top = master_body.left, master_body.top + master_body.height - caption_height
            placeholder.width, placeholder.height = master_body.width, caption_height


def _align_title_slide(prs) -> None:
    """The stock subtitle starts further in than the title."""
    layout = next(item for item in prs.slide_layouts if item.name == "Title Slide")
    title = next(p for p in layout.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.CENTER_TITLE)
    subtitle = next(p for p in layout.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.SUBTITLE)
    subtitle.left, subtitle.width = title.left, title.width


def _style_theme(master) -> None:
    part = master.part.part_related_by(RT.THEME)
    theme = part.blob.decode("utf-8")
    theme = re.sub(r'(<a:latin typeface=")[^"]*(")', rf"\g<1>{FONT}\g<2>", theme)
    for slot, color in (("dk2", NAVY), ("accent1", BLUE)):
        theme = re.sub(rf'(<a:{slot}>\s*<a:srgbClr val=")[0-9A-Fa-f]{{6}}', rf"\g<1>{color}", theme)
    part._blob = theme.encode("utf-8")


def generate_base_presentation(output_path: Path) -> None:
    prs = Presentation()
    ratio = WIDTH / prs.slide_width
    prs.slide_width = WIDTH
    prs.slide_height = HEIGHT

    master = prs.slide_master
    _widen(master.shapes, ratio)
    _style_master(master)
    _style_theme(master)
    for layout in prs.slide_layouts:
        _widen(layout.shapes, ratio)
        _style_layout(layout)
    _arrange_picture_layout(prs)
    _align_title_slide(prs)

    core = prs.core_properties
    core.author = ""
    core.last_modified_by = ""
    core.title = ""
    core.created = FIXED_DATE
    core.modified = FIXED_DATE

    buffer = io.BytesIO()
    prs.save(buffer)
    buffer.seek(0)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(output_path, "w") as target:
        for item in source.infolist():
            info = zipfile.ZipInfo(item.filename, date_time=FIXED_DATE.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            target.writestr(info, source.read(item.filename))

    print(f"Generated presentation template at {output_path}")


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    # The only copy: it ships with the presentation pack. A project overrides it with
    # its own templates/presentation/base.pptx or a base_pptx path in profiles/presentation.yaml.
    generate_base_presentation(
        repo_root
        / "src"
        / "docforge"
        / "packs"
        / "presentation"
        / "templates"
        / "presentation"
        / "base.pptx"
    )


if __name__ == "__main__":
    main()
