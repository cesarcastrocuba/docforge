---
{{ {
  "title": (("Evaluación de Impacto de IA: " + (company or slug | replace('-', ' ') | title)) if spanish else ("AI Impact Assessment: " + (company or slug | replace('-', ' ') | title))),
  "doc_type": "ai-impact-assessment",
  "system": company or (slug | replace('-', ' ') | title),
  "assessment_id": "AIIA-001",
  "version": "1.0.0",
  "status": "Borrador" if spanish else "Draft",
  "owner": "Responsable de negocio" if spanish else "Business owner",
  "role": "deployer",
  "fria": "voluntary",
  "decision": "pending",
  "language": language,
  "date": "2026-11-22",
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

# {{ "Resumen y Decisión {#sec-summary_and_decision}" if spanish else "Summary and Decision {#sec-summary_and_decision}" }}

{{ "[TODO: En una página: el uso, los daños y beneficios que cuentan, la decisión, quién la tomó y sus condiciones.]" if spanish else "[TODO: On one page: the use, the harms and benefits that matter, the decision, who took it and its conditions.]" }}

<!-- standards -->

<!-- impact-summary -->

# {{ "Sistema y Uso Previsto {#sec-system_and_use}" if spanish else "System and Intended Use {#sec-system_and_use}" }}

{{ "[TODO: Qué hace el sistema, en qué proceso, sus usos previstos y los que quedan fuera, y las alternativas, incluida no usar IA.]" if spanish else "[TODO: What the system does, in which process, its intended and unintended uses, and the alternatives, no AI included.]" }}

# {{ "Datos y Modelo {#sec-data_and_model}" if spanish else "Data and Model {#sec-data_and_model}" }}

{{ "[TODO: De dónde salen los datos y el modelo, qué se sabe de su calidad y qué información dio el proveedor.]" if spanish else "[TODO: Where the data and the model come from, what is known about their quality and what the provider disclosed.]" }}

# {{ "Entorno de Despliegue {#sec-deployment_environment}" if spanish else "Deployment Environment {#sec-deployment_environment}" }}

{{ "[TODO: Dónde, en qué idiomas, con qué frecuencia y durante cuánto tiempo se usa, y qué lo limita.]" if spanish else "[TODO: Where, in which languages, how often and for how long it is used, and what constrains it.]" }}

# {{ "Partes Afectadas {#sec-affected_parties}" if spanish else "Affected Parties {#sec-affected_parties}" }}

{{ "[TODO: Quién usa el sistema, sobre quién decide y a quién deja fuera, y qué dijeron esas personas.]" if spanish else "[TODO: Who uses the system, whom it is about and whom it leaves out, and what these people said.]" }}

<!-- affected-parties -->

# {{ "Beneficios y Daños {#sec-benefits_and_harms}" if spanish else "Benefits and Harms {#sec-benefits_and_harms}" }}

{{ "[TODO: Los impactos en personas y sociedad con gravedad, probabilidad y evidencia, generados desde data.impacts.]" if spanish else "[TODO: The impacts on people and society with severity, likelihood and evidence, generated from data.impacts.]" }}

<!-- impact-matrix -->

<!-- impact-table -->

# {{ "Fallos y Uso Indebido Previsible {#sec-failures_and_misuse}" if spanish else "Failures and Foreseeable Misuse {#sec-failures_and_misuse}" }}

{{ "[TODO: Cómo falla el sistema y cómo podría usarse para lo que no se evaluó.]" if spanish else "[TODO: How the system fails and how it could be used for something it was not assessed for.]" }}

# {{ "Supervisión Humana {#sec-human_oversight}" if spanish else "Human Oversight {#sec-human_oversight}" }}

{{ "[TODO: Quién supervisa, con qué tiempo, información y autoridad, y cómo se mide que lo hace.]" if spanish else "[TODO: Who oversees, with what time, information and authority, and how it is measured that they do.]" }}

# {{ "Medidas, Gobernanza y Reclamaciones {#sec-measures}" if spanish else "Measures, Governance and Complaints {#sec-measures}" }}

{{ "[TODO: Las medidas con responsable y prueba, y qué se hace si un riesgo se materializa, reclamaciones incluidas.]" if spanish else "[TODO: The measures with owner and test, and what is done when a risk materialises, complaints included.]" }}

<!-- impact-measures -->

# {{ "Derechos Fundamentales {#sec-fundamental_rights}" if spanish else "Fundamental Rights {#sec-fundamental_rights}" }}

{{ "[TODO: Si aplica el artículo 27 del Reglamento de IA y dónde responde el documento a cada punto.]" if spanish else "[TODO: Whether Article 27 of the AI Act applies and where the document answers each of its points.]" }}

<!-- fria-map -->

# {{ "Impacto Residual y Aprobación {#sec-residual_impact}" if spanish else "Residual Impact and Approval {#sec-residual_impact}" }}

{{ "[TODO: Qué daño permanece, en una frase, quién lo acepta, hasta cuándo y con qué condiciones.]" if spanish else "[TODO: Which harm remains, in one sentence, who accepts it, until when and on which conditions.]" }}

# {{ "Seguimiento y Revisión {#sec-monitoring_and_review}" if spanish else "Monitoring and Review {#sec-monitoring_and_review}" }}

{{ "[TODO: La medida de cada supuesto de la aprobación, el valor que detiene el uso y la próxima revisión.]" if spanish else "[TODO: The measure of each assumption of the approval, the value that stops the use and the next review.]" }}
