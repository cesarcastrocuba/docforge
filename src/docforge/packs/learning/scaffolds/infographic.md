---
{{ {
  "title": (("Infografía: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Infographic: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "infographic",
  "study": "study.json",
  "chapters": [1],
  "decisions": 1,
  "book": company or (slug | replace('-', ' ') | title),
  "edition": "1.0.0",
  "language": language,
  "date": "2026-12-17"
} | yaml_dump -}}
---

# {{ "Cómo leerla {#sec-about}" if spanish else "How to Read It {#sec-about}" }}

{{ "[TODO: Qué capítulo y edición dibuja y para quién. Añade a mano, citando el libro, una pirámide, una línea de tiempo o cifras clave si el capítulo las tiene. Genera study.json en el libro con `handbookforge study --edition <versión>` y cópialo junto a este borrador.]" if spanish else "[TODO: Which book and edition it summarizes, for whom and why it is worth reading. Write study.json in the book with `handbookforge study --edition <version>` and copy it beside this draft.]" }}

# {{ "El capítulo de un vistazo {#sec-figures}" if spanish else "The Chapter at a Glance {#sec-figures}" }}

<!-- infographic -->
