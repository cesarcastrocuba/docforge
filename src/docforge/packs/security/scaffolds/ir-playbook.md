---
{{ {
  "title": (("Playbook de Respuesta a Incidentes: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Incident Response Playbook: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "ir-playbook",
  "playbook_id": "PB-01",
  "scenario": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": "Equipo de respuesta a incidentes" if spanish else "Incident response team",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Equipo de respuesta a incidentes" if spanish else "Incident response team"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Equipo de respuesta a incidentes" if spanish else "Incident response team"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance y Disparador {#sec-scope_and_trigger}" if spanish else "Scope and Trigger {#sec-scope_and_trigger}" }}

{{ "[TODO: El tipo de incidente, qué activa el playbook y qué queda fuera.]" if spanish else "[TODO: The kind of incident, what starts the playbook and what is out of scope.]" }}

<!-- standards -->

# {{ "Gravedad y Escalado {#sec-severity_and_escalation}" if spanish else "Severity and Escalation {#sec-severity_and_escalation}" }}

{{ "[TODO: Cómo se fija la gravedad y cuándo se escala, y a quién.]" if spanish else "[TODO: How severity is set and when the incident goes up a level, to whom.]" }}

# {{ "Roles y Contactos {#sec-roles_and_contacts}" if spanish else "Roles and Contacts {#sec-roles_and_contacts}" }}

{{ "[TODO: Quién dirige, quién actúa y cómo localizarlos, por rol.]" if spanish else "[TODO: Who leads, who acts and how to reach them, by role.]" }}

# {{ "Pasos de Respuesta {#sec-response_steps}" if spanish else "Response Steps {#sec-response_steps}" }}

{{ "[TODO: Los pasos por fase, generados desde data.steps.]" if spanish else "[TODO: The steps by phase, generated from data.steps.]" }}

<!-- playbook-steps -->

<!-- playbook-owners -->

# {{ "Puntos de Decisión {#sec-decision_points}" if spanish else "Decision Points {#sec-decision_points}" }}

{{ "[TODO: Las decisiones que obliga a tomar y el criterio de cada una.]" if spanish else "[TODO: The decisions the playbook forces and the criterion of each.]" }}

# {{ "Comunicación {#sec-communication}" if spanish else "Communication {#sec-communication}" }}

{{ "[TODO: A quién se informa, de qué y cuándo, dentro y fuera, incluidas las notificaciones obligatorias.]" if spanish else "[TODO: Who is told what and when, inside and outside, notifications owed included.]" }}

# {{ "Gestión de Evidencias {#sec-evidence_handling}" if spanish else "Evidence Handling {#sec-evidence_handling}" }}

{{ "[TODO: Qué se preserva antes de que la contención lo cambie, y la cadena de custodia.]" if spanish else "[TODO: What is preserved before containment changes it, and the chain of custody.]" }}

# {{ "Recuperación y Cierre {#sec-recovery_and_closure}" if spanish else "Recovery and Closure {#sec-recovery_and_closure}" }}

{{ "[TODO: Cómo vuelve el servicio, cómo se verifica y quién cierra el incidente.]" if spanish else "[TODO: How service returns, how it is verified and who closes the incident.]" }}

# {{ "Revisión Posterior {#sec-post_incident_review}" if spanish else "Post-Incident Review {#sec-post_incident_review}" }}

{{ "[TODO: Cuándo se hace la revisión y cómo se actualiza el playbook.]" if spanish else "[TODO: When the review happens and how the playbook is updated.]" }}
