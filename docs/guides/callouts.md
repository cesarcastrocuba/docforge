# Callouts

A callout is a boxed note inside a document. Write it as a blockquote whose
first line names its kind, as on GitHub; a title may follow the marker:

```markdown
> [!WARNING]
> The job had no time limit, so nobody was alerted until a shop called.

> [!TIP] Faster builds
> Build one folder at a time while you write.
>
> - `docforge build` writes every format.
> - `docforge validate` checks them.
```

They read like this (on GitHub and on the DocForge site alike):

> [!WARNING]
> The job had no time limit, so nobody was alerted until a shop called.

> [!TIP] Faster builds
> Build one folder at a time while you write.
>
> - `docforge build` writes every format.
> - `docforge validate` checks them.

A callout may hold several paragraphs, lists, code and links. A blockquote
without a marker stays a quote.

## The six kinds

| Marker | Default title | Use it for |
| --- | --- | --- |
| `[!NOTE]` | Note | Context the reader may want but can skip |
| `[!TIP]` | Tip | A shortcut or a better way to do something |
| `[!IMPORTANT]` | Important | Something the reader must not miss |
| `[!WARNING]` | Warning | A step that can go wrong |
| `[!CAUTION]` | Caution | A step that can lose data or break something |
| `[!REVIEW]` | Review | An open point a reviewer must settle |

The first five are the Handbook's callouts; caution is DocForge's addition, in
a dark red. Each kind takes its accent and tint from the Handbook tokens
(`docforge.design.handbook.callout_tokens()`), so the same callout looks the
same everywhere. A marker that names no kind, such as `[!DANGER]`, renders as a
plain quote, and `docforge validate` warns with `callout_unknown`.

## In each format

| Format | How a callout looks |
| --- | --- |
| PDF and HTML | A box with a left border in the kind's accent, its tint behind and the title in bold accent |
| Word | The same box, drawn with paragraph borders and shading |
| PowerPoint | A paragraph that opens with its title in bold accent, in the full and the condensed deck |
| Markdown export | The `> [!KIND]` syntax, as written |
| Quarto export | A Quarto callout: `::: {.callout-warning title="Warning"}`; review is `.callout-note .review` |
| Plain text | The title on its own line, then the text |

CVs and cover letters keep their own look: a callout there is a quote that
opens with its title, without colours.

`docforge import` turns Quarto callouts into this syntax.
