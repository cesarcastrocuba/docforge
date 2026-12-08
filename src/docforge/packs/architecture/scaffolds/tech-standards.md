---
{{ {
  "title": ("Estándares Tecnológicos: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Technology Standards: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "tech-standards",
  "subtitle": ("Base de información de estándares" if spanish else "Standards Information Base"),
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
        "changes": "Estructura inicial" if spanish else "Initial skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Propósito y Alcance {#sec-purpose}" if spanish else "Purpose and Scope {#sec-purpose}" }}

{{ "[TODO: Qué gobierna el catálogo, quién debe seguirlo y cómo se piden excepciones.]" if spanish else "[TODO: What the catalogue governs, who must follow it and how exemptions are requested.]" }}

<!-- standards -->

# {{ "Ciclo de Vida de los Estándares {#sec-lifecycle}" if spanish else "Standards Lifecycle {#sec-lifecycle}" }}

{{ "Un estándar está propuesto, en prueba (provisional), activo, en retirada u obsoleto (retirado). Un estándar en prueba solo se usa en pilotos; uno en retirada puede reutilizarse pero no desplegarse de nuevo; uno retirado solo cambia dentro de un plan de desmantelamiento." if spanish else "A standard is proposed, provisional (trial), standard (active), phasing out (deprecated) or retired (obsolete). A provisional standard is used only in pilots; a phasing-out standard may be reused but not deployed anew; a retired one changes only as part of a decommissioning plan." }}

<!-- {{ "Declara data.standards con id, name, version, domain, category, class (legal, industry u organizational), status, owner, review, replaced_by y rationale." if spanish else "Declare data.standards with id, name, version, domain, category, class (legal, industry or organizational), status, owner, review, replaced_by and rationale." }} -->

<!-- standards-summary -->

# {{ "Catálogo de Estándares {#sec-catalog}" if spanish else "Standards Catalogue {#sec-catalog}" }}

<!-- standards-catalog -->

# {{ "Retirada y Sustitución {#sec-transitions}" if spanish else "Phase-Out and Replacement {#sec-transitions}" }}

<!-- standards-transitions -->

# {{ "Gobierno y Revisión {#sec-governance}" if spanish else "Governance and Review {#sec-governance}" }}

{{ "[TODO: Quién propone, aprueba y revisa los estándares, y cómo se evalúa un cambio de estado.]" if spanish else "[TODO: Who proposes, approves and reviews standards, and how a change of status is assessed.]" }}
