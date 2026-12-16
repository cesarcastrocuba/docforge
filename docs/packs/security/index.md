# Security package (`security`)

The `security` package writes the documents of a security practice, from the controls an
organisation applies to the report of an incident: eight document types, each following the
public standard its profession uses (ISO/IEC 27001 for the Statement of Applicability, OWASP ASVS
for application requirements, STRIDE for threat models, the ADS framework and MITRE ATT&CK for
detections, NIST SP 800-61 for incident response, HSEEP for exercises, NIS2 and the GDPR for
incident notifications, ISO/IEC 29147 and RFC 9116 for vulnerability disclosure). DocForge
checks every draft against its type before it builds Word, PDF or a site page.

The package builds on the architecture package's table, data and standards helpers, and its
diagrams come from DiagramForge's pack of the same name: `attack-tree`, `coverage-matrix` and
`incident-timeline` (see DiagramForge's
[Security pack](https://cesarcastrocuba.github.io/diagramforge/pack-security.html)). A threat
model still draws its data flow with the `dataflow` diagram of DiagramForge's generic pack.

Documents that serve security but belong to the whole architecture practice stay in the
[architecture package](../architecture/index.md): the risk register, the business continuity
and disaster recovery plan, the readiness review, the architecture review and the blameless
postmortem.

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Scaffold | `uv run docforge new <slug> --type <type>` | `workspace/<type>/<slug>/draft.md` |
| 2. Write | edit `draft.md`, and the data file a type with generated tables names | Every section marked `[TODO]` until written |
| 3. Build | `uv run docforge build workspace/<type>/<slug>/` | Word and PDF in the Handbook style |
| 4. Check | `uv run docforge validate …` then `uv run docforge lint …` | Structure, data and placeholders; then the depth a security review asks for |
| 5. Publish | `uv run docforge publish workspace/<type>/<slug>/` | An immutable version with checksums |

## Phases

The types are grouped like the functions of the NIST Cybersecurity Framework 2.0 that each one
serves. Any type can be written at any time, and DocForge does not tie a type to a role.

- **Govern**: the controls the organisation applies and how it receives reports of vulnerabilities (`control-matrix`, `disclosure-policy`).
- **Identify and protect**: what can go wrong in one system and the security requirements it must meet (`threat-model`, `security-requirements`).
- **Detect**: how an attack is noticed, one detection at a time (`detection-spec`).
- **Respond and recover**: who does what during an incident, and the report and notifications that follow it (`ir-playbook`, `incident-report`).
- **Exercise and improve**: how the response is rehearsed before a real incident tests it (`exercise-plan`).

## Generated tables and diagrams

| Type | Data | Markers |
| --- | --- | --- |
| `threat-model` | `data.threats` | `<!-- threat-table -->`, `<!-- risk-matrix -->` |
| `control-matrix` | `data.controls` | `<!-- control-summary -->`, `<!-- control-matrix -->`, `<!-- control-exclusions -->`, `<!-- control-coverage -->` (a `coverage-matrix` diagram) |
| `security-requirements` | `data.requirements` | `<!-- requirements-summary -->`, `<!-- requirements-table -->`, `<!-- requirements-gaps -->` |
| `detection-spec` | `data.cases` | `<!-- detection-summary -->`, `<!-- validation-cases -->` |
| `ir-playbook` | `data.steps` | `<!-- playbook-steps -->`, `<!-- playbook-owners -->` |
| `exercise-plan` | `data.objectives`, `data.injects` | `<!-- exercise-objectives -->`, `<!-- msel -->`, `<!-- objective-coverage -->` |
| `incident-report` | `data.timeline`, `data.notifications` | `<!-- incident-timeline -->` (an `incident-timeline` diagram and its table), `<!-- notification-deadlines -->` |
| `disclosure-policy` | `data.timelines` | `<!-- disclosure-timelines -->`, `<!-- security-txt -->` |

: Data and markers of the security types {#tbl-security-markers}

`<!-- standards -->` works as in the architecture package: it becomes one sentence that names
the type's standards and says that following them is alignment, not a certification.

## Depth review

`docforge lint` asks what a security review would ask, and warns when the answer is missing.
The warnings never block a build or a publish.

| Rule | Type | What it asks for |
| --- | --- | --- |
| `depth_thin` | Threat model, playbook, detection, incident report, exercise plan, disclosure policy | Enough prose to explain why, for whom and with what evidence |
| `depth_threat_*` | Threat model | Trust boundaries, residual risk, assumptions and out-of-scope |
| `depth_playbook_*` | Playbook | Escalation, and what evidence is preserved before containment |
| `depth_detection_*` | Detection | False positives and blind spots |
| `depth_incident_*` | Incident report | The root cause and corrective actions |
