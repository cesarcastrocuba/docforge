---
{{ {
  "title": ("Mapa de Capacidades: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Business Capability Map: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "capability-map",
  "scope": company or (slug | replace('-', ' ') | title),
  "heat": "maturity",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "0.1",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "0.1",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
        "changes": "Estructura inicial del mapa" if spanish else "Initial map skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Propósito y Alcance {#sec-purpose_and_scope}" if spanish else "Purpose and Scope {#sec-purpose_and_scope}" }}

<!-- {{ "Qué parte del negocio cubre el mapa y qué queda fuera." if spanish else "Which part of the business the map covers, and what it leaves out." }} -->

<!-- standards -->

# {{ "Mapa de Capacidades {#sec-capability_map}" if spanish else "Capability Map {#sec-capability_map}" }}

{{ "El mapa se lee de izquierda a derecha: cada columna es una capacidad de nivel 1, cada caja de nivel 2 agrupa sus capacidades de nivel 3 y el color indica la madurez." if spanish else "The map reads left to right: each column is a level 1 capability, each level 2 box groups its level 3 capabilities, and the colour shows maturity." }}

```diagram
type: capability-map
id: fig-capability-map
title: "{{ (company or slug | replace('-', ' ') | title) }}"
heat_scale: maturity
legend: auto
capabilities:
  - id: customer
    name: "{{ 'Clientes' if spanish else 'Customer' }}"
    level: 1
    heat: 3
  - id: customer-acquisition
    name: "{{ 'Captación de clientes' if spanish else 'Customer acquisition' }}"
    level: 2
    parent: customer
    heat: 2
  - id: marketing-campaigns
    name: "{{ 'Campañas de marketing' if spanish else 'Marketing campaigns' }}"
    level: 3
    parent: customer-acquisition
    heat: 2
  - id: customer-service
    name: "{{ 'Atención al cliente' if spanish else 'Customer service' }}"
    level: 2
    parent: customer
    heat: 4
  - id: case-management
    name: "{{ 'Gestión de casos' if spanish else 'Case management' }}"
    level: 3
    parent: customer-service
    heat: 4
  - id: operations
    name: "{{ 'Operaciones' if spanish else 'Operations' }}"
    level: 1
    heat: 2
  - id: order-fulfilment
    name: "{{ 'Cumplimiento de pedidos' if spanish else 'Order fulfilment' }}"
    level: 2
    parent: operations
    heat: 3
  - id: warehouse-picking
    name: "{{ 'Preparación en almacén' if spanish else 'Warehouse picking' }}"
    level: 3
    parent: order-fulfilment
    heat: 3
  - id: finance
    name: "{{ 'Finanzas' if spanish else 'Finance' }}"
    level: 1
    heat: 4
  - id: billing
    name: "{{ 'Facturación' if spanish else 'Billing' }}"
    level: 2
    parent: finance
    heat: 4
  - id: invoice-issuing
    name: "{{ 'Emisión de facturas' if spanish else 'Invoice issuing' }}"
    level: 3
    parent: billing
    heat: 5
```

# {{ "Definición de Capacidades {#sec-capability_definitions}" if spanish else "Capability Definitions {#sec-capability_definitions}" }}

<!-- capability-definitions -->

# {{ "Análisis del Mapa de Calor {#sec-heat_map_analysis}" if spanish else "Heat Map Analysis {#sec-heat_map_analysis}" }}

<!-- {{ "Brechas, fortalezas y prioridades que muestra el mapa." if spanish else "Gaps, strengths and priorities the map shows." }} -->

# {{ "Mapeo de Aplicaciones {#sec-application_mapping}" if spanish else "Application Mapping {#sec-application_mapping}" }}

<!-- {{ "Aplicaciones que sostienen cada capacidad y solapamientos." if spanish else "Applications that support each capability, and overlaps." }} -->

# {{ "Recomendaciones {#sec-recommendations}" if spanish else "Recommendations {#sec-recommendations}" }}

<!-- {{ "Inversiones y cambios propuestos, con su justificación." if spanish else "Proposed investments and changes, with their rationale." }} -->
