---
title: "Distributed Transaction Idempotency Protocol"
doc_type: "rfc"
rfc_id: 1
status: "accepted"
authors:
  - "Dr. Elena Rostova (Lead Systems Architect)"
reviewers:
  - "Core Platform Architecture Board"
  - "Marcus Vance (Principal Reliability Engineer)"
created: "2026-11-20"
review_until: "2026-12-20"
resulting_adr: 1
language: "en"
---

# Summary {#sec-summary}

This RFC proposes a standardized idempotency and retry protocol across all distributed service boundaries within the Acme Retail Core platform. By introducing cryptographically random idempotency keys with distributed lock-lease semantics and dedicated deduplication storage, we guarantee strict at-most-once execution semantics for state-mutating HTTP API requests while maintaining sub-10ms overhead on cache hits.

<!-- standards -->

# Motivation {#sec-motivation}

Under peak retail campaign loads, client network timeouts and mobile connection retries trigger duplicate mutation operations on payment processing and order allocation services. While read requests are inherently idempotent, checkout submissions and wallet debits lack a unified deduplication layer. Service-level ad-hoc mechanisms have led to race conditions, partial order reservations, and inconsistent state across storage shards. Standardizing idempotency across all services eliminates distributed state anomalies and establishes deterministic retry behavior.

# Proposal and Detailed Design {#sec-proposal}

All mutating endpoints (HTTP POST and PATCH) MUST require an `Idempotency-Key` header containing a valid UUIDv4 or ULID string.

When a request arrives at the API Gateway:

1. The gateway MUST validate that the `Idempotency-Key` header conforms to the required format. If missing or malformed, the gateway MUST return an HTTP 400 Bad Request error.
2. The processing worker MUST attempt to acquire an atomic distributed lease in Redis cluster storage with a 60-second time-to-live (TTL).
3. If an existing entry is found with status `COMPLETED`, the service MUST immediately return the cached response payload, HTTP status code, and response headers without re-executing business logic.
4. If an existing entry is found with status `PENDING`, the worker SHOULD wait up to 1500 milliseconds for resolution before returning HTTP 409 Conflict with a `Retry-After: 2` header.
5. Upon successful request processing, the worker MUST persist the serialized response body and headers with an expiration TTL of 24 hours.

Clients MAY safely retry any failed or timed-out request using the identical `Idempotency-Key` without risking duplicate billing or redundant resource allocation.

# Alternatives Considered {#sec-alternatives_considered}

- **Natural Key Deduplication**: Deriving uniqueness from customer ID, order timestamp, and items hash. Discarded because legitimate back-to-back duplicate orders with identical parameters within the same minute would be mistakenly dropped.
- **Relational Unique Constraints Only**: Relying solely on database unique indexes at the storage layer. Discarded because database rollback penalties under high concurrency cause database thread starvation and provide no unified caching layer for immediate client replay.

# Drawbacks and Risks {#sec-drawbacks_and_risks}

- **Storage Capacity Overhead**: Retaining cached request responses for 24 hours requires approximately 14 GB of high-throughput in-memory cluster storage per 10 million transactions.
- **Clock Drift Sensitivity**: Distributed lease expiration assumes synchronized system clocks across worker nodes via NTP with max drift under 50ms.

# Migration and Rollout {#sec-migration_and_rollout}

Rollout follows a three-stage progressive release:
1. **Telemetry Mode (Week 1)**: Gateway logs incoming headers and traces duplicate attempts without blocking requests.
2. **Opt-in Enforcement (Week 2)**: Header validation enforced for payment services; other microservices continue accepting unkeyed mutations.
3. **Strict Enforcement (Week 4)**: All external POST and PATCH endpoints require valid idempotency keys.

# Security and Privacy {#sec-security_and_privacy}

The idempotency storage layer MUST NOT store sensitive authentication credentials or raw PCI-DSS cardholder data. Cached authorization headers MUST be redacted before serialization. All cache entries are tenant-isolated by prefixing keys with the authenticated tenant domain identifier.

# Open Questions {#sec-open_questions}

- Should the retention TTL be configurable per endpoint via route metadata, or should 24 hours remain the uniform platform standard? (Consensus reached: uniform 24h default with route override capability).

# Decision Record {#sec-decision_record}

The Architecture Review Board reviewed this RFC on 2026-11-22 and reached unanimous consensus to approve the proposal. The decision has been recorded as ADR-0001 (Adopt PostgreSQL and Distributed Idempotency Protocol).

# References {#sec-references}

- IETF Draft: The Idempotency-Key HTTP Header Field (`draft-ietf-httpapi-idempotency-key-04`).
- RFC 8174: Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words.
- RFC 7231: Hypertext Transfer Protocol (HTTP/1.1): Semantics and Content.
