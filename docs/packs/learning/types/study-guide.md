# Study Guide (`study-guide`)

A study guide gathers a book's chapters on a few pages each: when to use the chapter, its key takeaway, its outline (linked to the book), the terms it defines, its pitfalls with their remedies, its decisions with their options and its review checklist. Every line quotes the edition; nothing is paraphrased.

## Frontmatter

```yaml
---
title: "Identity Architecture: Study Guide"
doc_type: "study-guide"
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
| 1 | How to Use This Guide | yes | Who it is for, which chapters it covers and how to study them. |
| 2 | Chapters | yes | Generated from study.json by <!-- study-guide -->. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- study-guide -->` writes one part per chapter, each with the lists and tables above.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `study_guide_study` | error | The study file is missing, unreadable or not `handbookforge.study/1` |
| `study_guide_chapter_unknown` | error | A chapter in `chapters` is not in the study file |
| `study_guide_edition` | error | `edition` differs from the study file's edition |
| `study_guide_book_url` | error | `book_url` is not an `https://` address |
| `study_guide_empty` | warning | None of the chosen chapters is in the study file |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type study-guide   # scaffold workspace/study-guide/<slug>/
uv run docforge build workspace/study-guide/<slug>/       # Word and PDF
uv run docforge validate workspace/study-guide/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/study-guide/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/study-guide/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
