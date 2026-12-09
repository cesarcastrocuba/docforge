# Cover letter (`cover_letter`)

A cover letter for one offer, written from a real episode and the reason for
that company. It lives in `workspace/cover_letter/<offer>/draft.md` and reads
the same `offer.md` as the CV.

## Templates

`modern`, matching the CV.

## What only you can write

Before drafting, write down one real episode that shows what the offer asks for,
and why this company. DocForge never fills them in from the offer.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `evidence_number` | error | A figure is not in the profile |
| `evidence_name` | error | A company or technology is not in the profile |
| `evidence_forbidden` | error | A claim the profile lists under Limits |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type cover_letter   # scaffold workspace/cover_letter/<slug>/
uv run docforge build workspace/cover_letter/<slug>/       # Word and PDF
uv run docforge validate workspace/cover_letter/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/cover_letter/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/cover_letter/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
