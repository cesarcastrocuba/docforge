---
{{ {
  "title": ("Coste Total de Propiedad: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Total Cost of Ownership: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "tco",
  "subtitle": ("Caso de negocio y comparación de escenarios" if spanish else "Business case and scenario comparison"),
  "currency": "EUR",
  "horizon_years": 5,
  "discount_rate": 8.0,
  "scenarios": ["baseline", "target"],
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else "Principal Architect",
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Resumen Ejecutivo {#sec-executive_summary}" if spanish else "Executive Summary {#sec-executive_summary}" }}

<!-- {{ "Decisión propuesta, magnitud de la inversión y resultado esperado." if spanish else "Proposed decision, size of the investment and expected outcome." }} -->

<!-- standards -->

# {{ "Alcance y Supuestos {#sec-scope_and_assumptions}" if spanish else "Scope and Assumptions {#sec-scope_and_assumptions}" }}

<!-- {{ "Qué se incluye, qué queda fuera y los supuestos del modelo." if spanish else "What is included, what is out of scope and the model's assumptions." }} -->

# {{ "Modelo de Costes {#sec-cost_model}" if spanish else "Cost Model {#sec-cost_model}" }}

<!-- {{ "Categorías CAPEX y OPEX, horizonte y tipos de cambio usados." if spanish else "CAPEX and OPEX categories, horizon and exchange rates used." }} -->

# {{ "Escenarios Comparados {#sec-scenarios_compared}" if spanish else "Scenarios Compared {#sec-scenarios_compared}" }}

<!-- {{ "La tabla se genera a partir de data.costs y, si existe, data.benefits." if spanish else "The table is generated from data.costs and, when present, data.benefits." }} -->

<!-- tco-summary -->

# {{ "Beneficios y ROI {#sec-benefits_and_roi}" if spanish else "Benefits and ROI {#sec-benefits_and_roi}" }}

<!-- {{ "Beneficios cuantificados, ROI y periodo de recuperación." if spanish else "Quantified benefits, ROI and payback period." }} -->

# {{ "Sensibilidad y Riesgos {#sec-sensitivity_and_risks}" if spanish else "Sensitivity and Risks {#sec-sensitivity_and_risks}" }}

<!-- {{ "Sensibilidad del resultado y riesgos financieros." if spanish else "Sensitivity of the result and financial risks." }} -->

# {{ "Recomendación {#sec-recommendation}" if spanish else "Recommendation {#sec-recommendation}" }}

<!-- {{ "Escenario recomendado y condiciones para su aprobación." if spanish else "Recommended scenario and conditions for approval." }} -->

# {{ "Anexos {#sec-annexes}" if spanish else "Annexes {#sec-annexes}" }}

<!-- {{ "Detalle de partidas, fuentes y cálculos auxiliares." if spanish else "Line-item detail, sources and supporting calculations." }} -->
