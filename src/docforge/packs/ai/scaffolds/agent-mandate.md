---
{{ {
  "title": (("Mandato de Agente: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Agent Mandate: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "agent-mandate",
  "agent": company or (slug | replace('-', ' ') | title),
  "mandate_id": "AM-001",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "task": "[TODO: La tarea en una frase]" if spanish else "[TODO: The task in one sentence]",
  "principal": "[TODO: En nombre de quién actúa]" if spanish else "[TODO: On whose behalf it acts]",
  "owner": "Responsable de negocio" if spanish else "Business owner",
  "identity": "agent-" + slug,
  "off_switch": "[TODO: Los roles que pueden detenerlo]" if spanish else "[TODO: The roles that may stop it]",
  "fallback": "[TODO: Cómo sigue el trabajo si se detiene]" if spanish else "[TODO: How the work goes on while it is stopped]",
  "valid_from": "2026-11-22",
  "valid_until": "2027-05-22",
  "language": language,
  "date": "2026-11-22",
  "max_pages": 3,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Responsable de negocio" if spanish else "Business owner"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Responsable de negocio" if spanish else "Business owner"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Tarea y Mandante {#sec-task_and_principal}" if spanish else "Task and Principal {#sec-task_and_principal}" }}

{{ "[TODO: La tarea en una frase, en nombre de quién actúa el agente y quién responde por él.]" if spanish else "[TODO: The task in one sentence, on whose behalf the agent acts and who answers for it.]" }}

<!-- mandate-card -->

<!-- standards -->

# {{ "Acciones Permitidas {#sec-permitted_actions}" if spanish else "Permitted Actions {#sec-permitted_actions}" }}

{{ "[TODO: Cada acción con su nivel de autoridad, generada desde data.actions.]" if spanish else "[TODO: Each action with its level of authority, generated from data.actions.]" }}

<!-- mandate-actions -->

# {{ "Límites {#sec-limits}" if spanish else "Limits {#sec-limits}" }}

{{ "[TODO: Límites por caso, cliente y periodo, y el punto de control que los aplica.]" if spanish else "[TODO: Limits per case, customer and period, and the control point that enforces them.]" }}

<!-- mandate-limits -->

# {{ "Acciones Prohibidas {#sec-prohibited_actions}" if spanish else "Prohibited Actions {#sec-prohibited_actions}" }}

{{ "[TODO: Lo que el agente no debe hacer nunca.]" if spanish else "[TODO: What the agent must never do.]" }}

<!-- mandate-prohibited -->

# {{ "Traspaso y Aprobación {#sec-handover_and_approval}" if spanish else "Handover and Approval {#sec-handover_and_approval}" }}

{{ "[TODO: Qué casos pasan a una persona, con qué información y quién responde si nadie contesta.]" if spanish else "[TODO: Which cases go to a person, with what information, and what happens if nobody answers.]" }}

# {{ "Efectos en Otros {#sec-effects_on_others}" if spanish else "Effects on Others {#sec-effects_on_others}" }}

{{ "[TODO: Quién lee lo que el agente cambia, otros agentes incluidos, y la medida que lo muestra.]" if spanish else "[TODO: Who reads what the agent changes, other agents included, and the measure that shows it.]" }}

<!-- mandate-effects -->

# {{ "Parada y Alternativa {#sec-off_switch}" if spanish else "Off Switch and Fallback {#sec-off_switch}" }}

{{ "[TODO: Quién puede detenerlo, qué pasa con las tareas en curso y cómo sigue el trabajo.]" if spanish else "[TODO: Who can stop it, what happens to tasks in progress and how the work goes on.]" }}

# {{ "Vigencia y Retirada {#sec-validity_and_withdrawal}" if spanish else "Validity and Withdrawal {#sec-validity_and_withdrawal}" }}

{{ "[TODO: Hasta cuándo vale y qué cambios de modelo, herramientas o calidad lo terminan antes.]" if spanish else "[TODO: Until when it holds and which changes of model, tools or quality end it early.]" }}
