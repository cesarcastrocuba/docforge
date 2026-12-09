# CV (`curriculum`)

A CV tailored to one job offer, built from the ingested career record and
checked for ATS parsing. One draft per offer, in
`workspace/curriculum/<offer>/draft.md`, written in one language (English by
default, Spanish with `language: es`).

## Frontmatter

`title` is required. `subtitle`, `target_company`, `target_role`, `max_pages`,
`template`, `language` and `contact` are optional; `contact` comes from
`resources/contact.yaml` when `docforge new` writes the draft.

## Templates

| Template | Look |
| --- | --- |
| `modern` (default) | One column, Calibri in Word, the platform accent |
| `executive` | One column, Liberation Sans, a dark green accent, different sizes |

Both keep real Word headings and lists, so an ATS reads them in order.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `evidence_number` | error | A figure is not in the profile |
| `evidence_percent` | error | A percentage is not in the profile |
| `evidence_date` | error | A month and year are not in the profile |
| `evidence_name` | error | A company or technology is not in the profile |
| `evidence_contact` | error | A contact detail is not in the profile |
| `evidence_forbidden` | error | A claim the profile lists under Limits |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type curriculum   # scaffold workspace/curriculum/<slug>/
uv run docforge build workspace/curriculum/<slug>/       # Word and PDF
uv run docforge validate workspace/curriculum/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/curriculum/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/curriculum/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
