---
{{ {
  "title": ("Visión de Arquitectura: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Architecture Vision: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "arch-vision",
  "initiative": company or (slug | replace('-', ' ') | title),
  "sponsor": contact.name if contact and contact.name else "Executive Sponsor",
  "version": "1.0.0",
  "status": "draft",
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Architecture Review Board"],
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

# {{ "Problema y Oportunidad {#sec-problem_and_opportunity}" if spanish else "Problem and Opportunity {#sec-problem_and_opportunity}" }}

{{ "[TODO: Describir el problema empresarial y la oportunidad estratégica que aborda la iniciativa.]" if spanish else "[TODO: Describe the business problem and strategic opportunity addressed by the initiative.]" }}

<!-- standards -->

# {{ "Objetivos de Negocio y Motores {#sec-business_goals_and_drivers}" if spanish else "Business Goals and Drivers {#sec-business_goals_and_drivers}" }}

{{ "[TODO: Detallar los objetivos estratégicos y los motores de cambio que impulsan la transformación.]" if spanish else "[TODO: Detail strategic business goals and drivers compelling the transformation.]" }}

# {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

{{ "[TODO: Definir los límites organizativos, funcionales y tecnológicos dentro y fuera de alcance.]" if spanish else "[TODO: Define organisational, functional, and technological in-scope and out-of-scope boundaries.]" }}

# {{ "Partes Interesadas y Preocupaciones {#sec-stakeholders_and_concerns}" if spanish else "Stakeholders and Concerns {#sec-stakeholders_and_concerns}" }}

{{ "Mapa de partes interesadas clasificado según poder e interés (TOGAF ADM Fase A):" if spanish else "Stakeholder power and interest map (TOGAF ADM Phase A):" }}

<!-- vision-stakeholder-map -->

# {{ "Restricciones {#sec-constraints}" if spanish else "Constraints {#sec-constraints}" }}

{{ "[TODO: Restricciones de negocio, financieras, temporales, técnicas y regulatorias que condicionan el diseño.]" if spanish else "[TODO: Business, financial, time, technical, and regulatory constraints conditioning the design.]" }}

# {{ "Principios de Aplicación {#sec-principles_that_apply}" if spanish else "Principles That Apply {#sec-principles_that_apply}" }}

{{ "[TODO: Enumerar los principios de arquitectura rectores aplicables a esta iniciativa.]" if spanish else "[TODO: List governing architecture principles applicable to this initiative.]" }}

# {{ "Resumen de la Arquitectura de Partida {#sec-baseline_architecture}" if spanish else "Baseline Architecture Summary {#sec-baseline_architecture}" }}

{{ "[TODO: Resumen de alto nivel del estado actual, capacidades existentes y deficiencias técnicas.]" if spanish else "[TODO: High-level summary of current state, existing capabilities, and technical shortcomings.]" }}

# {{ "Visión de la Arquitectura Objetivo {#sec-target_vision}" if spanish else "Target Architecture Vision {#sec-target_vision}" }}

{{ "[TODO: Visión global del estado objetivo y nuevas capacidades de negocio y tecnológicas habilitadas.]" if spanish else "[TODO: High-level vision of the target state and new business and technological capabilities enabled.]" }}

# {{ "Propuesta de Valor y KPIs {#sec-value_proposition_and_kpis}" if spanish else "Value Proposition and KPIs {#sec-value_proposition_and_kpis}" }}

{{ "Métricas clave de éxito y valores objetivo esperados:" if spanish else "Key performance indicators and expected target values:" }}

{% if spanish -%}
| Indicador Clave (KPI) | Línea Base | Valor Objetivo |
| :--- | :--- | :--- |
| Tiempo medio de respuesta | 1200 ms | < 250 ms |
| Disponibilidad del servicio | 99.0% | >= 99.95% |
| Tasa de automatización | 35% | >= 85% |
{%- else -%}
| Key Performance Indicator (KPI) | Baseline | Target Value |
| :--- | :--- | :--- |
| Mean response time | 1200 ms | < 250 ms |
| Service availability | 99.0% | >= 99.95% |
| Automation rate | 35% | >= 85% |
{%- endif %}

# {{ "Riesgos y Mitigaciones {#sec-risks}" if spanish else "Risks and Mitigations {#sec-risks}" }}

{{ "[TODO: Identificar los riesgos de transformación de arquitectura, su criticidad y medidas de mitigación.]" if spanish else "[TODO: Identify architecture transformation risks, criticality, and mitigations.]" }}

# {{ "Próximos Pasos {#sec-next_steps}" if spanish else "Next Steps {#sec-next_steps}" }}

{{ "[TODO: Próximos pasos hacia la Declaración de Trabajo de Arquitectura (Statement of Architecture Work).]" if spanish else "[TODO: Next steps leading toward the Statement of Architecture Work.]" }}
