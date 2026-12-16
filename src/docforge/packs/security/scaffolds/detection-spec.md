---
{{ {
  "title": (("Especificación de Detección: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Detection Specification: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "detection-spec",
  "detection_id": "DET-0001",
  "status": "experimental",
  "level": "medium",
  "attack": ["T1110"],
  "data_sources": [("Registros de inicio de sesión del proveedor de identidad" if spanish else "Identity provider sign-in logs")],
  "owner": "Ingeniería de detección" if spanish else "Detection engineering",
  "version": "1.0.0",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Ingeniería de detección" if spanish else "Detection engineering"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Ingeniería de detección" if spanish else "Detection engineering"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Objetivo {#sec-goal}" if spanish else "Goal {#sec-goal}" }}

{{ "[TODO: El comportamiento que busca la detección, en una o dos frases.]" if spanish else "[TODO: The behaviour the detection looks for, in one or two sentences.]" }}

<!-- standards -->

# {{ "Categorización {#sec-categorization}" if spanish else "Categorization {#sec-categorization}" }}

{{ "[TODO: Las tácticas y técnicas de ATT&CK que cubre.]" if spanish else "[TODO: The ATT&CK tactics and techniques it covers.]" }}

<!-- detection-summary -->

# {{ "Resumen de la Estrategia {#sec-strategy_abstract}" if spanish else "Strategy Abstract {#sec-strategy_abstract}" }}

{{ "[TODO: Cómo funciona: datos, lógica y umbrales, en palabras sencillas.]" if spanish else "[TODO: How it works: data, logic and thresholds, in plain words.]" }}

# {{ "Contexto Técnico {#sec-technical_context}" if spanish else "Technical Context {#sec-technical_context}" }}

{{ "[TODO: Lo que quien responde necesita para entender la alerta, incluida la regla.]" if spanish else "[TODO: What a responder needs to understand the alert, the rule itself included.]" }}

# {{ "Puntos Ciegos y Supuestos {#sec-blind_spots_and_assumptions}" if spanish else "Blind Spots and Assumptions {#sec-blind_spots_and_assumptions}" }}

{{ "[TODO: Lo que la detección no ve y lo que supone.]" if spanish else "[TODO: What the detection cannot see and what it assumes.]" }}

# {{ "Falsos Positivos {#sec-false_positives}" if spanish else "False Positives {#sec-false_positives}" }}

{{ "[TODO: La actividad legítima que se parece, y cómo distinguirla.]" if spanish else "[TODO: The benign activity that looks the same, and how to tell it apart.]" }}

# {{ "Validación {#sec-validation}" if spanish else "Validation {#sec-validation}" }}

{{ "[TODO: Cómo se demuestra la detección, generado desde data.cases.]" if spanish else "[TODO: How the detection is proven, generated from data.cases.]" }}

<!-- validation-cases -->

# {{ "Prioridad {#sec-priority}" if spanish else "Priority {#sec-priority}" }}

{{ "[TODO: La prioridad de la alerta y por qué.]" if spanish else "[TODO: The alert's priority and why.]" }}

# {{ "Respuesta {#sec-response}" if spanish else "Response {#sec-response}" }}

{{ "[TODO: Lo primero que hace el analista y el playbook al que pasa.]" if spanish else "[TODO: What the analyst does first, and the playbook it hands over to.]" }}
