---
{{ {
  "title": ("Postmortem de Incidente: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Incident Postmortem: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "postmortem",
  "subtitle": ("Relato sin culpa, impacto, causas y acciones de seguimiento" if spanish else "A blameless record of the impact, the causes and the follow-up actions"),
  "incident_id": "INC-" + (today[:4]) + "-001",
  "service": company or (slug | replace('-', ' ') | title),
  "severity": "sev2",
  "status": "draft",
  "authors": [contact.name] if contact and contact.name else (["Equipo de guardia"] if spanish else ["On-call team"]),
  "date": today,
  "started": today ~ "T09:00:00+00:00",
  "detected": today ~ "T09:05:00+00:00",
  "mitigated": today ~ "T09:40:00+00:00",
  "resolved": today ~ "T11:00:00+00:00",
  "language": language,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Equipo de guardia" if spanish else "On-call team"),
    "reviewers": ["Comité de Revisión de Incidentes" if spanish else "Incident Review Team"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Equipo de guardia" if spanish else "On-call team"),
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Resumen {#sec-summary}" if spanish else "Summary {#sec-summary}" }}

<!-- {{ "Qué pasó, durante cuánto tiempo y a quién afectó, en una o dos frases. Nombra roles y servicios, no personas." if spanish else "What happened, for how long and whom it affected, in one or two sentences. Name roles and services, not people." }} -->

<!-- postmortem-metrics -->

<!-- standards -->

# {{ "Impacto {#sec-impact}" if spanish else "Impact {#sec-impact}" }}

<!-- {{ "Efecto en usuarios, ingresos y equipo. Si una cifra es una estimación, dilo." if spanish else "Effect on users, revenue and the team. If a figure is an estimate, say so." }} -->

# {{ "Causas Raíz {#sec-root_causes}" if spanish else "Root Causes {#sec-root_causes}" }}

<!-- {{ "Las circunstancias que hicieron posible el incidente. Describe el sistema y el proceso, no a las personas; los 5 porqués ayudan a bajar un nivel más." if spanish else "The circumstances that made the incident possible. Describe the system and the process, not the people; the 5 Whys help go one level deeper." }} -->

# {{ "Desencadenante {#sec-trigger}" if spanish else "Trigger {#sec-trigger}" }}

<!-- {{ "El cambio, la carga o el fallo latente que inició el incidente." if spanish else "The change, load or latent defect that started the incident." }} -->

# {{ "Resolución {#sec-resolution}" if spanish else "Resolution {#sec-resolution}" }}

<!-- {{ "Qué detuvo el impacto, qué se desplegó y qué queda pendiente." if spanish else "What stopped the impact, what was deployed and what remains." }} -->

# {{ "Detección {#sec-detection}" if spanish else "Detection {#sec-detection}" }}

<!-- {{ "Cómo se detectó el incidente: una alerta, un cuadro de mando o una persona." if spanish else "How the incident was detected: an alert, a dashboard or a person." }} -->

# {{ "Acciones {#sec-action_items}" if spanish else "Action Items {#sec-action_items}" }}

<!-- {{ "Cada acción tiene tipo, prioridad, responsable, vencimiento y ticket. Las tablas se generan desde data.actions." if spanish else "Every action has a type, a priority, an owner, a due date and a ticket. The tables are generated from data.actions." }} -->

<!-- postmortem-actions -->

# {{ "Lecciones Aprendidas {#sec-lessons_learned}" if spanish else "Lessons Learned {#sec-lessons_learned}" }}

## {{ "Qué salió bien {#sec-went_well}" if spanish else "What went well {#sec-went_well}" }}

<!-- {{ "Qué funcionó y conviene conservar." if spanish else "What worked and should be kept." }} -->

## {{ "Qué salió mal {#sec-went_wrong}" if spanish else "What went wrong {#sec-went_wrong}" }}

<!-- {{ "Qué falló en el sistema o en el proceso, sin señalar a nadie." if spanish else "What failed in the system or the process, without pointing at anyone." }} -->

## {{ "Dónde hubo suerte {#sec-got_lucky}" if spanish else "Where we got lucky {#sec-got_lucky}" }}

<!-- {{ "Qué evitó que el impacto fuera mayor." if spanish else "What kept the impact from being worse." }} -->

# {{ "Cronología {#sec-timeline}" if spanish else "Timeline {#sec-timeline}" }}

<!-- {{ "La tabla se genera desde data.timeline, en orden y con el desfase desde el inicio." if spanish else "The table is generated from data.timeline, in order and with the offset from the start." }} -->

<!-- postmortem-timeline -->

# {{ "Información de Soporte {#sec-supporting_information}" if spanish else "Supporting Information {#sec-supporting_information}" }}

<!-- {{ "Cuadros de mando, registros, capturas e hilos de conversación que respaldan el relato." if spanish else "Dashboards, logs, screenshots and chat threads that support the account." }} -->
