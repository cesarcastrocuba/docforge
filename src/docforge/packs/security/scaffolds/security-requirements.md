---
{{ {
  "title": (("Requisitos de Seguridad: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Security Requirements: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "security-requirements",
  "system": company or (slug | replace('-', ' ') | title),
  "target_level": 2,
  "asvs_version": "5.0.0",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": "Arquitectura de seguridad" if spanish else "Security architecture",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitectura de seguridad" if spanish else "Security architecture"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Arquitectura de seguridad" if spanish else "Security architecture"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

{{ "[TODO: La aplicación, sus usuarios y los datos que maneja.]" if spanish else "[TODO: The application, its users and the data it handles.]" }}

<!-- standards -->

# {{ "Nivel Objetivo {#sec-target_level}" if spanish else "Target Level {#sec-target_level}" }}

{{ "[TODO: El nivel de ASVS que debe cumplir y por qué.]" if spanish else "[TODO: The ASVS level the application must meet and why.]" }}

<!-- requirements-summary -->

# {{ "Requisitos {#sec-requirements}" if spanish else "Requirements {#sec-requirements}" }}

{{ "[TODO: Cada requisito, su estado y su evidencia, generado desde data.requirements.]" if spanish else "[TODO: Every requirement, its status and its evidence, generated from data.requirements.]" }}

<!-- requirements-table -->

# {{ "Brechas y Plan {#sec-gaps_and_plan}" if spanish else "Gaps and Plan {#sec-gaps_and_plan}" }}

{{ "[TODO: Los requisitos no cumplidos en el nivel objetivo, con responsables y fechas.]" if spanish else "[TODO: The requirements not met at the target level, with owners and dates.]" }}

<!-- requirements-gaps -->

# {{ "Verificación {#sec-verification}" if spanish else "Verification {#sec-verification}" }}

{{ "[TODO: Cómo se verifican los requisitos: pruebas, revisiones y herramientas.]" if spanish else "[TODO: How the requirements are verified: tests, reviews and tools.]" }}

# {{ "Excepciones {#sec-exceptions}" if spanish else "Exceptions {#sec-exceptions}" }}

{{ "[TODO: Excepciones aceptadas, quién las aceptó y hasta cuándo.]" if spanish else "[TODO: Accepted exceptions, who accepted them and until when.]" }}
