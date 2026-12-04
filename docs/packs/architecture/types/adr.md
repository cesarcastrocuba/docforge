# Architecture Decision Record (`adr`)

ADRs record significant architectural choices made throughout a project's lifecycle.
They follow [MADR 4.0.0](https://adr.github.io/madr/), the current release of
Markdown Architectural Decision Records, with DocForge's `snake_case` frontmatter keys.

## Frontmatter Fields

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

## Sections (MADR 4.0.0, in this order)

- **Context and Problem Statement** (`# Context and Problem Statement {#sec-context}`, required)
- **Decision Drivers** (`# Decision Drivers {#sec-decision_drivers}`, optional)
- **Considered Options** (`# Considered Options {#sec-considered_options}`, required): a list of option titles
- **Decision Outcome** (`# Decision Outcome {#sec-decision_outcome}`, required): `Chosen option: "<title>", because <justification>.`
  - Consequences (`### Consequences {#sec-consequences}`, optional): `Good, because …` / `Bad, because …`
  - Confirmation (`### Confirmation {#sec-confirmation}`, optional): how compliance is checked, e.g. a review or an architecture test
- **Pros and Cons of the Options** (`# Pros and Cons of the Options {#sec-pros_and_cons}`, optional): one `###` per option with `Good`, `Neutral` and `Bad, because …` items
- **More Information** (`# More Information {#sec-more_information}`, optional): evidence, team agreement, when to revisit, related decisions

Spanish drafts use the same structure with `Opción elegida: "<título>", porque …` and
`Bueno`, `Neutral`, `Malo, porque …`. The section order is checked (`section_order`).

## Validation Gates

- `adr_superseded_link` (error): If `status: superseded`, `superseded_by` must be specified.
- `adr_option_chosen` (error): The text of the Decision Outcome, before its subsections, must name one of the options listed under Considered Options (list items, or one subheading per option in older records).
- `section_order` (error): The MADR sections appear in the order above.

---
