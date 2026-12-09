# Technology Standards (`tech-standards`)

A technology standards document is the enterprise's catalogue of approved standards: what new
systems must use, what may be piloted and what is on its way out. It follows the **TOGAF
Standards Information Base**: each standard has a **class** (legal and regulatory obligation,
industry standard or organizational standard), a **lifecycle stage** (proposed, provisional or
trial, standard or active, phasing out or deprecated, retired or obsolete) and an **architecture
domain**, and is reviewed periodically. The standards live in one data file; the summary, a
catalogue per domain and the phase-out table are generated from it.

## Standards

- *The TOGAF Standard*, 10th Edition (The Open Group, 2022), Architecture Repository, Standards
  Information Base; described in
  [TOGAF 9.1, chapter 41.4](https://pubs.opengroup.org/architecture/togaf91-doc/m/chap41.html):
  - a provisional (trial) standard is used only under pilot conditions;
  - a phasing-out (deprecated) standard may be reused but not deployed anew;
  - a retired (obsolete) standard changes only as part of a decommissioning plan;
  - a change of status is assessed for its impact on the landscape.

Product names in a catalogue are examples of what it governs; DocForge stays vendor-neutral.

## Frontmatter

```yaml
---
title: "Technology Standards: Larkspur Outfitters"
doc_type: "tech-standards"
scope: "All digital channels and back-office systems"
review_date: "2027-06-30"
data:
  standards: "data/standards.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `scope` | Enterprise or segment the standards apply to |
| `review_date` | Next review of the whole catalogue |
| `version`, `status`, `owner` | Version, state and accountable board |
| `data.standards` | CSV, YAML or spreadsheet with the columns below |

| Column | Meaning |
| --- | --- |
| `id`, `name`, `version` | The standard and the version that is approved |
| `domain` | `business`, `data`, `application` or `technology` |
| `category` | Area within the domain, such as relational database |
| `class` | `legal`, `industry` or `organizational` |
| `status` | `proposed`, `trial`, `active`, `deprecated` or `obsolete` (TOGAF's names are accepted too) |
| `owner` | Who keeps the standard current |
| `review` | Next review date, `YYYY-MM-DD` |
| `replaced_by` | Ids of the standards that replace a deprecated or obsolete one |
| `rationale` | Why it is phased out, or the pilot a trial standard is limited to |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Purpose and Scope | yes | What the catalogue governs, who must follow it and how exemptions are requested. |
| 2 | Standards Lifecycle | yes | The five stages (proposed, trial, active, deprecated, obsolete) and the summary by domain. |
| 3 | Standards Catalogue | yes | One table per architecture domain: category, standard, class, status and next review. |
| 4 | Phase-Out and Replacement | yes | Standards being phased out or retired, what replaces them and why. |
| 5 | Exemptions | no | Granted exemptions, their scope and expiry. |
| 6 | Governance and Review | no | Who proposes, approves and reviews standards, and how a change of status is assessed. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `std_data` | error | `data.standards` is missing or is not a list of rows |
| `std_name_missing` | error | A standard has no name |
| `std_domain_invalid` | error | The domain is not business, data, application or technology |
| `std_class_missing` | warning | No class |
| `std_class_invalid` | error | The class is not legal, industry or organizational |
| `std_status_invalid` | error | The status is not one of the five stages |
| `std_owner_missing` | warning | A trial or active standard has no owner |
| `std_review_invalid` | error | The review date is unreadable |
| `std_review_missing` | warning | A trial, active or deprecated standard has no review date |
| `std_review_overdue` | warning | The review date is before the document date |
| `std_replacement_missing` | warning | A deprecated standard names no replacement |
| `std_replacement_unused` | warning | A standard that is not retiring names a replacement |
| `std_replacement_retiring` | error | The replacement is itself deprecated or obsolete |
| `std_trial_unscoped` | warning | A trial standard does not state the pilot it is limited to |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type tech-standards   # scaffold workspace/tech-standards/<slug>/
uv run docforge build workspace/tech-standards/<slug>/       # Word and PDF
uv run docforge validate workspace/tech-standards/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/tech-standards/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/tech-standards/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
