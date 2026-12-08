---
{{ {
  "title": ("Modelo de Dominio: " + (company or slug | replace('-', ' ') | title)) if spanish else ("Domain Model: " + (company or slug | replace('-', ' ') | title)),
  "doc_type": "domain-model",
  "subtitle": ("Contextos delimitados, mapa de contextos, lenguaje ubicuo y agregados" if spanish else "Bounded contexts, context map, ubiquitous language and aggregates"),
  "domain": company or (slug | replace('-', ' ') | title),
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": contact.name if contact and contact.name else ("Arquitecto de Software" if spanish else "Software Architect"),
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else ("Arquitecto de Software" if spanish else "Software Architect"),
    "reviewers": ["Comité de Arquitectura" if spanish else "Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else ("Arquitecto de Software" if spanish else "Software Architect"),
        "changes": "Estructura inicial del modelo de dominio" if spanish else "Initial domain model skeleton"
      }
    ]
  }
} | yaml_dump -}}
---

# {{ "Visión del Dominio {#sec-domain_overview}" if spanish else "Domain Overview {#sec-domain_overview}" }}

{{ "[TODO: El dominio de negocio, sus objetivos y los subdominios en que se divide. El subdominio núcleo es el que justifica la inversión; los de soporte son propios pero no diferencian; los genéricos se compran o se reutilizan.]" if spanish else "[TODO: The business domain, its goals and the subdomains it splits into. The core subdomain is the one that justifies the investment; supporting ones are specific but do not differentiate; generic ones are bought or reused.]" }}

<!-- standards -->

# {{ "Contextos Delimitados {#sec-bounded_contexts}" if spanish else "Bounded Contexts {#sec-bounded_contexts}" }}

<!-- {{ "Declara data.contexts con las columnas id, name, type (core, supporting o generic), team y responsibility." if spanish else "Declare data.contexts with the columns id, name, type (core, supporting or generic), team and responsibility." }} -->

<!-- context-catalog -->

# {{ "Mapa de Contextos {#sec-context_map}" if spanish else "Context Map {#sec-context_map}" }}

<!-- {{ "Declara data.relationships con upstream, downstream y pattern: partnership, shared-kernel, customer-supplier, conformist, anticorruption-layer, open-host-service, published-language o separate-ways." if spanish else "Declare data.relationships with upstream, downstream and pattern: partnership, shared-kernel, customer-supplier, conformist, anticorruption-layer, open-host-service, published-language or separate-ways." }} -->

<!-- context-map -->

<!-- context-relationships -->

# {{ "Canvas de Contextos Delimitados {#sec-context_canvases}" if spanish else "Bounded Context Canvases {#sec-context_canvases}" }}

<!-- {{ "Un Bounded Context Canvas por contexto. Columnas opcionales de data.contexts: purpose, business_model (revenue, engagement, compliance), evolution (genesis, custom-built, product, commodity), roles, inbound, outbound, decisions, assumptions, metrics y questions." if spanish else "One Bounded Context Canvas per context. Optional data.contexts columns: purpose, business_model (revenue, engagement, compliance), evolution (genesis, custom-built, product, commodity), roles, inbound, outbound, decisions, assumptions, metrics and questions." }} -->

<!-- context-canvas -->

# {{ "Lenguaje Ubicuo {#sec-ubiquitous_language}" if spanish else "Ubiquitous Language {#sec-ubiquitous_language}" }}

<!-- ubiquitous-language -->

# {{ "Agregados {#sec-aggregates}" if spanish else "Aggregates {#sec-aggregates}" }}

<!-- aggregate-catalog -->

# {{ "Decisiones de Diseño {#sec-design_decisions}" if spanish else "Design Decisions {#sec-design_decisions}" }}

{{ "[TODO: Por qué las fronteras están donde están, con enlaces a los ADR que las fijan.]" if spanish else "[TODO: Why the boundaries fall where they do, with links to the ADRs that fix them.]" }}
