---
{{ {
  "title": (("Resumen Ejecutivo: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Executive Summary: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "executive-summary",
  "study": "study.json",
  "chapters": [],
  "book": company or (slug | replace('-', ' ') | title),
  "edition": "1.0.0",
  "language": language,
  "date": "2026-12-17"
} | yaml_dump -}}
---

# {{ "El libro {#sec-about}" if spanish else "About the Book {#sec-about}" }}

{{ "[TODO: Qué libro y edición resume, para quién y por qué leerlo. Genera study.json en el libro con `handbookforge study --edition <versión>` y cópialo junto a este borrador.]" if spanish else "[TODO: Which book and edition it summarizes, for whom and why it is worth reading. Write study.json in the book with `handbookforge study --edition <version>` and copy it beside this draft.]" }}

# {{ "Capítulo a capítulo {#sec-summary}" if spanish else "Chapter by Chapter {#sec-summary}" }}

<!-- executive-summary -->
