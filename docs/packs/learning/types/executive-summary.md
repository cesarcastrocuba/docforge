# Executive Summary (`executive-summary`)

An executive summary gives a sponsor the whole book in one table: each chapter with the first sentence of its key takeaway, when to read it (its first When to Use item) and the decisions it frames. Leave `chapters` empty to cover the book.

## Frontmatter

```yaml
---
title: "Identity Architecture: Executive Summary"
doc_type: "executive-summary"
study: "study.json"               # written by `handbookforge study`
chapters: [6]                     # default: every chapter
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
| 1 | About the Book | yes | Which book and edition it summarizes, and for whom. |
| 2 | Chapter by Chapter | yes | Generated from study.json by <!-- executive-summary -->. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- executive-summary -->` writes the table, each chapter linked to the book's site.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `executive_summary_study` | error | The study file is missing, unreadable or not `handbookforge.study/1` |
| `executive_summary_chapter_unknown` | error | A chapter in `chapters` is not in the study file |
| `executive_summary_edition` | error | `edition` differs from the study file's edition |
| `executive_summary_book_url` | error | `book_url` is not an `https://` address |
| `executive_summary_empty` | warning | None of the chosen chapters is in the study file |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type executive-summary   # scaffold workspace/executive-summary/<slug>/
uv run docforge build workspace/executive-summary/<slug>/       # Word and PDF
uv run docforge validate workspace/executive-summary/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/executive-summary/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/executive-summary/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
