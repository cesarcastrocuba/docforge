---
{{ {
  "title": (("Matriz de Controles: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Control Matrix: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "control-matrix",
  "scope": company or (slug | replace('-', ' ') | title),
  "framework": "iso27001-2022",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": "Seguridad de la información" if spanish else "Information security",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Seguridad de la información" if spanish else "Information security"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Seguridad de la información" if spanish else "Information security"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance y Contexto {#sec-scope_and_context}" if spanish else "Scope and Context {#sec-scope_and_context}" }}

{{ "[TODO: El alcance del sistema de gestión y lo que protegen los controles.]" if spanish else "[TODO: The scope of the management system and what the controls protect.]" }}

<!-- standards -->

# {{ "Método {#sec-method}" if spanish else "Method {#sec-method}" }}

{{ "[TODO: Cómo se eligieron los controles a partir de la evaluación de riesgos y quién los aprobó.]" if spanish else "[TODO: How controls were selected from the risk assessment and who approved them.]" }}

# {{ "Declaración de Aplicabilidad {#sec-statement_of_applicability}" if spanish else "Statement of Applicability {#sec-statement_of_applicability}" }}

{{ "[TODO: Cada control, aplicable o no, generado desde data.controls.]" if spanish else "[TODO: Every control, applicable or not, generated from data.controls.]" }}

<!-- control-summary -->

<!-- control-matrix -->

# {{ "Exclusiones {#sec-exclusions}" if spanish else "Exclusions {#sec-exclusions}" }}

{{ "[TODO: Los controles excluidos y por qué se excluye cada uno.]" if spanish else "[TODO: The excluded controls and why each one is excluded.]" }}

<!-- control-exclusions -->

# {{ "Estado de Implantación {#sec-implementation_status}" if spanish else "Implementation Status {#sec-implementation_status}" }}

{{ "[TODO: Hasta dónde están implantados los controles, por tema.]" if spanish else "[TODO: How far the controls are implemented, by theme.]" }}

<!-- control-coverage -->

# {{ "Brechas y Tratamiento {#sec-gaps_and_treatment}" if spanish else "Gaps and Treatment {#sec-gaps_and_treatment}" }}

{{ "[TODO: Los controles aún no implantados, el plan y el responsable.]" if spanish else "[TODO: The controls not yet implemented, the plan and the owner.]" }}

# {{ "Aprobación {#sec-approval}" if spanish else "Approval {#sec-approval}" }}

{{ "[TODO: Quién aprobó la matriz y cuándo se revisa.]" if spanish else "[TODO: Who approved the matrix and when it is reviewed.]" }}
