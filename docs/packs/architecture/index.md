# Architecture package (`architecture`)

The `architecture` package writes the documents of an architecture practice, from the vision
of an initiative to the postmortem of an incident: thirty-one document types, each following
the public standard its profession uses (MADR for decisions, arc42 for system documentation,
TOGAF for enterprise work, STRIDE for threat models, ISO 22301 for continuity, and others).
DocForge checks every draft against its type before it builds Word, PDF or a site page.

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Scaffold | `uv run docforge new <slug> --type <type>` | `workspace/<type>/<slug>/draft.md`; ADR and RFC folders are numbered (`NNNN-<slug>`) |
| 2. Write | edit `draft.md`, and the data file a type with generated tables names | Every section marked `[TODO]` until written |
| 3. Build | `uv run docforge build workspace/<type>/<slug>/` | Word and PDF in the Handbook style |
| 4. Check | `uv run docforge validate …` then `uv run docforge lint …` | Structure, evidence and placeholders; then the depth a review board asks for |
| 5. Publish | `uv run docforge publish workspace/<type>/<slug>/` | An immutable version with checksums |

## Phases

The types are grouped by the phase of an initiative where they are usually written. Any type
can be written at any time, and DocForge does not tie a type to a role: anyone can scaffold any
type. Each phase has its own page with its types, their standards and their samples.

- **Define**: where the organization is going, what it already has and the rules every decision follows (`arch-vision`, `operating-model`, `reference-arch`, `principles`, `tech-standards`, `api-guidelines`, `capability-map`, `value-stream`, `app-portfolio`).
- **Design**: how one solution is built and why, at the level a team can implement and secure (`sad`, `adr`, `domain-model`, `quality-scenarios`, `lld`, `interface-spec`, `data-architecture`, `threat-model`).
- **Decide**: proposals, comparisons and costs that settle an open choice (`rfc`, `tech-eval`, `tco`, `business-case`).
- **Deliver**: how to get from today to the target, and the agreement that governs delivery (`gap-analysis`, `migration-plan`, `roadmap`, `arch-contract`).
- **Validate**: whether the design is sound and the system is ready to run and to recover (`arch-review`, `readiness`, `bcdr`).
- **Operate**: what the team learns from each incident (`postmortem`).
- **Across every phase**: opened in Define and kept current until Operate (`risk-register`, `tech-debt-register`).

## Stating the standards in the document

Each type's profile lists its standards under `standards:`, with a link where one is public.
`<!-- standards -->` in a draft becomes one sentence that names them and says that following
them is alignment, not a certification:

> This document follows [MADR 4.0.0](https://adr.github.io/madr/). It is aligned with their
> structure and vocabulary; it is not a certification of conformance.

Every scaffold puts the marker at the end of its first section. `validate` warns with
`standards_not_stated` when a draft of a type with standards leaves it out, and a site built
with `docforge site build` shows the same list on each document's page. A project profile can
override `standards:` like any other profile field.

## Depth review

`docforge validate` checks that a document is well formed. `docforge lint`
also asks what an architecture review board would ask, and warns when the
answer is missing. The warnings never block a build or a publish.

| Rule | Type | What it asks for |
| --- | --- | --- |
| `depth_thin` | ADR, SAD, RFC, tech-eval, threat model, interface spec, readiness and other prose-led types | Enough text, in prose and hand-written tables, to explain why, for whom and with what evidence; code and diagram blocks are not counted |
| `depth_adr_options` | ADR | At least three considered options |
| `depth_adr_drivers`, `depth_adr_pros_cons` | ADR | The drivers that rank the options, and pros and cons for each |
| `depth_adr_consequences`, `depth_adr_confirmation` | ADR | A cost or downside among the consequences, and how compliance is checked |
| `depth_sad_sections` | SAD | Each arc42 section with at least 60 words |
| `depth_sad_scenarios`, `depth_sad_failure`, `depth_sad_risk_owner` | SAD | Quality scenarios with stimulus and response measure, a failure path in the runtime view, an owner per risk |
| `depth_rfc_alternatives`, `depth_rfc_section` | RFC | Three alternatives, and sections on rollout, security and unresolved questions |
| `depth_threat_*` | Threat model | Trust boundaries, residual risk, assumptions and out-of-scope |
| `depth_interface_gap` | Interface spec | Errors, idempotency, timeouts and retries, versioning, rate limits, authentication |
| `depth_readiness_*` | Readiness | A go/no-go rule and a rollback |

## End-to-End Walkthrough

### 1. Scaffold an ADR

```bash
uv run docforge new postgres-persistence --type adr --lang en
```
This inspects `workspace/adr/` for existing records, picks the next free ID (e.g. `0001`), and writes:
`workspace/adr/0001-postgres-persistence/draft.md`.

### 2. Scaffold a SAD

```bash
uv run docforge new retail-platform --type sad --company "Retail Platform" --lang en
```
This generates `workspace/sad/retail-platform/draft.md` pre-populated with:
- Formal document control metadata
- All 13 canonical sections
- Fictitious, validating C4 context and container diagrams
- An ADR index placeholder `<!-- adr-index -->`. `build` and `validate` replace it with a
  table of the ADRs (id, linked title, status, date) found in an `adr/` folder beside
  the SAD, or else in `workspace/adr/`. Rebuild the SAD after adding or changing an ADR:
  `docforge status` does not track ADR files as inputs of the SAD.

### 3. Build Artifacts

Compile intermediate Markdown into Word DOCX and styled PDF:
```bash
uv run docforge build workspace/adr/0001-postgres-persistence/
uv run docforge build workspace/sad/retail-platform/
```

### 4. Validate Quality Gates

Ensure no unresolved placeholders, broken cross-references, or missing diagrams exist:
```bash
uv run docforge validate workspace/adr/0001-postgres-persistence/
uv run docforge validate workspace/sad/retail-platform/
```

### 5. Publish Release

Create an immutable release tag (`v1`) under `published/`:
```bash
uv run docforge publish workspace/sad/retail-platform/ --notes "Initial architecture baseline"
```
