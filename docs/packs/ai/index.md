# AI pack (`ai`)

The `ai` pack writes the two documents that decide whether, and how far, an organisation lets an
AI system act: the impact assessment of a system and the mandate of an agent. DocForge checks
every draft against its type before it builds Word, PDF or a site page.

The pack holds only the documents that have no equivalent elsewhere. The rest of an AI
initiative uses the types that already exist: the business case, the reference architecture, the
decision records and the risk register of the [architecture pack](../architecture/index.md), and
the threat model, the control matrix and the incident report of the
[security pack](../security/index.md).

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Scaffold | `uv run docforge new <slug> --type <type>` | `workspace/<type>/<slug>/draft.md` |
| 2. Write | edit `draft.md` and the data files | Every section marked `[TODO]` until written |
| 3. Build | `uv run docforge build workspace/<type>/<slug>/` | Word and PDF in the Handbook style |
| 4. Check | `uv run docforge validate …` then `uv run docforge lint …` | Structure, data and placeholders; then the depth a governance board asks for |
| 5. Publish | `uv run docforge publish workspace/<type>/<slug>/` | An immutable version with checksums |

## Phases

- **Assess**: what an AI system does to people, for better and for worse, before the decision to use it (`ai-impact-assessment`).
- **Authorise**: what an AI agent may do, for whom, within which limits and until when (`agent-mandate`).

## Generated tables

| Type | Data | Markers |
| --- | --- | --- |
| `ai-impact-assessment` | `data.parties`, `data.impacts`, `data.measures` | `<!-- affected-parties -->`, `<!-- impact-summary -->`, `<!-- impact-matrix -->`, `<!-- impact-table -->`, `<!-- impact-measures -->`, `<!-- fria-map -->` |
| `agent-mandate` | `data.actions`, `data.limits`, `data.effects` | `<!-- mandate-card -->`, `<!-- mandate-actions -->`, `<!-- mandate-limits -->`, `<!-- mandate-prohibited -->`, `<!-- mandate-effects -->` |

: Data and markers of the AI types {#tbl-ai-markers}

`<!-- standards -->` works as in the architecture pack: it becomes one sentence that names
the type's standards and says that following them is alignment, not a certification.

## Depth review

`docforge lint` asks what a governance board would ask, and warns when the answer is missing.
The warnings never block a build or a publish.

| Rule | Type | What it asks for |
| --- | --- | --- |
| `depth_thin` | Both | Enough prose to explain why, for whom and with what evidence |
| `depth_impact_participation` | Impact assessment | Whom you spoke to, or who represents the affected people |
| `depth_impact_alternatives` | Impact assessment | A comparison with a smaller use and with none |
| `depth_impact_misuse` | Impact assessment | How the system fails and how it could be misused |
| `depth_impact_monitoring` | Impact assessment | A measure and a stop value for each assumption |
| `depth_mandate_switch` | Agent mandate | When the off switch is exercised |
| `depth_mandate_open_tasks` | Agent mandate | What happens to tasks in progress |
| `depth_mandate_change` | Agent mandate | Which changes end the mandate early |
