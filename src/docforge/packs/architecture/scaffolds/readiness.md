---
{{ {
  "title": ("Revisión de Preparación para Producción: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Production Readiness Review: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "readiness",
  "subtitle": ("Revisión previa al lanzamiento con los seis pilares de AWS Well-Architected" if spanish else "Pre-launch review across the six AWS Well-Architected pillars"),
  "service": company or (slug | replace('-', ' ') | title),
  "review_date": today,
  "decision": "pending",
  "reviewers": [contact.name if contact and contact.name else "Principal Architect"],
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Production Readiness Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else "Principal Architect",
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Resumen y Decisión {#sec-summary_and_decision}" if spanish else "Summary and Decision {#sec-summary_and_decision}" }}

{{ "[TODO: Qué se lanza, cuándo, qué se revisó y qué decisión se propone. La decisión del frontmatter es 'pending' hasta que el panel firme.]" if spanish else "[TODO: What launches, when, what was reviewed and which decision is proposed. The frontmatter decision stays 'pending' until the panel signs.]" }}

<!-- standards -->

# {{ "Alcance y Descripción del Servicio {#sec-scope_and_service}" if spanish else "Scope and Service Description {#sec-scope_and_service}" }}

{{ "[TODO: Servicio, usuarios, dependencias, datos que maneja y qué queda fuera de esta revisión.]" if spanish else "[TODO: Service, users, dependencies, the data it handles and what this review leaves out.]" }}

# {{ "Método de Revisión {#sec-review_method}" if spanish else "Review Method {#sec-review_method}" }}

{{ "[TODO: Panel revisor, sesiones, pruebas y evidencias revisadas, y cómo se puntuó cada pilar de AWS Well-Architected.]" if spanish else "[TODO: Review panel, sessions, tests and evidence examined, and how each AWS Well-Architected pillar was scored.]" }}

# {{ "Resultados por Pilar {#sec-results_by_pillar}" if spanish else "Results by Pillar {#sec-results_by_pillar}" }}

<!-- {{ "Un apartado por pilar de AWS Well-Architected. La tabla se genera desde data.checklist en el marcador readiness-summary." if spanish else "One part per AWS Well-Architected pillar. The table is generated from data.checklist at the readiness-summary marker." }} -->

<!-- readiness-summary -->

# {{ "Puntos Abiertos y Condiciones {#sec-open_items}" if spanish else "Open Items and Conditions {#sec-open_items}" }}

<!-- {{ "Elementos parciales o no cumplidos, por riesgo, con responsable y vencimiento. La tabla se genera en el marcador readiness-open-items." if spanish else "Partial and not-met items, by risk, with owner and due date. The table is generated at the readiness-open-items marker." }} -->

<!-- readiness-open-items -->

# {{ "Aprobación {#sec-sign_off}" if spanish else "Sign-off {#sec-sign_off}" }}

{% if spanish -%}
| Nombre | Rol | Decisión | Fecha |
| :--- | :--- | :--- | :--- |
| [TODO: Revisor] | [TODO: Rol en el panel] | [TODO: Go, condiciones o no go] | [TODO: Fecha] |
{%- else -%}
| Name | Role | Decision | Date |
| :--- | :--- | :--- | :--- |
| [TODO: Reviewer] | [TODO: Role in the panel] | [TODO: Go, conditions or no go] | [TODO: Date] |
{%- endif %}
