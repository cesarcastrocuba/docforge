# Generic package (`generic`)

Any document that needs the house style and nothing else: notes, guides,
reports and letters. It is also the fallback when a draft names no known type.

## How to run it

| Step | Command |
| --- | --- |
| Start from a file | `uv run docforge convert notes.pdf -o notes.md` or `uv run docforge import notes.docx --type generic` |
| Or write Markdown | any `draft.md`, with or without `doc_type: generic` |
| Build | `uv run docforge build <folder>` |
| Check and publish | `uv run docforge validate <folder>`, then `publish` |

## Document type

| Type | Templates | Checks |
| --- | --- | --- |
| [Generic document](types/generic.md) (`generic`) | `modern`, `executive` | Placeholders and long-document rules only |

Long-document features (cover, table of contents, captions, glossary, annexes),
diagrams, data tables and citations all work in a generic document. See
[Import and convert](../../guides/import-and-convert.md).
