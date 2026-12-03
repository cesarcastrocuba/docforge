---
{{ {
  "title": ("Plan de Continuidad de Negocio y Recuperación: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Business Continuity and Disaster Recovery Plan: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "bcdr",
  "subtitle": ("Análisis de impacto, estrategias de continuidad y pruebas" if spanish else "Impact analysis, continuity strategies and exercises"),
  "organisation": contact.name if contact and contact.name else (company or slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Responsable de Continuidad de Negocio" if spanish else "Business Continuity Manager"),
  "review_date": today,
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Responsable de Continuidad de Negocio" if spanish else "Business Continuity Manager"),
    "reviewers": ["Comité de Continuidad" if spanish else "Business Continuity Committee"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Responsable de Continuidad de Negocio" if spanish else "Business Continuity Manager"),
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance y Contexto {#sec-scope_and_context}" if spanish else "Scope and Context {#sec-scope_and_context}" }}

<!-- {{ "Organización o sistema protegido, alcance, supuestos y exclusiones." if spanish else "Protected organisation or system, scope, assumptions and exclusions." }} -->

<!-- standards -->

# {{ "Análisis de Impacto en el Negocio {#sec-business_impact_analysis}" if spanish else "Business Impact Analysis {#sec-business_impact_analysis}" }}

<!-- {{ "Servicios, niveles, MTPD, RTO y RPO; la tabla se genera desde data.services." if spanish else "Services, tiers, MTPD, RTO and RPO; the table is generated from data.services." }} -->

<!-- bcdr-bia -->

# {{ "Evaluación de Riesgos {#sec-risk_assessment}" if spanish else "Risk Assessment {#sec-risk_assessment}" }}

<!-- {{ "Amenazas, vulnerabilidades y riesgo para cada servicio crítico." if spanish else "Threats, vulnerabilities and risk for each critical service." }} -->

# {{ "Estrategias de Continuidad {#sec-continuity_strategies}" if spanish else "Continuity Strategies {#sec-continuity_strategies}" }}

<!-- {{ "Copia y restauración, sitio piloto, standby cálido o multisitio por servicio." if spanish else "Backup and restore, pilot light, warm standby or multi-site per service." }} -->

# {{ "Procedimientos de Recuperación {#sec-recovery_procedures}" if spanish else "Recovery Procedures {#sec-recovery_procedures}" }}

<!-- {{ "Pasos de declaración, recuperación y vuelta a la normalidad." if spanish else "Declaration, recovery and return-to-normal steps." }} -->

# {{ "Roles y Comunicación {#sec-roles_and_communication}" if spanish else "Roles and Communication {#sec-roles_and_communication}" }}

<!-- {{ "Quién decide, quién ejecuta y cómo se comunica la crisis." if spanish else "Who decides, who executes and how the crisis is communicated." }} -->

# {{ "Pruebas y Simulacros {#sec-exercising_and_testing}" if spanish else "Exercising and Testing {#sec-exercising_and_testing}" }}

<!-- {{ "Calendario de pruebas y resultado de la última de cada servicio." if spanish else "Exercise calendar and the latest result per service." }} -->

<!-- bcdr-tests -->

# {{ "Mantenimiento y Revisión {#sec-maintenance_and_review}" if spanish else "Maintenance and Review {#sec-maintenance_and_review}" }}

<!-- {{ "Revisión periódica, cambios que obligan a actualizar el plan y evidencias." if spanish else "Periodic review, changes that force an update and the evidence kept." }} -->
