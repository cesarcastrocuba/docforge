---
{{ {
  "title": ("Documento de Arquitectura: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Software Architecture Document: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "sad",
  "system": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "draft",
  "owner": contact.name if contact and contact.name else "Principal Architect",
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else "Principal Architect",
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---
{#- arc42 template 9.1 (https://arc42.org), sections 1 to 12 in their order, plus an
    annex with the ISO/IEC/IEEE 42010:2022 viewpoints and correspondences. #}

# {{ "Introducción y Objetivos {#sec-introduction_and_goals}" if spanish else "Introduction and Goals {#sec-introduction_and_goals}" }}

{{ "[TODO: Qué es el sistema, para quién y por qué se construye o se cambia, en dos o tres frases.]" if spanish else "[TODO: What the system is, who it is for and why it is being built or changed, in two or three sentences.]" }}

<!-- standards -->

## {{ "Visión General de Requisitos {#sec-requirements_overview}" if spanish else "Requirements Overview {#sec-requirements_overview}" }}

{{ "[TODO: Resumen breve de los requisitos funcionales y de las fuerzas que mueven el sistema. Enlaza los documentos de requisitos con su versión y ubicación en lugar de repetirlos.]" if spanish else "[TODO: Short summary of the functional requirements and driving forces. Link the requirements documents, with their version and location, instead of repeating them.]" }}

## {{ "Objetivos de Calidad {#sec-quality_goals}" if spanish else "Quality Goals {#sec-quality_goals}" }}

{{ "Los tres a cinco objetivos de calidad de la arquitectura más importantes para los interesados principales, por prioridad:" if spanish else "The three to five architecture quality goals that matter most to the major stakeholders, by priority:" }}

{% if spanish -%}
| Prioridad | Objetivo de calidad (ISO/IEC 25010:2023) | Escenario concreto |
| :--- | :--- | :--- |
| 1 | [TODO: Característica, por ejemplo Eficiencia de desempeño] | [TODO: Escenario medible] |
| 2 | [TODO: Característica] | [TODO: Escenario medible] |
| 3 | [TODO: Característica] | [TODO: Escenario medible] |
{%- else -%}
| Priority | Quality goal (ISO/IEC 25010:2023) | Concrete scenario |
| :--- | :--- | :--- |
| 1 | [TODO: Characteristic, e.g. Performance efficiency] | [TODO: Measurable scenario] |
| 2 | [TODO: Characteristic] | [TODO: Measurable scenario] |
| 3 | [TODO: Characteristic] | [TODO: Measurable scenario] |
{%- endif %}

## {{ "Partes Interesadas {#sec-stakeholders}" if spanish else "Stakeholders {#sec-stakeholders}" }}

{{ "Quién debe conocer la arquitectura, qué espera de esta documentación y qué preocupaciones (ISO/IEC/IEEE 42010) deben responder las vistas:" if spanish else "Who should know the architecture, what they expect from this documentation and which concerns (ISO/IEC/IEEE 42010) the views must answer:" }}

{% if spanish -%}
| Rol | Contacto | Expectativas sobre la documentación | Preocupaciones |
| :--- | :--- | :--- | :--- |
| [TODO: Rol, por ejemplo Equipo de desarrollo] | [TODO: Persona o equipo] | [TODO: Qué necesita leer aquí] | [TODO: Preocupaciones sobre el sistema] |
| [TODO: Rol, por ejemplo Operaciones] | [TODO: Persona o equipo] | [TODO: Qué necesita leer aquí] | [TODO: Preocupaciones sobre el sistema] |
{%- else -%}
| Role | Contact | Expectations of this documentation | Concerns |
| :--- | :--- | :--- | :--- |
| [TODO: Role, e.g. Development team] | [TODO: Person or team] | [TODO: What they need to read here] | [TODO: Their concerns about the system] |
| [TODO: Role, e.g. Operations] | [TODO: Person or team] | [TODO: What they need to read here] | [TODO: Their concerns about the system] |
{%- endif %}

# {{ "Restricciones de la Arquitectura {#sec-architecture_constraints}" if spanish else "Architecture Constraints {#sec-architecture_constraints}" }}

{{ "Requisitos que limitan la libertad de diseño e implementación, incluso más allá de este sistema:" if spanish else "Requirements that constrain the freedom of design and implementation, sometimes beyond this system:" }}

{% if spanish -%}
| Restricción | Tipo | Motivo |
| :--- | :--- | :--- |
| [TODO: Restricción] | [TODO: Técnica, organizativa, normativa o convención] | [TODO: Origen o justificación] |
{%- else -%}
| Constraint | Type | Background |
| :--- | :--- | :--- |
| [TODO: Constraint] | [TODO: Technical, organisational, regulatory or convention] | [TODO: Source or rationale] |
{%- endif %}

# {{ "Alcance y Contexto del Sistema {#sec-context_and_scope}" if spanish else "Context and Scope {#sec-context_and_scope}" }}

{{ "[TODO: Qué queda dentro del sistema y con quién se comunica: usuarios y sistemas vecinos.]" if spanish else "[TODO: What is inside the system and whom it communicates with: users and neighbouring systems.]" }}

## {{ "Contexto de Negocio {#sec-business_context}" if spanish else "Business Context {#sec-business_context}" }}

{{ "@fig-c4-context muestra el sistema como caja negra con todos sus interlocutores." if spanish else "@fig-c4-context shows the system as a black box with all its communication partners." }}

```diagram
type: c4-context
id: fig-c4-context
title: "{{ company or (slug | replace('-', ' ') | title) }}"
legend: auto
elements:
  - id: user
    kind: person
    label: "{{ 'Usuario' if spanish else 'User' }}"
    description: "{{ 'Usuario final del sistema' if spanish else 'End user of the system' }}"
  - id: core-system
    kind: system
    label: "{{ 'Sistema' if spanish else 'System' }}"
    description: "{{ 'El sistema que describe este documento' if spanish else 'The system this document describes' }}"
  - id: external-service
    kind: system
    external: true
    label: "{{ 'Servicio Externo' if spanish else 'External Service' }}"
    description: "{{ 'Sistema vecino' if spanish else 'Neighbouring system' }}"
relations:
  - from: user
    to: core-system
    label: "{{ 'Consulta y actualiza datos' if spanish else 'Views and updates data' }}"
  - from: core-system
    to: external-service
    label: "{{ 'Consulta' if spanish else 'Queries' }}"
```

{% if spanish -%}
| Interlocutor | Entradas al sistema | Salidas del sistema |
| :--- | :--- | :--- |
| [TODO: Usuario o sistema vecino] | [TODO: Datos o peticiones que envía] | [TODO: Datos o respuestas que recibe] |
{%- else -%}
| Communication partner | Inputs to the system | Outputs from the system |
| :--- | :--- | :--- |
| [TODO: User or neighbouring system] | [TODO: Data or requests it sends] | [TODO: Data or responses it receives] |
{%- endif %}

## {{ "Contexto Técnico {#sec-technical_context}" if spanish else "Technical Context {#sec-technical_context}" }}

{{ "Canales técnicos que unen el sistema con su entorno y qué entradas y salidas de negocio viajan por cada uno:" if spanish else "Technical channels that link the system to its environment, and which business inputs and outputs travel over each:" }}

{% if spanish -%}
| Canal | Protocolo o tecnología | Entradas y salidas que transporta |
| :--- | :--- | :--- |
| [TODO: Canal] | [TODO: Por ejemplo HTTPS/JSON] | [TODO: Entradas y salidas del contexto de negocio] |
{%- else -%}
| Channel | Protocol or technology | Inputs and outputs carried |
| :--- | :--- | :--- |
| [TODO: Channel] | [TODO: e.g. HTTPS/JSON] | [TODO: Business context inputs and outputs] |
{%- endif %}

# {{ "Estrategia de Solución {#sec-solution_strategy}" if spanish else "Solution Strategy {#sec-solution_strategy}" }}

{{ "Decisiones fundamentales y enfoques de solución que dan forma a la arquitectura:" if spanish else "Fundamental decisions and solution approaches that shape the architecture:" }}

{% if spanish -%}
| Objetivo o restricción | Enfoque | Detalle |
| :--- | :--- | :--- |
| [TODO: Objetivo de calidad o restricción] | [TODO: Tecnología, descomposición o patrón elegido] | [TODO: Sección o ADR con el detalle] |
{%- else -%}
| Goal or constraint | Approach | Details |
| :--- | :--- | :--- |
| [TODO: Quality goal or constraint] | [TODO: Technology, decomposition or pattern chosen] | [TODO: Section or ADR with the details] |
{%- endif %}

# {{ "Vista de Bloques de Construcción {#sec-building_block_view}" if spanish else "Building Block View {#sec-building_block_view}" }}

{{ "[TODO: Descomposición estática del sistema en bloques de construcción y sus dependencias, de lo general a lo particular.]" if spanish else "[TODO: Static decomposition of the system into building blocks and their dependencies, from the overall system down.]" }}

## {{ "Caja Blanca del Sistema General (Nivel 1) {#sec-building_blocks_level_1}" if spanish else "Whitebox Overall System (Level 1) {#sec-building_blocks_level_1}" }}

{{ "@fig-c4-container descompone el sistema en sus contenedores." if spanish else "@fig-c4-container decomposes the system into its containers." }}

```diagram
type: c4-container
id: fig-c4-container
title: "{{ company or (slug | replace('-', ' ') | title) }}"
legend: auto
boundaries:
  - id: system-boundary
    label: "{{ 'Sistema' if spanish else 'System' }}"
    kind: system
    contains:
      - web-app
      - api-service
      - database
elements:
  - id: web-app
    kind: container
    label: "{{ 'Aplicación Web' if spanish else 'Web Application' }}"
    shape: web-browser
    technology: "[TODO]"
    description: "{{ 'Interfaz de usuario' if spanish else 'User interface' }}"
  - id: api-service
    kind: container
    label: "{{ 'Servicio API' if spanish else 'API Service' }}"
    technology: "[TODO]"
    description: "{{ 'Lógica de negocio' if spanish else 'Business logic' }}"
  - id: database
    kind: database
    label: "{{ 'Base de Datos' if spanish else 'Database' }}"
    technology: "[TODO]"
    description: "{{ 'Datos persistentes' if spanish else 'Persistent data' }}"
relations:
  - from: web-app
    to: api-service
    label: "{{ 'Envía peticiones a la API' if spanish else 'Sends API requests' }}"
    technology: "[TODO]"
  - from: api-service
    to: database
    label: "{{ 'Lee y escribe' if spanish else 'Reads and writes' }}"
```

{{ "**Motivación.** [TODO: Por qué el sistema se descompone así.]" if spanish else "**Motivation.** [TODO: Why the system is decomposed this way.]" }}

{% if spanish -%}
| Bloque de construcción | Responsabilidad | Interfaces |
| :--- | :--- | :--- |
| [TODO: Contenedor] | [TODO: Qué hace] | [TODO: Interfaces que ofrece o usa] |
{%- else -%}
| Building block | Responsibility | Interfaces |
| :--- | :--- | :--- |
| [TODO: Container] | [TODO: What it does] | [TODO: Interfaces it provides or uses] |
{%- endif %}

## {{ "Nivel 2 {#sec-building_blocks_level_2}" if spanish else "Level 2 {#sec-building_blocks_level_2}" }}

{{ "@fig-c4-component abre la caja blanca de un bloque del nivel 1. Repite este apartado para cada bloque que lo necesite." if spanish else "@fig-c4-component opens the white box of one level 1 building block. Repeat this part for each block that needs it." }}

```diagram
type: c4-component
id: fig-c4-component
title: "{{ 'Servicio API' if spanish else 'API Service' }}"
legend: auto
boundaries:
  - id: api-boundary
    label: "{{ 'Servicio API' if spanish else 'API Service' }}"
    kind: container
    contains:
      - api-controller
      - domain-logic
elements:
  - id: api-controller
    kind: component
    label: "{{ 'Controlador' if spanish else 'Controller' }}"
    technology: "[TODO]"
    description: "{{ 'Recibe las peticiones' if spanish else 'Receives requests' }}"
  - id: domain-logic
    kind: component
    label: "{{ 'Lógica de Dominio' if spanish else 'Domain Logic' }}"
    technology: "[TODO]"
    description: "{{ 'Aplica las reglas de negocio' if spanish else 'Applies the business rules' }}"
  - id: database
    kind: database
    label: "{{ 'Base de Datos' if spanish else 'Database' }}"
    technology: "[TODO]"
relations:
  - from: api-controller
    to: domain-logic
    label: "{{ 'Invoca' if spanish else 'Invokes' }}"
  - from: domain-logic
    to: database
    label: "{{ 'Lee y escribe' if spanish else 'Reads and writes' }}"
```

{% if spanish -%}
| Bloque de construcción | Responsabilidad | Interfaces |
| :--- | :--- | :--- |
| [TODO: Componente] | [TODO: Qué hace] | [TODO: Interfaces que ofrece o usa] |
{%- else -%}
| Building block | Responsibility | Interfaces |
| :--- | :--- | :--- |
| [TODO: Component] | [TODO: What it does] | [TODO: Interfaces it provides or uses] |
{%- endif %}

# {{ "Vista de Ejecución {#sec-runtime_view}" if spanish else "Runtime View {#sec-runtime_view}" }}

{{ "[TODO: Escenarios importantes que muestran cómo colaboran los bloques en tiempo de ejecución: casos de uso clave, interfaces externas críticas, arranque, operación y errores.]" if spanish else "[TODO: Important scenarios showing how the building blocks cooperate at runtime: key use cases, critical external interfaces, start-up, operation and error handling.]" }}

## {{ "Escenario 1: [TODO: Nombre del escenario] {#sec-runtime_scenario_1}" if spanish else "Scenario 1: [TODO: Scenario name] {#sec-runtime_scenario_1}" }}

```diagram
type: sequence
id: fig-runtime-1
title: "{{ 'Escenario 1' if spanish else 'Scenario 1' }}"
participants:
  - {id: web-app, kind: container, label: "{{ 'Aplicación Web' if spanish else 'Web Application' }}"}
  - {id: api-service, kind: container, label: "{{ 'Servicio API' if spanish else 'API Service' }}"}
  - {id: database, kind: database, label: "{{ 'Base de Datos' if spanish else 'Database' }}"}
messages:
  - {from: web-app, to: api-service, label: "{{ 'Petición' if spanish else 'Request' }}"}
  - {from: api-service, to: database, label: "{{ 'Consulta' if spanish else 'Query' }}"}
  - {from: database, to: api-service, label: "{{ 'Resultado' if spanish else 'Result' }}", kind: reply}
  - {from: api-service, to: web-app, label: "{{ 'Respuesta' if spanish else 'Response' }}", kind: reply}
```

{{ "@fig-runtime-1 muestra los pasos:" if spanish else "@fig-runtime-1 shows the steps:" }}

1. {{ "[TODO: Paso 1]" if spanish else "[TODO: Step 1]" }}
2. {{ "[TODO: Paso 2]" if spanish else "[TODO: Step 2]" }}

# {{ "Vista de Despliegue {#sec-deployment_view}" if spanish else "Deployment View {#sec-deployment_view}" }}

{{ "[TODO: Infraestructura técnica en la que se ejecuta el sistema y cómo se asignan a ella los bloques de construcción.]" if spanish else "[TODO: The technical infrastructure the system runs on, and how the building blocks are mapped onto it.]" }}

## {{ "Infraestructura Nivel 1 {#sec-infrastructure_level_1}" if spanish else "Infrastructure Level 1 {#sec-infrastructure_level_1}" }}

```diagram
type: deployment
id: fig-deployment
title: "{{ 'Producción' if spanish else 'Production' }}"
legend: auto
nodes:
  - {id: production, label: "{{ 'Producción' if spanish else 'Production' }}", technology: "[TODO]", contains: [api-service, database]}
elements:
  - {id: api-service, kind: container, label: "{{ 'Servicio API' if spanish else 'API Service' }}", technology: "[TODO]", description: "{{ 'Lógica de negocio' if spanish else 'Business logic' }}"}
  - {id: database, kind: database, label: "{{ 'Base de Datos' if spanish else 'Database' }}", technology: "[TODO]", description: "{{ 'Datos persistentes' if spanish else 'Persistent data' }}"}
relations:
  - {from: api-service, to: database, label: "{{ 'Lee y escribe' if spanish else 'Reads and writes' }}"}
```

{{ "@fig-deployment muestra los entornos y nodos. **Motivación.** [TODO: Por qué esta infraestructura.] **Calidad y rendimiento.** [TODO: Características de calidad y rendimiento de la infraestructura.]" if spanish else "@fig-deployment shows the environments and nodes. **Motivation.** [TODO: Why this infrastructure.] **Quality and performance.** [TODO: Quality and performance features of the infrastructure.]" }}

{% if spanish -%}
| Bloque de construcción | Nodo o entorno |
| :--- | :--- |
| [TODO: Contenedor de la vista de bloques] | [TODO: Dónde se ejecuta] |
{%- else -%}
| Building block | Node or environment |
| :--- | :--- |
| [TODO: Container from the building block view] | [TODO: Where it runs] |
{%- endif %}

## {{ "Infraestructura Nivel 2 {#sec-infrastructure_level_2}" if spanish else "Infrastructure Level 2 {#sec-infrastructure_level_2}" }}

{{ "[TODO: Estructura interna de los nodos del nivel 1 que lo necesiten, o elimina este apartado.]" if spanish else "[TODO: Internal structure of the level 1 nodes that need it, or remove this part.]" }}

# {{ "Conceptos Transversales {#sec-cross_cutting_concepts}" if spanish else "Cross-cutting Concepts {#sec-cross_cutting_concepts}" }}

{{ "Reglas y soluciones que se aplican en varios bloques de construcción:" if spanish else "Rules and solutions that apply across several building blocks:" }}

## {{ "Seguridad {#sec-concept_security}" if spanish else "Security {#sec-concept_security}" }}

{{ "[TODO: Autenticación, autorización y protección de datos.]" if spanish else "[TODO: Authentication, authorisation and data protection.]" }}

## {{ "Observabilidad {#sec-concept_observability}" if spanish else "Observability {#sec-concept_observability}" }}

{{ "[TODO: Registros, métricas, trazas y alertas.]" if spanish else "[TODO: Logs, metrics, traces and alerts.]" }}

# {{ "Decisiones de Arquitectura {#sec-architecture_decisions}" if spanish else "Architecture Decisions {#sec-architecture_decisions}" }}

{{ "Decisiones importantes, costosas, de gran escala o arriesgadas, registradas como ADR:" if spanish else "Important, expensive, large-scale or risky decisions, recorded as ADRs:" }}

<!-- adr-index -->

# {{ "Requisitos de Calidad {#sec-quality_requirements}" if spanish else "Quality Requirements {#sec-quality_requirements}" }}

{{ "Todos los requisitos de calidad relevantes. Los más importantes ya figuran como objetivos de calidad en @sec-quality_goals." if spanish else "All relevant quality requirements. The most important ones are already the quality goals in @sec-quality_goals." }}

## {{ "Resumen de Requisitos de Calidad {#sec-quality_requirements_overview}" if spanish else "Quality Requirements Overview {#sec-quality_requirements_overview}" }}

{% if spanish -%}
| Característica (ISO/IEC 25010:2023) | Requisito |
| :--- | :--- |
| [TODO: Característica] | [TODO: Descripción breve del requisito] |
{%- else -%}
| Characteristic (ISO/IEC 25010:2023) | Requirement |
| :--- | :--- |
| [TODO: Characteristic] | [TODO: Short description of the requirement] |
{%- endif %}

## {{ "Escenarios de Calidad {#sec-quality_scenarios}" if spanish else "Quality Scenarios {#sec-quality_scenarios}" }}

{% if spanish -%}
| ID | Escenario (origen, estímulo, entorno) | Respuesta esperada | Medida |
| :--- | :--- | :--- | :--- |
| Q-1 | [TODO: Quién o qué provoca qué, y en qué condiciones] | [TODO: Cómo reacciona el sistema] | [TODO: Valor medible] |
{%- else -%}
| ID | Scenario (source, stimulus, environment) | Expected response | Measure |
| :--- | :--- | :--- | :--- |
| Q-1 | [TODO: Who or what triggers what, under which conditions] | [TODO: How the system reacts] | [TODO: Measurable value] |
{%- endif %}

# {{ "Riesgos y Deuda Técnica {#sec-risks_and_technical_debt}" if spanish else "Risks and Technical Debts {#sec-risks_and_technical_debt}" }}

{% if spanish -%}
| Riesgo o deuda técnica | Probabilidad e impacto | Medida prevista |
| :--- | :--- | :--- |
| [TODO: Riesgo o deuda] | [TODO: Alta, media o baja] | [TODO: Mitigación o plan de pago] |
{%- else -%}
| Risk or technical debt | Likelihood and impact | Planned measure |
| :--- | :--- | :--- |
| [TODO: Risk or debt] | [TODO: High, medium or low] | [TODO: Mitigation or repayment plan] |
{%- endif %}

# {{ "Glosario {#sec-glossary}" if spanish else "Glossary {#sec-glossary}" }}

{% if spanish -%}
| Término | Definición |
| :--- | :--- |
| [TODO: Término del dominio o técnico] | [TODO: Definición] |
{%- else -%}
| Term | Definition |
| :--- | :--- |
| [TODO: Domain or technical term] | [TODO: Definition] |
{%- endif %}

# {{ "Anexos {#sec-annexes}" if spanish else "Annexes {#sec-annexes}" }}

{{ "Material complementario de la arquitectura." if spanish else "Supplementary architecture material." }}

# {{ "Puntos de Vista y Correspondencias (ISO/IEC/IEEE 42010) {#ann-viewpoints}" if spanish else "Viewpoints and Correspondences (ISO/IEC/IEEE 42010) {#ann-viewpoints}" }}

{{ "Cada vista de este documento sigue un punto de vista que declara qué preocupaciones de @sec-stakeholders responde:" if spanish else "Each view in this document follows a viewpoint that states which concerns from @sec-stakeholders it answers:" }}

{% if spanish -%}
| Punto de vista | Preocupaciones que responde | Interesados | Tipos de modelo | Vista |
| :--- | :--- | :--- | :--- | :--- |
| Contexto | [TODO: Por ejemplo alcance e interfaces externas] | [TODO: Roles] | Contexto de sistema C4, tablas de interfaces | @sec-context_and_scope |
| Bloques de construcción | [TODO: Por ejemplo descomposición y responsabilidades] | [TODO: Roles] | Contenedores y componentes C4 | @sec-building_block_view |
| Ejecución | [TODO: Por ejemplo comportamiento de los escenarios clave] | [TODO: Roles] | Diagramas de secuencia | @sec-runtime_view |
| Despliegue | [TODO: Por ejemplo infraestructura y operación] | [TODO: Roles] | Diagramas de despliegue | @sec-deployment_view |
{%- else -%}
| Viewpoint | Concerns framed | Stakeholders | Model kinds | View |
| :--- | :--- | :--- | :--- | :--- |
| Context | [TODO: e.g. scope and external interfaces] | [TODO: Roles] | C4 system context, interface tables | @sec-context_and_scope |
| Building blocks | [TODO: e.g. decomposition and responsibilities] | [TODO: Roles] | C4 containers and components | @sec-building_block_view |
| Runtime | [TODO: e.g. behaviour of the key scenarios] | [TODO: Roles] | Sequence diagrams | @sec-runtime_view |
| Deployment | [TODO: e.g. infrastructure and operations] | [TODO: Roles] | Deployment diagrams | @sec-deployment_view |
{%- endif %}

{{ "Reglas de correspondencia entre vistas:" if spanish else "Correspondence rules between the views:" }}

- {{ "Cada interlocutor del contexto de negocio aparece como interfaz en el nivel 1 de la vista de bloques." if spanish else "Every communication partner in the business context appears as an interface in level 1 of the building block view." }}
- {{ "Cada contenedor de la vista de bloques se ejecuta en un nodo de la vista de despliegue." if spanish else "Every container in the building block view runs on a node in the deployment view." }}
- {{ "Los escenarios de la vista de ejecución solo usan bloques de la vista de bloques." if spanish else "The runtime scenarios only use building blocks from the building block view." }}
- {{ "Cada preocupación de las partes interesadas la responde al menos una vista." if spanish else "Every stakeholder concern is answered by at least one view." }}
- {{ "Cada ADR citado existe; DocForge lo comprueba al validar." if spanish else "Every ADR cited exists; DocForge checks this on validation." }}
