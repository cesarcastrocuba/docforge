---
{{ {
  "title": (("Política de Divulgación de Vulnerabilidades: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Vulnerability Disclosure Policy: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "disclosure-policy",
  "organisation": company or (slug | replace('-', ' ') | title),
  "report_to": ["https://example.org/security/report"],
  "policy_url": "https://example.org/security/policy",
  "expires": "2027-06-30",
  "languages": ["en", "es"],
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": "Equipo de seguridad de producto" if spanish else "Product security team",
  "language": language,
  "date": "2026-11-22",
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Equipo de seguridad de producto" if spanish else "Product security team"),
    "history": [
      {
        "version": "1.0.0",
        "date": "2026-11-22",
        "author": contact.name if contact and contact.name else ("Equipo de seguridad de producto" if spanish else "Product security team"),
        "changes": "Versión inicial" if spanish else "Initial version"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

{{ "[TODO: Los productos y servicios que cubre la política.]" if spanish else "[TODO: The products and services the policy covers.]" }}

<!-- standards -->

# {{ "Cómo Informar {#sec-how_to_report}" if spanish else "How to Report {#sec-how_to_report}" }}

{{ "[TODO: Dónde informar, qué incluir y cómo cifrarlo.]" if spanish else "[TODO: Where to report, what to include and how to encrypt it.]" }}

<!-- security-txt -->

# {{ "Qué Esperar {#sec-what_to_expect}" if spanish else "What to Expect {#sec-what_to_expect}" }}

{{ "[TODO: Las etapas de gestión de un informe y sus plazos objetivo.]" if spanish else "[TODO: The stages of handling a report and their target times.]" }}

<!-- disclosure-timelines -->

# {{ "Puerto Seguro {#sec-safe_harbour}" if spanish else "Safe Harbour {#sec-safe_harbour}" }}

{{ "[TODO: Qué investigación de buena fe está autorizada y cuál no.]" if spanish else "[TODO: What good-faith research is authorised and what is not.]" }}

# {{ "Divulgación Coordinada {#sec-coordinated_disclosure}" if spanish else "Coordinated Disclosure {#sec-coordinated_disclosure}" }}

{{ "[TODO: Cómo y cuándo se publican la corrección y el aviso, y con quién.]" if spanish else "[TODO: How and when a fix and an advisory are published, and with whom.]" }}

# {{ "Fuera de Alcance {#sec-out_of_scope}" if spanish else "Out of Scope {#sec-out_of_scope}" }}

{{ "[TODO: Hallazgos y métodos que la política no acepta.]" if spanish else "[TODO: Findings and methods the policy does not accept.]" }}

# {{ "Reconocimiento {#sec-recognition}" if spanish else "Recognition {#sec-recognition}" }}

{{ "[TODO: Cómo se reconoce a quien informa.]" if spanish else "[TODO: How reporters are credited.]" }}

# {{ "Notificación Regulatoria {#sec-regulatory_reporting}" if spanish else "Regulatory Reporting {#sec-regulatory_reporting}" }}

{{ "[TODO: Notificaciones debidas a las autoridades, como las vulnerabilidades explotadas activamente según el Reglamento de Ciberresiliencia.]" if spanish else "[TODO: Reports owed to authorities, such as actively exploited vulnerabilities under the Cyber Resilience Act.]" }}
