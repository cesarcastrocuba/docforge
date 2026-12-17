---
{{ {
  "title": (("Guía de Estudio: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Study Guide: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "study-guide",
  "study": "study.json",
  "chapters": [1],
  "book": company or (slug | replace('-', ' ') | title),
  "edition": "1.0.0",
  "language": language,
  "date": "2026-12-17"
} | yaml_dump -}}
---

# {{ "Cómo usar esta guía {#sec-how_to_use}" if spanish else "How to Use This Guide {#sec-how_to_use}" }}

{{ "[TODO: Para quién es la guía y cómo estudiar los capítulos. Genera study.json en el libro con `handbookforge study --edition <versión>` y cópialo junto a este borrador.]" if spanish else "[TODO: Who the guide is for and how to study the chapters. Write study.json in the book with `handbookforge study --edition <version>` and copy it beside this draft.]" }}

# {{ "Capítulos {#sec-chapters}" if spanish else "Chapters {#sec-chapters}" }}

<!-- study-guide -->
