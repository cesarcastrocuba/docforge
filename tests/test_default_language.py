"""English is the default language for new drafts and for drafts that omit it."""

from __future__ import annotations

from pathlib import Path

from docforge.longdoc.processor import is_spanish_frontmatter
from docforge.models.document import DocumentFrontmatter
from docforge.packs import clear_cache
from docforge.renderers.base import is_spanish, parse_draft_markdown
from docforge.scaffold import create_document_scaffold


def test_a_draft_without_language_is_english(tmp_path: Path):
    assert DocumentFrontmatter.model_fields["language"].default == "en"
    draft = tmp_path / "draft.md"
    draft.write_text("---\ntitle: Report\ndoc_type: generic\n---\n\n# Report\n", encoding="utf-8")
    fm = parse_draft_markdown(draft).frontmatter
    assert fm.language == "en"
    assert not is_spanish(fm)
    assert not is_spanish_frontmatter(fm)


def test_new_drafts_are_english_unless_asked(tmp_path: Path):
    clear_cache()
    english = create_document_scaffold(tmp_path, "pay", doc_type="sad")[0].read_text(encoding="utf-8")
    assert "language: en" in english and "Introduction and Goals" in english
    spanish = create_document_scaffold(tmp_path, "pagos", doc_type="sad", language="es")[0].read_text(encoding="utf-8")
    assert "language: es" in spanish and "Introducción y Objetivos" in spanish
