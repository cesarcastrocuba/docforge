# Proposal (`proposal`)

A technical and commercial proposal for a client. It has a cover page, a table
of contents with real page numbers (measured with LibreOffice when installed;
otherwise Word updates the field), automatic section numbering and tables whose
header repeats on every page.

## Templates

| Template | Look |
| --- | --- |
| `modern` (default) | One column, the platform look |
| `two-column` | Two columns for dense technical sections |
| `base.docx` | The Word base that carries styles; replace it with a corporate template through `base_docx` in a project profile |

## Required frontmatter

`title`, `client`, `reference`, `date` and `valid_until`.

## Checks

`validate` checks:

- every required field, with `date` and `valid_until` as `YYYY-MM-DD` and the
  validity no earlier than the proposal date;
- each price table: the items add up to its total row;
- a total quoted in the text matches the table;
- images are local files inside the project (no remote URLs);
- leftover `[TODO]` placeholders and the long-document rules: references,
  captions and required sections.
