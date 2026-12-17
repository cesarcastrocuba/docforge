---
{{ {
  "title": (("Cuestionario: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Quiz: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "quiz",
  "study": "study.json",
  "chapters": [1],
  "book": company or (slug | replace('-', ' ') | title),
  "edition": "1.0.0",
  "language": language,
  "date": "2026-12-17"
} | yaml_dump -}}
---

# {{ "Instrucciones {#sec-instructions}" if spanish else "Instructions {#sec-instructions}" }}

{{ "[TODO: Qué capítulos cubre, cuánto tiempo dar y cómo se puntúa. Genera study.json en el libro con `handbookforge study --edition <versión>` y cópialo junto a este borrador.]" if spanish else "[TODO: Which chapters it covers, how long to allow and how it is scored. Write study.json in the book with `handbookforge study --edition <version>` and copy it beside this draft.]" }}

# {{ "Preguntas {#sec-questions}" if spanish else "Questions {#sec-questions}" }}

<!-- quiz -->

# {{ "Respuestas {#sec-answers}" if spanish else "Answers {#sec-answers}" }}

<!-- quiz-answers -->
