---
title: "Use PostgreSQL for Relational Data Persistence"
doc_type: "adr"
adr_id: 1
status: "accepted"
date: "2026-11-20"
decision_makers:
  - "Lead Architect"
  - "Principal Data Engineer"
consulted:
  - "Security Engineering Lead"
  - "Site Reliability Lead"
informed:
  - "Product Engineering Teams"
tags:
  - "database"
  - "persistence"
  - "sql"
language: "en"
---

# Context and Problem Statement {#sec-context}

The retail platform requires an ACID-compliant transactional persistence layer to store customer accounts, product catalogs, shopping baskets, and orders. The data model is inherently relational with strong foreign key integrity requirements and complex financial transaction semantics.

<!-- standards -->

# Decision Drivers {#sec-decision_drivers}

- Strong ACID compliance for payment and inventory transactions.
- Rich ecosystem of indexing options (B-Tree, GIN, GiST) and JSONB support for flexible product attributes.
- Mature cloud-managed hosting options with automated failover and point-in-time recovery.
- Open-source licensing with zero proprietary vendor lock-in.

# Considered Options {#sec-considered_options}

The following persistence technologies were evaluated:

- Option 1: PostgreSQL 16
- Option 2: MySQL 8.4
- Option 3: Managed NoSQL Document Store

# Decision Outcome {#sec-decision_outcome}

Chosen option: "Option 1: PostgreSQL 16", because it provides the strongest transactional guarantees, battle-tested MVCC concurrency, native JSONB support for dynamic catalogs, and extensive operational tooling across all major cloud providers.

### Consequences {#sec-consequences}

- Good, because consistency is guaranteed for all checkout, balance deduction, and order state transition workflows.
- Good, because native JSONB columns allow semi-structured metadata without sacrificing SQL query capabilities.
- Good, because there is a robust ecosystem of monitoring, connection pooling (PgBouncer), and continuous backup utilities.
- Bad, because horizontal write scaling requires manual sharding or specialized extensions compared to native distributed databases.
- Bad, because connection overhead requires diligent pool sizing and connection proxying under high peak traffic.

### Confirmation {#sec-confirmation}

Schema migrations are reviewed in the data platform design review. An architecture test in the service build fails when a service opens a connection to any relational engine other than the managed PostgreSQL 16 cluster.

# Pros and Cons of the Options {#sec-pros_and_cons}

Detailed trade-offs for each evaluated option:

### Option 1: PostgreSQL 16

Open-source relational database management system with advanced indexing, concurrency control (MVCC), and JSONB capabilities.

- Good, because of superior transactional consistency, rich type support, and extensions.
- Good, because JSONB indexes support performant querying of varied catalog schemas.
- Bad, because scaling write workloads across nodes requires architectural sharding.

### Option 2: MySQL 8.4

Widely used relational database with InnoDB storage engine and native replication support.

- Good, because of widespread developer familiarity and mature tooling.
- Bad, because JSON support and advanced indexing are less versatile than PostgreSQL.

### Option 3: Managed NoSQL Document Store

Schema-flexible distributed document database providing horizontal partitioning at the cost of cross-entity consistency.

- Good, because of turnkey horizontal scale and low latency for simple lookups.
- Bad, because multi-document ACID transactions introduce performance penalties and complexity.

# More Information {#sec-more_information}

- [PostgreSQL 16 Documentation](https://www.postgresql.org/docs/16/)
- [SAD Persistence Architecture](#)
