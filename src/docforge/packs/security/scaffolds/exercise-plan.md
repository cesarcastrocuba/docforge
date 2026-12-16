---
{{ {
  "title": (("Plan de Ejercicio: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Exercise Plan: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "exercise-plan",
  "exercise_type": "tabletop",
  "scenario": company or (slug | replace('-', ' ') | title),
  "exercise_date": "2026-12-01",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": "Director del ejercicio" if spanish else "Exercise director",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Director del ejercicio" if spanish else "Exercise director"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Director del ejercicio" if spanish else "Exercise director"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Visión General {#sec-overview}" if spanish else "Overview {#sec-overview}" }}

{{ "[TODO: Por qué se hace el ejercicio, su tipo, fecha y alcance.]" if spanish else "[TODO: Why the exercise is run, its type, date and scope.]" }}

<!-- standards -->

# {{ "Objetivos y Capacidades {#sec-objectives_and_capabilities}" if spanish else "Objectives and Capabilities {#sec-objectives_and_capabilities}" }}

{{ "[TODO: Objetivos evaluables, generados desde data.objectives.]" if spanish else "[TODO: Objectives that can be evaluated, generated from data.objectives.]" }}

<!-- exercise-objectives -->

# {{ "Escenario {#sec-scenario}" if spanish else "Scenario {#sec-scenario}" }}

{{ "[TODO: El incidente que se juega y lo que saben los participantes al empezar.]" if spanish else "[TODO: The incident the exercise plays and what participants know at the start.]" }}

# {{ "Participantes y Roles {#sec-participants_and_roles}" if spanish else "Participants and Roles {#sec-participants_and_roles}" }}

{{ "[TODO: Jugadores, facilitadores, controladores, evaluadores y observadores.]" if spanish else "[TODO: Players, facilitators, controllers, evaluators and observers.]" }}

# {{ "Calendario e Inyecciones {#sec-schedule_and_injects}" if spanish else "Schedule and Injects {#sec-schedule_and_injects}" }}

{{ "[TODO: La lista maestra de eventos, generada desde data.injects.]" if spanish else "[TODO: The Master Scenario Events List, generated from data.injects.]" }}

<!-- msel -->

<!-- objective-coverage -->

# {{ "Evaluación {#sec-evaluation}" if spanish else "Evaluation {#sec-evaluation}" }}

{{ "[TODO: Cómo se juzga cada objetivo y quién lo registra.]" if spanish else "[TODO: How each objective is judged and who records it.]" }}

# {{ "Logística {#sec-logistics}" if spanish else "Logistics {#sec-logistics}" }}

{{ "[TODO: Lugar, herramientas, canales de comunicación y horarios.]" if spanish else "[TODO: Place, tools, communication channels and timing.]" }}

# {{ "Seguridad y Reglas {#sec-safety_and_ground_rules}" if spanish else "Safety and Ground Rules {#sec-safety_and_ground_rules}" }}

{{ "[TODO: Qué no se toca, la palabra de parada y cómo se separan los incidentes reales.]" if spanish else "[TODO: What must not be touched, the stop word and how real incidents are kept apart.]" }}

# {{ "Revisión Posterior {#sec-after_action_review}" if spanish else "After-Action Review {#sec-after_action_review}" }}

{{ "[TODO: Cuándo se hacen la revisión en caliente y el informe posterior, y quién es responsable del plan de mejora.]" if spanish else "[TODO: When the hot wash and the after-action report happen and who owns the improvement plan.]" }}
