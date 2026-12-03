---
{{ {
  "title": ("Hoja de Ruta de Arquitectura: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Architecture Roadmap: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "roadmap",
  "subtitle": ("Plan de transición por mesetas" if spanish else "Transition plan by plateaus"),
  "baseline": ("Estado actual" if spanish else "Current state"),
  "target": ("Estado objetivo" if spanish else "Target state"),
  "horizon": "2026-Q1 to 2027-Q4",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Architecture Review Board"],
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

# {{ "Contexto y Motores de Cambio {#sec-context_and_drivers}" if spanish else "Context and Drivers {#sec-context_and_drivers}" }}

<!-- {{ "Objetivos de negocio y motores que exigen el cambio." if spanish else "Business goals and drivers that require the change." }} -->

<!-- standards -->

# {{ "Arquitectura de Partida {#sec-baseline_architecture}" if spanish else "Baseline Architecture {#sec-baseline_architecture}" }}

<!-- {{ "Estado actual: sistemas, capacidades y limitaciones." if spanish else "Current state: systems, capabilities and limitations." }} -->

# {{ "Arquitectura Objetivo {#sec-target_architecture}" if spanish else "Target Architecture {#sec-target_architecture}" }}

<!-- {{ "Estado objetivo y capacidades que habilita." if spanish else "Target state and the capabilities it enables." }} -->

# {{ "Análisis de Brechas {#sec-gap_analysis}" if spanish else "Gap Analysis {#sec-gap_analysis}" }}

<!-- {{ "Brechas entre el estado actual y el objetivo." if spanish else "Gaps between the baseline and the target." }} -->

# {{ "Mesetas de Transición {#sec-transition_plateaus}" if spanish else "Transition Plateaus {#sec-transition_plateaus}" }}

<!-- {{ "Estados intermedios estables del recorrido de migración." if spanish else "Stable intermediate states along the migration." }} -->

# {{ "Paquetes de Trabajo {#sec-work_packages}" if spanish else "Work Packages {#sec-work_packages}" }}

<!-- {{ "Las tablas se generan a partir de data.work_packages." if spanish else "The tables are generated from data.work_packages." }} -->

<!-- roadmap-plan -->

# {{ "Dependencias y Riesgos {#sec-dependencies_and_risks}" if spanish else "Dependencies and Risks {#sec-dependencies_and_risks}" }}

<!-- {{ "Dependencias externas y riesgos del plan." if spanish else "External dependencies and risks of the plan." }} -->

# {{ "Gobierno {#sec-governance}" if spanish else "Governance {#sec-governance}" }}

<!-- {{ "Decisión, seguimiento y criterios de salida de cada meseta." if spanish else "Decision, tracking and exit criteria for each plateau." }} -->

# {{ "Referencias {#sec-references}" if spanish else "References {#sec-references}" }}

<!-- {{ "Documentos, estándares y decisiones relacionadas." if spanish else "Related documents, standards and decisions." }} -->
