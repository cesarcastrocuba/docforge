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

| Section | Required | Content |
| --- | --- | --- |
| Overview and parties | yes | Purpose, provider, consumers and scope |
| Interaction diagram | no | A `sequence` diagram of one call or message exchange |
| Operations or messages | yes | Generated from `contract` at `<!-- interface-operations -->` |
| Data model | no | Resources, fields, types and validation rules |
| Errors | yes | RFC 9457 problem details and domain error codes |
| Security | yes | Authentication, authorization, encryption and secrets |
| Non-functional requirements and SLA | yes | Availability, latency, throughput and limits |
| Versioning and deprecation | no | Semantic versioning, compatibility and retirement |
| Change log | no | Published versions and what changed in each |

## Generated operations table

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

| Code | Level | When |
| --- | --- | --- |
| `interface_version_invalid` | error | `version` is not Semantic Versioning 2.0.0 |
| `interface_contract_missing` | error | `contract` does not exist or leaves the project root |
| `interface_contract_invalid` | error | The file is neither OpenAPI 3.x nor AsyncAPI 3.x |
| `interface_sla_missing` | warning | No `sla` mapping is declared |

Errors block publishing because an interface both parties integrate against
cannot have an unknown version or an unreadable contract. A missing SLA is a
warning: the document can still be reviewed while the targets are negotiated.

## Usage

```bash
uv run docforge new order-intake --type interface-spec --lang en
uv run docforge build workspace/interface-spec/order-intake/
uv run docforge validate workspace/interface-spec/order-intake/
```

The scaffold writes every required section, a valid `sequence` diagram and the
`<!-- interface-operations -->` marker. A fictitious, buildable example lives in
[`examples/architecture/interface-spec/`](../../../../examples/architecture/interface-spec/draft.md).
