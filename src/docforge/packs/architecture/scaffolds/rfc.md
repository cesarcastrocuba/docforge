---
{{ {
  "title": slug | replace('-', ' ') | title,
  "doc_type": "rfc",
  "rfc_id": rfc_id | default(1),
  "status": "draft",
  "authors": [contact.name] if (contact and contact.name) else ["Lead Architect"],
  "reviewers": ["Architecture Review Board"],
  "created": today,
  "review_until": None,
  "resulting_adr": None,
  "language": language
} | yaml_dump -}}
---

# {{ "Resumen {#sec-summary}" if spanish else "Summary {#sec-summary}" }}

{{ "[TODO: Resumen ejecutivo del cambio de diseño propuesto, alcance e impacto técnico.]" if spanish else "[TODO: Executive summary of the proposed architectural design change, scope, and technical impact.]" }}

<!-- standards -->

# {{ "Motivación {#sec-motivation}" if spanish else "Motivation {#sec-motivation}" }}

{{ "[TODO: Planteamiento del problema, contexto actual y justificación de por qué este cambio es necesario.]" if spanish else "[TODO: Problem statement, architectural context, and rationale explaining why this change is necessary.]" }}

# {{ "Propuesta y Diseño Detallado {#sec-proposal}" if spanish else "Proposal and Detailed Design {#sec-proposal}" }}

{{ "[TODO: Especificación técnica detallada. Las palabras clave de requisito deben escribirse en MAYÚSCULAS: MUST, SHOULD, MAY según RFC 8174.]" if spanish else "[TODO: Detailed technical specification. Requirement keywords MUST be written in uppercase: MUST, SHOULD, MAY according to RFC 8174.]" }}

# {{ "Alternativas Consideradas {#sec-alternatives_considered}" if spanish else "Alternatives Considered {#sec-alternatives_considered}" }}

- **{{ "Alternativa 1" if spanish else "Alternative 1" }}**: {{ "[TODO: Descripción de la alternativa y motivo por el que se descartó.]" if spanish else "[TODO: Description of the alternative and why it was discarded.]" }}
- **{{ "Alternativa 2" if spanish else "Alternative 2" }}**: {{ "[TODO: Descripción de la alternativa y motivo por el que se descartó.]" if spanish else "[TODO: Description of the alternative and why it was discarded.]" }}

# {{ "Inconvenientes y Riesgos {#sec-drawbacks_and_risks}" if spanish else "Drawbacks and Risks {#sec-drawbacks_and_risks}" }}

{{ "[TODO: Compromisos de diseño, complejidad añadida y posibles riesgos operativos o de rendimiento.]" if spanish else "[TODO: Architectural trade-offs, added system complexity, and operational or performance risks.]" }}

# {{ "Migración y Despliegue {#sec-migration_and_rollout}" if spanish else "Migration and Rollout {#sec-migration_and_rollout}" }}

{{ "[TODO: Estrategia de transición, plan de despliegue progresivo, compatibilidad hacia atrás y plan de reversión.]" if spanish else "[TODO: Migration strategy, phased rollout schedule, backward compatibility, and rollback procedure.]" }}

# {{ "Seguridad y Privacidad {#sec-security_and_privacy}" if spanish else "Security and Privacy {#sec-security_and_privacy}" }}

{{ "[TODO: Análisis de vectores de ataque, modelo de amenazas, autenticación, autorización y privacidad de datos.]" if spanish else "[TODO: Security analysis, threat boundaries, authentication, authorization, and data privacy impact.]" }}

# {{ "Preguntas Abiertas {#sec-open_questions}" if spanish else "Open Questions {#sec-open_questions}" }}

- {{ "[TODO: Cuestión o duda técnica abierta pendiente de resolución durante la fase de revisión.]" if spanish else "[TODO: Open technical question or unresolved design decision to be addressed during review.]" }}

# {{ "Registro de Decisión {#sec-decision_record}" if spanish else "Decision Record {#sec-decision_record}" }}

{{ "[TODO: Síntesis del consenso alcanzado y referencia al ADR resultante al pasar a estado aceptado.]" if spanish else "[TODO: Summary of review consensus and link to the resulting ADR once accepted.]" }}

# {{ "Referencias {#sec-references}" if spanish else "References {#sec-references}" }}

- {{ "[TODO: Enlaces a especificaciones IETF, tickets de arquitectura y bibliografía relevante.]" if spanish else "[TODO: Citations, external RFC specifications, and relevant architecture documentation.]" }}
