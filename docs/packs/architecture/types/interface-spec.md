# Interface Specifications (`interface-spec`)

An interface specification is an Interface Control Document for one interface
between a provider and its consumers. It follows **ISO/IEC/IEEE 29148**, which
places interface requirements inside the requirements specification and requires
them to be stated, verifiable and owned by both parties. The machine-readable
contract is an **OpenAPI 3.1** document for synchronous interfaces or an
**AsyncAPI 3.0** document for event-driven ones, errors use **RFC 9457 problem
details**, and the interface version follows **Semantic Versioning 2.0.0**.

The profile is long-document aware: cover page, document control, table of
contents, numbered section headings and numbered captions come from the
long-document settings in `profiles/interface-spec.yaml`. No custom layout code
is involved.

## Standards

<!-- generated: standards -->
The type follows:

- ISO/IEC/IEEE 29148
- [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0)
- [AsyncAPI 3.0](https://www.asyncapi.com/docs/reference/specification/v3.0.0)
- [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)

Following them is alignment with their structure and vocabulary, not a certification.
<!-- /generated -->

## Frontmatter

```yaml
---
title: "Order Submission Interface: Meridian Commerce to Northwind Fulfilment"
doc_type: "interface-spec"
interface_id: "IF-ORD-014"
version: "1.2.0"                 # required, Semantic Versioning 2.0.0
provider: "Meridian Commerce Platform"
consumers:
  - "Northwind Fulfilment Gateway"
style: "rest"                    # rest | event | grpc | file | other
contract: "contracts/orders-api.yaml"
language: "en"
date: "2026-11-22"
sla:
  availability: "99.95%"
  latency_p95_ms: 250
  throughput: "1,200 requests per second"
---
```

| Field | Meaning |
| --- | --- |
| `interface_id` | Identifier both parties quote in tickets and incident reports |
| `version` | Interface version, required and checked as Semantic Versioning 2.0.0 |
| `provider` | System or team that exposes the interface |
| `consumers` | Systems or teams that consume it |
| `style` | Interaction style: `rest`, `event`, `grpc`, `file` or `other` |
| `contract` | OpenAPI 3.x or AsyncAPI 3.x file, relative to the draft and inside the project |
| `sla` | `availability`, `latency_p95_ms` and `throughput` targets |

`contract` is optional: an interface described in prose is still a valid
Interface Control Document. `sla` is optional at the schema level, but leaving it
out produces the `interface_sla_missing` warning because an interface without
service levels cannot be tested.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Overview and Parties | yes | Interface purpose, provider, consumers and contract scope. |
| 2 | Interaction Diagram | no | Sequence of one call or one message exchange. |
| 3 | Operations or Messages | yes | REST operations, event messages or gRPC calls, with their response codes. |
| 4 | Data Model | no | Resources, fields, types, requiredness and validation rules. |
| 5 | Errors | yes | RFC 9457 problem details and domain-specific error codes. |
| 6 | Security | yes | Interface authentication, authorization, encryption and secrets. |
| 7 | Non-Functional Requirements and SLA | yes | Availability, p95 latency, throughput and usage limits. |
| 8 | Versioning and Deprecation | no | Semantic versioning, compatibility and retirement rules. |
| 9 | Change Log | no | Published interface versions and what changed in each. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

### Generated operations table

When the draft declares a contract, the preprocessor replaces
`<!-- interface-operations -->` with a Markdown table and a numbered caption:

- **OpenAPI 3.x:** method, path, summary, success codes (2xx) and error codes
  (4xx and 5xx) for every operation under `paths`. `operationId` is the summary
  when `summary` is absent.
- **AsyncAPI 3.x:** channel, operation and message for every entry under
  `operations`; the channel shows its `address` when the contract declares one.

The caption ids are `tbl-operations` for OpenAPI and `tbl-messages` for
AsyncAPI, so the prose can cite them with `@tbl-operations`. When no contract is
declared, the marker becomes a short localized note instead of an empty table.
A contract that parses but declares no operations produces a note as well.

The file is parsed with the `yaml` and `json` support already in the core; this
type adds no dependency. A generated table never fails the build: if the contract
cannot be read, the check reports the defect and the marker becomes a note.

The contract is read by the preprocessor, so it is not a recorded build input:
`docforge status` does not mark the build stale when only the contract changes.
Rebuild the document after editing the contract.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `interface_version_invalid` | error | `version` is not Semantic Versioning 2.0.0 |
| `interface_contract_missing` | error | `contract` does not exist or leaves the project root |
| `interface_contract_invalid` | error | The file is neither OpenAPI 3.x nor AsyncAPI 3.x |
| `interface_sla_missing` | warning | No `sla` mapping is declared |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type interface-spec   # scaffold workspace/interface-spec/<slug>/
uv run docforge build workspace/interface-spec/<slug>/       # Word and PDF
uv run docforge validate workspace/interface-spec/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/interface-spec/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/interface-spec/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
