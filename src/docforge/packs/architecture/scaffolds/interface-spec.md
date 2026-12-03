---
{{ {
  "title": ("Especificación de Interfaz: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Interface Specification: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "interface-spec",
  "interface_id": "IF-001",
  "version": "1.0.0",
  "provider": company or (slug | replace('-', ' ') | title),
  "consumers": [],
  "style": "rest",
  "language": language,
  "date": "2026-11-22",
  "sla": {
    "availability": "99.9%",
    "latency_p95_ms": 250,
    "throughput": "500 requests per second"
  },
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Integration Review Board"],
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

# {{ "Resumen y Partes {#sec-overview}" if spanish else "Overview and Parties {#sec-overview}" }}

{{ "[TODO: Propósito del interfaz, valor que aporta y qué queda fuera de su alcance.]" if spanish else "[TODO: Interface purpose, the value it provides and what is out of scope.]" }}

- **{{ "Proveedor" if spanish else "Provider" }}**: {{ company or (slug | replace('-', ' ') | title) }}
- **{{ "Consumidores" if spanish else "Consumers" }}**: {{ "[TODO: Sistemas o equipos que consumen el interfaz]" if spanish else "[TODO: Systems or teams that consume the interface]" }}

<!-- standards -->

# {{ "Diagrama de Interacción {#sec-interaction}" if spanish else "Interaction Diagram {#sec-interaction}" }}

```diagram
type: sequence
id: fig-interaction
title: "{{ 'Intercambio de una petición' if spanish else 'One request exchange' }}"
participants:
  - id: consumer
    kind: system
    label: "{{ 'Sistema consumidor' if spanish else 'Consumer system' }}"
    external: true
  - id: provider
    kind: container
    label: "{{ 'API proveedora' if spanish else 'Provider API' }}"
messages:
  - from: consumer
    to: provider
    label: "{{ 'Envía la petición' if spanish else 'Sends the request' }}"
  - from: provider
    to: consumer
    label: "{{ 'Devuelve la respuesta' if spanish else 'Returns the response' }}"
    kind: reply
```

{{ "La @fig-interaction muestra el intercambio síncrono mínimo del interfaz." if spanish else "@fig-interaction shows the minimal synchronous exchange of the interface." }}

# {{ "Operaciones o Mensajes {#sec-operations}" if spanish else "Operations or Messages {#sec-operations}" }}

{{ "Las operaciones que expone el interfaz se resumen a continuación. Declare `contract` en el frontmatter y esta tabla se generará desde el fichero OpenAPI o AsyncAPI." if spanish else "The operations the interface exposes are summarised below. Declare `contract` in the frontmatter and this table is generated from the OpenAPI or AsyncAPI file." }}

<!-- interface-operations -->

# {{ "Modelo de Datos {#sec-data_model}" if spanish else "Data Model {#sec-data_model}" }}

{{ "[TODO: Recursos, campos, tipos, obligatoriedad y reglas de validación.]" if spanish else "[TODO: Resources, fields, types, requiredness and validation rules.]" }}

# {{ "Errores {#sec-errors}" if spanish else "Errors {#sec-errors}" }}

{{ "Los errores se devuelven como RFC 9457 problem details: `type`, `title`, `status`, `detail` e `instance`." if spanish else "Errors are returned as RFC 9457 problem details: `type`, `title`, `status`, `detail` and `instance`." }}

{{ "[TODO: Códigos de error propios del dominio y cuándo se devuelven.]" if spanish else "[TODO: Domain-specific error codes and when each is returned.]" }}

# {{ "Seguridad {#sec-security}" if spanish else "Security {#sec-security}" }}

{{ "[TODO: Autenticación, autorización, cifrado en tránsito, gestión de secretos y auditoría.]" if spanish else "[TODO: Authentication, authorization, transport encryption, secret management and audit.]" }}

# {{ "Requisitos No Funcionales y SLA {#sec-nfr_sla}" if spanish else "Non-Functional Requirements and SLA {#sec-nfr_sla}" }}

{{ "El interfaz se compromete a una disponibilidad del 99,9 %, una latencia p95 de 250 ms y un rendimiento de 500 peticiones por segundo." if spanish else "The interface commits to 99.9% availability, a p95 latency of 250 ms and 500 requests per second." }}

# {{ "Versionado y Deprecación {#sec-versioning}" if spanish else "Versioning and Deprecation {#sec-versioning}" }}

{{ "El interfaz sigue Semantic Versioning 2.0.0. Un cambio incompatible incrementa la versión mayor y abre un periodo de convivencia documentado aquí." if spanish else "The interface follows Semantic Versioning 2.0.0. A breaking change raises the major version and opens a documented coexistence period here." }}

# {{ "Historial de Cambios {#sec-change_log}" if spanish else "Change Log {#sec-change_log}" }}

- **1.0.0** — {{ "Versión inicial." if spanish else "Initial version." }}
