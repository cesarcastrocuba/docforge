---
{{ {
  "title": (("Tarjetas de Estudio: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Flashcards: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "flashcards",
  "study": "study.json",
  "chapters": [1],
  "book": company or (slug | replace('-', ' ') | title),
  "edition": "1.0.0",
  "language": language,
  "date": "2026-12-17"
} | yaml_dump -}}
---

# {{ "Cómo Usarlas {#sec-how_to_use}" if spanish else "How to Use Them {#sec-how_to_use}" }}

{{ "[TODO: Para quién son las tarjetas y cómo repasarlas. Genera study.json en el libro con `handbookforge study --edition <versión>` y cópialo junto a este borrador.]" if spanish else "[TODO: Who the cards are for and how to review them. Write study.json in the book with `handbookforge study --edition <version>` and copy it beside this draft.]" }}

# {{ "Tarjetas {#sec-cards}" if spanish else "Cards {#sec-cards}" }}

<!-- flashcards -->
