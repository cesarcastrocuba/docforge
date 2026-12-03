---
{{ {
  "title": (("Modelo de Amenazas: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Threat Model: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "threat-model",
  "system": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Equipo de seguridad" if spanish else "Security team"),
    "reviewers": ["Security Engineering"],
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Equipo de seguridad" if spanish else "Security team"),
        "changes": "Modelo inicial de amenazas" if spanish else "Initial threat model"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance y Activos {#sec-scope_and_assets}" if spanish else "Scope and Assets {#sec-scope_and_assets}" }}

{{ "[TODO: Qué se modela y qué activos protege.]" if spanish else "[TODO: What is modelled and which assets it protects.]" }}

<!-- standards -->

# {{ "Diagrama de Flujo de Datos {#sec-data_flow_diagram}" if spanish else "Data-Flow Diagram {#sec-data_flow_diagram}" }}

```diagram
type: dataflow
id: fig-dfd
orientation: portrait
title: "{{ 'Flujo de datos del pedido' if spanish else 'Order data flow' }}"
elements:
  - {id: customer, kind: external, label: "{{ 'Cliente' if spanish else 'Customer' }}", at: [0, 0]}
  - {id: web, kind: process, label: "1. {{ 'Caja' if spanish else 'Checkout' }}", at: [0, 1]}
  - {id: payments, kind: external, label: "{{ 'Pasarela de pago' if spanish else 'Payment provider' }}", at: [0, 2]}
  - {id: db, kind: store, label: "D1 {{ 'Pedidos' if spanish else 'Orders' }}", at: [1, 0]}
  - {id: orders, kind: process, label: "2. {{ 'Registrar pedido' if spanish else 'Place order' }}", at: [1, 1]}
boundaries:
  - {id: platform, label: "{{ 'Proceso de pedidos' if spanish else 'Order processing' }}", contains: [web, orders]}
relations:
  - {from: customer, to: web, label: "{{ 'Solicitud de pedido' if spanish else 'Order request' }}"}
  - {from: web, to: orders, label: "{{ 'Carrito validado' if spanish else 'Validated cart' }}"}
  - {from: orders, to: db, label: "{{ 'Registro del pedido' if spanish else 'Order record' }}"}
  - {from: orders, to: payments, label: "{{ 'Solicitud de pago' if spanish else 'Payment request' }}"}
  - {from: payments, to: orders, label: "{{ 'Resultado del pago' if spanish else 'Payment result' }}"}
```

# {{ "Límites de Confianza {#sec-trust_boundaries}" if spanish else "Trust Boundaries {#sec-trust_boundaries}" }}

{{ "[TODO: Fronteras donde cambia el nivel de confianza.]" if spanish else "[TODO: Boundaries where the trust level changes.]" }}

# {{ "Amenazas {#sec-threats}" if spanish else "Threats {#sec-threats}" }}

{{ "[TODO: Registra las amenazas STRIDE en el archivo declarado en data.threats.]" if spanish else "[TODO: Record the STRIDE threats in the file declared by data.threats.]" }}

<!-- threat-table -->

# {{ "Mitigaciones {#sec-mitigations}" if spanish else "Mitigations {#sec-mitigations}" }}

- {{ "[TODO: Control que reduce la amenaza]" if spanish else "[TODO: Control that reduces the threat]" }}

# {{ "Riesgo Residual {#sec-residual_risk}" if spanish else "Residual Risk {#sec-residual_risk}" }}

{{ "[TODO: Riesgo que queda tras aplicar las mitigaciones.]" if spanish else "[TODO: Risk left after the mitigations are applied.]" }}

<!-- risk-matrix -->

# {{ "Supuestos {#sec-assumptions}" if spanish else "Assumptions {#sec-assumptions}" }}

- {{ "[TODO: Supuesto del modelo o dato que falta]" if spanish else "[TODO: Model assumption or missing data]" }}

# {{ "Validación {#sec-validation}" if spanish else "Validation {#sec-validation}" }}

{{ "[TODO: Cómo se revisó el modelo y cuándo se repetirá.]" if spanish else "[TODO: How the model was reviewed and when it will be repeated.]" }}
