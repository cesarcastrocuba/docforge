# Troubleshooting

What the most common messages mean and what to do. Run `uv run docforge doctor` first: most
problems are a missing optional tool.

## `validate` fails

| Problem code | Meaning | Fix |
| --- | --- | --- |
| `unresolved_placeholders` | `[TODO: …]` markers are still in the draft; the message lists them | Write those sections |
| `stale_artifact` | `draft.docx` or `draft.pdf` is older than `draft.md` | Run `docforge build` again, then `validate` |
| A check of the type (for example an ADR outcome that names no considered option) | The draft breaks a rule of its type | Read the message; the type's page lists its checks |

Add `--json` to `validate` (and to most commands) to get every problem with its code, severity and
file, for a script or an agent.

## `build` says a format is not supported

`--formats` takes `docx`, `pdf`, `txt`, `pptx`, `md`, `qmd`, `html` and `viewer`; the error lists
them. `pptx` is for decks (`docforge deck`).

## The Word table of contents is empty

DocForge fills it at build time only when LibreOffice (`soffice`) is on `PATH`. `doctor` shows
whether it was found.

## No page previews

Previews (`previews/draft_page-N.png`, written by `validate`) need Poppler's `pdftoppm`; `doctor`
shows whether it was found.

## Cloud icons draw as generic boxes

The vendor packs are not bundled. Run `uv run docforge icons sync <pack> --accept-terms` for
`aws`, `azure`, `gcp` or `k8s`; `docforge icons status` shows which are present.

## Scanned PDFs import as empty text

`convert --ocr` needs Tesseract with the document's languages (`--ocr-lang`, default `spa+eng`).

## Still stuck

Open an [issue](https://github.com/cesarcastrocuba/docforge/issues) with the command, its output
with `--json` when it has it, and what `doctor` printed. For a vulnerability, follow
[Security](https://cesarcastrocuba.github.io/docforge/project/security.html) instead.
