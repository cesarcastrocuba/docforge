---
{{ {
  "title": (("Informe Breve: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Briefing: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "briefing",
  "study": "study.json",
  "chapters": [1],
  "book": company or (slug | replace('-', ' ') | title),
  "edition": "1.0.0",
  "language": language,
  "date": "2026-12-17"
} | yaml_dump -}}
---

# {{ "Propósito {#sec-purpose}" if spanish else "Purpose {#sec-purpose}" }}

{{ "[TODO: Qué reunión o decisión sirve el informe y quién lo lee. Genera study.json en el libro con `handbookforge study --edition <versión>` y cópialo junto a este borrador.]" if spanish else "[TODO: Which meeting or decision the briefing serves and who reads it. Write study.json in the book with `handbookforge study --edition <version>` and copy it beside this draft.]" }}

# {{ "Informe {#sec-briefing}" if spanish else "Briefing {#sec-briefing}" }}

<!-- briefing -->
