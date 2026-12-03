---
{{ {
  "title": ("Principios de Arquitectura: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Architecture Principles: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "principles",
  "scope": company or (slug | replace('-', ' ') | title),
  "owner": contact.name if contact and contact.name else "Architecture Review Board",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Architecture Review Board",
    "reviewers": ["Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else "Architecture Review Board",
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Propósito y Alcance {#sec-purpose}" if spanish else "Purpose and Scope {#sec-purpose}" }}

{{ "[TODO: Qué decisiones de arquitectura gobiernan estos principios y a qué organización aplican.]" if spanish else "[TODO: Which architecture decisions these principles govern and which organisation they apply to.]" }}

<!-- standards -->

# {{ "Principios {#sec-principles}" if spanish else "Principles {#sec-principles}" }}

{{ "Cada principio sigue la plantilla de TOGAF: un nombre y los apartados de declaración, justificación e implicaciones. El dominio agrupa cada principio en negocio, datos, aplicación o tecnología." if spanish else "Every principle follows the TOGAF template: a name plus statement, rationale and implications. The domain groups each principle under business, data, application or technology." }}

## P-01 · {{ "Los datos son un activo compartido" if spanish else "Data is a shared asset" }}

**{{ "Dominio" if spanish else "Domain" }}:** data

### {{ "Declaración" if spanish else "Statement" }}

{{ "[TODO: Una frase que enuncia la regla.]" if spanish else "[TODO: One sentence that states the rule.]" }}

### {{ "Justificación" if spanish else "Rationale" }}

{{ "[TODO: Por qué el principio importa y qué riesgo evita.]" if spanish else "[TODO: Why the principle matters and which risk it avoids.]" }}

### {{ "Implicaciones" if spanish else "Implications" }}

{{ "[TODO: Qué exige en procesos, herramientas o presupuesto.]" if spanish else "[TODO: What it requires in process, tooling or budget.]" }}

### {{ "Estado" if spanish else "Status" }}

{{ "Propuesto" if spanish else "Proposed" }}

# {{ "Estándares y Directrices {#sec-standards}" if spanish else "Standards and Guidelines {#sec-standards}" }}

{{ "[TODO: Estándares obligatorios, recomendados y su ámbito de aplicación.]" if spanish else "[TODO: Mandatory and recommended standards and where each applies.]" }}

# {{ "Proceso de Excepciones y Exenciones {#sec-exceptions}" if spanish else "Exceptions and Waivers Process {#sec-exceptions}" }}

1. {{ "Solicitud con el principio afectado, el motivo y la duración." if spanish else "Request naming the affected principle, the reason and the duration." }}
2. {{ "Evaluación del riesgo por el equipo de arquitectura." if spanish else "Risk assessment by the architecture team." }}
3. {{ "Aprobación, plazo de caducidad y revisión en la siguiente iteración." if spanish else "Approval, expiry date and review in the next iteration." }}

# {{ "Gobierno y Revisión {#sec-governance}" if spanish else "Governance and Review {#sec-governance}" }}

{{ "[TODO: Responsables, cadencia de revisión y criterios de retirada de un principio.]" if spanish else "[TODO: Owners, review cadence and the criteria to retire a principle.]" }}
