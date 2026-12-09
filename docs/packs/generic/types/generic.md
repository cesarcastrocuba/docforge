# Generic document (`generic`)

Clean Word and PDF from any Markdown, without domain checks. Only `title` is
required.

## Templates

| Template | Look |
| --- | --- |
| `modern` (default) | The platform look |
| `executive` | A more formal look with a different type scale |

## Checks

<!-- generated: checks -->
The type has no checks of its own; `validate` runs the core checks every document gets (placeholders, required sections, cross-references and page limits).
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type generic   # scaffold workspace/generic/<slug>/
uv run docforge build workspace/generic/<slug>/       # Word and PDF
uv run docforge validate workspace/generic/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/generic/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/generic/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
