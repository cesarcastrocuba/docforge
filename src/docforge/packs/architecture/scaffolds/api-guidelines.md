---
{{ {
  "title": ("Guía de Diseño de APIs: " + (company or slug | replace('-', ' ') | title)) if spanish else ("API Design Guidelines: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "api-guidelines",
  "subtitle": ("Reglas para diseñar APIs HTTP" if spanish else "Rules for designing HTTP APIs"),
  "scope": ("APIs públicas, de socios e internas" if spanish else "Public, partner and internal APIs"),
  "openapi_version": "3.1",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto de Soluciones" if spanish else "Solution Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto de Soluciones" if spanish else "Solution Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto de Soluciones" if spanish else "Solution Architect"),
        "changes": "Estructura inicial" if spanish else "Initial skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Introducción {#sec-introduction}" if spanish else "Introduction {#sec-introduction}" }}

{{ "[TODO: Propósito de la guía y las APIs a las que se aplica.]" if spanish else "[TODO: Purpose of the guidelines and the APIs they apply to.]" }}

<!-- api-conformance -->

<!-- standards -->

# {{ "Principios {#sec-principles}" if spanish else "Principles {#sec-principles}" }}

{{ "[TODO: Las pocas convicciones de las que salen las reglas, como API primero y un contrato descrito en OpenAPI.]" if spanish else "[TODO: The few beliefs the rules follow from, such as API first and a contract described in OpenAPI.]" }}

# {{ "Reglas {#sec-rules}" if spanish else "Rules {#sec-rules}" }}

<!-- {{ "Declara data.rules con id, category, level (MUST, MUST NOT, SHOULD, SHOULD NOT o MAY), statement (con la palabra clave en mayúsculas), rationale, references y lint." if spanish else "Declare data.rules with id, category, level (MUST, MUST NOT, SHOULD, SHOULD NOT or MAY), statement (with the keyword in capitals), rationale, references and lint." }} -->

<!-- api-rules-summary -->

<!-- api-rules -->

# {{ "Errores {#sec-errors}" if spanish else "Errors {#sec-errors}" }}

{{ "Los errores se devuelven como detalles del problema (RFC 9457), con el tipo de medio application/problem+json." if spanish else "Errors are returned as problem details (RFC 9457), with the media type application/problem+json." }}

<!-- {{ "Declara data.problems con type, title, status y use para los tipos de problema propios." if spanish else "Declare data.problems with type, title, status and use for your own problem types." }} -->

<!-- api-problem-types -->

# {{ "Gobierno y Excepciones {#sec-governance}" if spanish else "Governance and Exceptions {#sec-governance}" }}

{{ "[TODO: Cómo se comprueba la conformidad (revisión, lint), cómo se concede una excepción y cómo cambia la guía.]" if spanish else "[TODO: How conformance is checked (review, linting), how an exception is granted and how the guidelines change.]" }}
