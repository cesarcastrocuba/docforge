---
{{ {
  "title": (("Revisión de Arquitectura: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Architecture Review: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "arch-review",
  "system": company or (slug | replace('-', ' ') | title),
  "review_date": "2026-11-22",
  "reviewers": [contact.name if contact and contact.name else ("Revisor principal" if spanish else "Lead reviewer")],
  "scope": ("Límites del sistema y atributos de calidad revisados" if spanish else "System boundaries and reviewed quality attributes"),
  "method": "lightweight",
  "language": language,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Revisor principal" if spanish else "Lead reviewer"),
    "reviewers": ["Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Revisor principal" if spanish else "Lead reviewer"),
        "changes": "Estructura inicial de la revisión" if spanish else "Initial review skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Resumen Ejecutivo {#sec-executive_summary}" if spanish else "Executive Summary {#sec-executive_summary}" }}

{{ "[TODO: Veredicto de la revisión y hallazgos principales.]" if spanish else "[TODO: Review verdict and headline findings.]" }}

<!-- standards -->

# {{ "Alcance y Método {#sec-scope_and_method}" if spanish else "Scope and Method {#sec-scope_and_method}" }}

{{ "[TODO: Qué se revisó, contra qué descripción ISO/IEC/IEEE 42010 y con qué método ATAM.]" if spanish else "[TODO: What was reviewed, against which ISO/IEC/IEEE 42010 description and with which ATAM method.]" }}

# {{ "Impulsores de Negocio {#sec-business_drivers}" if spanish else "Business Drivers {#sec-business_drivers}" }}

{{ "[TODO: Objetivos de negocio y restricciones que condicionan la arquitectura.]" if spanish else "[TODO: Business goals and constraints that shape the architecture.]" }}

# {{ "Enfoques Arquitectónicos {#sec-architectural_approaches}" if spanish else "Architectural Approaches {#sec-architectural_approaches}" }}

{{ "[TODO: Patrones y tácticas que usa la arquitectura y el atributo de calidad al que sirve cada uno.]" if spanish else "[TODO: The patterns and tactics the architecture uses and the quality attribute each one serves.]" }}

# {{ "Árbol de Utilidad de Atributos de Calidad {#sec-quality_attribute_utility_tree}" if spanish else "Quality Attribute Utility Tree {#sec-quality_attribute_utility_tree}" }}

{{ "[TODO: Registra cada escenario en el archivo declarado en data.utility_tree, con attribute, refinement, id, scenario, importance y difficulty (H, M o L).]" if spanish else "[TODO: Record each scenario in the file declared by data.utility_tree, with attribute, refinement, id, scenario, importance and difficulty (H, M or L).]" }}

<!-- utility-tree -->

# {{ "Escenarios Analizados {#sec-scenarios_analysed}" if spanish else "Scenarios Analysed {#sec-scenarios_analysed}" }}

{{ "[TODO: Escenarios con estímulo, respuesta y medida.]" if spanish else "[TODO: Scenarios with stimulus, response and measure.]" }}

# {{ "Hallazgos {#sec-findings}" if spanish else "Findings {#sec-findings}" }}

{{ "[TODO: Registra los hallazgos en el archivo declarado en data.findings.]" if spanish else "[TODO: Record the findings in the file declared by data.findings.]" }}

<!-- review-findings -->

{{ "Recuento por gravedad y estado:" if spanish else "Count per severity and status:" }}

<!-- review-summary -->

# {{ "Riesgos y No Riesgos {#sec-risks_and_non_risks}" if spanish else "Risks and Non-Risks {#sec-risks_and_non_risks}" }}

{{ "[TODO: Riesgos arquitectónicos y decisiones que la revisión considera seguras.]" if spanish else "[TODO: Architectural risks and decisions the review considers safe.]" }}

# {{ "Temas de Riesgo {#sec-risk_themes}" if spanish else "Risk Themes {#sec-risk_themes}" }}

{{ "[TODO: Agrupa los riesgos en temas y nombra el impulsor de negocio que amenaza cada tema.]" if spanish else "[TODO: Group the risks into themes and name the business driver each theme threatens.]" }}

# {{ "Puntos de Sensibilidad y Compromisos {#sec-sensitivity_points_and_trade_offs}" if spanish else "Sensitivity Points and Trade-offs {#sec-sensitivity_points_and_trade_offs}" }}

{{ "[TODO: Puntos de sensibilidad y compromisos entre atributos de calidad.]" if spanish else "[TODO: Sensitivity points and trade-offs between quality attributes.]" }}

# {{ "Recomendaciones {#sec-recommendations}" if spanish else "Recommendations {#sec-recommendations}" }}

1. {{ "[TODO: Acción recomendada y prioridad]" if spanish else "[TODO: Recommended action and priority]" }}

# {{ "Plan de Acción {#sec-action_plan}" if spanish else "Action Plan {#sec-action_plan}" }}

{{ "[TODO: Responsable, fecha y estado de cada acción.]" if spanish else "[TODO: Owner, due date and status for each action.]" }}

# {{ "Anexos {#sec-annexes}" if spanish else "Annexes {#sec-annexes}" }}

{{ "[TODO: Evidencia, cuestionarios y material complementario.]" if spanish else "[TODO: Evidence, questionnaires and supporting material.]" }}
