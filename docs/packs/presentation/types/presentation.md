# Deck (`presentation`)

A slide deck with one idea per slide, built to PPTX and PDF, with a condensed
one-sheet variant. Drafts live in `workspace/presentation/<slug>/draft.md`.

## Templates

`base.pptx`, generated from the design tokens, with the ten layouts listed on
the [package page](../index.md). A project can use its own corporate template
with `base_pptx` in its profile.

## Checks

<!-- generated: checks -->
The type has no checks of its own; `validate` runs the core checks every document gets (placeholders, required sections, cross-references and page limits).
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge deck <slug> --topic "..."   # scaffold workspace/presentation/<slug>/
uv run docforge build workspace/presentation/<slug>/       # Word and PDF, PowerPoint
uv run docforge validate workspace/presentation/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/presentation/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/presentation/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
