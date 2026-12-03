---
{{ {
  "title": ("Evaluación Técnica: " + (slug | replace('-', ' ') | title)) if spanish else ("Technology Evaluation: " + (slug | replace('-', ' ') | title)),
  "doc_type": "tech-eval",
  "question": ("¿Qué solución debemos adoptar para " + (slug | replace('-', ' '))) if spanish else ("Which technology solution should we adopt for " + (slug | replace('-', ' '))),
  "options": ["Option A", "Option B"],
  "scale": "1-5",
  "recommendation": "Option A",
  "language": language,
  "date": "2026-11-22"
} | yaml_dump -}}
---

# {{ "Contexto y Pregunta {#sec-context_and_question}" if spanish else "Context and Question {#sec-context_and_question}" }}

{{ "[TODO: Contexto del sistema, objetivos técnicos y formulación precisa de la pregunta de evaluación.]" if spanish else "[TODO: Background context, system requirements, and the precise technical evaluation question.]" }}

<!-- standards -->

# {{ "Opciones Evaluadas {#sec-options}" if spanish else "Evaluated Options {#sec-options}" }}

- **Option A**: {{ "[TODO: Descripción general de la opción A, arquitectura y características principales.]" if spanish else "[TODO: Overview of Option A, architecture, and primary characteristics.]" }}
- **Option B**: {{ "[TODO: Descripción general de la opción B, arquitectura y características principales.]" if spanish else "[TODO: Overview of Option B, architecture, and primary characteristics.]" }}

# {{ "Criterios y Ponderaciones {#sec-criteria_and_weights}" if spanish else "Criteria and Weights {#sec-criteria_and_weights}" }}

{{ "[TODO: Criterios seleccionados basados en características de calidad de ISO/IEC 25010 (adecuación funcional, rendimiento, mantenibilidad) y criterios de coste/comunidad, junto a sus ponderaciones relativas.]" if spanish else "[TODO: Evaluation criteria grouped by ISO/IEC 25010 product quality characteristics (functional suitability, performance, maintainability) plus cost and community criteria, with assigned weights.]" }}

# {{ "Matriz de Evaluación {#sec-scoring_matrix}" if spanish else "Scoring Matrix {#sec-scoring_matrix}" }}

<!-- tech-eval-matrix -->

# {{ "Análisis de Sensibilidad {#sec-sensitivity_analysis}" if spanish else "Sensitivity Analysis {#sec-sensitivity_analysis}" }}

{{ "[TODO: Evaluación de cómo varían los resultados al alterar ponderaciones clave o escenarios extremos.]" if spanish else "[TODO: Robustness analysis assessing outcome stability under altered weighting scenarios.]" }}

# {{ "Recomendación {#sec-recommendation}" if spanish else "Recommendation {#sec-recommendation}" }}

{{ "Recomendamos adoptar **Option A** porque obtiene la puntuación ponderada más alta y satisface los requisitos críticos de arquitectura." if spanish else "We recommend adopting **Option A** as it achieved the highest weighted score and best aligns with our architectural requirements." }}

# {{ "Riesgos y Mitigaciones {#sec-risks}" if spanish else "Risks and Mitigations {#sec-risks}" }}

- **Option A**: {{ "[TODO: Riesgo principal identificado para la tecnología elegida y plan de mitigación.]" if spanish else "[TODO: Primary adoption risk for the recommended technology and mitigation plan.]" }}

# {{ "Referencias {#sec-references}" if spanish else "References {#sec-references}" }}

- {{ "[TODO: Enlaces a fuentes de evaluación, benchmarks oficiales y documentación técnica.]" if spanish else "[TODO: Citations, official benchmarks, product documentation, and reference links.]" }}
