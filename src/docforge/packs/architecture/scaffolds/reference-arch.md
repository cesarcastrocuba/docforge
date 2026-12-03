---
{{ {
  "title": ("Arquitectura de Referencia: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Reference Architecture: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "reference-arch",
  "subtitle": ("Bloques de construcción de arquitectura (ABB) y de soluciones (SBB)" if spanish else "Architecture (ABB) and Solution (SBB) Building Blocks"),
  "name": company or (slug | replace('-', ' ') | title),
  "domain": ["application", "technology"],
  "version": "1.0.0",
  "status": "draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto Principal" if spanish else "Principal Architect"),
  "review_date": today,
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto Principal" if spanish else "Principal Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto Principal" if spanish else "Principal Architect"),
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Propósito y Alcance {#sec-purpose_and_scope}" if spanish else "Purpose and Scope {#sec-purpose_and_scope}" }}

<!-- {{ "Objetivo de la arquitectura de referencia, dominios que cubre y límites fuera de alcance." if spanish else "Purpose of the reference architecture, domains covered, and out-of-scope boundaries." }} -->

{{ "Esta arquitectura de referencia establece patrones arquitectónicos reutilizables y bloques de construcción para guiar el diseño y la entrega consistente de soluciones." if spanish else "This reference architecture establishes reusable architectural patterns and building blocks to guide consistent solution design and delivery." }}

<!-- standards -->

# {{ "Problema y Contexto {#sec-problem_and_context}" if spanish else "Problem and Context {#sec-problem_and_context}" }}

<!-- {{ "Problema que resuelve, contexto organizativo y cuándo usarla y cuándo no usarla." if spanish else "Problem solved, organizational context, and when to use and when not to use this reference architecture." }} -->

{{ "Define el contexto operativo y los criterios claros sobre cuándo aplicar esta arquitectura de referencia y cuándo considerar patrones alternativos." if spanish else "Defines the operating context and clear criteria on when to apply this reference architecture and when alternative patterns should be considered." }}

# {{ "Principios Aplicados {#sec-principles_applied}" if spanish else "Principles Applied {#sec-principles_applied}" }}

<!-- {{ "Principios de arquitectura aplicados (pueden referenciar documentos de principios de TOGAF)." if spanish else "Architecture principles applied (may reference TOGAF principles documents)." }} -->

{{ "Los principios rectores garantizan cohesión técnica, desacoplamiento, interoperabilidad basada en estándares abiertos y evolución sostenible." if spanish else "The guiding principles ensure technical cohesion, loose coupling, open-standards interoperability, and sustainable evolution." }}

# {{ "Visión General de la Arquitectura {#sec-architecture_overview}" if spanish else "Architecture Overview {#sec-architecture_overview}" }}

<!-- {{ "Estructura conceptual y relaciones entre bloques en un diagrama c4-container o c4-component." if spanish else "Conceptual structure and relationships between building blocks in a c4-container or c4-component diagram." }} -->

```diagram
type: c4-container
id: fig-reference-arch-overview
title: "{{ company or (slug | replace('-', ' ') | title) }}"
legend: auto
elements:
  - id: client
    kind: container
    label: {{ "Aplicación Cliente" if spanish else "Client Application" }}
    technology: {{ "Web / Móvil" if spanish else "Web / Mobile" }}
    description: {{ "Consumidor de servicios de referencia" if spanish else "Consumer of reference services" }}
  - id: gateway
    kind: container
    label: {{ "Pasarela de API" if spanish else "API Gateway" }}
    technology: {{ "Proxy Inverso" if spanish else "Reverse Proxy" }}
    description: {{ "Punto de entrada y aplicación de políticas" if spanish else "Entry point and policy enforcement" }}
  - id: core_service
    kind: container
    label: {{ "Servicio de Negocio Principal" if spanish else "Core Business Service" }}
    technology: {{ "Motor de Contenedores" if spanish else "Container Runtime" }}
    description: {{ "Servicio de capacidad de negocio reutilizable" if spanish else "Reusable business capability service" }}
  - id: event_broker
    kind: container
    label: {{ "Gestor de Eventos" if spanish else "Event Broker" }}
    technology: {{ "Mensajería" if spanish else "Messaging" }}
    description: {{ "Distribución asíncrona de eventos" if spanish else "Asynchronous event distribution" }}
relations:
  - from: client
    to: gateway
    label: {{ "Peticiones entrantes" if spanish else "Ingress requests" }}
    technology: HTTPS / REST
  - from: gateway
    to: core_service
    label: {{ "Peticiones distribuidas" if spanish else "Dispatched requests" }}
    technology: gRPC / REST
  - from: core_service
    to: event_broker
    label: {{ "Publicar eventos de dominio" if spanish else "Publish domain events" }}
    technology: AMQP / Kafka
```

# {{ "Bloques de Construcción de Arquitectura {#sec-architecture_building_blocks}" if spanish else "Architecture Building Blocks {#sec-architecture_building_blocks}" }}

<!-- {{ "Bloques de construcción de arquitectura (ABB) por dominio, independientes de la tecnología (se genera con el marcador reference-abbs)." if spanish else "Architecture building blocks (ABBs) by domain, technology-agnostic (generated with the reference-abbs marker)." }} -->

<!-- reference-abbs -->

# {{ "Bloques de Construcción de Soluciones {#sec-solution_building_blocks}" if spanish else "Solution Building Blocks {#sec-solution_building_blocks}" }}

<!-- {{ "Bloques de construcción de soluciones (SBB) con los ABB que realizan, estándares y ciclo de vida (se genera con el marcador reference-sbbs)." if spanish else "Solution building blocks (SBBs) with the ABBs they realise, standards and lifecycle (generated with the reference-sbbs marker)." }} -->

<!-- reference-sbbs -->

## {{ "Cobertura de ABB {#sec-abb_coverage}" if spanish else "ABB Coverage {#sec-abb_coverage}" }}

<!-- reference-coverage -->

# {{ "Decisiones Clave {#sec-key_decisions}" if spanish else "Key Decisions {#sec-key_decisions}" }}

<!-- {{ "Decisiones arquitectónicas significativas que sustentan la referencia (referencias ADR-NNNN)." if spanish else "Significant architectural decisions underpinning the reference (ADR-NNNN references)." }} -->

{{ "Las decisiones de diseño fundamentales están documentadas en registros de decisiones de arquitectura (ADR) formales." if spanish else "Fundamental design decisions are recorded in formal architecture decision records (ADRs)." }}

# {{ "Atributos de Calidad {#sec-quality_attributes}" if spanish else "Quality Attributes {#sec-quality_attributes}" }}

<!-- {{ "Requisitos no funcionales clave: disponibilidad, seguridad, rendimiento, escalabilidad y observabilidad." if spanish else "Key non-functional requirements: availability, security, performance, scalability, and observability." }} -->

{{ "Los atributos de calidad prioritarios para esta arquitectura de referencia abarcan alta disponibilidad, resiliencia ante fallos, seguridad por diseño y observabilidad integral." if spanish else "Priority quality attributes for this reference architecture include high availability, fault resilience, security by design, and end-to-end observability." }}

# {{ "Variaciones y Opciones {#sec-variations_and_options}" if spanish else "Variations and Options {#sec-variations_and_options}" }}

<!-- {{ "Patrones alternativos, variaciones admitidas y criterios para seleccionar una opción frente a otra." if spanish else "Alternative patterns, admitted variations, and selection criteria between options." }} -->

{{ "Se contemplan variaciones para adaptarse a diferentes escalas de carga y requisitos de aislamiento de datos sin comprometer los principios de diseño." if spanish else "Variations are provided to accommodate differing workload scales and data isolation requirements without compromising the architectural foundation." }}

# {{ "Restricciones {#sec-constraints}" if spanish else "Constraints {#sec-constraints}" }}

<!-- {{ "Limitaciones técnicas, normativas, operativas o presupuestarias que aplican a las implementaciones." if spanish else "Technical, regulatory, operational, or budgetary limitations applying to implementations." }} -->

{{ "Las soluciones derivadas deben ajustarse a la normativa aplicable, directrices corporativas de seguridad y límites operativos de la plataforma." if spanish else "Derived solutions must adhere to applicable regulatory compliance, corporate security guidelines, and operational platform constraints." }}

# {{ "Conformidad {#sec-conformance}" if spanish else "Conformance {#sec-conformance}" }}

<!-- {{ "Criterios y mecanismos para comprobar que una solución concreta es conforme con esta arquitectura de referencia." if spanish else "Criteria and mechanisms to verify that a specific solution conforms to this reference architecture." }} -->

{{ "Para acreditar conformidad, las soluciones deben realizar los ABB obligatorios utilizando los SBB estándar aprobados o solicitar una dispensa justificada." if spanish else "To demonstrate conformance, solutions must realise mandatory ABBs using approved standard SBBs or obtain a justified dispensation." }}

# {{ "Gobierno {#sec-governance}" if spanish else "Governance {#sec-governance}" }}

<!-- {{ "Proceso de gobernanza, excepciones, revisiones periódicas y responsabilidades del comité de arquitectura." if spanish else "Governance process, dispensation exceptions, periodic reviews, and architecture board responsibilities." }} -->

{{ "El comité de arquitectura revisa periódicamente la relevancia de esta arquitectura de referencia y gestiona las solicitudes de excepción y evolución técnica." if spanish else "The architecture review board periodically reviews the currency of this reference architecture and governs dispensation requests and lifecycle transitions." }}
