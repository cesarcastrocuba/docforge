---
{{ {
  "title": (("Informe de Incidente de Seguridad: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Security Incident Report: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "incident-report",
  "incident_id": "INC-0001",
  "severity": "Alta" if spanish else "High",
  "incident_status": "closed",
  "detected_at": "2026-11-22T02:10Z",
  "aware_at": "2026-11-22T02:25Z",
  "significant": false,
  "personal_data": false,
  "version": "1.0.0",
  "owner": "Responsable del incidente" if spanish else "Incident manager",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Responsable del incidente" if spanish else "Incident manager"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Responsable del incidente" if spanish else "Incident manager"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Resumen {#sec-summary}" if spanish else "Summary {#sec-summary}" }}

{{ "[TODO: Qué pasó, cuándo y en qué estado está el incidente, en un párrafo.]" if spanish else "[TODO: What happened, when, and where the incident stands, in a paragraph.]" }}

<!-- standards -->

# {{ "Impacto {#sec-impact}" if spanish else "Impact {#sec-impact}" }}

{{ "[TODO: A quién y a qué afectó: servicios, datos, clientes, dinero.]" if spanish else "[TODO: Who and what was affected: services, data, customers, money.]" }}

# {{ "Cronología {#sec-timeline}" if spanish else "Timeline {#sec-timeline}" }}

{{ "[TODO: El incidente en orden, generado desde data.timeline.]" if spanish else "[TODO: The incident in order, generated from data.timeline.]" }}

<!-- incident-timeline -->

# {{ "Detección y Respuesta {#sec-detection_and_response}" if spanish else "Detection and Response {#sec-detection_and_response}" }}

{{ "[TODO: Cómo se detectó, contuvo y erradicó.]" if spanish else "[TODO: How it was detected, contained and eradicated.]" }}

# {{ "Causa Raíz {#sec-root_cause}" if spanish else "Root Cause {#sec-root_cause}" }}

{{ "[TODO: Por qué el incidente fue posible.]" if spanish else "[TODO: Why the incident was possible.]" }}

# {{ "Notificaciones {#sec-notifications}" if spanish else "Notifications {#sec-notifications}" }}

{{ "[TODO: Lo que exigía la ley y cuándo se hizo, generado desde data.notifications.]" if spanish else "[TODO: What the law asked for and when it was done, generated from data.notifications.]" }}

<!-- notification-deadlines -->

# {{ "Acciones Correctivas {#sec-corrective_actions}" if spanish else "Corrective Actions {#sec-corrective_actions}" }}

{{ "[TODO: Qué cambia, quién es responsable y para cuándo.]" if spanish else "[TODO: What changes, who owns it and by when.]" }}

# {{ "Lecciones Aprendidas {#sec-lessons_learned}" if spanish else "Lessons Learned {#sec-lessons_learned}" }}

{{ "[TODO: Qué fue bien, qué no y qué conserva el equipo.]" if spanish else "[TODO: What went well, what did not, and what the team keeps.]" }}
