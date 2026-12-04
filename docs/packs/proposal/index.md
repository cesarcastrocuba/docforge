# Business package (`proposal`)

Technical and commercial proposals for a client: scope, approach, plan, team and
price, with a cover page, a table of contents and numbered sections.

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Write the draft | `workspace/proposal/<client>/draft.md` with `doc_type: proposal` | The proposal in Markdown |
| 2. Build | `uv run docforge build workspace/proposal/<client>/` | DOCX and PDF |
| 3. Check | `uv run docforge validate workspace/proposal/<client>/` | Required fields, placeholders and the financial checks |
| 4. Send | `uv run docforge share workspace/proposal/<client>/` | Clean copies without tool metadata |
| 5. Publish | `uv run docforge publish workspace/proposal/<client>/` | An immutable version |

## Document type

| Type | Templates | Required frontmatter | Checks |
| --- | --- | --- | --- |
| [Proposal](types/proposal.md) (`proposal`) | `modern`, `two-column`, `base.docx` | `title`, `client`, `reference`, `date`, `valid_until` | Required fields, placeholders, totals and dates |

The proposal is a long document: cover, document control, table of contents,
numbered captions and annexes all apply. See
[Long documents](../../guides/long-documents.md) and, for prices read from a
spreadsheet or CSV, [Data-bound documents](../../guides/data-bound-documents.md).
