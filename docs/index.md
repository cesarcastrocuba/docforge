# DocForge

DocForge turns Markdown drafts with YAML frontmatter into Word, PDF and PowerPoint
documents, and checks each one against the rules of its type before it is
published. It runs on your machine, needs no network to build, and every release
can be rebuilt byte for byte.

DocForge is one **core** and a set of **packs**. The core builds, checks and
publishes any document. A pack adds what one kind of work needs: its document
types and their sections, the standards they follow, templates, commands and
checks. Packs do not mix: an ADR belongs to the Architecture pack, a CV to
the Career pack.

| Pack | Code name | For | Types |
| --- | --- | --- | --- |
| [Architecture](packs/architecture/index.md) | `architecture` | Architects who hand documents to a review board, a delivery team or a client | 30: ADR, SAD, RFC, roadmap, risk register and more |
| [Security](packs/security/index.md) | `security` | Security architects, engineers and incident responders | 8: threat model, control matrix, detection spec, IR playbook, incident report and more |
| [AI](packs/ai/index.md) | `ai` | Owners of AI uses, AI governance boards and architects | 2: AI system impact assessment and agent mandate |
| [Learning](packs/learning/index.md) | `learning` | Readers and trainers studying a handbook | 6: flashcards, quiz, study guide, briefing, executive summary and infographic built from a book's study data |
| [Career](packs/curriculum/index.md) | `curriculum` | One person applying to one job offer | CV, cover letter |
| [Presentations](packs/presentation/index.md) | `presentation` | Anyone presenting to stakeholders | Slide deck |
| [Business](packs/proposal/index.md) | `proposal` | Teams answering a client request | Proposal |
| [Generic](packs/generic/index.md) | `generic` | Any document that needs the house style and no domain checks | Generic document |

## Where to start

- [Get started](getting-started.md): what DocForge is, install, a quickstart, FAQ and troubleshooting.
- [From draft to document](concepts/core.md): how a draft becomes a checked, versioned release.
- [Packs](concepts/packages.md): what a pack contains and how to pick one.
- [Samples and worked cases](concepts/samples-and-cases.md): what DocForge shows for each pack.
- [Tech stack](concepts/stack.md): what DocForge is built with and what it needs.

## The rest of the documentation

| Section | Pages |
| --- | --- |
| Packs | [Architecture](packs/architecture/index.md) · [Career](packs/curriculum/index.md) · [Presentations](packs/presentation/index.md) · [Business](packs/proposal/index.md) · [Generic](packs/generic/index.md) · [Write your own pack](packs/authoring.md) · [Pack API](packs/pack-api.md) · [Plugins](packs/plugins.md) |
| Diagrams | On DiagramForge's site: [Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html) · [Diagram types](https://cesarcastrocuba.github.io/diagramforge/types.html) · [Writing diagrams](https://cesarcastrocuba.github.io/diagramforge/writing.html) · [Embedding and layout](https://cesarcastrocuba.github.io/diagramforge/embedding-and-layout.html) · [Icons](https://cesarcastrocuba.github.io/diagramforge/icons.html) |
| Guides | [Long documents](guides/long-documents.md) · [Callouts](guides/callouts.md) · [Data-bound documents](guides/data-bound-documents.md) · [Sources and citations](guides/sources-and-citations.md) · [Workbooks](guides/workbooks.md) · [Brand tokens](guides/brand-tokens.md) · [Import and convert](guides/import-and-convert.md) · [Sharing documents](guides/sharing.md) · [Documents in the browser](guides/viewer.md) · [Releases and provenance](guides/releases-and-provenance.md) · [Initiatives](guides/initiatives.md) · [Example sites](guides/example-sites.md) |
| Automation | [JSON output and Python API](automation/json-output.md) · [MCP server](automation/mcp.md) · [Coding agents](automation/agents.md) |
| Reference | [Commands](reference/commands.md) · [Document types](concepts/document-types.md) |
| Project | [Onboarding](onboarding.md) · [Architecture](architecture.md) · [Codebase guide](codebase-guide.md) · [Glossary](glossary.md) · [Contributing](contributing.md) · [Design specs (internal)](specs/README.md) |
