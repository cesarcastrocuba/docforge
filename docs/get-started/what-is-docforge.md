# What is DocForge

DocForge turns Markdown drafts with YAML frontmatter into Word, PDF and PowerPoint, checks each
document against the rules of its type, and publishes immutable versions that rebuild byte for
byte. It runs on your machine, needs no network to build, and works from the command line, from
Python or through an MCP server for coding agents.

## One core, eight packs

The **core** builds, checks and publishes any document: cover, document control, contents, lists
of figures and tables, numbered captions, glossary, annexes, diagrams, data-bound tables, checked
citations and immutable releases. A **pack** adds what one kind of work needs: its document types
and their sections, the standards they follow, templates, commands and checks. Packs do not mix:
an ADR belongs to the Architecture pack, a CV to the Career pack.

| Pack | For | Types |
| --- | --- | --- |
| [Architecture](../packs/architecture/index.md) | Architects who hand documents to a review board, a delivery team or a client | 30, each following a published standard: ADR (MADR 4.0.0), SAD (arc42), RFC, roadmap, risk register and more |
| [Security](../packs/security/index.md) | Security architects, engineers and incident responders | 8: threat model, control matrix, detection spec, IR playbook, incident report and more |
| [AI](../packs/ai/index.md) | Owners of AI uses, AI governance boards and architects | 2: AI system impact assessment (ISO/IEC 42005, AI Act Article 27) and agent mandate |
| [Learning](../packs/learning/index.md) | Readers and trainers studying a handbook | 6, built from a book's study data with no AI: flashcards, quiz, study guide, briefing, executive summary, infographic |
| [Career](../packs/curriculum/index.md) | One person applying to one job offer | CV and cover letter, with evidence and ATS checks |
| [Presentations](../packs/presentation/index.md) | Anyone presenting to stakeholders | Slide decks with ten layouts and full, share and condensed variants |
| [Business](../packs/proposal/index.md) | Teams answering a client request | Technical and commercial proposals |
| [Generic](../packs/generic/index.md) | Any document that needs the house style | One generic document, no domain checks |

A project or an installed Python package can add its own pack: [Write your own pack](../packs/authoring.md).

## How a draft becomes a release

1. `docforge new` (or `deck`, or `ingest` for a CV) writes a draft with every section of its type marked `[TODO]`.
2. You write the sections; tables and figures can read CSV, JSON, YAML or spreadsheets.
3. `docforge build` writes Word and PDF (PowerPoint for decks) beside the draft.
4. `docforge validate` blocks on errors (placeholders left, missing sections, the checks of the type, outputs older than the draft); `docforge lint` only warns.
5. `docforge publish` copies the draft and its outputs into `published/<type>/<slug>/v<N>/` with a manifest that `docforge verify` rebuilds.

[From draft to document](../concepts/core.md) explains each step.

## Where DocForge sits

DocForge is one of the forges of the [Forge Platform](https://cesarcastrocuba.github.io/forge-platform/).
It pins three of them by a released commit: CoreForge (shared site and SDLC utilities),
DesignForge (the look: tokens, fonts, site theme, viewer and posters) and DiagramForge (diagrams
from YAML). The six case repositories build their example sites with DocForge.
[Dependencies and versions](https://cesarcastrocuba.github.io/docforge/reference/dependencies.html) lists the pins and the users at the
site's last build.
