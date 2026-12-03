---
{{ {
  "title": ("Registro de Riesgos: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Risk Register: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "risk-register",
  "subtitle": ("Riesgos, supuestos, incidencias, dependencias y deuda técnica" if spanish else "Risks, assumptions, issues, dependencies and technical debt"),
  "initiative": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto de Soluciones" if spanish else "Solution Architect"),
  "review_date": today,
  "scale": 5,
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
        "changes": "Registro inicial de riesgos" if spanish else "Initial risk register"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Contexto y Alcance {#sec-context_and_scope}" if spanish else "Context and Scope {#sec-context_and_scope}" }}

<!-- {{ "Iniciativa, objetivos y límites del registro (ISO 31000:2018, 6.3.2 y 6.3.3). Qué cubre el registro y qué no." if spanish else "Initiative, objectives and the bounds of the register (ISO 31000:2018, 6.3.2 and 6.3.3). What the register covers and what it leaves out." }} -->

<!-- standards -->

# {{ "Criterios de Riesgo {#sec-risk_criteria}" if spanish else "Risk Criteria {#sec-risk_criteria}" }}

{{ "Solo los riesgos y la deuda técnica se puntúan: cada uno de ellos se valora de 1 a 5 en probabilidad y en impacto, y la puntuación es el producto de ambas, de 1 a 25; los supuestos, las incidencias y las dependencias llevan responsable, fecha y estado. Las bandas son una decisión de DocForge: alto desde 15, medio de 6 a 14 y bajo hasta 5. El apetito de riesgo de la iniciativa se declara aquí, en prosa, y los elementos que lo superan llevan tratamiento." if spanish else "Only risks and technical debt are scored: each is rated from 1 to 5 on likelihood and on impact, and the score is the product of the two, from 1 to 25; assumptions, issues and dependencies carry an owner, a date and a status. The bands are DocForge's choice: high from 15, medium from 6 to 14 and low up to 5. The initiative's risk appetite is stated here, in prose, and items that exceed it carry a treatment." }}

# {{ "Resumen del Registro {#sec-register_summary}" if spanish else "Register Summary {#sec-register_summary}" }}

<!-- {{ "Recuento por tipo y por banda, abiertos y cerrados; se genera desde data.items." if spanish else "Count per kind and per band, open and closed; generated from data.items." }} -->

<!-- risk-summary -->

<!-- {{ "Registro RAID generado: supuestos, incidencias y dependencias." if spanish else "Generated RAID log: assumptions, issues and dependencies." }} -->

<!-- raid-log -->

# {{ "Riesgos {#sec-risks}" if spanish else "Risks {#sec-risks}" }}

<!-- {{ "Matriz de probabilidad × impacto y registro ordenado por puntuación, de mayor a menor." if spanish else "Likelihood × impact matrix and the register ordered by score, highest first." }} -->

<!-- risk-matrix -->

<!-- risk-register -->

# {{ "Supuestos {#sec-assumptions}" if spanish else "Assumptions {#sec-assumptions}" }}

<!-- {{ "Qué se da por cierto sin prueba, y qué ocurre si no se cumple." if spanish else "What is taken as true without proof, and what happens if it does not hold." }} -->

# {{ "Incidencias {#sec-issues}" if spanish else "Issues {#sec-issues}" }}

<!-- {{ "Problemas ya materializados y su resolución." if spanish else "Problems that have already materialised and their resolution." }} -->

# {{ "Dependencias {#sec-dependencies}" if spanish else "Dependencies {#sec-dependencies}" }}

<!-- {{ "Equipos, proveedores o sistemas externos de los que depende la iniciativa." if spanish else "Teams, suppliers or external systems the initiative depends on." }} -->

# {{ "Deuda Técnica {#sec-technical_debt}" if spanish else "Technical Debt {#sec-technical_debt}" }}

<!-- {{ "Deuda puntuada con el mismo producto de probabilidad e impacto; es una decisión de DocForge." if spanish else "Debt scored with the same likelihood × impact product; this is DocForge's choice." }} -->

# {{ "Plan de Tratamiento {#sec-treatment_plan}" if spanish else "Treatment Plan {#sec-treatment_plan}" }}

<!-- {{ "Opción elegida por elemento (evitar, reducir, compartir, retener o aprovechar una oportunidad), responsable, fecha y criterio de eficacia (ISO 31000:2018, 6.5.2 y 6.5.3). Un riesgo alto retenido exige una aceptación explícita del responsable." if spanish else "Option per item (avoid, reduce, share, retain or pursue), owner, date and effectiveness measure (ISO 31000:2018, 6.5.2 and 6.5.3). A retained high risk needs an explicit acceptance by the owner." }} -->

# {{ "Seguimiento y Revisión {#sec-monitoring_and_review}" if spanish else "Monitoring and Review {#sec-monitoring_and_review}" }}

<!-- {{ "Frecuencia de revisión, indicadores y quién informa a quién (ISO 31000:2018, 6.6 y 6.7)." if spanish else "Review cadence, indicators and who reports to whom (ISO 31000:2018, 6.6 and 6.7)." }} -->
