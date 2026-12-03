{%- set contract = (kind == "contract") -%}
---
{{ {
  "title": ((("Contrato de Arquitectura: " if contract else "Declaración de Trabajo de Arquitectura: ") if spanish else ("Architecture Contract: " if contract else "Statement of Architecture Work: ")) + (company or slug | replace('-', ' ') | title)),
  "doc_type": "arch-contract",
  "kind": "contract" if contract else "statement-of-work",
  "initiative": company or (slug | replace('-', ' ') | title),
  "parties": [
    "Architecture Review Board",
    company or (slug | replace('-', ' ') | title)
  ],
  "version": "1.0.0",
  "status": "draft",
  "signatories": [
    {
      "name": contact.name if contact and contact.name else "Principal Architect",
      "role": "Principal Architect",
      "date": None
    },
    {
      "name": "Executive Sponsor",
      "role": "Business Sponsor",
      "date": None
    }
  ],
  "language": language,
  "date": today,
  "document_control": {
    "version": "1.0.0",
    "status": "Borrador" if spanish else "Draft",
    "owner": contact.name if contact and contact.name else "Principal Architect",
    "reviewers": ["Architecture Review Board"],
    "history": [
      {
        "version": "1.0.0",
        "date": today,
        "author": contact.name if contact and contact.name else "Principal Architect",
        "changes": "Estructura inicial del documento" if spanish else "Initial document skeleton"
      }
    ]
  }
} | yaml_dump -}}
---
{% if contract %}
# {{ "Partes {#sec-parties}" if spanish else "Parties {#sec-parties}" }}

{{ "[TODO: Quién firma el contrato: el comité de arquitectura y el equipo o proveedor que entrega.]" if spanish else "[TODO: Who signs the contract: the architecture board and the team or supplier that delivers.]" }}

# {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

{{ "[TODO: Qué cubre el contrato y qué queda fuera.]" if spanish else "[TODO: What the contract covers and what it leaves out.]" }}

# {{ "Arquitectura y Principios de Cumplimiento {#sec-architecture_and_principles}" if spanish else "Architecture and Principles to Comply With {#sec-architecture_and_principles}" }}

{{ "[TODO: La arquitectura de referencia, los principios y los estándares que la entrega debe cumplir, con su versión.]" if spanish else "[TODO: The reference architecture, principles and standards the delivery must comply with, with their versions.]" }}

# {{ "Entregables {#sec-deliverables}" if spanish else "Deliverables {#sec-deliverables}" }}

{{ "[TODO: Qué se entrega y cuándo.]" if spanish else "[TODO: What is delivered and when.]" }}

# {{ "Requisitos de Conformidad {#sec-conformance_requirements}" if spanish else "Conformance Requirements {#sec-conformance_requirements}" }}

{{ "[TODO: Los requisitos verificables que la entrega debe cumplir y cómo se comprueban.]" if spanish else "[TODO: The verifiable requirements the delivery must meet and how each is checked.]" }}

# {{ "Métricas y Medidas {#sec-measures}" if spanish else "Measures {#sec-measures}" }}

{{ "[TODO: Las medidas que muestran el cumplimiento, con su umbral y su fuente.]" if spanish else "[TODO: The measures that show conformance, with their threshold and source.]" }}

# {{ "Gobierno y Dispensas {#sec-governance_and_dispensations}" if spanish else "Governance and Dispensations {#sec-governance_and_dispensations}" }}

{{ "[TODO: Quién revisa el cumplimiento, cada cuánto, y cómo se pide y concede una dispensa.]" if spanish else "[TODO: Who reviews conformance, how often, and how a dispensation is requested and granted.]" }}

# {{ "Proceso de Cambio {#sec-change_process}" if spanish else "Change Process {#sec-change_process}" }}

{{ "[TODO: Cómo se modifica el contrato y quién lo aprueba.]" if spanish else "[TODO: How the contract is amended and who approves it.]" }}

# {{ "Firma y Aceptación {#sec-sign_off}" if spanish else "Sign-off {#sec-sign_off}" }}

<!-- contract-signatures -->
{% else %}

# {{ "Solicitud y Antecedentes {#sec-request_and_background}" if spanish else "Request and Background {#sec-request_and_background}" }}

{{ "[TODO: Describir la solicitud formal de trabajo de arquitectura y los antecedentes de negocio.]" if spanish else "[TODO: Describe the formal architecture work request and business background.]" }}

<!-- standards -->

# {{ "Alcance {#sec-scope}" if spanish else "Scope {#sec-scope}" }}

{{ "[TODO: Alcance específico de los trabajos de arquitectura a realizar.]" if spanish else "[TODO: Specific scope of the architecture work to be performed.]" }}

# {{ "Referencia a la Visión de Arquitectura {#sec-architecture_vision_reference}" if spanish else "Architecture Vision Reference {#sec-architecture_vision_reference}" }}

{{ "[TODO: Citar la Visión de Arquitectura aprobada y sus directrices estratégicas.]" if spanish else "[TODO: Reference the approved Architecture Vision and its strategic guidance.]" }}

# {{ "Roles y Responsabilidades {#sec-roles_and_responsibilities}" if spanish else "Roles and Responsibilities {#sec-roles_and_responsibilities}" }}

{{ "[TODO: Asignación de roles, responsabilidades y matriz RACI del equipo de arquitectura.]" if spanish else "[TODO: Allocation of roles, responsibilities, and team RACI matrix.]" }}

# {{ "Enfoque {#sec-approach}" if spanish else "Approach {#sec-approach}" }}

{{ "[TODO: Enfoque metodológico, fases del TOGAF ADM aplicables y herramientas.]" if spanish else "[TODO: Methodological approach, applicable TOGAF ADM phases, and tooling.]" }}

# {{ "Plan y Entregables {#sec-plan_and_deliverables}" if spanish else "Plan and Deliverables {#sec-plan_and_deliverables}" }}

{{ "[TODO: Calendario de trabajo, hitos clave y entregables previstos.]" if spanish else "[TODO: Schedule of work, milestones, and intended deliverables.]" }}

# {{ "Criterios de Aceptación {#sec-acceptance_criteria}" if spanish else "Acceptance Criteria {#sec-acceptance_criteria}" }}

{{ "Criterios verificables para la aprobación y aceptación formal de los entregables:" if spanish else "Verifiable criteria for formal review and acceptance of deliverables:" }}

- {{ "Aprobación formal por parte del Architecture Review Board." if spanish else "Formal sign-off by the Architecture Review Board." }}
- {{ "Cumplimiento de las directrices y estándares de arquitectura corporativos." if spanish else "Full compliance with enterprise architecture standards and guidelines." }}
- {{ "Validación de requisitos de rendimiento y seguridad por los equipos respectivos." if spanish else "Performance and security requirements verified by respective engineering leads." }}

# {{ "Riesgos {#sec-risks}" if spanish else "Risks {#sec-risks}" }}

{{ "[TODO: Riesgos identificados para la ejecución de este trabajo y contingencias.]" if spanish else "[TODO: Identified execution risks and contingencies.]" }}

# {{ "Aprobaciones y Firmas {#sec-approvals}" if spanish else "Approvals and Sign-off {#sec-approvals}" }}

<!-- contract-signatures -->
{% endif %}
