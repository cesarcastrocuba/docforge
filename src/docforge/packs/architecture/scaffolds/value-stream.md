---
{{ {
  "title": ("Flujo de Valor: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Value Stream: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "value-stream",
  "subtitle": ("Etapas, partes interesadas y capacidades habilitadoras" if spanish else "Stages, stakeholders and enabling capabilities"),
  "value_stream": (slug | replace('-', ' ') | title),
  "stakeholder": "[TODO]",
  "value": "[TODO]",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto de Negocio" if spanish else "Business Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto de Negocio" if spanish else "Business Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto de Negocio" if spanish else "Business Architect"),
        "changes": "Estructura inicial del flujo de valor" if spanish else "Initial value stream skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Visión del Flujo de Valor {#sec-overview}" if spanish else "Value Stream Overview {#sec-overview}" }}

{{ "[TODO: Qué hace el flujo de valor de principio a fin, quién lo desencadena y qué valor recibe esa parte interesada al final.]" if spanish else "[TODO: What the value stream does end to end, who triggers it and what value that stakeholder receives at the end.]" }}

<!-- standards -->

# {{ "Diagrama del Flujo de Valor {#sec-diagram}" if spanish else "Value Stream Diagram {#sec-diagram}" }}

<!-- {{ "Declara data.stages con id, name, description, stakeholders, entrance, exit, value_item y capabilities." if spanish else "Declare data.stages with id, name, description, stakeholders, entrance, exit, value_item and capabilities." }} -->

<!-- value-stream-diagram -->

# {{ "Etapas del Flujo de Valor {#sec-stages}" if spanish else "Value Stream Stages {#sec-stages}" }}

{{ "Cada etapa sigue la plantilla de la guía de TOGAF sobre flujos de valor: descripción, partes interesadas participantes, criterios de entrada y salida y el elemento de valor que añade." if spanish else "Each stage follows the TOGAF Series Guide value stream stage template: description, participating stakeholders, entrance and exit criteria and the value item it adds." }}

<!-- value-stream-stages -->

# {{ "Mapeo Cruzado de Capacidades {#sec-cross_map}" if spanish else "Capability Cross-Mapping {#sec-cross_map}" }}

<!-- capability-cross-map -->

# {{ "Evaluación y Oportunidades {#sec-assessment}" if spanish else "Assessment and Opportunities {#sec-assessment}" }}

{{ "[TODO: Etapas o capacidades que no alcanzan lo esperado y las iniciativas que cerrarían la brecha.]" if spanish else "[TODO: Stages or capabilities that fall short, and the initiatives that would close the gap.]" }}
