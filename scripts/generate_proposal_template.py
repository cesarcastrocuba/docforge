"""Generate the base DOCX template for commercial proposals.

This script creates a clean, reproducible base document with:
- Standard A4 page geometry and 0.75-inch margins
- Different first page setting (no header/footer on cover page)
- Right-aligned page numbering field ('PAGE / NUMPAGES') in the footer
- Empty document body
- Deterministic ZIP timestamps for byte-level stability
"""

from __future__ import annotations

import datetime
import io
import sys
import zipfile
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor

from docforge.design import docx_values, key_tokens

_VALUES = docx_values(key_tokens())  # templates stay in the key palette

FIXED_TIMESTAMP = datetime.datetime(2026, 1, 1, 0, 0, 0)


def create_base_docx(output_path: Path) -> Path:
    """Build and save a clean base DOCX template."""
    doc = docx.Document()
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    section.different_first_page_header_footer = True

    # Footer for subsequent pages (page 2+)
    footer = section.footer
    footer_p = footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    run = footer_p.add_run()
    run.font.name = _VALUES["body_font"]
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor.from_string(_VALUES["muted_soft"].lstrip("#"))

    fld1 = OxmlElement("w:fldSimple")
    fld1.set(qn("w:instr"), "PAGE")
    footer_p._p.append(fld1)

    run_sep = footer_p.add_run(" / ")
    run_sep.font.name = _VALUES["body_font"]
    run_sep.font.size = Pt(8.5)
    run_sep.font.color.rgb = RGBColor.from_string(_VALUES["muted_soft"].lstrip("#"))

    fld2 = OxmlElement("w:fldSimple")
    fld2.set(qn("w:instr"), "NUMPAGES")
    footer_p._p.append(fld2)

    # Clear any body paragraphs
    for p in list(doc.paragraphs):
        p._element.getparent().remove(p._element)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    with zipfile.ZipFile(buffer) as src, zipfile.ZipFile(output_path, "w") as dst:
        for item in src.infolist():
            info = zipfile.ZipInfo(item.filename, date_time=FIXED_TIMESTAMP.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            dst.writestr(info, src.read(item.filename))

    return output_path


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    # The only copy: it ships with the proposal pack. A project overrides it with its
    # own templates/proposal/base.docx or a docx.base_docx path in profiles/proposal.yaml.
    targets = [
        repo_root
        / "src"
        / "docforge"
        / "packs"
        / "proposal"
        / "templates"
        / "proposal"
        / "base.docx"
    ]
    if len(sys.argv) > 1:
        targets = [Path(p) for p in sys.argv[1:]]

    for target in targets:
        create_base_docx(target)
        print(f"Generated proposal base template: {target}")


if __name__ == "__main__":
    main()
