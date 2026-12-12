"""Paint a Word page with the theme's paper colour, as the handbooks do.

The fonts of a Word file are named and embedded by DesignForge (``designforge.docx``), which
replaced this package's ``docx_fonts`` module.
"""

from __future__ import annotations

import io
import zipfile

from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % W_NS
# CT_Settings children that come before embedTrueTypeFonts, in schema order.
_SETTINGS_BEFORE = {
    "writeProtection", "view", "zoom", "removePersonalInformation", "removeDateAndTime",
    "doNotDisplayPageBoundaries", "displayBackgroundShape", "printPostScriptOverText",
    "printFractionalCharacterWidth", "printFormsData",
}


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
