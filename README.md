# DocForge

Markdown in, checked documents out. DocForge turns Markdown drafts with YAML
frontmatter into Word, PDF and PowerPoint, checks each one against the rules of
its type, and publishes immutable versions that rebuild byte for byte. It runs
locally, needs no network to build, and works from the command line, from
Python, or through an MCP server for coding agents.

**Site:** <https://cesarcastrocuba.github.io/docforge/> ·
**Documentation:** [docs/index.md](docs/index.md) ·
**Architecture examples:** <https://cesarcastrocuba.github.io/docforge-solutions-architecture/>

## One core, eight packs

The core builds, checks and publishes any document. A pack adds what one kind
of work needs: document types, the standards they follow, templates, commands
and checks.

| Pack | Code name | Types | Read |
| --- | --- | --- | --- |
| Architecture | `architecture` | 30 types, each following a published standard: ADR (MADR 4.0.0), SAD (arc42 9.1, C4, ISO/IEC/IEEE 42010), RFC, technology evaluation, TCO, roadmap, architecture review (ATAM), interface spec (OpenAPI, AsyncAPI), principles, capability map, low-level design, production readiness, migration plan, BC/DR, architecture vision, architecture contract, application portfolio, data architecture, postmortem, reference architecture, risk register, domain model (DDD, Bounded Context Canvas), quality attribute scenarios (SEI ATAM, ISO/IEC 25010:2023), gap analysis (TOGAF), value stream (TOGAF Series Guide, BIZBOK), technical debt register (SEI technical debt item), technology standards (TOGAF Standards Information Base), business case (HM Treasury Five Case Model), API design guidelines (BCP 14, RFC 9457, OpenAPI), operating model (Operating Model Canvas, Ross, Weill and Robertson) | [Architecture](docs/packs/architecture/index.md) |
| Security | `security` | 8 types: threat model (STRIDE per element, OWASP Threat Modeling Process), control matrix (ISO/IEC 27001:2022 Statement of Applicability, NIST CSF 2.0), security requirements (OWASP ASVS 5.0), detection specification (MITRE ATT&CK, Sigma, Palantir ADS), incident response playbook (NIST SP 800-61 Rev. 3, ISO/IEC 27035-2), exercise plan (HSEEP), incident report (NIST SP 800-61 Rev. 3, NIS2 Article 23, GDPR Articles 33-34), vulnerability disclosure policy (ISO/IEC 29147, RFC 9116, CRA Article 14) | [Security](docs/packs/security/index.md) |
| AI | `ai` | 2 types: AI system impact assessment (ISO/IEC 42005:2025, AI Act Article 27) and agent mandate (IMDA Model AI Governance Framework for Agentic AI, OWASP Top 10 for Agentic Applications) | [AI](docs/packs/ai/index.md) |
| Learning | `learning` | 6 types built from a book's `study.json` (`handbookforge study`), with no AI: flashcards (glossary terms, pitfalls, decisions), quiz (multiple choice, fixed seed, answer key citing each section), study guide, briefing, executive summary and infographic (DiagramForge steps, cycle and compare diagrams) | [Learning](docs/packs/learning/index.md) |
| Career | `curriculum` | CV and cover letter for one job offer, with evidence and ATS checks | [Career](docs/packs/curriculum/index.md) |
| Presentations | `presentation` | Slide decks with ten layouts, full, share and condensed variants | [Presentations](docs/packs/presentation/index.md) |
| Business | `proposal` | Technical and commercial proposals | [Business](docs/packs/proposal/index.md) |
| Generic | `generic` | Any document in the house style, without domain checks | [Generic](docs/packs/generic/index.md) |

A project or an installed Python package can add its own package:
[Write your own pack](docs/packs/authoring.md).

## Quick start

```bash
git clone https://github.com/cesarcastrocuba/docforge.git
cd docforge
uv run docforge doctor                                   # what this machine can build

uv run docforge new checkout --type sad                  # scaffold a draft
uv run docforge build workspace/sad/checkout/            # Word and PDF
uv run docforge validate workspace/sad/checkout/         # block on errors
uv run docforge publish workspace/sad/checkout/          # immutable v1
```

Each pack page starts with its own version of these steps. See
[Getting started](docs/getting-started.md).

## What the core gives every pack

| Area | What you get | Docs |
| --- | --- | --- |
| Long documents | Cover, document control, table of contents, lists of figures and tables, numbered captions, cross-references, glossary, annexes, required sections | [Long documents](docs/guides/long-documents.md) |
| Diagrams | C4 at three levels, deployment, sequence, data flow, swimlanes, capability maps, DDD context maps, ArchiMate-style layered views, value streams, class and entity-relationship diagrams, state machines, module dependencies and unit charts from YAML; cloud icons; import from Mermaid, D2, draw.io and PlantUML | [Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html) (DiagramForge) |
| Data and sources | Tables and figures read from CSV, JSON, YAML or spreadsheets; citations checked against a source registry | [Data](docs/guides/data-bound-documents.md), [Sources](docs/guides/sources-and-citations.md) |
| Look | One set of design tokens for Word, PDF, PowerPoint and diagrams, with contrast checks | [Brand tokens](docs/guides/brand-tokens.md) |
| Checks | `validate` blocks on errors, `lint` only warns | [Commands](docs/reference/commands.md) |
| Releases | Immutable versions with `manifest.json`, `verify`, `diff`, clean copies with `share` | [Releases](docs/guides/releases-and-provenance.md), [Sharing](docs/guides/sharing.md) |
| Initiatives | A deck, a SAD and its ADRs versioned and published together | [Initiatives](docs/guides/initiatives.md) |
| Automation | Python API, `--json` on commands, MCP server | [JSON output](docs/automation/json-output.md), [MCP](docs/automation/mcp.md), [Agents](docs/automation/agents.md) |

## Tech stack

Python 3.14+ with uv; python-docx, WeasyPrint and python-pptx for the formats; an
own diagram layout engine; optional LibreOffice, Poppler and Tesseract; Quarto
and GitHub Pages for the sites. Details: [Tech stack](docs/concepts/stack.md).

## Samples and worked cases

Each pack page of the [DocForge site](https://cesarcastrocuba.github.io/docforge/) shows samples: one invented
document per type and template, built with every release. Full scenarios live in example sites, one per pack, listed on the site's
[Examples](https://cesarcastrocuba.github.io/docforge/examples.html) page; the first one is
[Architecture examples](https://cesarcastrocuba.github.io/docforge-solutions-architecture/).
See [Samples and worked cases](docs/concepts/samples-and-cases.md).

## Contributing

Every change goes through a pull request with passing tests. Start with
[Onboarding](docs/onboarding.md), then the [Architecture](docs/architecture.md),
the [Codebase guide](docs/codebase-guide.md) and the [Glossary](docs/glossary.md).
[Contributing](docs/contributing.md) covers CI, the sensitive-data scan, the test
suite and how a release is made. `AGENTS.md` and `CLAUDE.md` hold the instructions for coding agents.

## Licence

DocForge is MIT (see `LICENSE`), like the hub and the build files of the example
repositories. The Inter and JetBrains Mono fonts that documents embed come from
DesignForge and keep their SIL Open Font License (`OFL.txt` next to each there),
and cloud icon packs are never bundled:
`docforge icons sync` downloads them under their vendors' terms.
