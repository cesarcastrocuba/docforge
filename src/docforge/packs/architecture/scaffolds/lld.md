---
{{ {
  "title": ("Diseño de Bajo Nivel: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Low-Level Design: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "lld",
  "subtitle": ("Diseño detallado del componente según IEEE 1016-2009" if spanish else "Detailed component design following IEEE 1016-2009"),
  "system": company or (slug | replace('-', ' ') | title),
  "component": company or (slug | replace('-', ' ') | title),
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

# {{ "Introducción {#sec-introduction}" if spanish else "Introduction {#sec-introduction}" }}

<!-- {{ "Propósito, alcance y referencias del diseño (front matter de la descripción de diseño de IEEE 1016-2009, que no es un punto de vista)." if spanish else "Purpose, scope and references of the design (IEEE 1016-2009 design-description front matter, which is not a design viewpoint)." }} -->

<!-- standards -->

## {{ "Propósito {#sec-purpose}" if spanish else "Purpose {#sec-purpose}" }}

{{ "[TODO: Qué decide este documento, para qué componente y qué queda para el SAD.]" if spanish else "[TODO: What this document decides, for which component, and what the SAD keeps.]" }}

## {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

{{ "[TODO: Límites del componente y de las versiones que cubre este diseño.]" if spanish else "[TODO: Component boundaries and the versions this design covers.]" }}

## {{ "Referencias {#sec-references}" if spanish else "References {#sec-references}" }}

{{ "[TODO: SAD, especificaciones de interfaz, ADR y estándares que este diseño respeta.]" if spanish else "[TODO: SAD, interface specifications, ADRs and standards this design respects.]" }}

# {{ "Interesados del Diseño y sus Preocupaciones {#sec-stakeholders}" if spanish else "Design Stakeholders and Concerns {#sec-stakeholders}" }}

{% if spanish -%}
| Interesado | Preocupación | Vista que la responde |
| :--- | :--- | :--- |
| [TODO: Rol o equipo] | [TODO: Qué necesita saber] | [TODO: Sección o figura] |
{%- else -%}
| Stakeholder | Concern | View that answers it |
| :--- | :--- | :--- |
| [TODO: Role or team] | [TODO: What they need to know] | [TODO: Section or figure] |
{%- endif %}

# {{ "Contexto {#sec-context}" if spanish else "Context {#sec-context}" }}

{{ "[TODO: Vecinos del componente, entradas y salidas, y qué no controla el componente.]" if spanish else "[TODO: The component's neighbours, inputs and outputs, and what the component does not control.]" }}

{% if spanish -%}
| Vecino | Entrada al componente | Salida del componente | Protocolo |
| :--- | :--- | :--- | :--- |
| [TODO: Sistema o actor] | [TODO: Datos o peticiones] | [TODO: Datos o respuestas] | [TODO: Protocolo] |
{%- else -%}
| Neighbour | Input to the component | Output from the component | Protocol |
| :--- | :--- | :--- | :--- |
| [TODO: System or actor] | [TODO: Data or requests] | [TODO: Data or responses] | [TODO: Protocol] |
{%- endif %}

# {{ "Composición {#sec-composition}" if spanish else "Composition {#sec-composition}" }}

{{ "@fig-lld-composition abre la caja blanca del componente en sus módulos internos." if spanish else "@fig-lld-composition opens the component's white box into its internal modules." }}

```diagram
type: c4-component
id: fig-lld-composition
title: "{{ company or (slug | replace('-', ' ') | title) }}"
legend: auto
boundaries:
  - id: component-boundary
    label: "{{ 'Componente' if spanish else 'Component' }}"
    kind: container
    contains: [entry-point, domain-logic, data-store]
elements:
  - id: entry-point
    kind: component
    label: "{{ 'Punto de Entrada' if spanish else 'Entry Point' }}"
    technology: "[TODO]"
    description: "{{ 'Valida y enruta cada petición' if spanish else 'Validates and routes each request' }}"
  - id: domain-logic
    kind: component
    label: "{{ 'Lógica de Dominio' if spanish else 'Domain Logic' }}"
    technology: "[TODO]"
    description: "{{ 'Aplica las reglas del componente' if spanish else 'Applies the component rules' }}"
  - id: data-store
    kind: component
    label: "{{ 'Acceso a Datos' if spanish else 'Data Access' }}"
    technology: "[TODO]"
    description: "{{ 'Lee y escribe el estado del componente' if spanish else 'Reads and writes component state' }}"
relations:
  - from: entry-point
    to: domain-logic
    label: "{{ 'Pasa el comando validado' if spanish else 'Passes the validated command' }}"
  - from: domain-logic
    to: data-store
    label: "{{ 'Lee y guarda el agregado' if spanish else 'Reads and saves the aggregate' }}"
```

# {{ "Estructura Lógica {#sec-logical_structure}" if spanish else "Logical Structure {#sec-logical_structure}" }}

{% if spanish -%}
| Módulo o clase | Responsabilidad | Depende de |
| :--- | :--- | :--- |
| [TODO: Módulo o clase] | [TODO: Qué decide y qué no] | [TODO: Otros módulos] |
{%- else -%}
| Module or class | Responsibility | Depends on |
| :--- | :--- | :--- |
| [TODO: Module or class] | [TODO: What it decides and what it does not] | [TODO: Other modules] |
{%- endif %}

# {{ "Interfaces {#sec-interfaces}" if spanish else "Interfaces {#sec-interfaces}" }}

{% if spanish -%}
| Operación | Entrada | Salida | Errores |
| :--- | :--- | :--- | :--- |
| [TODO: Operación o mensaje] | [TODO: Contrato de entrada] | [TODO: Contrato de salida] | [TODO: Errores posibles] |
{%- else -%}
| Operation | Input | Output | Errors |
| :--- | :--- | :--- | :--- |
| [TODO: Operation or message] | [TODO: Input contract] | [TODO: Output contract] | [TODO: Possible errors] |
{%- endif %}

# {{ "Información {#sec-information}" if spanish else "Information {#sec-information}" }}

{% if spanish -%}
| Entidad | Atributos | Relaciones | Persistencia |
| :--- | :--- | :--- | :--- |
| [TODO: Entidad] | [TODO: Atributos y tipos] | [TODO: Relaciones] | [TODO: Dónde se guarda] |
{%- else -%}
| Entity | Attributes | Relations | Persistence |
| :--- | :--- | :--- | :--- |
| [TODO: Entity] | [TODO: Attributes and types] | [TODO: Relations] | [TODO: Where it is stored] |
{%- endif %}

# {{ "Interacción {#sec-interaction}" if spanish else "Interaction {#sec-interaction}" }}

{{ "@fig-lld-interaction muestra el escenario clave paso a paso." if spanish else "@fig-lld-interaction shows the key scenario step by step." }}

```diagram
type: sequence
id: fig-lld-interaction
title: "{{ 'Escenario clave' if spanish else 'Key scenario' }}"
participants:
  - {id: client, kind: system, label: "{{ 'Cliente' if spanish else 'Client' }}", external: true}
  - {id: entry-point, kind: container, label: "{{ 'Punto de Entrada' if spanish else 'Entry Point' }}"}
  - {id: domain-logic, kind: container, label: "{{ 'Lógica de Dominio' if spanish else 'Domain Logic' }}"}
  - {id: data-store, kind: container, label: "{{ 'Acceso a Datos' if spanish else 'Data Access' }}"}
messages:
  - {from: client, to: entry-point, label: "{{ 'Envía un comando' if spanish else 'Sends a command' }}"}
  - {from: entry-point, to: domain-logic, label: "{{ 'Invocación' if spanish else 'Invocation' }}"}
  - {from: domain-logic, to: data-store, label: "{{ 'Guarda el agregado' if spanish else 'Saves the aggregate' }}"}
  - {from: data-store, to: domain-logic, label: "{{ 'Confirmación' if spanish else 'Acknowledgement' }}", kind: reply}
  - {from: domain-logic, to: client, label: "{{ 'Resultado' if spanish else 'Result' }}", kind: reply}
```

# {{ "Dinámica de Estados {#sec-state_dynamics}" if spanish else "State Dynamics {#sec-state_dynamics}" }}

{% if spanish -%}
| Estado | Evento | Guarda | Acción | Estado siguiente |
| :--- | :--- | :--- | :--- | :--- |
| [TODO: Estado] | [TODO: Evento] | [TODO: Condición] | [TODO: Acción] | [TODO: Estado siguiente] |
{%- else -%}
| State | Event | Guard | Action | Next state |
| :--- | :--- | :--- | :--- | :--- |
| [TODO: State] | [TODO: Event] | [TODO: Condition] | [TODO: Action] | [TODO: Next state] |
{%- endif %}

# {{ "Algoritmos {#sec-algorithms}" if spanish else "Algorithms {#sec-algorithms}" }}

{{ "[TODO: Reglas, cálculos y orden de operaciones que no son obvios en el código.]" if spanish else "[TODO: Rules, calculations and operation order that are not obvious in the code.]" }}

# {{ "Recursos {#sec-resources}" if spanish else "Resources {#sec-resources}" }}

{% if spanish -%}
| Recurso | Límite | Capacidad | Concurrencia |
| :--- | :--- | :--- | :--- |
| [TODO: Recurso] | [TODO: Límite] | [TODO: Capacidad esperada] | [TODO: Cómo se coordina] |
{%- else -%}
| Resource | Limit | Capacity | Concurrency |
| :--- | :--- | :--- | :--- |
| [TODO: Resource] | [TODO: Limit] | [TODO: Expected capacity] | [TODO: How it is coordinated] |
{%- endif %}

# {{ "Gestión de Errores {#sec-error_handling}" if spanish else "Error Handling {#sec-error_handling}" }}

{% if spanish -%}
| Fallo | Detección | Respuesta | Registro |
| :--- | :--- | :--- | :--- |
| [TODO: Fallo] | [TODO: Cómo se detecta] | [TODO: Qué hace el componente] | [TODO: Qué se registra] |
{%- else -%}
| Failure | Detection | Response | Log |
| :--- | :--- | :--- | :--- |
| [TODO: Failure] | [TODO: How it is detected] | [TODO: What the component does] | [TODO: What is logged] |
{%- endif %}

# {{ "Configuración {#sec-configuration}" if spanish else "Configuration {#sec-configuration}" }}

{% if spanish -%}
| Parámetro | Valor por defecto | Entornos | Efecto |
| :--- | :--- | :--- | :--- |
| [TODO: Parámetro] | [TODO: Valor por defecto] | [TODO: Dónde cambia] | [TODO: Qué cambia] |
{%- else -%}
| Parameter | Default | Environments | Effect |
| :--- | :--- | :--- | :--- |
| [TODO: Parameter] | [TODO: Default value] | [TODO: Where it changes] | [TODO: What it changes] |
{%- endif %}

# {{ "Enfoque de Pruebas {#sec-test_approach}" if spanish else "Test Approach {#sec-test_approach}" }}

{% if spanish -%}
| Nivel | Qué cubre | Herramienta | Criterio de salida |
| :--- | :--- | :--- | :--- |
| [TODO: Unidad, integración o contrato] | [TODO: Qué se prueba] | [TODO: Herramienta] | [TODO: Cuándo se considera suficiente] |
{%- else -%}
| Level | What it covers | Tool | Exit criterion |
| :--- | :--- | :--- | :--- |
| [TODO: Unit, integration or contract] | [TODO: What is tested] | [TODO: Tool] | [TODO: When it is enough] |
{%- endif %}

# {{ "Trazabilidad {#sec-traceability}" if spanish else "Traceability {#sec-traceability}" }}

<!-- {{ "Requisitos, elemento de diseño y prueba en una tabla generada desde el fichero `requirements` en el marcador `lld-traceability`." if spanish else "Requirements, design element and test in a table generated from the `requirements` file at the `lld-traceability` marker." }} -->

<!-- lld-traceability -->
