---
{{ {
  "title": slug | replace('-', ' ') | title,
  "doc_type": "adr",
  "adr_id": adr_id | default(1),
  "status": "proposed",
  "date": today,
  "decision_makers": [contact.name] if contact and contact.name else ["Lead Architect"],
  "consulted": [],
  "informed": [],
  "tags": ["architecture", "decision"],
  "language": language
} | yaml_dump -}}
---

# {{ "Contexto y Planteamiento del Problema {#sec-context}" if spanish else "Context and Problem Statement {#sec-context}" }}

{{ "[TODO: Describe el contexto y el problema en dos o tres frases, o como una historia. Puedes plantearlo como pregunta. Deja claro el alcance de la decisión, por ejemplo nombrando los componentes afectados.]" if spanish else "[TODO: Describe the context and problem statement in two or three sentences, or as a story. You may phrase the problem as a question. Make the scope of the decision explicit, for instance by naming the components involved.]" }}

<!-- standards -->

# {{ "Criterios de Decisión {#sec-decision_drivers}" if spanish else "Decision Drivers {#sec-decision_drivers}" }}

- {{ "[TODO: Criterio 1, por ejemplo una calidad deseada, una preocupación, una restricción o una fuerza]" if spanish else "[TODO: Decision driver 1, for instance a desired quality, a concern, a constraint or a force]" }}
- {{ "[TODO: Criterio 2]" if spanish else "[TODO: Decision driver 2]" }}

# {{ "Opciones Consideradas {#sec-considered_options}" if spanish else "Considered Options {#sec-considered_options}" }}

- {{ "Opción 1: Solución Principal" if spanish else "Option 1: Primary Solution" }}
- {{ "Opción 2: Solución Alternativa" if spanish else "Option 2: Alternative Solution" }}

# {{ "Decisión Tomada {#sec-decision_outcome}" if spanish else "Decision Outcome {#sec-decision_outcome}" }}

{{ 'Opción elegida: "Opción 1: Solución Principal", porque [TODO: justificación, por ejemplo la única que cumple un criterio eliminatorio, la que resuelve una fuerza concreta o la mejor valorada abajo].' if spanish else 'Chosen option: "Option 1: Primary Solution", because [TODO: justification, e.g. the only option that meets a knock-out decision shopper, the one that resolves a given force, or the best one in the comparison below].' }}

### {{ "Consecuencias {#sec-consequences}" if spanish else "Consequences {#sec-consequences}" }}

- {{ "Bueno, porque [TODO: consecuencia positiva, por ejemplo la mejora de una calidad deseada]" if spanish else "Good, because [TODO: positive consequence, e.g. an improvement of a desired quality]" }}
- {{ "Malo, porque [TODO: consecuencia negativa, por ejemplo una calidad que se resiente]" if spanish else "Bad, because [TODO: negative consequence, e.g. a quality that is compromised]" }}

### {{ "Confirmación {#sec-confirmation}" if spanish else "Confirmation {#sec-confirmation}" }}

{{ "[TODO: Cómo se comprobará que la implementación cumple la decisión: una revisión de diseño o de código, un test de arquitectura o una función de aptitud automática.]" if spanish else "[TODO: How compliance with this decision will be confirmed: a design or code review, an architecture test, or an automated fitness function.]" }}

# {{ "Pros y Contras de las Opciones {#sec-pros_and_cons}" if spanish else "Pros and Cons of the Options {#sec-pros_and_cons}" }}

### {{ "Opción 1: Solución Principal" if spanish else "Option 1: Primary Solution" }}

{{ "[TODO: Ejemplo, descripción o enlace a más información.]" if spanish else "[TODO: Example, description or pointer to more information.]" }}

- {{ "Bueno, porque [TODO: argumento a favor]" if spanish else "Good, because [TODO: argument for]" }}
- {{ "Neutral, porque [TODO: argumento que no pesa a favor ni en contra]" if spanish else "Neutral, because [TODO: argument that weighs neither for nor against]" }}
- {{ "Malo, porque [TODO: argumento en contra]" if spanish else "Bad, because [TODO: argument against]" }}

### {{ "Opción 2: Solución Alternativa" if spanish else "Option 2: Alternative Solution" }}

{{ "[TODO: Ejemplo, descripción o enlace a más información.]" if spanish else "[TODO: Example, description or pointer to more information.]" }}

- {{ "Bueno, porque [TODO: argumento a favor]" if spanish else "Good, because [TODO: argument for]" }}
- {{ "Malo, porque [TODO: argumento en contra]" if spanish else "Bad, because [TODO: argument against]" }}

# {{ "Más Información {#sec-more_information}" if spanish else "More Information {#sec-more_information}" }}

{{ "[TODO: Evidencias que respalden la decisión, acuerdo del equipo, cuándo y cómo se aplicará, cuándo conviene revisarla y enlaces a decisiones relacionadas.]" if spanish else "[TODO: Evidence for the decision, the team agreement, when and how it will be realised, when it should be revisited, and links to related decisions.]" }}
