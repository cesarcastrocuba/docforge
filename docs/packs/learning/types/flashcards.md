# Flashcards (`flashcards`)

Review cards for a book's chapters. The cards come ready in the book's study data
(`handbookforge study`, made by `handbookforge.practice`), so the book's site and this document show
the same ones. Three kinds of card come from the edition's own words:

- `terms`: the glossary term on the front, its meaning on the back.
- `pitfalls`: a Common Pitfall's name on the front, its remedy (the callout's last sentence) on
  the back.
- `decisions`: a Decision & Trade-off question on the front, its options and when to choose each
  on the back.

Each card cites the section it comes from, linked to the book's site when `book_url` is set.

## Frontmatter

```yaml
---
title: "Identity Architecture: Flashcards"
doc_type: "flashcards"
study: "study.json"               # written by `handbookforge study`
chapters: [6]                     # default: every chapter
cards: [terms, pitfalls, decisions]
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
| 1 | How to Use Them | yes | Who they are for, which edition they quote and how to review them. |
| 2 | Cards | yes | Generated from study.json by <!-- flashcards -->. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- flashcards -->` writes one table per chapter: kind, front, back and section.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `flashcards_study` | error | The study file is missing, unreadable or not `handbookforge.study/1` |
| `flashcards_chapter_unknown` | error | A chapter in `chapters` is not in the study file |
| `flashcards_edition` | error | `edition` differs from the study file's edition |
| `flashcards_book_url` | error | `book_url` is not an `https://` address |
| `flashcards_empty` | warning | The chosen chapters and kinds give no card |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type flashcards   # scaffold workspace/flashcards/<slug>/
uv run docforge build workspace/flashcards/<slug>/       # Word and PDF
uv run docforge validate workspace/flashcards/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/flashcards/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/flashcards/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
