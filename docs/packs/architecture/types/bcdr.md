# Business Continuity and Disaster Recovery Plan (`bcdr`)

The `bcdr` document type records how an organisation or a system keeps its
services running through a disruption, and how it recovers them. It holds the
business impact analysis, the continuity strategies, the recovery procedures and
the exercise record, and generates the impact and exercise tables from one data
file.

## Standard

The type follows two published standards for the plan itself:

- **ISO 22301:2019**, *Security and resilience — Business continuity management
  systems — Requirements*, from [ISO](https://www.iso.org/standard/75106.html).
  It supplies the scope, the risk assessment, the continuity strategies, the
  recovery procedures, the exercising and the maintenance and review cycle.
- **ISO/TS 22317:2021**, *Security and resilience — Business continuity
  management systems — Guidelines for business impact analysis*, from
  [ISO](https://www.iso.org/standard/79073.html). It supplies the business impact
  analysis: prioritised activities, products and services, and the maximum
  tolerable period of disruption (MTPD), the recovery time objective (RTO) and
  the recovery point objective (RPO).

ISO/TS 22317 speaks of *prioritised* activities, products and services; it does
not define a tier scheme. `tier` is DocForge's label for that priority, so the
impact analysis can sort services by criticality and the narrative can say what
a tier means for the organisation.

The four continuity strategies (`backup-restore`, `pilot-light`, `warm-standby`,
`multi-site`) are **not** ISO vocabulary. They follow the AWS disaster recovery
guidance in
[Disaster Recovery Options in the Cloud](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html),
which names the four recovery site approaches, so the analysis can compare cost
and recovery speed without a free-text field. The document does not invent a
maturity score or a second risk scale.

ISO 22301 requires the content of a plan but does not fix a mandatory sequence
for these headings, so the profile declares a recommended order with
`section_order: loose`. The content the standard requires is marked required.

## Frontmatter

```yaml
---
title: "Business Continuity and Disaster Recovery Plan: Water Services"
doc_type: "bcdr"
organisation: "Fictional Water Services"   # or `system`
version: "2.1.0"
status: "Approved"
owner: "Business Continuity Manager"
review_date: "2026-11-02"                   # YYYY-MM-DD
language: "en"
date: "2026-11-22"
data:
  services: "data/services.csv"             # the impact analysis
---
```

One of `organisation` or `system` is required; declaring both is allowed. Neither
is a profile requirement, because the profile cannot express an "or" and the
fields model enforces it instead. `review_date` is an ISO date, quoted or
unquoted in YAML, and anchors the twelve-month exercise check.

## Services

`data.services` is a CSV, YAML or JSON list of rows:

| Column | Meaning |
| :--- | :--- |
| `service` | Service name; dependencies use it |
| `tier` | Criticality tier, for example `1`, `2`, `3` |
| `mtpd` | Maximum tolerable period of disruption |
| `rto` | Recovery time objective |
| `rpo` | Recovery point objective |
| `strategy` | `backup-restore`, `pilot-light`, `warm-standby` or `multi-site` |
| `depends_on` | One service name, or several separated by commas or semicolons |
| `last_test` | Date of the last continuity exercise, `YYYY-MM-DD` |
| `test_result` | `pass`, `partial` or `fail` |

Durations read `30m`, `4h`, `2d`, and also `90s`, `1w` and fractional values such
as `1,5h`. They are compared in minutes and shown in a compact token whose number
follows the document language (`1,5h` in Spanish, `1.5h` in English), so a reader
never has to convert between `4 hours` and `240 minutes`. An unreadable duration
is `bcdr_data`, not a silently ignored row. A YAML data file may hold `last_test`
as an unquoted date, which the type accepts.

Service names are the key: `depends_on` and the tables match them without regard
to case. A repeated service name is `bcdr_data`, because dependencies would be
ambiguous. The strategy and the test result accept the usual spelling variants
(`backup`, `pilot_light`, `multi_site`) and are normalised. Numeric tiers sort as
numbers, so tier 2 comes before tier 10.

## Sections

The profile declares the sections in order and checks the required ones:

1. Scope and Context (required)
2. Business Impact Analysis (required, contains `<!-- bcdr-bia -->`)
3. Risk Assessment (required)
4. Continuity Strategies (required)
5. Recovery Procedures (required)
6. Roles and Communication (required)
7. Exercising and Testing (required, contains `<!-- bcdr-tests -->`)
8. Maintenance and Review

The markers are replaced, before rendering and validation, with:

- a **business impact analysis** table: service, tier, MTPD, RTO, RPO and
  continuity strategy, sorted by tier and then name;
- a **continuity exercise record**: the last test date and result per service.

Tier, strategy and result are localised (`Nivel 1`, `Standby cálido`,
`Superada`). The tables carry caption ids (`tbl-bcdr-bia`, `tbl-bcdr-tests`) and
appear in the list of tables. The profile uses the long-document settings from
the core: cover, document control, TOC, numbered captions and section numbering.

## Checks

| Code | Level | When |
| :--- | :--- | :--- |
| `bcdr_rto_exceeds_mtpd` | error | A service's RTO is longer than its MTPD, so recovery always breaches the impact limit |
| `bcdr_unknown_dependency` | error | `depends_on` names a service that the file does not declare |
| `bcdr_dependency_slower` | warning | A service depends on one with a longer RTO |
| `bcdr_untested` | warning | A service has no recorded test, or its last test is more than twelve months before `review_date` |
| `bcdr_strategy_invalid` | error | `strategy` is not one of the four continuity strategies |
| `bcdr_test_result_invalid` | error | `test_result` is not `pass`, `partial` or `fail` |
| `bcdr_data` | error | A row is malformed: no service name, a repeated name, an unreadable duration or date, or not a list of rows |

An RTO equal to the MTPD is accepted: it still meets the limit. A missing MTPD or
RTO is not compared, and a missing dependency RTO cannot trigger
`bcdr_dependency_slower`. The twelve-month
window is counted in calendar months back from `review_date`, and a test exactly
twelve months old is still accepted. Without a `review_date`, only a missing test
warns, so validation stays deterministic.

## Example

[`examples/architecture/bcdr/`](../../../../examples/architecture/bcdr/draft.md) is a
fictitious water utility with eight services across three tiers, all four
continuity strategies and a failed exercise with a corrective action. Build and
validate it with:

```bash
uv run docforge build examples/architecture/bcdr/
uv run docforge validate examples/architecture/bcdr/
```

## Scaffold

```bash
uv run docforge new water-continuity --type bcdr --lang en
```

`docforge new` writes `workspace/bcdr/water-continuity/draft.md` with every
section, both markers and a review date of today. It validates with warnings for
the empty sections until the service file and the prose are added.
