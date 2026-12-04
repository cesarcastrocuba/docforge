"""Documents take the Handbook look: one style source for the web and every output."""

from __future__ import annotations

import io
import json
import zipfile

import docx

from docforge.design import (
    DIRECTORY,
    DOCUMENT_FONTS,
    FONTS_DIRECTORY,
    HANDBOOK_ROLES,
    builtin_data,
    bundled_font_file,
    contrast_ratio,
    default_tokens,
    load_tokens,
    standard_fonts,
)
from docforge.design.docx_fonts import embed_fonts, font_key, obfuscate

HANDBOOK = json.loads((DIRECTORY / "handbook" / "tokens.json").read_text(encoding="utf-8"))


def test_every_mapped_role_has_the_handbook_print_colour():
    tokens = default_tokens()
    for role, source in HANDBOOK_ROLES.items():
        assert tokens.color_value(role) == HANDBOOK["color"][source]["print"], role


def test_documents_use_the_handbook_type():
    body = HANDBOOK["type"]["body"]
    typ = default_tokens().type
    assert (typ.text_family, typ.docx_text_family, typ.pptx_family) == ("Inter",) * 3
    assert typ.code_family == HANDBOOK["type"]["code"]["print_family"]
    assert (typ.body_size_pt, typ.line_height) == (body["print_size_pt"], body["line_height"])


def test_the_default_colours_pass_wcag_aa_on_paper():
    tokens = default_tokens()
    for foreground, background in (("text", "canvas"), ("muted", "canvas"), ("accent", "canvas"),
                                   ("on_solid", "accent_solid"), ("text", "code"), ("text", "stripe")):
        ratio = contrast_ratio(tokens.color_value(foreground), tokens.color_value(background))
        assert ratio >= 4.5, (foreground, background, ratio)


def test_standard_fonts_put_back_the_key_fonts_but_keep_the_colours():
    tokens = standard_fonts(default_tokens())
    key = builtin_data()["type"]
    assert tokens.type.docx_text_family == key["docx_text_family"]
    assert tokens.type.body_size_pt == key["body_size_pt"]
    assert tokens.color_value("accent") == HANDBOOK["color"]["accent"]["print"]


def test_standard_fonts_keep_a_brand_own_font(tmp_path):
    brand = tmp_path / "tokens.json"
    brand.write_text(json.dumps({"type": {"docx_text_family": "Georgia"}}), encoding="utf-8")
    assert standard_fonts(load_tokens(brand)).type.docx_text_family == "Georgia"


def test_the_bundled_fonts_exist_with_their_licences():
    for _family, relative, _weight, _style in DOCUMENT_FONTS:
        assert (FONTS_DIRECTORY / relative).is_file(), relative
    assert (FONTS_DIRECTORY / "inter" / "OFL.txt").is_file()
    assert (FONTS_DIRECTORY / "jetbrains-mono" / "OFL.txt").is_file()
    assert bundled_font_file("Inter", bold=True).name == "Inter-Bold.ttf"
    assert bundled_font_file("Calibri") is None


def test_a_word_file_embeds_inter_with_fallbacks():
    buffer = io.BytesIO()
    docx.Document().save(buffer)
    data = embed_fonts(buffer.getvalue(), ["Inter", "Calibri"])
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        table = archive.read("word/fontTable.xml").decode("utf-8")
        settings = archive.read("word/settings.xml").decode("utf-8")
        types = archive.read("[Content_Types].xml").decode("utf-8")
        part = archive.read("word/fonts/font1.odttf")
    assert sum(name.endswith(".odttf") for name in names) == 4
    assert 'w:name="Inter"' in table and 'w:val="Segoe UI"' in table
    assert "embedTrueTypeFonts" in settings and 'Extension="odttf"' in types
    regular = (FONTS_DIRECTORY / "inter" / "Inter-Regular.ttf").read_bytes()
    assert obfuscate(part, font_key(regular)) == regular
    docx.Document(io.BytesIO(data))


def test_a_word_file_without_bundled_fonts_is_unchanged():
    buffer = io.BytesIO()
    docx.Document().save(buffer)
    assert embed_fonts(buffer.getvalue(), ["Calibri"]) == buffer.getvalue()


def test_documents_are_printed_on_handbook_paper():
    from docforge.design import paper_css

    tokens = default_tokens()
    assert tokens.color_value("paper") == HANDBOOK["color"]["canvas"]["print"]
    assert tokens.color_value("canvas") != tokens.color_value("paper")  # white-on-teal stays white
    assert paper_css(tokens) == "@page { background: %s; }" % HANDBOOK["color"]["canvas"]["print"]


def test_cvs_and_letters_keep_white_paper():
    from docforge.design import paper_css

    tokens = standard_fonts(default_tokens())
    assert tokens.color_value("paper") == "#FFFFFF"
    assert paper_css(tokens) == ""


def test_a_word_page_is_painted_and_shown():
    from docforge.design.docx_fonts import paint_page

    buffer = io.BytesIO()
    docx.Document().save(buffer)
    data = paint_page(embed_fonts(buffer.getvalue(), ["Inter"]), "#F6F1E7")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        document = archive.read("word/document.xml").decode("utf-8")
        settings = archive.read("word/settings.xml").decode("utf-8")
    assert '<w:background w:color="F6F1E7"/>' in document
    assert settings.index("displayBackgroundShape") < settings.index("embedTrueTypeFonts")
    docx.Document(io.BytesIO(data))
    assert paint_page(buffer.getvalue(), "#FFFFFF") == buffer.getvalue()
