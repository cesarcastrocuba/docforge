# Data Architecture (`data-architecture`)

The `data-architecture` document type describes how an organisation or a system
manages its data: the domains and their owners, the entities, the flows between
systems, the quality rules, the security classification and the lifecycle.

## Standards

The type follows **DAMA-DMBOK, 2nd Edition (revised 2024)**, the Data Management
Body of Knowledge of DAMA International. DAMA defines eleven knowledge areas;
this type draws on eight of them:

- **Data governance**: the owners, stewards and decision rights the
  `data-ownership` table records.
- **Data architecture**: the domains and the conceptual model.
- **Data modelling and design**: the entity catalog and its relationships.
- **Data quality**: the quality dimensions and their measures.
- **Metadata**: the technical and business metadata that describes each entity.
- **Reference and master data**: the golden records and the small code lists.
- **Data security**: the classification levels and their controls.
- **Data integration and interoperability**: the interfaces between systems.

Three knowledge areas are out of scope in this version, and the document does not
pretend to cover them:

- **Data storage and operations**: database operations, technology management
  and the run of the stores themselves.
- **Data warehousing and business intelligence**: analytics stores, reporting
  models and BI delivery.
- **Document and content management**: unstructured content, records management
  and its lifecycle.

They are left out because this type describes an architecture, not the run of the
database estate, the delivery of analytics or a records management policy; each
belongs to its own document and its own audience.

Retention is not a separate knowledge area. DAMA treats the data lifecycle as
cross-cutting, with retention set by governance, security, and storage and
operations; the `retention` column records the period those areas agree for each
entity. The `owner`, `steward`, `system_of_record`, `retention` and
`quality_dimensions` columns therefore restate DAMA concepts rather than invent
new ones, and the type adds no score or maturity level of its own.

The classification levels `public`, `internal`, `confidential` and `restricted`
are a common four-level convention, not DAMA's names: DAMA-DMBOK describes
classification schemes under data security without fixing this list. The check
only enforces that an entity declares one of the four values.

DAMA-DMBOK defines the knowledge areas, not a document order, so the profile
checks that the required sections exist but not their order.

## Frontmatter

```yaml
---
title: "Data Architecture: Fictional Group"
doc_type: "data-architecture"
organisation: "Fictional Group"      # or "system", at least one
system: "Customer data platform"
version: "1.0.0"
status: "Review"
owner: "Data Architecture Office"
language: "en"
date: "2026-11-22"
data:
  entities: "data/entities.csv"
---
```

At least one of `organisation` and `system` is required, in the frontmatter model
rather than in a check: a data architecture without a subject cannot be read.
`date` is the standard document date field.

## Data file

### Entity data

`data.entities` is a CSV, YAML or JSON list with one row per entity:

| Column | Meaning |
| :--- | :--- |
| `entity` | Entity name, for example `Customer` |
| `domain` | Data domain that owns the entity |
| `owner` | Accountable business owner |
| `steward` | Team or person who maintains the data |
| `classification` | `public`, `internal`, `confidential` or `restricted` |
| `system_of_record` | The application that holds the authoritative copy |
| `retention` | Retention period, for example `7 years` |
| `quality_dimensions` | Dimensions measured for the entity, separated by `;` or `,` |

A completely blank row is skipped, so a trailing empty line in a spreadsheet
export is harmless. Any other row must name an `entity`: a header that says
`name` instead of `entity`, or a row with an owner and no entity, is a data
error (`data_catalog_unreadable`) rather than a silently dropped entity. The
generated tables are sorted by entity, so reordering rows in the data file does
not change the document.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Scope | yes | Which organisation or system the architecture covers, and what it leaves out. |
| 2 | Data Domains and Ownership | yes | Domains, owners and stewards; table generated from data.entities. |
| 3 | Conceptual Model | no | Entities, relationships and the catalog (governance, classification and lifecycle). |
| 4 | Data Flows and Lineage | no | Origin, transformations and destination, with a dataflow diagram. |
| 5 | Master and Reference Data | no | Which master and reference data exists and who governs it. |
| 6 | Data Quality | no | Quality dimensions, measures and thresholds (DAMA-DMBOK, quality). |
| 7 | Metadata | no | Technical and business metadata, and its catalog. |
| 8 | Security and Classification | no | Classification public, internal, confidential or restricted, and its controls. |
| 9 | Retention and Lifecycle | no | Retention periods, archiving and deletion (DAMA-DMBOK, lifecycle). |
| 10 | Integration and Interoperability | no | Interfaces, formats and contracts between systems. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

`Data Flows and Lineage` is drawn with a `dataflow` diagram: externals, processes
and data stores, with a label on every relation because it carries the data. See
DiagramForge's [generic pack](https://cesarcastrocuba.github.io/diagramforge/pack-generic.html) for the notation and its checks,
and [Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html) for the block in a draft. The scaffold writes a small valid diagram; replace it with the
real lineage.

The profile turns on cover page, document control, table of contents, numbered
captions, lists of figures and tables, and section numbering.

## Generated content

Two markers are replaced before every renderer and before validation:

- `<!-- data-catalog -->` becomes two tables, both sorted by entity. **Data
  entity catalog** (entity, domain, owner, steward) records governance; **Entity
  classification and lifecycle** (entity, classification, system of record,
  retention, quality dimensions) records security and lifecycle. Two tables keep
  every column wide enough in Word, whose table columns all take the same width:
  a single eight-column table broke labels in the middle of a word.
  Classification names are shown in the document language (`Restringido` in
  Spanish) while the data file keeps the declared values.
- `<!-- data-ownership -->` becomes one row per domain, in alphabetical order,
  with the number of entities, the owners and the stewards (both alphabetical),
  and a total row. Counts go through the data-binding `number` filter, so Spanish
  writes `1.000` and English `1,000`.

Both expansions are deterministic. Without a data file each marker becomes a
short note that names the expected columns, which lets a draft be written before
the inventory is complete.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `data_entity_without_owner` | error | An entity has no accountable owner |
| `data_unknown_classification` | error | `classification` is not `public`, `internal`, `confidential` or `restricted` |
| `data_catalog_unreadable` | error | The data file cannot be read as a list of rows, or a non-blank row has no `entity` |
| `data_restricted_without_retention` | warning | A restricted entity has no retention period |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type data-architecture   # scaffold workspace/data-architecture/<slug>/
uv run docforge build workspace/data-architecture/<slug>/       # Word and PDF
uv run docforge validate workspace/data-architecture/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/data-architecture/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/data-architecture/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
