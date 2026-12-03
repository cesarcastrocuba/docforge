---
title: "Data Architecture: Bright Harbour Logistics"
subtitle: "Customer, shipment and finance data across the transport platform"
doc_type: "data-architecture"
organisation: "Bright Harbour Logistics"
system: "Transport and customer data platform"
version: "1.0.0"
status: "Review"
owner: "Data Architecture Office"
language: "en"
date: "2026-11-22"
data:
  entities: "data/entities.csv"
document_control:
  version: "1.0.0"
  status: "Review"
  owner: "Data Architecture Office"
  reviewers:
    - "Data Governance Council"
    - "Chief Information Security Officer"
  approvers:
    - "Chief Data Officer"
  history:
    - version: "0.9.0"
      date: "2026-10-20"
      author: "Data Architecture Office"
      changes: "Entity inventory and domain ownership"
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Data Architecture Office"
      changes: "Lineage, quality measures and retention model"
contact:
  name: "Bright Harbour Logistics"
  email: "data.architecture@example.com"
  location: "Rotterdam, Netherlands"
---

# Scope {#sec-scope}

This architecture covers the customer, shipment and finance data of Bright Harbour Logistics,
a fictitious freight forwarder. It follows eight of the eleven knowledge areas of DAMA-DMBOK,
2nd Edition (revised 2024): governance, architecture, modelling, quality, metadata, reference
and master data, security, and integration and interoperability.

Data storage and operations, data warehousing and business intelligence, and document and
content management are out of scope. Operational telemetry from vehicles, the workshop
scheduling system of the maintenance division and the HR records of the shared services
agreement remain outside this version.

<!-- standards -->

# Data Domains and Ownership {#sec-data_domains_and_ownership}

The data estate is organised into five domains. Each domain has an accountable owner in the
business and a steward in the team that runs the system of record. The table is generated from
`data/entities.csv`, so it cannot drift from the entity catalog.

<!-- data-ownership -->

Ownership means accountability for the definition and the quality of the data, not for the
application that stores it. A domain owner signs off changes to the entities of the domain
before they reach production.

# Conceptual Model {#sec-conceptual_model}

The conceptual model identifies the entities the business talks about, independent of any
schema. Customers place shipments, carriers move them, and finance bills them. The first table
records the domain, owner and steward of each entity; the second its classification, system of
record, retention period and quality dimensions.

<!-- data-catalog -->

# Data Flows and Lineage {#sec-data_flows_and_lineage}

Customer records arrive from the CRM suite and shipment records from the transport management
system. The ingestion process stages both, the match-and-cleanse step resolves them into golden
records, and the result lands in the master data store and the warehouse.

```diagram
type: dataflow
id: fig-lineage
orientation: portrait
title: Customer and shipment data lineage
elements:
  - {id: crm, kind: external, label: CRM suite, at: [0, 0]}
  - {id: tms, kind: external, label: Transport system, at: [1, 0]}
  - {id: ingest, kind: process, label: 1. Ingest, at: [0, 1]}
  - {id: cleanse, kind: process, label: 2. Match and cleanse, at: [1, 1]}
  - {id: master, kind: store, label: D1 Master data, at: [0, 2]}
  - {id: warehouse, kind: store, label: D2 Warehouse, at: [1, 2]}
relations:
  - {from: crm, to: ingest, label: customer records}
  - {from: tms, to: ingest, label: shipment records}
  - {from: ingest, to: cleanse, label: staged rows}
  - {from: cleanse, to: master, label: golden records}
  - {from: cleanse, to: warehouse, label: curated facts}
```

Lineage is recorded at entity level: the catalog names the system of record, and this diagram
names the two stores that receive the curated copy. Column-level lineage lives in the data
platform metadata catalog and is not repeated here.

# Master and Reference Data {#sec-master_and_reference_data}

Customer and carrier are master data: one golden record per real-world party, owned by the
domain owner and maintained through a match-and-merge process. Country, currency, incoterm and
unit of measure are reference data, published as small code lists with an effective date.

Master data is written only by the match-and-cleanse process. Operational systems read it
through the master data service and keep a local copy for no longer than one day.

# Data Quality {#sec-data_quality}

Quality is measured on the dimensions the catalog declares for each entity: accuracy,
completeness, timeliness and uniqueness. Each dimension has one measure and one threshold:

| Dimension | Measure | Threshold |
| :--- | :--- | :--- |
| Accuracy | Addresses validated against the postal reference | 98% |
| Completeness | Shipments with a carrier and a delivery window | 99.5% |
| Timeliness | Shipment events loaded within 15 minutes | 95% |
| Uniqueness | Duplicate customer records after matching | below 0.5% |

: Data quality measures and thresholds {#tbl-data-quality}

A breach opens a data quality incident with the domain steward. The incident is closed when
the measure returns above its threshold for two consecutive weeks.

# Metadata {#sec-metadata}

Two kinds of metadata are maintained. Technical metadata (schemas, owners, lineage and
freshness) is collected automatically from the platform. Business metadata (definitions,
synonyms, quality rules and classification) is curated by the data governance council and
published in the same catalog as the entities in @tbl-data-catalog.

# Security and Classification {#sec-security_and_classification}

Every entity carries one DAMA classification:

| Classification | Meaning | Controls |
| :--- | :--- | :--- |
| Public | May be published | Integrity controls only |
| Internal | Staff and partners | Authentication, audit log |
| Confidential | Need to know | Encryption at rest, row-level access |
| Restricted | Legal or contractual limit | Encryption, field masking, named access list |

: Classification levels and their controls {#tbl-data-classification-levels}

Restricted entities are the customer address and the payment record. Both are masked outside
the systems that need the full value, and access is granted by name through the access review.

# Retention and Lifecycle {#sec-retention_and_lifecycle}

Retention follows the legal and contractual obligations of the freight business: seven years
for customer and invoice records, ten years for payment and shipment records, and the life of
the relationship plus two years for the carrier master.

Deletion is a governed process, not a database job. A retention expiry creates a deletion
request that the domain owner approves, and the platform records the deletion in the audit log.
A restricted entity without a retention period is reported by `docforge validate`, because the
group cannot prove compliance without it.

# Integration and Interoperability {#sec-integration_and_interoperability}

Operational systems integrate through the master data service for reads and through events for
changes. The warehouse receives curated facts in the open table format, so analytics does not
depend on a proprietary driver.

Two interfaces carry restricted data: the payment file exchange with the bank and the address
validation call to the postal provider. Both use mutual TLS, a fixed partner certificate and a
payload signature, and both are recorded in the interface specification pack.
