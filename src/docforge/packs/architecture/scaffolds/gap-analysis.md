---
{{ {
  "title": ("Análisis de Brechas: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Gap Analysis: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "gap-analysis",
  "subtitle": ("Arquitectura base frente a arquitectura objetivo" if spanish else "Baseline versus Target Architecture"),
  "scope": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto Empresarial" if spanish else "Enterprise Architect"),
        "changes": "Estructura inicial del análisis" if spanish else "Initial analysis skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Propósito y Alcance {#sec-purpose_scope}" if spanish else "Purpose and Scope {#sec-purpose_scope}" }}

{{ "[TODO: Por qué se hace el análisis, qué dominios de arquitectura cubre (negocio, datos, aplicaciones, tecnología) y qué parte de la empresa.]" if spanish else "[TODO: Why the analysis is done, which architecture domains it covers (business, data, application, technology) and which part of the enterprise.]" }}

<!-- standards -->

# {{ "Arquitectura Base {#sec-baseline}" if spanish else "Baseline Architecture {#sec-baseline}" }}

{{ "[TODO: Los bloques de construcción actuales y de dónde sale su descripción: inventario, portafolio de aplicaciones o entrevistas.]" if spanish else "[TODO: The building blocks in place today and where their description comes from: inventory, application portfolio or interviews.]" }}

# {{ "Arquitectura Objetivo {#sec-target}" if spanish else "Target Architecture {#sec-target}" }}

{{ "[TODO: Los bloques de la arquitectura objetivo y la visión o los requisitos a los que responden.]" if spanish else "[TODO: The building blocks of the target and the vision or requirements they answer.]" }}

# {{ "Matrices de Brechas {#sec-gap_matrix}" if spanish else "Gap Matrices {#sec-gap_matrix}" }}

{{ "Cada matriz sigue la técnica de análisis de brechas de TOGAF: los bloques de la línea base en filas, con una última fila Nuevo, y los del objetivo en columnas, con una última columna Eliminado. Todo lo que queda en Eliminado o en Nuevo es una brecha." if spanish else "Each matrix follows the TOGAF gap analysis technique: baseline building blocks as rows, with a final row New, and target building blocks as columns, with a final column Eliminated. Anything under Eliminated or New is a gap." }}

<!-- {{ "Declara data.blocks con id, name, domain, baseline, target, resolution (eliminate, reinstate, develop o procure), category, solution, depends_on y work_package." if spanish else "Declare data.blocks with id, name, domain, baseline, target, resolution (eliminate, reinstate, develop or procure), category, solution, depends_on and work_package." }} -->

<!-- gap-summary -->

<!-- gap-matrix -->

# {{ "Brechas, Soluciones y Dependencias Consolidadas {#sec-consolidated}" if spanish else "Consolidated Gaps, Solutions and Dependencies {#sec-consolidated}" }}

<!-- gap-consolidated -->

# {{ "Preocupaciones de las Partes Interesadas e Impacto {#sec-impact}" if spanish else "Stakeholder Concerns and Impact {#sec-impact}" }}

{{ "[TODO: Preocupaciones aún sin atender y las brechas de personas, procesos, herramientas, información, medición, finanzas e instalaciones.]" if spanish else "[TODO: Concerns not yet addressed, and the people, process, tools, information, measurement, financial and facilities gaps.]" }}

# {{ "Transición y Próximos Pasos {#sec-next_steps}" if spanish else "Transition and Next Steps {#sec-next_steps}" }}

{{ "[TODO: Cómo se agrupan las brechas en paquetes de trabajo y arquitecturas de transición.]" if spanish else "[TODO: How the gaps group into work packages and transition architectures.]" }}
