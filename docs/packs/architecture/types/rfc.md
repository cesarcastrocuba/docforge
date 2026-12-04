# Architecture Design Proposal (`rfc`)

The `rfc` (Request for Comments) document type provides a structured framework for proposing, reviewing, and reaching engineering consensus on significant architectural changes before committing them into formal Architecture Decision Records (ADRs).

## Standards and Citations

The `rfc` type adheres to established industry standards:

1. **IETF RFC Publication Process**: Structured technical proposal style following [IETF RFC Structure Guidelines](https://www.ietf.org/standards/rfcs/) and RFC format traditions.
2. **PEP 1 Proposal Lifecycle**: State machine transitions derived from [Python Enhancement Proposal (PEP) 1](https://peps.python.org/pep-0001/):
   - `draft`: Initial drafting in progress by authors.
   - `review`: Open for technical comments and architectural review.
   - `accepted`: Consensus reached; links to an implementation `resulting_adr`.
   - `rejected`: Consensus against adoption; rationale documented.
   - `withdrawn`: Author voluntarily retracted the proposal.
   - `superseded`: Replaced by a subsequent RFC.
3. **RFC 2119 & RFC 8174 Requirement Keywords**: Conformance to [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) ("Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words"). Requirement levels MUST be written in ALL-CAPS (`MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, `MAY`).

## Frontmatter Specification

```yaml
---
title: "Idempotency and Retry Protocol for Payment Gateways"
doc_type: "rfc"
rfc_id: 1                                # Integer identifier (required)
status: "review"                         # draft | review | accepted | rejected | withdrawn | superseded (required)
authors:                                 # List of authors (required)
  - "Carlos Mendoza (Principal Architect)"
reviewers:                               # Reviewers or review board
  - "Architecture Review Board"
  - "Payment Core Engineering"
created: "2026-11-22"                    # Creation date YYYY-MM-DD (required)
review_until: "2026-12-22"               # Review deadline date YYYY-MM-DD
resulting_adr: 1                         # Resulting ADR ID when accepted
supersedes: null                         # Prior RFC ID(s) superseded by this proposal
language: "en"                           # en | es
---
```

## Canonical Sections

The document skeleton enforces rigorous technical review:

1. **Summary** (`# Summary {#sec-summary}`, required): Executive overview of the proposed change, context, and expected impact.
2. **Motivation** (`# Motivation {#sec-motivation}`, required): Concrete business and technical drivers explaining why the change is necessary.
3. **Proposal and Detailed Design** (`# Proposal and Detailed Design {#sec-proposal}`, required): Exact technical specification, protocol flows, and architectural models. Requirements MUST use uppercase keywords.
4. **Alternatives Considered** (`# Alternatives Considered {#sec-alternatives_considered}`, required): Competing technical designs evaluated and reasons for rejection.
5. **Drawbacks and Risks** (`# Drawbacks and Risks {#sec-drawbacks_and_risks}`, optional): Added complexity, performance trade-offs, and operational liabilities.
6. **Migration and Rollout** (`# Migration and Rollout {#sec-migration_and_rollout}`, optional): Phased deployment, database migration, backward compatibility, and rollback strategy.
7. **Security and Privacy** (`# Security and Privacy {#sec-security_and_privacy}`, optional): Threat boundaries, authentication, authorization, and data privacy impact.
8. **Open Questions** (`# Open Questions {#sec-open_questions}`, optional): Unresolved points under discussion during the review period.
9. **Decision Record** (`# Decision Record {#sec-decision_record}`, optional): Final review consensus and link to the resulting ADR.
10. **References** (`# References {#sec-references}`, optional): Citations to official standards, RFCs, and external documentation.

## Validation Gates and Quality Checks

The RFC validator enforces strict quality controls:

- `rfc_accepted_without_adr` (**error**): An RFC with `status: accepted` MUST declare a `resulting_adr`.
- `rfc_adr_unknown` (**error**): When declared, `resulting_adr` MUST reference an existing ADR in the project.
- `rfc_review_closed` (**warning**): Warns when an RFC remains in `status: review` after `review_until` date has passed.
- `rfc_keywords_lowercase` (**warning**): Warns when RFC requirement keywords (`must`, `should`, `may`) appear in lowercase in the Detailed Design section, violating RFC 8174.

## CLI Usage

### 1. Scaffold an RFC

```bash
uv run docforge new payment-idempotency --type rfc --lang en
```

### 2. Compile to PDF and DOCX

```bash
uv run docforge build workspace/rfc/0001-payment-idempotency/
```

### 3. Validate Conformance

```bash
uv run docforge validate workspace/rfc/0001-payment-idempotency/
```
