# API Design Guidelines (`api-guidelines`)

API design guidelines are an organization's rules for designing HTTP APIs, so that its APIs
look like one product to the teams that use them. The document follows the conventions that
public API guidelines share: each rule states one requirement with a **requirement level from
BCP 14** (MUST, MUST NOT, SHOULD, SHOULD NOT or MAY), gives its rationale and names the lint
rule that checks it, if any; errors use the **problem details** format of RFC 9457; and every API
is described with the **OpenAPI Specification**. The rules and the problem types live in data
files; the conformance paragraph, the summary, a table of rules per category and the problem
type registry are generated from them.

## Standards

- [BCP 14](https://www.rfc-editor.org/info/bcp14) (RFC 2119 and RFC 8174): the requirement
  keywords mean what BCP 14 says only when they appear in capitals. `<!-- api-conformance -->`
  writes the boilerplate paragraph of RFC 8174.
- [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), HTTP Semantics: methods, status codes and
  headers keep their standard meaning.
- [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457), Problem Details for HTTP APIs: the
  `type`, `title`, `status`, `detail` and `instance` members, the media type
  `application/problem+json`, absolute type URIs, and `about:blank` when the status code says
  everything.
- The [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): the version APIs are
  described in is stated in `openapi_version`.

The example's lint rule names are generic; DocForge does not tie the guidelines to one linter.

## Frontmatter

```yaml
---
title: "API Design Guidelines: Larkspur Outfitters"
doc_type: "api-guidelines"
scope: "Public, partner and internal HTTP APIs"
openapi_version: "3.1"
data:
  rules: "data/rules.yaml"
  problems: "data/problems.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `scope` | The APIs the guidelines apply to |
| `openapi_version` | OpenAPI version APIs are described in (`3.x`) |
| `version`, `status`, `owner` | Version, state and accountable team |
| `data.rules` | The rules, with the columns below |
| `data.problems` | Optional registry of problem types |

| Rule column | Meaning |
| --- | --- |
| `id`, `category` | Identifier quoted by reviews and lint reports; the group it is listed in |
| `level` | `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT` or `MAY` (`REQUIRED`, `SHALL`, `RECOMMENDED`, `NOT RECOMMENDED` and `OPTIONAL` are read as their equivalents) |
| `statement` | The rule, with its keyword in capitals |
| `rationale`, `references` | Why the rule exists; the standards it relies on |
| `lint` | The lint rule that checks it, when one does |

| Problem column | Meaning |
| --- | --- |
| `type` | Absolute URI of the problem type |
| `title`, `status` | Its fixed title and HTTP status code (4xx or 5xx) |
| `use` | When it is returned |

## Sections

| Section | Required | Content |
| --- | --- | --- |
| Introduction | yes | Purpose, scope and `<!-- api-conformance -->` |
| Principles | yes | The beliefs the rules follow from |
| Rules | yes | `<!-- api-rules-summary -->` and `<!-- api-rules -->`, one table per category |
| Errors | yes | `<!-- api-problem-types -->`: the RFC 9457 members and the registry |
| Versioning and compatibility | no | Breaking changes, version names and deprecation |
| Security | no | Authentication, authorization and data never exposed |
| Governance and exceptions | yes | Linting, reviews, exceptions and changes to the guidelines |

## Checks

| Code | Level | When |
| --- | --- | --- |
| `api_data` | error | A data file is missing or is not a list of rows |
| `api_rules_missing` | error | No rules |
| `api_id_missing`, `api_duplicate` | error | A rule has no id, or two share one |
| `api_level_invalid` | error | The level is not a BCP 14 keyword |
| `api_statement_missing` | error | A rule has no statement |
| `api_keyword_missing` | warning | The statement has no BCP 14 keyword in capitals |
| `api_keyword_mismatch` | warning | The statement's keyword is not the rule's level |
| `api_category_missing` | warning | A rule has no category |
| `api_rationale_missing` | warning | A MUST or MUST NOT rule gives no rationale |
| `api_problem_type_missing`, `api_problem_duplicate` | error | A problem type has no URI, or two share one |
| `api_problem_type_relative` | warning | The type URI is relative; RFC 9457 recommends absolute URIs |
| `api_problem_blank` | warning | `about:blank` is listed; it needs no registry entry |
| `api_problem_title_missing` | error | A problem type has no title |
| `api_problem_status_invalid` | error | The status is not a 4xx or 5xx code |

## Usage

```bash
uv run docforge new platform --type api-guidelines --lang en
uv run docforge build workspace/api-guidelines/platform/
uv run docforge validate workspace/api-guidelines/platform/
```

A fictitious, buildable example lives in
[`examples/architecture/api-guidelines/`](../../../../examples/architecture/api-guidelines/draft.md).
