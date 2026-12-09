# Architecture Design Proposal (`rfc`)

The `rfc` (Request for Comments) document type provides a structured framework for proposing, reviewing, and reaching engineering consensus on significant architectural changes before committing them into formal Architecture Decision Records (ADRs).

## Standards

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

## Frontmatter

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

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Summary | yes | High-level executive summary of the design proposal. |
| 2 | Motivation | yes | Problem statement and technical rationale for change. |
| 3 | Proposal and Detailed Design | yes | Detailed technical specification. Requirements MUST use uppercase keywords. |
| 4 | Alternatives Considered | yes | Other technical options evaluated and why they were not chosen. |
| 5 | Drawbacks and Risks | no | Trade-offs, limitations, and operational risks. |
| 6 | Migration and Rollout | no | Data migration strategy and progressive rollout plan. |
| 7 | Security and Privacy | no | Security architecture, access control, and privacy aspects. |
| 8 | Open Questions | no | Unresolved points and topics needing further discussion. |
| 9 | Decision Record | no | Outcome of the review process and associated ADR. |
| 10 | References | no | External specifications, related documents, and citations. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `rfc_accepted_without_adr` | error | An RFC with `status: accepted` MUST declare a `resulting_adr`. |
| `rfc_adr_unknown` | error | When declared, `resulting_adr` MUST reference an existing ADR in the project. |
| `rfc_review_closed` | warning | Warns when an RFC remains in `status: review` after `review_until` date has passed. |
| `rfc_keywords_lowercase` | warning | Warns when RFC requirement keywords (`must`, `should`, `may`) appear in lowercase in the Detailed Design section, violating RFC 8174. |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type rfc   # scaffold workspace/rfc/NNNN-<slug>/
uv run docforge build workspace/rfc/NNNN-<slug>/       # Word and PDF
uv run docforge validate workspace/rfc/NNNN-<slug>/    # structure, checks and evidence
uv run docforge lint workspace/rfc/NNNN-<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/rfc/NNNN-<slug>/     # an immutable version with checksums
```

ADR and RFC folders are numbered when they are scaffolded.
<!-- /generated -->
