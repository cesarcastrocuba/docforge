# Proposal (`proposal`)

A technical and commercial proposal for a client. It has a cover page, a table
of contents with real page numbers (measured with LibreOffice when installed;
otherwise Word updates the field), automatic section numbering and tables whose
header repeats on every page.

## Frontmatter

`title`, `client`, `reference`, `date` and `valid_until`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Cover | no | — |
| 2 | Table of Contents | no | — |
| 3 | Executive Summary | yes | High-level summary of the proposal and value delivered. |
| 4 | Introduction | no | General context and purpose of the document. |
| 5 | Context and Need | yes | Business problem or opportunity being addressed. |
| 6 | Scope | yes | What is in and out of scope. |
| 7 | Proposed Solution | yes | Architecture, technical and methodological approach. |
| 8 | Plan and Deliverables | yes | Phases, timeline, and key deliverables. |
| 9 | Team | no | Profiles and roles involved. |
| 10 | Budget | yes | Economic breakdown and commercial terms. |
| 11 | Assumptions and Risks | no | Starting assumptions and risk mitigations. |
| 12 | Conclusions | yes | Closing summary, next steps, and added value. |
| 13 | Annexes | no | Complementary material, specs, or detailed diagrams. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Templates

| Template | Look |
| --- | --- |
| `modern` (default) | One column, the platform look |
| `two-column` | Two columns for dense technical sections |
| `base.docx` | The Word base that carries styles; replace it with a corporate template through `base_docx` in a project profile |

## Checks

<!-- generated: checks -->
The type has no checks of its own; `validate` runs the core checks every document gets (placeholders, required sections, cross-references and page limits).
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type proposal   # scaffold workspace/proposal/<slug>/
uv run docforge build workspace/proposal/<slug>/       # Word and PDF
uv run docforge validate workspace/proposal/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/proposal/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/proposal/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
