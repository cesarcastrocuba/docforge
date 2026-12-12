# Apply a project or document brand

DocForge reads one validated token document for HTML/PDF, Word, PowerPoint and
both diagram themes. The built-in values preserve the existing DocForge look.

```bash
uv run docforge brand init
# Edit resources/brand/tokens.json, then:
uv run docforge brand check
uv run docforge brand preview --out brand-preview
```

`init` refuses to overwrite an existing brand. `check [path]` and `preview [path]`
accept partial JSON files; omitted values inherit the packaged defaults.
Both commands exit 1 on invalid files. Preview writes HTML/PDF swatches, native
DOCX/PPTX samples, classic/outline SVGs and the resolved token file.
## Choose a brand

Resolution is per document, in this order:

1. Frontmatter `brand: path/to/tokens.json` (relative to the project root, or the
   draft's directory outside a project; absolute paths are also accepted).
2. Project `resources/brand/tokens.json`.
3. The packaged key palette, DiagramForge's `tokens/builtin.json` (`docforge.design.BUILTIN_TOKENS`), with the Handbook look applied.

An explicitly selected missing or invalid file fails; it does not silently fall
back. Brand changes, deletion and later creation of the optional project brand
invalidate existing build records. A brand scope uses `ContextVar`, so nested
renderers share the document's tokens without leaking them into the next build.

```json
{
  "color": {
    "heading": {"print": "#14532D", "light": "#14532D"},
    "accent": {"print": "#9A3412", "light": "#9A3412"}
  },
  "diagram": {
    "classic": {"container": {"fill": "#14532D"}},
    "outline": {"container": {"stroke": "#14532D", "text": "#14532D"}},
    "cloud": {
      "frame": {"stroke": "#8A8886", "fill": "#FFFFFF"},
      "step": {"fill": "#0078D4", "stroke": "#0078D4", "text": "#FFFFFF"}
    }
  }
}
```

## Token contract

| Section | Values |
| --- | --- |
| `color` | Required semantic roles: canvas, surface, text, muted, heading, accent, accent_solid, on_solid, border, code, rule. Every role has light and print, with optional dark. |
| `type` | Text/display/code families, DOCX text/display families, body/small sizes in points, three heading sizes and line height. `executive_family` and `pptx_family` preserve those established output variants. |
| `space` | Page margin in mm, paragraph spacing and section spacing in points. |
| `diagram` | Classic/outline palettes keyed by existing element/frame/relation kinds, plus `cloud` for the frame tints, step accent and text. Data-flow and swimlane palettes retain their distinct notations, including trust boundaries and alternating lane fills. |
| `contrast` | Foreground/background role names, scheme and required WCAG contrast ratio. All independently broken rules are reported; unknown roles or missing schemes are errors. |

Additional named color roles preserve current visual distinctions: `strong`,
`muted_soft`, `stripe`, `executive`, `black`, and `pptx_*` theme slots. These avoid
flattening the executive template and native chart palette into one color.
PPTX dk1/lt1/dk2/accent1 use black/canvas/heading/accent; other theme slots use their
`pptx_*` roles. Diagram colors are explicit per kind and can be adjusted separately
from prose colors. Font names are validated before generating CSS or Office XML.

The JSON Schema rejects unknown fields, malformed colors and nonpositive metrics.
Objects merge recursively; lists (including contrast rules) replace the inherited
list. `load_tokens(path=None)` returns a Pydantic `Tokens` model and raises a
`TokenError` whose `errors` list identifies each broken rule. `docx_values()` and
`css_variables()` expose the resolved print values for integrations.

HTML templates use generated `--df-*` variables. Existing template size variants
retain their ratios when the body size changes; explicit heading, spacing and
line-height changes apply through generated overrides. DOCX style patches and
PowerPoint master-theme changes are applied at build time; packaged binary bases
are preserved. Custom profile colors outside the built-in palette remain intact.
