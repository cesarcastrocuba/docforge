# Briefing (`briefing`)

A briefing gives a meeting one chapter at a time: the key takeaway, the first `items` decisions with their options, the first `items` pitfalls with their remedies and the first `items` review questions (default 3). Each line cites and links its section.

## Frontmatter

```yaml
---
title: "Identity Architecture: Briefing"
doc_type: "briefing"
study: "study.json"               # written by `handbookforge study`
chapters: [6]                     # default: every chapter
items: 3                          # decisions, pitfalls and questions per chapter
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
| 1 | Purpose | yes | Which meeting or decision the briefing serves and who reads it. |
| 2 | Briefing | yes | Generated from study.json by <!-- briefing -->. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- briefing -->` writes one part per chapter.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `briefing_study` | error | The study file is missing, unreadable or not `handbookforge.study/1` |
| `briefing_chapter_unknown` | error | A chapter in `chapters` is not in the study file |
| `briefing_edition` | error | `edition` differs from the study file's edition |
| `briefing_book_url` | error | `book_url` is not an `https://` address |
| `briefing_empty` | warning | None of the chosen chapters is in the study file |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type briefing   # scaffold workspace/briefing/<slug>/
uv run docforge build workspace/briefing/<slug>/       # Word and PDF
uv run docforge validate workspace/briefing/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/briefing/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/briefing/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
