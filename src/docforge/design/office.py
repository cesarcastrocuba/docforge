"""Apply a resolved brand to in-memory Office templates without rewriting bases."""

from lxml import etree

from . import Tokens, builtin_data

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def apply_pptx_tokens(prs, tokens: Tokens) -> None:
    """Override all master theme parts, preserving layout geometry and relationships."""
    from docforge.design import platform_data

    defaults = platform_data()
    roles = {
        slot: "pptx_" + slot
        for slot in (
            "dk1",
            "lt1",
            "dk2",
            "lt2",
            "accent1",
            "accent2",
            "accent3",
            "accent4",
            "accent5",
            "accent6",
            "hlink",
            "folHlink",
        )
    }
    roles.update(dk1="black", lt1="canvas", dk2="heading", accent1="accent")
    # Existing master and layout typography keeps its ratios to the body token.
    factor = tokens.type.body_size_pt / defaults["type"]["body_size_pt"]
    if factor != 1:
        for master in prs.slide_masters:
            for owner in [master, *master.slide_layouts]:
                for node in owner._element.iter(A + "defRPr"):
                    if node.get("sz"):
                        node.set("sz", str(round(int(node.get("sz")) * factor)))
    for part in prs.part.package.iter_parts():
        if "/theme/" not in str(part.partname) or not str(part.partname).endswith(
            ".xml"
        ):
            continue
        root = etree.fromstring(part.blob)
        for slot, role in roles.items():
            node = root.find(f".//{A}clrScheme/{A}{slot}")
            if node is None:
                continue
            for child in list(node):
                node.remove(child)
            etree.SubElement(
                node, A + "srgbClr", val=tokens.color_value(role).lstrip("#")
            )
        for kind in ("majorFont", "minorFont"):
            for node in root.findall(f".//{A}{kind}/{A}latin"):
                node.set(
                    "typeface",
                    tokens.type.display_family
                    if kind == "majorFont"
                    and tokens.type.display_family != defaults["type"]["display_family"]
                    else tokens.type.text_family
                    if tokens.type.text_family != defaults["type"]["text_family"]
                    else tokens.type.pptx_family,
                )
        part._blob = etree.tostring(
            root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
    paper = tokens.color_value("paper")
    if paper.upper() != "#FFFFFF":
        # Slides sit on the Handbook paper. The master background is painted
        # directly, so bg1 (the light text on solid fills) stays as it is.
        P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        for master in prs.slide_masters:
            data = master._element.find(f"{P}cSld")
            for existing in data.findall(f"{P}bg"):
                data.remove(existing)
            background = etree.SubElement(data, f"{P}bg")
            data.remove(background)
            data.insert(0, background)
            properties = etree.SubElement(background, f"{P}bgPr")
            fill = etree.SubElement(properties, f"{A}solidFill")
            etree.SubElement(fill, f"{A}srgbClr", val=paper.lstrip("#").upper())
            etree.SubElement(properties, f"{A}effectLst")


def apply_docx_tokens(doc, tokens: Tokens) -> None:
    """Rebrand existing styles and header/footer runs; preserve base geometry."""
    from docx.shared import RGBColor

    from . import color_replacements

    replacements = color_replacements(tokens)
    for style in doc.styles:
        if not hasattr(style, "font"):
            continue
        font = style.font
        if font.color.rgb is not None:
            current = "#" + str(font.color.rgb)
            font.color.rgb = RGBColor.from_string(
                replacements.get(current, current).lstrip("#")
            )
        if tokens.type.docx_text_family != builtin_data()["type"]["docx_text_family"]:
            font.name = (
                tokens.type.docx_display_family
                if style.name.startswith("Heading")
                else tokens.type.docx_text_family
            )
    for part in doc.part.package.parts:
        if not str(part.partname).startswith(("/word/header", "/word/footer")):
            continue
        for node in part.element.iter():
            if node.tag.endswith("}color"):
                key = (
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
                )
                old = "#" + node.get(key, "")
                if old in replacements:
                    node.set(key, replacements[old].lstrip("#"))
            elif (
                node.tag.endswith("}rFonts")
                and tokens.type.docx_text_family
                != builtin_data()["type"]["docx_text_family"]
            ):
                for key in ("ascii", "hAnsi", "cs"):
                    node.set(
                        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                        + key,
                        tokens.type.docx_text_family,
                    )
