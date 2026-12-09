# Architecture Decision Record (`adr`)

ADRs record significant architectural choices made throughout a project's lifecycle.
They follow [MADR 4.0.0](https://adr.github.io/madr/), the current release of
Markdown Architectural Decision Records, with DocForge's `snake_case` frontmatter keys.

## Standards

<!-- generated: standards -->
The type follows:

- [MADR 4.0.0](https://adr.github.io/madr/)

Following them is alignment with their structure and vocabulary, not a certification.
<!-- /generated -->

## Frontmatter

```yaml
---
title: "Adopt PostgreSQL for Relational Storage"
doc_type: "adr"
adr_id: 1                                # Integer identifier (required)
status: "accepted"                       # proposed | accepted | rejected | deprecated | superseded (required)
date: "2026-11-22"                       # When the decision was last updated, YYYY-MM-DD (required)
decision_makers:                         # MADR decision-makers: everyone involved in the decision
  - "Jane Doe (Lead Architect)"
consulted:                               # Opinions sought, two-way communication
  - "John Smith (Security Lead)"
informed:                                # Kept up to date, one-way communication
  - "Platform Teams"
tags:                                    # Classification tags
  - "database"
supersedes: 2                            # Optional ID(s) of superseded ADR(s)
superseded_by: null                      # Optional ID(s) of superseding ADR(s); MADR's "superseded by ADR-NNNN"
language: "en"                           # en | es
---
```

`deciders`, the MADR 3 name, is still accepted as an alias of `decision_makers`.
The PDF header and the top of the Word document list the number, status, date, the
three groups of people and any superseding links.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Context and Problem Statement | yes | Context and problem in two or three sentences, or as a story; it may be a question. Make the scope of the decision explicit. |
| 2 | Decision Drivers | no | Forces behind the decision: a desired quality, a concern, a constraint. |
| 3 | Considered Options | yes | A list with the title of each option considered. |
| 4 | Decision Outcome | yes | Chosen option: "<title>", because <justification>. |
| 5 | Consequences | no | Inside the decision outcome: "Good, because…" and "Bad, because…". |
| 6 | Confirmation | no | Inside the decision outcome: how compliance will be confirmed (review, architecture test, fitness function). |
| 7 | Pros and Cons of the Options | no | Per option: "Good, because…", "Neutral, because…", "Bad, because…". |
| 8 | More Information | no | Evidence, team agreement, when to revisit the decision and links to related decisions. |

The sections must appear in this order; `validate` checks it.
<!-- /generated -->

Spanish drafts use the same structure with `Opción elegida: "<título>", porque …` and
`Bueno`, `Neutral`, `Malo, porque …`. The section order is checked (`section_order`).

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `adr_superseded_link` | error | If `status: superseded`, `superseded_by` must be specified. |
| `adr_option_chosen` | error | The text of the Decision Outcome, before its subsections, must name one of the options listed under Considered Options (list items, or one subheading per option in older records). |
| `section_order` | error | The MADR sections appear in the order above. |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type adr   # scaffold workspace/adr/NNNN-<slug>/
uv run docforge build workspace/adr/NNNN-<slug>/       # Word and PDF
uv run docforge validate workspace/adr/NNNN-<slug>/    # structure, checks and evidence
uv run docforge lint workspace/adr/NNNN-<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/adr/NNNN-<slug>/     # an immutable version with checksums
```

ADR and RFC folders are numbered when they are scaffolded.
<!-- /generated -->
