# Architecture Principles (`principles`)

An architecture principles document states the rules that govern design
decisions, in the form **TOGAF** defines for an architecture principle: a short
name, the statement, the rationale and the implications. The principles are
grouped by the four architecture domains: business, data, application and
technology. Standards and guidelines make the principles testable, and an
exceptions process keeps a documented waiver from becoming a silent precedent.

The profile is long-document aware: cover page, document control, table of
contents, numbered section headings and numbered captions come from the
long-document settings in `profiles/principles.yaml`. No custom layout code is
involved.

## Standards

<!-- generated: standards -->
The type follows:

- [TOGAF Standard, 10th Edition, architecture principles](https://www.opengroup.org/togaf)

Following them is alignment with their structure and vocabulary, not a certification.
<!-- /generated -->

## Frontmatter

```yaml
---
title: "Architecture Principles: Lumen Grid Customer Platform"
doc_type: "principles"
scope: "Lumen Grid customer data platform programme, 2026 to 2028"
owner: "Architecture Review Board"
language: "en"
date: "2026-11-22"
data:
  principles: "data/principles.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `scope` | Business, programme or portfolio the principles govern |
| `owner` | Body accountable for the principles |
| `data.principles` | Optional YAML or CSV file with the principles (see below) |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Purpose and Scope | yes | Which decisions the principles govern and which organisation they apply to. |
| 2 | Principles | yes | One H2 per principle with its four H3 headings: statement, rationale, implications and status. |
| 3 | Standards and Guidelines | no | Mandatory and recommended standards and where each applies. |
| 4 | Exceptions and Waivers Process | no | Who requests, reviews, approves and expires a waiver. |
| 5 | Governance and Review | no | Owners, review cadence and retirement criteria. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

### Generated principles

Declare the data file in the frontmatter and place `<!-- principles -->` under
the Principles section. Each row becomes one H2 section with the four H3
headings, localized in Spanish and English.

```yaml
- id: "P-01"
  name: "Build once for the whole programme"
  domain: "business"          # business | data | application | technology
  statement: "A capability needed by two teams is delivered once."
  rationale: "Four teams solving one problem produce four support burdens."
  implications: "Teams fund the shared service and accept its roadmap."
  status: "Approved"
```

Rows are ordered by domain in the TOGAF order — business, data, application,
technology — and keep their authored order inside each domain. The output is
deterministic. A row missing `statement`, `rationale` or `implications` renders
an empty heading, which `principle_incomplete` reports as an error. When the data
file declares no principles, the marker becomes a short localized note instead of
an empty section.

## The principle template

Each principle is a level-2 heading with the name, followed by four level-3
headings. TOGAF's name is the heading itself, so it is not repeated inside the
body:

```markdown

### P-01 · Build once for the whole programme

**Domain:** Business

#### Statement

A capability needed by two programme teams is delivered once as a shared service.

#### Rationale

Four teams solving the same problem produce four support burdens.

#### Implications

Teams fund a shared service before their own delivery.

#### Status

Approved
```

`Status` is the fourth H3 heading. The `Domain:` line carries the TOGAF domain so
the four domain groups stay visible even when principles are generated.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `principle_incomplete` | error | A principle H2 lacks a non-empty statement, rationale or implications H3 |
| `principle_duplicate` | error | Two principles share an id or a name |
| `principle_domain_invalid` | warning | `Domain:` is outside business, data, application and technology |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type principles   # scaffold workspace/principles/<slug>/
uv run docforge build workspace/principles/<slug>/       # Word and PDF
uv run docforge validate workspace/principles/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/principles/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/principles/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
