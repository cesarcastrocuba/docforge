# Packs

A pack (a *pack* in the code) holds everything one kind of work needs:

| Part | Where | What it gives |
| --- | --- | --- |
| Manifest | `pack.yaml` | Name, version, document types, the family shown on the sites, the order of its types |
| Profiles | `profiles/<type>.yaml` | Required frontmatter, sections, standards, default formats, the checks that run |
| Templates | `templates/<type>/` | The look of each format: HTML for PDF, a base DOCX or PPTX |
| Scaffolds | `scaffolds/<type>.md` | The draft that `docforge new` writes, with every section marked `[TODO]` |
| Fields, checks, hooks | `fields.py`, `checks.py`, `hooks.py` | Frontmatter models, the type's own checks, generated tables and indexes |
| Commands | `commands.py` | Commands only this pack needs, such as `ingest` and `match` for Career |

The core stays generic: no core file names a pack, and a test fails if one
does. A new kind of document therefore needs a new pack, not a core change.

## The built-in packs

| Pack | Code name | Types | Templates | Own commands | Page |
| --- | --- | --- | --- | --- | --- |
| Architecture | `architecture` | 31 | `modern` per type | none; `new --type` numbers ADR and RFC folders | [Architecture](../packs/architecture/index.md) |
| Career | `curriculum` | `curriculum`, `cover_letter` | CV: `modern`, `executive`; letter: `modern` | `ingest`, `match`, `track`, `prep`; it also relies on `release`, `status`, `diff`, `ats-check` and `voice` | [Career](../packs/curriculum/index.md) |
| Presentations | `presentation` | `presentation` | `base.pptx` with ten layouts | `deck` | [Presentations](../packs/presentation/index.md) |
| Business | `proposal` | `proposal` | `modern`, `two-column`, `base.docx` | none | [Business](../packs/proposal/index.md) |
| Generic | `generic` | `generic` | `modern`, `executive` | none (`convert` and `import` are core) | [Generic](../packs/generic/index.md) |

The code name is the folder and the value of `doc_type`; the sites use the
display name. Generic is the fallback: a draft with no known `doc_type` builds
as a generic document.

## Which pack do I need?

| If you need to… | Pack | Start with |
| --- | --- | --- |
| Record a decision, describe a system, review a design, plan a migration | Architecture | `uv run docforge new <slug> --type adr` |
| Apply to a job offer | Career | `uv run docforge ingest --domain curriculum` |
| Present to stakeholders | Presentations | `uv run docforge deck <slug> --topic "…"` |
| Answer a client request | Business | a draft with `doc_type: proposal` |
| Convert or restyle any document | Generic | `uv run docforge convert <file>` |

## Installed and project packs

Built-in packs live in `src/docforge/packs/`: `curriculum` (CV and cover
letter), `proposal`, `presentation`, `architecture` (thirty types), `security` (eight types), `ai` (two types), `learning` (six types) and `generic`. A project adds
`packs/<name>/pack.yaml`; an installed package exposes the folder through the
`docforge.packs` entry-point group. A project pack wins over an installed one, which
wins over the built-in pack with the same document type, and a project
`profiles/<type>.yaml` still deep-merges over the chosen pack profile.

```bash
uv run docforge packs
uv run docforge packs show proposal
uv run docforge packs --json
```

To write a pack, see [Write your own pack](../packs/authoring.md) and the [Pack API](../packs/pack-api.md).
