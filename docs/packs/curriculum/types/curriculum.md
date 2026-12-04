# CV (`curriculum`)

A CV tailored to one job offer, built from the ingested career record and
checked for ATS parsing. One draft per offer, in
`workspace/curriculum/<offer>/draft.md`, written in one language (English by
default, Spanish with `language: es`).

## Templates

| Template | Look |
| --- | --- |
| `modern` (default) | One column, Calibri in Word, the platform accent |
| `executive` | One column, Liberation Sans, a dark green accent, different sizes |

Both keep real Word headings and lists, so an ATS reads them in order.

## Frontmatter

`title` is required. `subtitle`, `target_company`, `target_role`, `max_pages`,
`template`, `language` and `contact` are optional; `contact` comes from
`resources/contact.yaml` when `docforge new` writes the draft.

## Checks

The evidence check compares the draft with `resources/curriculum/profile.md`:

| Code | Level | When |
| --- | --- | --- |
| `evidence_number` | error | A figure is not in the profile |
| `evidence_percent` | error | A percentage is not in the profile |
| `evidence_date` | error | A month and year are not in the profile |
| `evidence_name` | error | A company or technology is not in the profile |
| `evidence_contact` | error | A contact detail is not in the profile |
| `evidence_forbidden` | error | A claim the profile lists under Limits |

`ats-check` and `validate` also review section names, dates, contact layout,
headers and footers, text boxes, tables, hidden text, unusual characters and
the PDF text layer; see the [ATS checklist](../ats-checklist.md). Language
warnings and `lint` never block publication.
