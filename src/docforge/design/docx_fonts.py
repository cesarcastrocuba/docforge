"""Embed the bundled document fonts in a Word file, so it shows Inter without it installed.

Ported from the Handbook Hub toolkit (handbook_toolkit/docx_fonts.py). The font
table names each document font with fallbacks (Segoe UI, Calibri, Arial;
Consolas, Courier New), and each bundled family is carried as obfuscated
TrueType parts (ISO/IEC 29500-1, 17.8.1). The fonts are SIL OFL 1.1 with an
installable embedding flag and are embedded unmodified.
"""

from __future__ import annotations

import hashlib
import io
import re
import uuid
import zipfile
from typing import Dict, Tuple

from lxml import etree

from docforge.design import DOCUMENT_CODE_FAMILY, DOCUMENT_TEXT_FAMILY, FONTS_DIRECTORY

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
W = "{%s}" % W_NS
R = "{%s}" % R_NS
FONT_RELATIONSHIP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font"
OBFUSCATED_FONT = "application/vnd.openxmlformats-officedocument.obfuscatedFont"
PACKAGE_RELATIONSHIPS = "http://schemas.openxmlformats.org/package/2006/relationships"

EMBEDDED_FONTS: Dict[str, Tuple[Tuple[str, str], ...]] = {
    DOCUMENT_TEXT_FAMILY: (
        ("embedRegular", "inter/Inter-Regular.ttf"),
        ("embedBold", "inter/Inter-Bold.ttf"),
        ("embedItalic", "inter/Inter-Italic.ttf"),
        ("embedBoldItalic", "inter/Inter-BoldItalic.ttf"),
    ),
    DOCUMENT_CODE_FAMILY: (
        ("embedRegular", "jetbrains-mono/JetBrainsMono-Regular.ttf"),
        ("embedBold", "jetbrains-mono/JetBrainsMono-Bold.ttf"),
        ("embedItalic", "jetbrains-mono/JetBrainsMono-Italic.ttf"),
    ),
}
FALLBACKS = {
    DOCUMENT_TEXT_FAMILY: ("Segoe UI", "Calibri", "Arial"),
    DOCUMENT_CODE_FAMILY: ("Consolas", "Courier New"),
}
EMBED_TAGS = ("embedRegular", "embedBold", "embedItalic", "embedBoldItalic")
# CT_Settings children that come before embedTrueTypeFonts, in schema order.
_SETTINGS_BEFORE = {
    "writeProtection", "view", "zoom", "removePersonalInformation", "removeDateAndTime",
    "doNotDisplayPageBoundaries", "displayBackgroundShape", "printPostScriptOverText",
    "printFractionalCharacterWidth", "printFormsData",
}


def font_key(data: bytes) -> str:
    """A GUID derived from the font bytes, so the same font always gets the same key."""
    digest = hashlib.sha256(data).hexdigest()
    return "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, "docforge:font:" + digest)).upper() + "}"


def obfuscate(data: bytes, key: str) -> bytes:
    """XOR the first 32 bytes with the GUID bytes in reverse order (ISO/IEC 29500-1, 17.8.1)."""
    guid = bytes.fromhex(key.strip("{}").replace("-", ""))[::-1]
    head = bytes(byte ^ guid[index % 16] for index, byte in enumerate(data[:32]))
    return head + data[32:]


def _font_node(table, name: str):
    for node in table.findall(W + "font"):
        if node.get(W + "name") == name:
            return node
    return etree.SubElement(table, W + "font", {W + "name": name})


def embed_fonts(data: bytes, families) -> bytes:
    """Name ``families`` in the font table with fallbacks and embed the bundled ones."""
    wanted = [family for family in dict.fromkeys(families) if family in EMBEDDED_FONTS]
    if not wanted:
        return data
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        members = {info.filename: archive.read(info.filename) for info in infos}
    if "word/fontTable.xml" in members:
        table = etree.fromstring(members["word/fontTable.xml"])
    else:
        table = etree.Element(W + "fonts", nsmap={"w": W_NS, "r": R_NS})
    relationships = []
    count = 0
    for family in wanted:
        chain = (family, *FALLBACKS[family])
        for index, name in enumerate(chain):
            node = _font_node(table, name)
            if index + 1 < len(chain) and node.find(W + "altName") is None:
                alternate = etree.Element(W + "altName", {W + "val": chain[index + 1]})
                node.insert(0, alternate)
        node = _font_node(table, family)
        for tag in EMBED_TAGS:
            for existing in node.findall(W + tag):
                node.remove(existing)
        for tag, relative in EMBEDDED_FONTS[family]:
            count += 1
            font = (FONTS_DIRECTORY / relative).read_bytes()
            key = font_key(font)
            part = f"fonts/font{count}.odttf"
            members["word/" + part] = obfuscate(font, key)
            identifier = f"rIdFont{count}"
            relationships.append(
                f'<Relationship Id="{identifier}" Type="{FONT_RELATIONSHIP}" Target="{part}"/>'
            )
            etree.SubElement(node, W + tag, {R + "id": identifier, W + "fontKey": key})
    members["word/fontTable.xml"] = etree.tostring(table, xml_declaration=True, encoding="UTF-8", standalone=True)
    members["word/_rels/fontTable.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<Relationships xmlns="{PACKAGE_RELATIONSHIPS}">' + "".join(relationships) + "</Relationships>"
    ).encode("utf-8")
    types = members["[Content_Types].xml"].decode("utf-8")
    types = re.sub(r'<Default Extension="odttf"[^>]*/>', "", types)
    types = re.sub(
        r"(<Types\b[^>]*>)",
        lambda match: match.group(1) + f'<Default Extension="odttf" ContentType="{OBFUSCATED_FONT}"/>',
        types,
        count=1,
    )
    if "word/fontTable.xml" not in types:
        types = types.replace(
            "</Types>",
            '<Override PartName="/word/fontTable.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml"/></Types>',
        )
    members["[Content_Types].xml"] = types.encode("utf-8")
    if "word/settings.xml" in members:
        settings = etree.fromstring(members["word/settings.xml"])
        for existing in settings.findall(W + "embedTrueTypeFonts"):
            settings.remove(existing)
        position = 0
        for index, child in enumerate(settings):
            if etree.QName(child).localname in _SETTINGS_BEFORE:
                position = index + 1
        settings.insert(position, etree.Element(W + "embedTrueTypeFonts"))
        members["word/settings.xml"] = etree.tostring(settings, xml_declaration=True, encoding="UTF-8", standalone=True)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def paint_page(data: bytes, color: str) -> bytes:
    """Give the Word page a background colour and ask Word to show it, as the handbooks do."""
    if color.upper() == "#FFFFFF":
        return data
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = {info.filename: archive.read(info.filename) for info in archive.infolist()}
    document = etree.fromstring(members["word/document.xml"])
    for existing in document.findall(W + "background"):
        document.remove(existing)
    document.insert(0, etree.Element(W + "background", {W + "color": color.lstrip("#").upper()}))
    members["word/document.xml"] = etree.tostring(document, xml_declaration=True, encoding="UTF-8", standalone=True)
    if "word/settings.xml" in members:
        settings = etree.fromstring(members["word/settings.xml"])
        if settings.find(W + "displayBackgroundShape") is None:
            before = _SETTINGS_BEFORE - {"displayBackgroundShape", "printPostScriptOverText",
                                         "printFractionalCharacterWidth", "printFormsData"}
            position = 0
            for index, child in enumerate(settings):
                if etree.QName(child).localname in before:
                    position = index + 1
            settings.insert(position, etree.Element(W + "displayBackgroundShape"))
        members["word/settings.xml"] = etree.tostring(settings, xml_declaration=True, encoding="UTF-8", standalone=True)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()
