# Domain Model (`domain-model`)

A domain model records the strategic and tactical design of a business domain as
**Domain-Driven Design** describes it: the subdomains (core, supporting and generic),
the bounded contexts, the **context map** of how their models relate, the
ubiquitous language of each context and the aggregates that protect its
invariants. Contexts, relationships, terms and aggregates live in data files, so
the tables and the context-map diagram are generated and checked against each
other.

The profile is long-document aware: cover page, document control, table of
contents, a list of tables, numbered sections and numbered captions come from the
long-document settings in `profiles/domain-model.yaml`.

## Standards

- Eric Evans, *Domain-Driven Design: Tackling Complexity in the Heart of Software*
  (2003): bounded contexts and the context map in part IV (chapter 14 names the
  relationship patterns), aggregates in part II.
- Vaughn Vernon, *Implementing Domain-Driven Design* (2013), chapters 2 and 3: the
  core, supporting and generic subdomain types and the context-map notation.
- [Bounded Context Canvas, version 5](https://github.com/ddd-crew/bounded-context-canvas)
  by the DDD Crew: the template for describing one context (purpose, strategic
  classification, domain roles, inbound and outbound communication, ubiquitous
  language, business decisions, assumptions, verification metrics and open
  questions).

The relationship patterns are Evans's: partnership, shared kernel,
customer-supplier, conformist, anticorruption layer, open host service, published
language and separate ways. Big ball of mud, from the same body of practice, marks
a legacy area. Their abbreviations (OHS, PL, ACL, CF, SK and the others) are
accepted in the data. Evans fixes no document order: the section order below goes
from the problem space to the solution space, which is DocForge's choice.

## Frontmatter

```yaml
---
title: "Domain Model: Larkspur Outfitters Checkout"
doc_type: "domain-model"
domain: "Online retail checkout"
version: "1.0.0"
status: "Proposed"
owner: "Software Architecture Team"
language: "en"
date: "2026-12-08"
data:
  contexts: "data/contexts.yaml"
  relationships: "data/relationships.yaml"
  terms: "data/terms.yaml"
  aggregates: "data/aggregates.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `domain` | Business domain the model covers |
| `version`, `status`, `owner` | Version, state and accountable architect or team |
| `data.contexts` | Bounded contexts: `id`, `name`, `type` (`core`, `supporting` or `generic`), `team`, `responsibility`, and the optional canvas columns below |
| `data.relationships` | `upstream`, `downstream`, `pattern` (one or more, comma separated), `notes` |
| `data.terms` | Ubiquitous language: `term`, `context`, `definition` |
| `data.aggregates` | `id`, `context`, `name`, `root`, `invariants` and `events` (lists, or text separated by `;` or `,`) |

The canvas columns of `data.contexts` are all optional: `purpose` (defaults to
`responsibility`), `business_model` (`revenue`, `engagement` or `compliance`: the
canvas's revenue generator, engagement creator and compliance enforcer),
`evolution` (`genesis`, `custom-built`, `product` or `commodity`), `roles`,
`inbound`, `outbound`, `decisions`, `assumptions`, `metrics` and `questions`
(lists, or text separated by `;` or `,`). The canvas's ubiquitous language row is
filled from the terms of `data.terms` for that context.

Every data file is optional; a marker whose file is not declared becomes a short
note that names the columns it needs.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Domain Overview | yes | The business domain, its goals and the subdomains it splits into: core, supporting and generic. |
| 2 | Bounded Contexts | yes | One row per context with its type, team and responsibility; generated from data.contexts. |
| 3 | Context Map | yes | The context-map diagram and the relationship patterns between contexts (Evans, chapter 14). |
| 4 | Bounded Context Canvases | no | One Bounded Context Canvas (DDD Crew, v5) per context: purpose, strategic classification, roles, communication, decisions and metrics. |
| 5 | Ubiquitous Language | no | The terms of each context and what they mean inside it. |
| 6 | Aggregates | no | The consistency boundaries: root, invariants and the domain events they publish. |
| 7 | Design Decisions | no | Why the boundaries fall where they do, with links to the ADRs. |
| 8 | Open Questions | no | Boundaries or terms still under discussion and who decides them. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

### The context map

`<!-- context-map -->` becomes a `context-map` diagram (see
DiagramForge's [Context maps](https://cesarcastrocuba.github.io/diagramforge/pack-architecture.html#context-maps)) with the id
`fig-context-map`. Each context is a box coloured by its subdomain type; each
relationship is a line from the upstream to the downstream context, labelled with
the pattern on each side, such as `U: OHS, PL / D: ACL`. Partnership, shared
kernel and separate ways are symmetric and are drawn without an arrow.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `domain_data` | error | A declared data file is missing or is not a list of rows |
| `domain_context_id_missing` | error | A context row has no `id` |
| `domain_context_duplicate` | error | Two contexts share an id (compared without case) |
| `domain_context_type_invalid` | error | A context type is not `core`, `supporting` or `generic` |
| `domain_context_responsibility_missing` | warning | A context does not state its responsibility |
| `domain_core_missing` | warning | No context is typed `core` |
| `domain_business_model_invalid` | warning | `business_model` is not one of the canvas values |
| `domain_evolution_invalid` | warning | `evolution` is not one of the canvas values |
| `domain_core_commodity` | warning | A core context is classified as a commodity |
| `domain_context_isolated` | warning | A context has no relationship while the model has more than one context |
| `domain_relationship_incomplete` | error | A relationship has no upstream or no downstream |
| `domain_context_unknown` | error | A relationship, term or aggregate names a context that is not declared |
| `domain_relationship_self` | error | A context is related to itself |
| `domain_relationship_duplicate` | error | The same upstream and downstream pair appears in two rows |
| `domain_pattern_missing` | error | A relationship names no pattern |
| `domain_pattern_invalid` | error | A pattern is not one of Evans's patterns or their abbreviations |
| `domain_pattern_conflict` | warning | A relationship is both conformist and an anticorruption layer, or mixes a symmetric pattern with an upstream/downstream one |
| `domain_term_incomplete` | error | A glossary row has no term or no definition |
| `domain_term_duplicate` | error | A term is defined twice in the same context |
| `domain_aggregate_duplicate` | error | Two aggregates share an id |
| `domain_aggregate_context_missing` | error | An aggregate names no context |
| `domain_aggregate_root_missing` | error | An aggregate names no root entity |
| `domain_aggregate_invariants_missing` | warning | An aggregate states no invariant |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type domain-model   # scaffold workspace/domain-model/<slug>/
uv run docforge build workspace/domain-model/<slug>/       # Word and PDF
uv run docforge validate workspace/domain-model/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/domain-model/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/domain-model/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
