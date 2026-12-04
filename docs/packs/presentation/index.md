# Presentations package (`presentation`)

Slide decks built from Markdown for stakeholders: one idea per slide, a title
that states the conclusion, the detail in speaker notes, and the sources on the
slide. DocForge writes PowerPoint and, through LibreOffice, PDF.

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Scaffold | `uv run docforge deck <slug> --topic "…" [--from notes.pdf] [--slides 8] [--lang es]` | `workspace/presentation/<slug>/brief.md`, `draft.md` and `material/` |
| 2. Write | edit `draft.md` | Slides separated by `---`, a layout per slide, notes after `Note:` |
| 3. Build | `uv run docforge build workspace/presentation/<slug>/` | `draft.pptx` and `draft.pdf`, plus each variant |
| 4. Check | `uv run docforge validate workspace/presentation/<slug>/` | Text overflow measured with the real font, evidence from `material/`, PNG previews |
| 5. Publish | `uv run docforge publish workspace/presentation/<slug>/` | An immutable version |

With source material, a deck uses only what the material supports. With a topic
only, cite each source on its slide with `Source:` and never invent figures,
dates, names or quotes.

## Document type

| Type | Template | Formats | Checks |
| --- | --- | --- | --- |
| [Deck](types/presentation.md) (`presentation`) | `base.pptx` | PPTX, PDF | Overflow, missing titles, layout rules, evidence, previews |

## Layouts

Ten layouts, chosen per slide with `<!-- layout: … -->`:

| Layout | For |
| --- | --- |
| `title` | The opening slide |
| `section` | A divider, optionally with a ribbon of method steps |
| `content` | Text, a table, a chart or one diagram |
| `two-column` | Two blocks side by side |
| `image` | A full picture with a caption |
| `timeline` | Up to six phases on a shared axis, with gates and sub-phases |
| `cards` | Two to six options, one highlighted |
| `comparison` | A table with a highlighted row |
| `appendix` | Starts A1, A2… numbering and its index |
| `closing` | The last slide |

## Variants

| Variant | Files | What changes |
| --- | --- | --- |
| `full` | `draft.pptx`, `draft.pdf` | The deck as written |
| `share` | `draft.share.pptx`, `draft.share.pdf` | No speaker notes and no `<!-- private -->` slides |
| `condensed` | `draft.condensed.pptx`, `draft.condensed.pdf` | One dense sheet per part |

Declare them with `variants: [full, condensed]` in the frontmatter. Every rule
and example: [Layouts and variants](layouts-and-variants.md).
