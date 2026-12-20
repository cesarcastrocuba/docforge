# Quickstart

Every pack follows the same steps: create a draft, write it, build it, check it, publish it. This
page builds an ADR; the table below gives the first command of every pack.

## A first document

```bash
uv run docforge new payments-queue --type adr
```

DocForge numbers ADRs and RFCs, so the draft is `workspace/adr/0001-payments-queue/draft.md`. Open
it: every section of the type is there, marked `[TODO]`.

```bash
uv run docforge build workspace/adr/0001-payments-queue/
```

`build` writes `draft.docx` and `draft.pdf` beside the draft (`--formats` adds `html`, `md`,
`txt` or `viewer`). Building a draft that still has `[TODO]` markers works; checking it does not:

```bash
uv run docforge validate workspace/adr/0001-payments-queue/
```

`validate` fails with `unresolved_placeholders` until every `[TODO]` is written, and with
`stale_artifact` when the draft changed after the last build. Write the sections, build again and
validate again. Then:

```bash
uv run docforge lint workspace/adr/0001-payments-queue/       # writing habits, warnings only
uv run docforge publish workspace/adr/0001-payments-queue/ --notes "First version"
```

`publish` copies the draft and its outputs into `published/adr/0001-payments-queue/v1/` with a
`manifest.json`; `docforge verify` rebuilds it and compares.

## The first command of each pack

| Pack | Create the draft | Then |
| --- | --- | --- |
| Architecture | `uv run docforge new checkout --type sad` | Fill in the twelve arc42 sections |
| Security | `uv run docforge new storefront --type threat-model` | Fill in the sections and the data files named in the frontmatter |
| Learning | `uv run docforge new chapter-6 --type flashcards` | Copy the book's `study.json` beside the draft, set `chapters` and `edition` |
| Career | `uv run docforge ingest --domain curriculum`, then `uv run docforge new acme-architect --company "Acme" --role "Architect"` | Write the CV and the letter from your profile and the offer |
| Presentations | `uv run docforge deck q4-plan --topic "Platform plan" --slides 8` | One idea per slide, detail in speaker notes |
| Business | Write `workspace/proposal/<client>/draft.md` with `doc_type: proposal` | Fill in client, reference, date and validity |
| Generic | `uv run docforge convert notes.pdf -o notes.md`, or any Markdown | Build it with the house style |

Commands find the project root by walking up from the current directory, so they give the same
result from the root or from any subfolder.

## Next

- Your pack's page under [Packs](../concepts/packages.md), with its types, samples and phases.
- [Examples](https://cesarcastrocuba.github.io/docforge/examples.html): full worked cases, one site per pack.
- [Commands](../reference/commands.md): every command and option.
