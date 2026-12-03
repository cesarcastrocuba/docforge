---
{{ {
  "title": ("Plan de Migración: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Migration Plan: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "migration-plan",
  "subtitle": ("Estrategia por carga de trabajo y plan por oleadas" if spanish else "Strategy by workload and a wave-based plan"),
  "program": (company or slug | replace('-', ' ') | title) + (" — programa de migración" if spanish else " — migration programme"),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Oficina de Arquitectura Empresarial" if spanish else "Enterprise Architecture Office"),
  "start": today,
  "end": today,
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Oficina de Arquitectura Empresarial" if spanish else "Enterprise Architecture Office"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Oficina de Arquitectura Empresarial" if spanish else "Enterprise Architecture Office"),
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Contexto y Alcance {#sec-context_and_scope}" if spanish else "Context and Scope {#sec-context_and_scope}" }}

<!-- {{ "Por qué se migra, qué entra en el programa y qué queda fuera." if spanish else "Why the migration happens, what the programme covers and what it leaves out." }} -->

<!-- standards -->

# {{ "Estado Actual {#sec-baseline}" if spanish else "Baseline {#sec-baseline}" }}

<!-- {{ "Inventario de partida, costes actuales y limitaciones." if spanish else "Starting inventory, current costs and constraints." }} -->

# {{ "Estado Objetivo {#sec-target}" if spanish else "Target {#sec-target}" }}

<!-- {{ "Plataforma de destino, estándares y criterios de aceptación." if spanish else "Target platform, standards and acceptance criteria." }} -->

# {{ "Estrategia por Carga de Trabajo {#sec-strategy_by_workload}" if spanish else "Strategy by Workload {#sec-strategy_by_workload}" }}

<!-- {{ "Una de las 7 R de AWS por carga; las tablas se generan desde data.workloads." if spanish else "One of the AWS 7 Rs per workload; the tables are generated from data.workloads." }} -->

<!-- migration-inventory -->

<!-- migration-strategy-summary -->

# {{ "Oleadas y Calendario {#sec-waves_and_schedule}" if spanish else "Waves and Schedule {#sec-waves_and_schedule}" }}

<!-- {{ "Agrupación en oleadas, fechas y criterio de entrada y salida de cada una." if spanish else "Wave grouping, dates and the entry and exit criteria of each wave." }} -->

<!-- migration-waves -->

# {{ "Dependencias {#sec-dependencies}" if spanish else "Dependencies {#sec-dependencies}" }}

<!-- {{ "Dependencias entre cargas, equipos y proveedores." if spanish else "Dependencies between workloads, teams and suppliers." }} -->

# {{ "Cutover {#sec-cutover}" if spanish else "Cutover {#sec-cutover}" }}

<!-- {{ "Secuencia de corte, ventana, comprobaciones y criterio de marcha atrás." if spanish else "Cutover sequence, window, checks and the trigger to roll back." }} -->

# {{ "Reversión {#sec-rollback}" if spanish else "Rollback {#sec-rollback}" }}

<!-- {{ "Cómo se revierte cada oleada y cuánto se tarda." if spanish else "How each wave is reversed and how long it takes." }} -->

# {{ "Validación y Aceptación {#sec-validation_and_acceptance}" if spanish else "Validation and Acceptance {#sec-validation_and_acceptance}" }}

<!-- {{ "Pruebas, criterios de aceptación y responsables de la firma." if spanish else "Tests, acceptance criteria and who signs off." }} -->

# {{ "Retirada {#sec-decommissioning}" if spanish else "Decommissioning {#sec-decommissioning}" }}

<!-- {{ "Qué se apaga, cuándo y con qué evidencias." if spanish else "What is switched off, when and with what evidence." }} -->

# {{ "Riesgos {#sec-risks}" if spanish else "Risks {#sec-risks}" }}

<!-- {{ "Riesgos del programa, impacto y mitigación." if spanish else "Programme risks, impact and mitigation." }} -->

# {{ "Comunicación {#sec-communication}" if spanish else "Communication {#sec-communication}" }}

<!-- {{ "A quién se informa, cuándo y por qué canal." if spanish else "Who is informed, when and through which channel." }} -->
