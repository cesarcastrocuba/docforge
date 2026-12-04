# Layouts and variants

Scaffold a deck from a topic or from source files:

```bash
# Scaffold a PowerPoint presentation deck from topic or sources (supports --ocr and --structured)
uv run docforge deck q4-strategy --topic "Cloud Strategy" --from notes.pdf --ocr --slides 6
```


Slides in `presentation` drafts are separated by `---` and styled entirely from the active brand tokens (never hard-coded colours). Add `Kicker: Delivery approach` on any slide to draw a small accent eyebrow line above the title.

- **`timeline`** (`<!-- layout: timeline -->`, up to 6 phases): phases formatted as `- Name | Span | gate (optional): details (optional)`. Numeric spans sharing a unit (`W1–2`, `W4-12`, `M1–3`, `Q1–Q2`) draw overlapping bars on a shared axis. A phase may hold sub-phases as nested bullets (`- Build | W5–12` then `  - Dev | W5–7: three services`): the parent bar splits into labelled segments, side by side, and two sub-phases that share a boundary week split that week in half so neither paints over the other. The phase card lists each sub-phase in bold with its details and gate (`**Test** (gate G4): replay…`). A sub-phase outside its parent's span, in another unit, or overlapping its neighbour is a syntax error. An open-ended last phase (`W13+`, `after W12`, `después de S12`) starts there and has no end: the axis gains one wider trailing column labelled with the span, the bar runs to the axis end on a dashed, muted fill, and it shows its span inside when it fits at 8 pt. Spans with no numbers at all (`later`) still draw evenly spaced chevrons:
  ```markdown
  <!-- layout: timeline -->
  Kicker: Delivery approach
  # Four phases, six gates, twelve weeks
  - Assess | W1–3 | gate G1: inventory, risks
  - Plan | W3–5 | gate G2: landing zone, pipelines
  - Build | W5–12 | gate G3
    - Dev | W5–7: three services live
    - Test | W7–9 | gate G4: load run against the baseline
    - Prod | W9–11: one depot, then a wave
    - Hypercare | W11–12: on-call split
  - Optimize | W13+ | gate G6: cost, egress
  ```
- **`cards`** (`<!-- layout: cards -->`, 2 to 6 cards): each card is a `##` heading with up to four bullets; `{.highlight}` marks the recommended card with an accent border and localized badge (`Recommended` / `Recomendado`). Use `{.highlight badge="Key decision"}` for your own badge text, or `{.highlight badge=""}` to highlight the card with no badge. `<!-- cards: columns=N -->` (1 to 6) fixes the number of columns, so five archetypes can sit on one row instead of the automatic grid; without it nothing changes. A plain paragraph after the last card becomes the slide's footer line, drawn under the grid in body text with a leading `**Label:**` kept bold:
  ```markdown
  <!-- layout: cards -->
  # Three runtime options
  <!-- cards: columns=3 -->
  ## Dedicated VMs
  - Manual OS patching
  ## Managed Kubernetes {.highlight}
  - Declarative GitOps rollouts
  - Queue-driven autoscaling

  **Assumption:** no new on-call rotation this quarter.
  ```
- **`comparison`** (`<!-- layout: comparison -->`): a Markdown table with bold first column and proportional column widths (`calculate_column_widths`), highlighting any data row whose first cell starts with `**` or carries `{.highlight}`:
  ```markdown
  <!-- layout: comparison -->
  # Runtime comparison
  | Criterion | VMs | Managed Kubernetes |
  | :--- | :--- | :--- |
  | **Operational toil** | High | Low |
  | Verdict {.highlight} | Retire | Recommended |
  ```
- **`appendix`** (`<!-- layout: appendix -->`): section divider that starts `A1, A2…` footer numbering on subsequent slides; `<!-- appendix-index -->` renders the numbered list of appendix slides.
- **`steps:` and `Steps:`** (a deck that follows a method): `steps:` is a list of 2 to 9 short labels, and a `section` slide adds a `Steps: 1-3` line (or `Steps: 4, 5`) naming the steps that part covers, counting from 1. The section slide then draws a numbered ribbon of pills under the subtitle, the covered steps in the `accent` token and the rest in `muted`. Labels wrap to two lines at no less than 8 pt, and `docforge validate` reports `deck_text_overflow` when a label cannot fit; a step number outside the list is a syntax error with its line. Without `steps:` nothing changes:
  ```markdown
  ---
  title: "Order service migration"
  doc_type: "presentation"
  steps: ["Clarify the question", "List the constraints", "Shape the options", "Prove the choice"]
  variants: [full, condensed]
  ---

  <!-- layout: section -->
  # 1 · Frame the move
  Steps: 1-2
  What the service does today and what limits the options
  ```

## Deck variants

`variants:` lists what `docforge build` writes (default `[full]`); an unknown name fails and lists the four names:

- `full`: `draft.pptx` / `draft.pdf`, the expanded deck with one idea per slide and `Note:` speaker notes.
- `share`: `draft.share.pptx` / `draft.share.pdf`, the full deck without speaker notes and without slides marked `<!-- private -->`.
- `condensed`: `draft.condensed.pptx` / `draft.condensed.pdf`, where every `section` slide and the members that follow it become one dense sheet, so the same `draft.md` is also the version to print or send ahead.
- `condensed-share`: `draft.condensed.share.pptx` / `draft.condensed.share.pdf`, the condensed deck built like `share`.

`full` is always built; a variant you remove has its stale files and previews deleted. `docforge validate` checks every listed variant — overflow, the condensed fit, diagram size — writes previews named `previews/draft.condensed-NN.png` (and `.condensed.share-NN.png`), and runs the evidence checks once on the draft text, since the variants hold no new text.

In a condensed variant a `section` slide opens a group: the slides after it, up to the next `section`, `closing` or `appendix` slide, become panels of one sheet, and every panel is stacked in source order under the sheet's kicker (`1 · Getting started`) and title. `title`, `closing`, `appendix` and the slides after the `appendix` divider render as in the full deck. Each member keeps its content type: `cards` become a card grid, a comparison or table a table, a diagram a diagram laid out for its panel, a chart a chart, a `timeline` its bars and phase cards, `two-column` two text columns, and `image` the picture fitted to the panel. Text after a table, chart or diagram (a `content` slide's trailing text) is drawn under the figure, in the full deck and in the panel. One body size is chosen per sheet — the largest from the full-deck size down to 8 pt that lets every panel fit, with headings scaling with it — and `docforge validate` reports `deck_condensed_overflow` when even 8 pt does not fit: the sheet, the body size it needs, how much to cut and the biggest panels, or `deck_diagram_small` when a diagram panel falls below the minimum diagram font. Consecutive `cards` slides with the same `Kicker:` merge into one grid on the sheet.

Per-slide directives, written as HTML comments like `layout`, tune the condensed sheets; the full variant ignores them except as noted:

- `<!-- condensed: omit -->`: leave the slide out of the condensed variants.
- `<!-- condensed: only -->`: leave the slide out of `full` and `share`, and include it in the condensed ones (a band that only makes sense on a sheet).
- `<!-- condensed: keep -->`: inside a group, keep the slide standalone, rendered after the group's sheet.
- `<!-- condensed: beside -->`: share a row with the previous panel; `<!-- condensed: beside width=40% -->` fixes this panel's share of the row (10–90 %) and gives the rest to the earlier panels. The fixed shares in one row must add up to less than 100 %, or the earlier panel would have no width and the line is a `DeckSyntaxError`.
- `<!-- condensed: below -->`: stack this panel under the previous one, in the same column of the same row, instead of starting a new row. A row is then a set of columns, each a stack of panels that share the column's height in proportion to their measured need; a single tall panel in another column (a diagram) spans the whole row. On the first panel of a sheet, or combined with `beside` or `width=`, it is a `DeckSyntaxError`.
- `<!-- condensed: no-heading -->`: drop the panel heading a member's title would otherwise become.
- `<!-- condensed: order=N -->`: place the panel at position `N` on the sheet before rows are built (default: source order), so an author can put a panel beside one that comes later without reordering the full deck.

`order=N` and `beside width=…` combine with the other positioning directives; contradictory pairs (`omit` with `only`, `keep` with `beside`, `below` with `beside` or `width=`) are a `DeckSyntaxError` with the line. A group's speaker notes are joined in order, each member's part prefixed by its slide title, so the sheet can still be presented. Appendix slides keep their `A1, A2…` order in every variant; when `condensed: omit` removes one, the ones after it are renumbered, exactly as `share` renumbers around omitted private appendix slides. See [`examples/presentation/architecture-deck/`](../../../examples/presentation/architecture-deck).

Custom types without their own template fall back to `generic/` with
the same template name.
