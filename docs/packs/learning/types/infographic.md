# Infographic (`infographic`)

An infographic draws a chapter on one page with DiagramForge's `infographic` diagram pack: its numbered sections as `steps`, each linked to its section; its Key Takeaway split at the semicolons as a `cycle` (when it has three to eight clauses); its Decision & Trade-off questions as a short list, each linked to its section, and its first `decisions` of them (default none) as `compare` diagrams, one option per column with when to choose it and what follows. The document is a one-page A3 landscape poster: the steps run across the top on one row, the takeaway and the decisions sit side by side below, and hand-added figures (a `stats` band with `orientation: landscape`) go underneath. The figures are made once in HandbookForge (`handbookforge.infographic`) and stored in the study file as `chapters[].infographic`, so the book site's study page draws the same ones; this type adds the links to `book_url`. A study file written before HandbookForge 0.38.0 has no figures and gives a note asking to write it again. Every label quotes the book. A `pyramid`, `timeline` or `stats` diagram needs levels, dates or figures the study data does not hold as structure: add those as `diagram` blocks by hand, quoting the section they come from.

## Frontmatter

```yaml
---
title: "Identity Architecture at a Glance"
doc_type: "infographic"
study: "study.json"               # written by `handbookforge study`
chapters: [6]                     # default: every chapter
decisions: 1                      # Decision & Trade-off callouts drawn per chapter (0-6)
book: "Security Architecture Handbook"
edition: "1.1.0"                  # must match the study file
book_url: "https://cesarcastrocuba.github.io/handbook-security-architecture"
---
```

Required fields are `title` and `study`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | How to Read It | yes | Which chapter and edition it draws, and for whom. |
| 2 | The Chapter at a Glance | yes | Generated from study.json by <!-- infographic -->. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- infographic -->` writes one heading per chapter followed by its `diagram` blocks, numbered as figures. See [the infographic diagram pack](https://cesarcastrocuba.github.io/diagramforge/pack-infographic.html) for the six diagram types.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `infographic_study` | error | The study file is missing, unreadable or not `handbookforge.study/1` |
| `infographic_chapter_unknown` | error | A chapter in `chapters` is not in the study file |
| `infographic_edition` | error | `edition` differs from the study file's edition |
| `infographic_book_url` | error | `book_url` is not an `https://` address |
| `infographic_empty` | warning | None of the chosen chapters is in the study file |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type infographic   # scaffold workspace/infographic/<slug>/
uv run docforge build workspace/infographic/<slug>/       # Word and PDF
uv run docforge validate workspace/infographic/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/infographic/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/infographic/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
