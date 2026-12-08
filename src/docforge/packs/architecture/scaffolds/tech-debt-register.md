---
{{ {
  "title": ("Registro de Deuda Técnica: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Technical Debt Register: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "tech-debt-register",
  "subtitle": ("Partidas, principal, interés y plan de pago" if spanish else "Items, principal, interest and repayment"),
  "system": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto de Software" if spanish else "Software Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto de Software" if spanish else "Software Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto de Software" if spanish else "Software Architect"),
        "changes": "Estructura inicial" if spanish else "Initial skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Contexto y Alcance {#sec-context}" if spanish else "Context and Scope {#sec-context}" }}

{{ "[TODO: El sistema o portafolio, cómo se detecta la deuda y la unidad de principal e interés.]" if spanish else "[TODO: The system or portfolio, how debt is found and the unit used for principal and interest.]" }}

<!-- standards -->

# {{ "Resumen de la Deuda {#sec-summary}" if spanish else "Debt Summary {#sec-summary}" }}

<!-- {{ "Declara data.items con id, name, description, consequences, remediation, reporter, assignee, type, quadrant, principal, interest, status, found, target, risk y adr." if spanish else "Declare data.items with id, name, description, consequences, remediation, reporter, assignee, type, quadrant, principal, interest, status, found, target, risk and adr." }} -->

<!-- debt-summary -->

<!-- debt-quadrant -->

# {{ "Registro de Deuda {#sec-register}" if spanish else "Debt Register {#sec-register}" }}

<!-- debt-register -->

# {{ "Partidas de Deuda Técnica {#sec-items}" if spanish else "Technical Debt Items {#sec-items}" }}

{{ "Cada partida sigue la plantilla de partida de deuda técnica: nombre, descripción, consecuencias, enfoque de remediación e informante o responsable." if spanish else "Each item follows the technical debt item template: name, description, consequences, remediation approach and reporter or assignee." }}

<!-- debt-items -->

# {{ "Plan de Pago {#sec-repayment}" if spanish else "Repayment Plan {#sec-repayment}" }}

{{ "[TODO: Qué partidas se pagan en qué iteración o versión, y la parte de la capacidad reservada.]" if spanish else "[TODO: Which items are repaid in which iteration or release, and the share of capacity set aside.]" }}
