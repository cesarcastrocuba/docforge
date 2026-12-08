---
{{ {
  "title": ("Caso de Negocio: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Business Case: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "business-case",
  "subtitle": ("Modelo de cinco casos" if spanish else "Five Case Model"),
  "proposal": (slug | replace('-', ' ') | title),
  "stage": "obc",
  "currency": "EUR",
  "discount_rate": 3.5,
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
    "reviewers": ["Comité de Inversiones" if spanish else "Investment Committee"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
        "changes": "Estructura inicial del caso de negocio" if spanish else "Initial business case skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Resumen Ejecutivo {#sec-executive_summary}" if spanish else "Executive Summary {#sec-executive_summary}" }}

{{ "[TODO: La propuesta, la opción preferida, su coste y su valor, y la decisión que se pide.]" if spanish else "[TODO: The proposal, the preferred option, its cost and value, and the decision asked for.]" }}

<!-- standards -->

# {{ "Caso Estratégico {#sec-strategic_case}" if spanish else "Strategic Case {#sec-strategic_case}" }}

{{ "[TODO: Encaje estratégico, situación actual y necesidades de negocio.]" if spanish else "[TODO: Strategic fit, existing arrangements and business needs.]" }}

<!-- {{ "Declara data.objectives con id, objective, measure, target y by." if spanish else "Declare data.objectives with id, objective, measure, target and by." }} -->

<!-- spending-objectives -->

{{ "[TODO: Alcance, beneficios, riesgos, restricciones y dependencias.]" if spanish else "[TODO: Scope, benefits, risks, constraints and dependencies.]" }}

# {{ "Caso Económico {#sec-economic_case}" if spanish else "Economic Case {#sec-economic_case}" }}

<!-- {{ "Declara data.csfs (id, name, description), data.options (id, name, kind, description, meets, shortlisted, reason, optimism_bias) y data.cashflows (option, year, costs, benefits)." if spanish else "Declare data.csfs (id, name, description), data.options (id, name, kind, description, meets, shortlisted, reason, optimism_bias) and data.cashflows (option, year, costs, benefits)." }} -->

<!-- critical-success-factors -->

<!-- options-longlist -->

<!-- economic-appraisal -->

{{ "[TODO: La opción preferida, los costes y beneficios no monetizados y el análisis de sensibilidad.]" if spanish else "[TODO: The preferred option, the unmonetised costs and benefits and the sensitivity analysis.]" }}

# {{ "Caso Comercial {#sec-commercial_case}" if spanish else "Commercial Case {#sec-commercial_case}" }}

{{ "[TODO: Estrategia de compra, resultados requeridos, reparto de riesgos, pagos y contrato.]" if spanish else "[TODO: Procurement strategy, required outputs, risk allocation, payment mechanisms and contract.]" }}

# {{ "Caso Financiero {#sec-financial_case}" if spanish else "Financial Case {#sec-financial_case}" }}

{{ "[TODO: Financiación, presupuesto por año, tratamiento contable y contingencia.]" if spanish else "[TODO: Funding, budget by year, accounting treatment and contingency.]" }}

# {{ "Caso de Gestión {#sec-management_case}" if spanish else "Management Case {#sec-management_case}" }}

{{ "[TODO: Gobierno, plan, gestión del cambio, beneficios, riesgos, aseguramiento y evaluación.]" if spanish else "[TODO: Governance, plan, change, benefits realisation, risk management, assurance and evaluation.]" }}
