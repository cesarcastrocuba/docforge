# Vulnerability Disclosure Policy (`disclosure-policy`)

A vulnerability disclosure policy tells researchers and customers how to report a vulnerability,
what happens next and when, what research is authorised, and how fixes and advisories are
published. DocForge generates the `security.txt` that points to it and checks the fields that
file requires. A manufacturer of products with digital elements also says how it meets the
reporting duty of the Cyber Resilience Act.

## Standards

- ISO/IEC 29147:2018, *Vulnerability disclosure*, and ISO/IEC 30111:2019, *Vulnerability
  handling processes*.
- [RFC 9116](https://www.rfc-editor.org/rfc/rfc9116), *A File Format to Aid in Security
  Vulnerability Disclosure* (`security.txt`): `Contact` and `Expires` are required, and
  `Expires` should be less than a year ahead.
- The [Cyber Resilience Act, Regulation (EU) 2024/2847](https://eur-lex.europa.eu/eli/reg/2024/2847/oj),
  Article 14: from 11 September 2026, an actively exploited vulnerability is notified through
  ENISA's single reporting platform to the CSIRT designated as coordinator (an early warning
  within 24 hours, a notification within 72 hours and a final report within 14 days of a
  corrective measure being available).

## Frontmatter

```yaml
---
title: "Vulnerability Disclosure Policy"
doc_type: "disclosure-policy"
organisation: "Fictional Retail Group"
report_to:
  - "security@example.com"
  - "https://example.com/security/report"
policy_url: "https://example.com/security/policy"
expires: "2027-06-30"
languages: ["en", "es"]
encryption: "https://example.com/security/pgp-key.txt"
cra: true
data:
  timelines: "data/timelines.csv"
---
```

Required fields are `title`, `organisation` and `report_to`. An e-mail address in `report_to`
becomes a `mailto:` URI in `security.txt`.

## Data file

`data.timelines` (optional) holds `stage` (`acknowledge`, `triage`, `fix` or `disclose`),
`target_days` and `note`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Scope | yes | The products and services the policy covers. |
| 2 | How to Report | yes | Where to report, what to include and how to encrypt it. |
| 3 | What to Expect | yes | The stages of handling a report and their target times. |
| 4 | Safe Harbour | yes | What good-faith research is authorised and what is not. |
| 5 | Coordinated Disclosure | yes | How and when a fix and an advisory are published, and with whom. |
| 6 | Out of Scope | no | Findings and methods the policy does not accept. |
| 7 | Recognition | no | How reporters are credited. |
| 8 | Regulatory Reporting | no | Reports owed to authorities, such as actively exploited vulnerabilities under the Cyber Resilience Act. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- disclosure-timelines -->` becomes the table of stages and target times, and
`<!-- security-txt -->` the `security.txt` file built from the frontmatter.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `disclosure_contact_missing` | error | No `report_to` |
| `disclosure_contact_invalid` | error | `report_to` is not an e-mail address or an https, mailto or tel URI (RFC 9116) |
| `disclosure_expires_missing` | error | No `expires` date (RFC 9116 requires Expires) |
| `disclosure_expires_past` | error | `expires` is not after the document date |
| `disclosure_expires_far` | warning | `expires` is more than a year ahead |
| `disclosure_url_insecure` | error | `policy_url` or `encryption` is not an https URL |
| `disclosure_data` | error | The timelines data file cannot be read |
| `disclosure_stage_invalid` | error | A timeline stage is unknown |
| `disclosure_days_invalid` | error | A stage's `target_days` is not a number |
| `disclosure_stage_order` | warning | A later stage is due before an earlier one |
| `disclosure_cra_missing` | warning | `cra` is true but the policy does not say how actively exploited vulnerabilities are reported (CRA Article 14) |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type disclosure-policy   # scaffold workspace/disclosure-policy/<slug>/
uv run docforge build workspace/disclosure-policy/<slug>/       # Word and PDF
uv run docforge validate workspace/disclosure-policy/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/disclosure-policy/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/disclosure-policy/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
