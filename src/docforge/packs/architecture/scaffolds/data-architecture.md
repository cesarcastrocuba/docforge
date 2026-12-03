---
{{ {
  "title": ("Arquitectura de Datos: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Data Architecture: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "data-architecture",
  "subtitle": ("Entidades, dominios, linaje y gobierno del dato" if spanish else "Entities, domains, lineage and data governance"),
  "organisation": company or (slug | replace('-', ' ') | title),
  "language": language,
  "date": today,
  "document_control": {
    "version": "0.1",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto de Datos" if spanish else "Data Architect"),
    "reviewers": ["Consejo de Gobierno del Dato" if spanish else "Data Governance Council"],
    "history": [
      {
        "version": "0.1",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto de Datos" if spanish else "Data Architect"),
        "changes": "Estructura inicial de la arquitectura de datos" if spanish else "Initial data architecture skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

<!-- {{ "Qué organización o sistema cubre la arquitectura y qué queda fuera." if spanish else "Which organisation or system the architecture covers, and what it leaves out." }} -->

<!-- standards -->

# {{ "Dominios de Datos y Propiedad {#sec-data_domains_and_ownership}" if spanish else "Data Domains and Ownership {#sec-data_domains_and_ownership}" }}

<!-- {{ "La tabla se genera a partir de data.entities; cada entidad necesita propietario." if spanish else "The table is generated from data.entities; every entity needs an owner." }} -->

<!-- data-ownership -->

# {{ "Modelo Conceptual {#sec-conceptual_model}" if spanish else "Conceptual Model {#sec-conceptual_model}" }}

<!-- {{ "Entidades, relaciones y catálogo de entidades." if spanish else "Entities, relationships and the entity catalog." }} -->

<!-- data-catalog -->

# {{ "Flujos de Datos y Linaje {#sec-data_flows_and_lineage}" if spanish else "Data Flows and Lineage {#sec-data_flows_and_lineage}" }}

{{ "El diagrama muestra el recorrido entre el sistema de origen, el proceso de ingesta y el almacén de datos maestros." if spanish else "The diagram shows the path from the source system through ingestion to the master data store." }}

```diagram
type: dataflow
id: fig-data-flow
orientation: portrait
title: "{{ 'Flujo de datos' if spanish else 'Data flow' }}"
elements:
  - {id: source, kind: external, label: "{{ 'Sistema de origen' if spanish else 'Source system' }}", at: [0, 0]}
  - {id: ingest, kind: process, label: "{{ '1. Ingesta' if spanish else '1. Ingest' }}", at: [0, 1]}
  - {id: master, kind: store, label: "{{ 'D1 Datos maestros' if spanish else 'D1 Master data' }}", at: [1, 1]}
relations:
  - {from: source, to: ingest, label: "{{ 'Registros' if spanish else 'Records' }}"}
  - {from: ingest, to: master, label: "{{ 'Entidades' if spanish else 'Entities' }}"}
```

# {{ "Datos Maestros y de Referencia {#sec-master_and_reference_data}" if spanish else "Master and Reference Data {#sec-master_and_reference_data}" }}

<!-- {{ "Qué datos maestros y de referencia existen y quién los gobierna." if spanish else "Which master and reference data exists and who governs it." }} -->

# {{ "Calidad de Datos {#sec-data_quality}" if spanish else "Data Quality {#sec-data_quality}" }}

<!-- {{ "Dimensiones de calidad, medidas y umbrales." if spanish else "Quality dimensions, measures and thresholds." }} -->

# {{ "Metadatos {#sec-metadata}" if spanish else "Metadata {#sec-metadata}" }}

<!-- {{ "Metadatos técnicos y de negocio, y su catálogo." if spanish else "Technical and business metadata, and its catalog." }} -->

# {{ "Seguridad y Clasificación {#sec-security_and_classification}" if spanish else "Security and Classification {#sec-security_and_classification}" }}

<!-- {{ "Clasificación public, internal, confidential o restricted y sus controles." if spanish else "Classification public, internal, confidential or restricted, and its controls." }} -->

# {{ "Retención y Ciclo de Vida {#sec-retention_and_lifecycle}" if spanish else "Retention and Lifecycle {#sec-retention_and_lifecycle}" }}

<!-- {{ "Plazos de retención, archivo y borrado." if spanish else "Retention periods, archiving and deletion." }} -->

# {{ "Integración e Interoperabilidad {#sec-integration_and_interoperability}" if spanish else "Integration and Interoperability {#sec-integration_and_interoperability}" }}

<!-- {{ "Interfaces, formatos y contratos entre sistemas." if spanish else "Interfaces, formats and contracts between systems." }} -->
