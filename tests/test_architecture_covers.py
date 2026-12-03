"""Word covers of architecture documents list each type's own fields."""

from __future__ import annotations


import pytest
from docx import Document

from docforge.packs import frontmatter_model
from docforge.packs.architecture.fields import FIELDS
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.docx_renderer import DocxRenderer
from support import builtin_templates

TEMPLATES = builtin_templates()


@pytest.mark.parametrize("doc_type", sorted(set(FIELDS) - {"adr"}))
def test_every_covered_type_declares_cover_fields(doc_type):
    model = FIELDS[doc_type]
    assert model.COVER_FIELDS, doc_type
    for attribute, label_es, label_en, _ in model.COVER_FIELDS:
        assert label_es and label_en
        assert hasattr(frontmatter_model(doc_type), attribute) or attribute in frontmatter_model(
            doc_type
        ).model_fields, (doc_type, attribute)


def test_cover_meta_is_localized_and_skips_empty_values():
    model = frontmatter_model("sad")
    fm = model.model_validate(
        {"title": "Tienda", "doc_type": "sad", "system": "Tienda", "version": "1.0",
         "status": "draft", "language": "es"}
    )
    assert fm.cover_meta == {"Sistema": "Tienda", "Versión": "1.0", "Estado": "draft"}


def test_numbered_ids_show_with_their_prefix():
    model = frontmatter_model("rfc")
    fm = model.model_validate(
        {"title": "T", "doc_type": "rfc", "rfc_id": 3, "status": "accepted",
         "resulting_adr": 7, "language": "en"}
    )
    assert fm.cover_meta["RFC"] == "RFC-0003"
    assert fm.cover_meta["Resulting ADR"] == "ADR-0007"


def test_sad_word_cover_lists_its_fields(tmp_path):
    (tmp_path / "resources").mkdir()
    draft = tmp_path / "workspace" / "sad" / "shop" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: \"Shop\"\ndoc_type: sad\nsystem: Shop Platform\nversion: \"2.1\"\n"
        "status: approved\nowner: Platform Board\nlanguage: en\n---\n\n# Introduction\n\nText.\n",
        encoding="utf-8",
    )
    output = draft.with_name("draft.docx")

    assert DocxRenderer().render(parse_draft_markdown(draft, root=tmp_path), output, TEMPLATES).success

    text = "\n".join(paragraph.text for paragraph in Document(str(output)).paragraphs)
    for expected in ("System: Shop Platform", "Version: 2.1", "Status: approved", "Owner: Platform Board"):
        assert expected in text
