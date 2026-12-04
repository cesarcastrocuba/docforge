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

| Section | Required | Content |
| --- | --- | --- |
| Purpose and scope | yes | Which decisions the principles govern and where they apply |
| Principles | yes | One H2 per principle, or `<!-- principles -->` generated from data |
| Standards and guidelines | no | Mandatory and recommended standards and their scope |
| Exceptions and waivers process | no | Who requests, reviews, approves and expires a waiver |
| Governance and review | no | Owners, review cadence and retirement criteria |

## The principle template

Each principle is a level-2 heading with the name, followed by four level-3
headings. TOGAF's name is the heading itself, so it is not repeated inside the
body:

```markdown
## P-01 · Build once for the whole programme

**Domain:** Business

### Statement

A capability needed by two programme teams is delivered once as a shared service.

### Rationale

Four teams solving the same problem produce four support burdens.

### Implications

Teams fund a shared service before their own delivery.

### Status

Approved
```

`Status` is the fourth H3 heading. The `Domain:` line carries the TOGAF domain so
the four domain groups stay visible even when principles are generated.

## Generated principles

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

## Checks

| Code | Level | When |
| --- | --- | --- |
| `principle_incomplete` | error | A principle H2 lacks a non-empty statement, rationale or implications H3 |
| `principle_duplicate` | error | Two principles share an id or a name |
| `principle_domain_invalid` | warning | `Domain:` is outside business, data, application and technology |

The checks read the rendered Markdown, so they cover both hand-written principles
and principles generated from data. The id is the leading token of the H2, such
as `P-01` in `## P-01 · Name`; a heading without an id is identified by its name.

## Usage

```bash
uv run docforge new platform-principles --type principles --lang en
uv run docforge build workspace/principles/platform-principles/
uv run docforge validate workspace/principles/platform-principles/
```

The scaffold writes every section and one complete principle with the four H3
headings. A fictitious, buildable example lives in
[`examples/architecture/principles/`](../../../../examples/architecture/principles/draft.md).
