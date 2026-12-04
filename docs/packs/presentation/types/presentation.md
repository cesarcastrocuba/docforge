# Deck (`presentation`)

A slide deck with one idea per slide, built to PPTX and PDF, with a condensed
one-sheet variant. Drafts live in `workspace/presentation/<slug>/draft.md`.

## Template

`base.pptx`, generated from the design tokens, with the ten layouts listed on
the [package page](../index.md). A project can use its own corporate template
with `base_pptx` in its profile.

## Checks

`validate` measures each text box against the real template font and reports
overflow, slides without a title, empty timelines or variants, too many cards or
bullets, leftover placeholders and, when the deck has `material/`, claims the
material does not support. It writes PNG previews to `previews/` for a last look.
