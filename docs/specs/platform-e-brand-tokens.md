# Platform E: brand / design tokens as the single source of every colour and font

Wave 2 of the "DocForge as a generic deterministic document toolkit" plan. Copy this file to
`docs/specs/platform-e-brand-tokens.md`.

**Reference design:** this follows the proven design in the user's handbooks-hub repo. Read, but do not
modify:
- `/home/ubuntu/github/handbooks-hub/tools/src/handbook_toolkit/design/tokens.json`;
- `/home/ubuntu/github/handbooks-hub/tools/src/handbook_toolkit/design.py`, the generators and the WCAG contrast check;
- `/home/ubuntu/github/handbooks-hub/schemas/design-tokens.schema.json`.

Reuse its shape, adapted to DocForge's outputs. Do not copy its colours: DocForge keeps its own current
look.

## Problem today

Colours and fonts are hard-coded in many places:
- about 130 hex literals across `templates/*/*.html`;
- the palettes in `src/docforge/diagrams/theme.py`;
- the binary base DOCX and PPTX templates made by `scripts/generate_presentation_template.py` and
  `scripts/generate_proposal_template.py`.

A company brand therefore cannot be applied in one place.

## 1. Token file and schema

- **Built-in file:** `src/docforge/design/tokens.json`, the default DocForge brand. Its values are the colours and fonts in
  use today, so the default output does not change visually.
- **Schema:** `src/docforge/design/tokens.schema.json`, checked with `jsonschema` (add it as a dependency if missing).
- **Top-level keys:**
  - `color`: roles `canvas, surface, text, muted, heading, accent, accent_solid, on_solid, border, code, rule`, each `{light, print}`. A `dark` value is optional, for future web output.
  - `type`: `{text_family, display_family, code_family, docx_text_family, docx_display_family, body_size_pt, small_size_pt, heading_scale: [h1, h2, h3], line_height}`.
  - `space`: `{page_margin_mm, paragraph_after_pt, section_gap_pt}`.
  - `diagram`: per-kind stroke and fill for the classic and outline themes. Use the same keys as `theme.py`'s palettes.
  - `contrast`: a list of `{foreground, background, scheme, minimum}`.
- **Validation:** `docforge.design.load_tokens(path=None) -> Tokens`, a pydantic model, checks the schema, the role references and the WCAG contrast (relative luminance, as in the reference). It raises one error per broken rule.

## 2. A brand chosen per project or document

Resolution order:
1. frontmatter `brand: path/to/tokens.json`;
2. the project's `resources/brand/tokens.json`;
3. the built-in tokens.

A brand file may be partial. It is deep-merged over the built-in tokens and the merged result is validated.
Platform B's `collect_inputs` must include the brand file. If B has merged when you start, add it there;
if not, list it in your report.

## 3. Generators: every output reads tokens

- **HTML/PDF templates:**
  - A generated `:root{--df-*}` CSS block, from the `print` scheme, is injected into every template through a Jinja variable.
  - Replace the hex literals in the templates with `var(--df-...)`.
  - Every template must render identically with the default tokens. Prove it: the PDF page count is the same and the pixels match in a pdftoppm comparison of the first page of each template's fixture build, with a small tolerance.
- **DOCX:** the styles DocForge already creates or edits (headings, body, table header, callouts) take their colours and fonts from tokens at build time, through `docx_values()`. The base `reference`/template DOCX remains, but tokens override it.
- **PPTX:**
  - Theme colours (`dk1, lt1, accent1..6`) and fonts set from tokens at build time, or the theme XML of the template generated from tokens.
  - Pick the less risky option and explain why in the report.
- **Diagrams:** `theme.py` reads its palettes from the tokens' `diagram` section. The default diagram output must stay byte-identical: the golden `tests/fixtures/diagrams/golden/shapes.txt` must not change.

## 4. CLI

- `docforge brand check [path]`: validate the tokens, contrast included. Exit 1 on errors.
- `docforge brand preview [path] --out DIR`:
  - writes a swatch page (HTML and PDF) showing every role, the type scale and both diagram themes;
  - writes one sample DOCX and PPTX in that brand.
- `docforge brand init`: copy the built-in tokens to `resources/brand/tokens.json` for editing.

## Tests

`tests/test_brand_tokens.py`:
- the schema and contrast errors;
- the deep merge;
- the resolution order;
- the default tokens leave the golden diagrams unchanged and leave the HTML free of hex literals, apart from the generated block;
- a custom brand changes the DOCX heading colour, the PPTX accent1, the PDF CSS variable and the colour of a diagram box;
- `brand check` and `brand preview` exit codes.

The full `uv run pytest -q` must pass.

## Report

Write `report-platform-e.md` in the worktree root (not committed). It must cover:
- the files changed;
- the PPTX approach and why;
- the visual-parity evidence: page counts and pixel diffs per template;
- previews of a contrasting test brand (for example dark green and orange) in `brand-preview/`, so the reviewer can see every output change;
- the final pytest line.

Do not commit or push.
