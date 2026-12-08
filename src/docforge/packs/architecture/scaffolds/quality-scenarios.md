---
{{ {
  "title": ("Escenarios de Calidad: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Quality Scenarios: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "quality-scenarios",
  "subtitle": ("Árbol de utilidad, escenarios y funciones de aptitud" if spanish else "Utility tree, scenarios and fitness functions"),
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
        "changes": "Estructura inicial de los escenarios" if spanish else "Initial scenarios skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Impulsores de Negocio {#sec-business_drivers}" if spanish else "Business Drivers {#sec-business_drivers}" }}

{{ "[TODO: Los objetivos de negocio y las restricciones que hacen que unas cualidades importen más que otras.]" if spanish else "[TODO: The business goals and constraints that make some qualities matter more than others.]" }}

<!-- standards -->

# {{ "Árbol de Utilidad {#sec-utility_tree}" if spanish else "Utility Tree {#sec-utility_tree}" }}

{{ "Cada escenario cuelga de una característica de ISO/IEC 25010:2023 y de un refinamiento, y lleva su valoración (importancia, dificultad) en alta, media o baja, como en el árbol de utilidad de ATAM." if spanish else "Each scenario hangs from an ISO/IEC 25010:2023 characteristic and a refinement, and carries its (importance, difficulty) rating of high, medium or low, as in the ATAM utility tree." }}

<!-- utility-tree -->

# {{ "Escenarios de Atributos de Calidad {#sec-scenarios}" if spanish else "Quality Attribute Scenarios {#sec-scenarios}" }}

<!-- {{ "Declara data.scenarios con id, attribute, refinement, source, stimulus, artifact, environment, response, measure, importance, difficulty, fitness y automated." if spanish else "Declare data.scenarios with id, attribute, refinement, source, stimulus, artifact, environment, response, measure, importance, difficulty, fitness and automated." }} -->

<!-- scenario-catalog -->

# {{ "Funciones de Aptitud {#sec-fitness_functions}" if spanish else "Fitness Functions {#sec-fitness_functions}" }}

<!-- fitness-functions -->

# {{ "Compromisos y Puntos de Sensibilidad {#sec-tradeoffs}" if spanish else "Trade-offs and Sensitivity Points {#sec-tradeoffs}" }}

{{ "[TODO: Dónde mejorar una cualidad cuesta otra, y qué decisión de arquitectura lo provoca.]" if spanish else "[TODO: Where improving one quality costs another, and which architecture decision causes it.]" }}
