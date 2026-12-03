---
{{ {
  "title": ("Evaluación del Portfolio de Aplicaciones: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Application Portfolio Assessment: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "app-portfolio",
  "subtitle": ("Inventario, evaluación TIME y coste por cuadrante" if spanish else "Inventory, TIME assessment and cost by quadrant"),
  "organisation": company or (slug | replace('-', ' ') | title),
  "currency": "EUR",
  "language": language,
  "date": today,
  "document_control": {
    "version": "0.1",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "0.1",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
        "changes": "Evaluación inicial del portfolio" if spanish else "Initial portfolio assessment"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Propósito y Alcance {#sec-purpose_and_scope}" if spanish else "Purpose and Scope {#sec-purpose_and_scope}" }}

<!-- {{ "Qué organización y qué periodo cubre la evaluación, y qué queda fuera." if spanish else "Which organisation and period the assessment covers, and what it leaves out." }} -->

<!-- standards -->

# {{ "Método {#sec-method}" if spanish else "Method {#sec-method}" }}

{{ "Cada aplicación se puntúa de 1 a 5 en valor de negocio y en encaje técnico; la escala y el umbral de 3 son una decisión de este documento. La decisión TIME se deriva de las dos puntuaciones: valor 3 o más y encaje 3 o más es Invertir; valor 3 o más y encaje menor que 3 es Migrar; valor menor que 3 y encaje 3 o más es Tolerar; el resto es Eliminar." if spanish else "Every application is scored from 1 to 5 on business value and technical fit; the scale and the threshold of 3 are this document's choice. The TIME decision follows from the two scores: value 3 or more and fit 3 or more is Invest; value 3 or more and fit below 3 is Migrate; value below 3 and fit 3 or more is Tolerate; the rest is Eliminate." }}

# {{ "Catálogo de Aplicaciones {#sec-catalog}" if spanish else "Application Catalog {#sec-catalog}" }}

<!-- {{ "La tabla se genera a partir de data.applications; no copies cifras a mano." if spanish else "The table is generated from data.applications; do not copy figures by hand." }} -->

<!-- portfolio-catalog -->

# {{ "Evaluación TIME {#sec-time_assessment}" if spanish else "TIME Assessment {#sec-time_assessment}" }}

<!-- portfolio-time -->

# {{ "Coste por Cuadrante {#sec-cost_by_quadrant}" if spanish else "Cost by Quadrant {#sec-cost_by_quadrant}" }}

<!-- portfolio-cost -->

# {{ "Recomendaciones {#sec-recommendations}" if spanish else "Recommendations {#sec-recommendations}" }}

<!-- {{ "Decisiones propuestas por cuadrante: invertir, migrar, tolerar o eliminar." if spanish else "Proposed decisions per quadrant: invest, migrate, tolerate or eliminate." }} -->

# {{ "Enlace con la Hoja de Ruta {#sec-roadmap_link}" if spanish else "Roadmap Link {#sec-roadmap_link}" }}

<!-- {{ "Cómo encajan las decisiones en la hoja de ruta de arquitectura." if spanish else "How the decisions fit the architecture roadmap." }} -->
