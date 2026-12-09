---
{{ {
  "title": ("Modelo Operativo: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Operating Model: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "operating-model",
  "subtitle": ("Lienzo del modelo operativo actual y objetivo" if spanish else "Current and target Operating Model Canvas"),
  "organization": company or (slug | replace('-', ' ') | title),
  "value_proposition": ("[TODO: Qué se ofrece y a quién]" if spanish else "[TODO: What is offered, to whom]"),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
    "reviewers": ["Comité de Dirección" if spanish else "Executive Committee"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
        "changes": "Estructura inicial" if spanish else "Initial skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Estrategia y Propuesta de Valor {#sec-context}" if spanish else "Strategy and Value Proposition {#sec-context}" }}

{{ "[TODO: Qué ofrece la organización y a quién, y las decisiones estratégicas a las que sirve el modelo operativo.]" if spanish else "[TODO: What the organization offers to whom, and the strategic choices the operating model must serve.]" }}

<!-- standards -->

# {{ "Tipo de Modelo Operativo {#sec-type}" if spanish else "Operating Model Type {#sec-type}" }}

{{ "[TODO: Cuánto necesita el negocio integrar sus procesos (datos compartidos entre unidades) y estandarizarlos (el mismo proceso en todas partes). Indica operating_model, o integration y standardization, en el frontmatter.]" if spanish else "[TODO: How much the business needs to integrate its processes (data shared across units) and to standardize them (the same process everywhere). Set operating_model, or integration and standardization, in the frontmatter.]" }}

<!-- operating-model-type -->

# {{ "Lienzo del Modelo Operativo {#sec-canvas}" if spanish else "Operating Model Canvas {#sec-canvas}" }}

<!-- {{ "Declara data.elements con area (processes, organisation, locations, information, suppliers o management-system), name, current, target y owner." if spanish else "Declare data.elements with area (processes, organisation, locations, information, suppliers or management-system), name, current, target and owner." }} -->

<!-- operating-model-canvas -->

# {{ "Modelo Operativo Objetivo {#sec-target}" if spanish else "Target Operating Model {#sec-target}" }}

{{ "[TODO: Cómo se trabajará, y los principios de diseño que lo guían.]" if spanish else "[TODO: How the work will be done, and the design principles behind it.]" }}

# {{ "Cambios y Transición {#sec-changes}" if spanish else "Changes and Transition {#sec-changes}" }}

<!-- operating-model-changes -->
