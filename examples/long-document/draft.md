---
title: "Plataforma de Datos Distribuida"
subtitle: "Arquitectura y Especificación Técnica"
doc_type: "proposal"
language: "es"
template: "modern"
client: "Nexus Analytics"
reference: "NEX-2026-0042"
date: "2026-11-20"
valid_until: "2026-12-31"
cover_page: true
table_of_contents: true
toc_depth: 3
list_of_figures: true
list_of_tables: true
caption_numbering: "chapter"
require_references: true
require_caption_ids: true
glossary: "glossary.yaml"
sections_check: true
document_control:
  version: "1.2"
  status: "Revisión"
  owner: "María Gómez"
  reviewers:
    - "Carlos López"
    - "Elena Morales"
  history:
    - version: "1.0"
      date: "2026-10-15"
      author: "María Gómez"
      changes: "Borrador inicial"
    - version: "1.1"
      date: "2026-11-01"
      author: "Carlos López"
      changes: "Revisión de alcance y presupuesto"
    - version: "1.2"
      date: "2026-11-20"
      author: "María Gómez"
      changes: "Incorporación de diagramas y anexos"
contact:
  name: "María Gómez"
  email: "maria.gomez@example.com"
  phone: "+34 600 111 222"
  location: "Madrid, España"
---

# Resumen Ejecutivo {#sec-executive-summary}

La presente propuesta técnica describe el diseño y despliegue de una plataforma moderna de ingesta y análisis de eventos en tiempo real para Nexus Analytics. Como se detalla en la @sec-scope, el proyecto abarcará todas las fases desde la arquitectura base hasta la puesta en producción.

# Introducción {#sec-introduction}

Este documento establece los requerimientos funcionales, no funcionales y comerciales para la renovación del ecosistema analítico corporativo.

# Contexto y Necesidad {#sec-context-and-need}

Nexus Analytics experimenta un incremento sustancial en el volumen de datos de telemetría proveniente de dispositivos IoT. Los sistemas heredados presentan cuellos de botella que limitan el procesamiento en tiempo real.

# Alcance {#sec-scope}

El alcance del servicio incluye la instalación, configuración y validación de los clústeres de cómputo y almacenamiento distribuido. Para detalles adicionales sobre equipamiento físico, véase la @sec-hardware y el protocolo en el @ann-security.

# Solución Propuesta {#sec-proposed-solution}

La arquitectura contempla una capa desacoplada de ingesta y un motor de procesamiento continuo de baja latencia. En la @fig-arch se muestra la topología global de la solución.

![Topología de la Arquitectura Distribuida](images/architecture.png){#fig-arch}

Adicionalmente, el flujo de procesamiento se detalla mediante el diagrama contextual que se expone a continuación, correspondiente a la @fig-pipeline.

```diagram
id: fig-pipeline
type: c4-context
title: "Diagrama de Flujo de Ingesta"
elements:
  - id: source
    kind: system
    label: "Fuentes IoT"
    description: "Dispositivos periféricos y sensores de telemetría"
    external: true
  - id: ingestion
    kind: system
    label: "Ingesta en Tiempo Real"
    description: "Pipeline distribuido basado en Apache Kafka y Apache Flink"
relations:
  - from: source
    to: ingestion
    label: "Telemetría MQTT"
```

El dimensionamiento preliminar de capacidades se detalla en la @tbl-components.

| Componente | Tecnología | Capacidad Estimada |
|---|---|---|
| Ingesta | Apache Kafka | 50.000 msgs/s |
| Procesamiento | Apache Flink | < 5 ms latencia |
: Especificaciones de Componentes {#tbl-components}

# Plan y Entregables {#sec-plan-and-deliverables}

El plan de trabajo se organiza en tres hitos principales a lo largo de un período de 12 semanas, cubriendo diseño, pruebas de estrés y despliegue en producción.

# Equipo de Trabajo {#sec-team}

El equipo estará compuesto por un arquitecto de soluciones sénior y dos ingenieros especialistas en infraestructura distribuida.

# Presupuesto {#sec-budget}

A continuación se detalla la oferta económica para la totalidad del proyecto, recogida en la @tbl-budget.

| Concepto | Horas | Tarifa | Total |
|---|---|---|---|
| Arquitectura e Instalación | 80 | 50,00 € | 4.000,00 € |
| Configuración y Pruebas | 120 | 50,00 € | 6.000,00 € |
| Total | | | 10.000,00 € |
: Desglose Presupuestario {#tbl-budget}

El importe total de la propuesta asciende a 10.000,00 €.

# Supuestos y Riesgos {#sec-assumptions-and-risks}

Se asume la disponibilidad oportuna de los accesos a la infraestructura de red por parte del cliente y la provisión de las ventanas de despliegue pactadas.

# Conclusiones {#sec-conclusions}

La propuesta presentada asegura escalabilidad horizontal y cumplimiento riguroso de los niveles de servicio demandados por Nexus Analytics.

# Anexos {#sec-annexes}

A continuación se presentan los anexos técnicos y normativos que complementan la presente propuesta de arquitectura.

# Especificaciones de Hardware {#sec-hardware}

A continuación se detallan los requerimientos de hardware físico para los nodos del clúster. La disposición en bastidores se esquematiza en la @fig-rack.

![Disposición Física en Rack](images/rack.png){#fig-rack}

Las especificaciones técnicas de los servidores se resumen en la @tbl-hardware-specs.

| Servidor | CPU | RAM | Almacenamiento |
|---|---|---|---|
| Nodo Maestro | 32 núcleos | 128 GB | 2 TB NVMe |
| Nodos Trabajadores | 64 núcleos | 256 GB | 8 TB NVMe |
: Ficha Técnica de Hardware {#tbl-hardware-specs}

# Protocolos de Seguridad {#ann-security}

Este anexo describe las políticas de cifrado en tránsito mediante TLS 1.3 y autenticación mutua mediante certificados X.509 entre los componentes del clúster.
