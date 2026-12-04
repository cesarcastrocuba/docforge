# Initiative packages

An initiative is a set of documents that travel together: a deck, a solution
architecture document, its ADRs, a risk register. DocForge versions the set as a
package, keeps one assumptions register for all of them, and publishes one
folder with the package, a combined PDF and, when asked, clean copies.

The package lives in `workspace/initiative/<slug>/`. Each member is still its own
draft under `workspace/`, built and published exactly as before. The package adds
one version and one release on top.

## The manifest

`workspace/initiative/<slug>/initiative.yaml`:

```yaml
title: Order service platform move
version: 0.1.0
status: draft            # draft | review | approved
owner: A. Architect
date: 2026-11-26
language: en             # optional; en by default, es translates the annex labels
members:                 # project-relative order = package order
  - path: workspace/presentation/order-move/
    role: deck
  - path: workspace/sad/order-move/
    role: blueprint
  - path: workspace/adr/0001-keep-the-broker/
  - path: workspace/adr/0002-runtime-choice/
assumptions: assumptions.yaml   # optional, relative to the manifest
changelog: CHANGELOG.md         # optional, generated if absent
```

The manifest is validated with `src/docforge/initiative/schemas/initiative.schema.json`.
`members` must contain at least one entry. A `role` is free text and only labels
the member in the status table and `initiative.json`.

## The assumptions register

`assumptions.yaml` is a list. Every assumption says what it rests on and what
later confirmed or corrected it:

```yaml
- id: A-01
  statement: The fictional platform team owns the landing zone.
  status: assumed                 # assumed | confirmed | corrected | retired
  owner: A. Architect
  date: 2026-11-20
- id: A-02
  statement: The invented queue keeps the current message format.
  status: confirmed
  owner: D. Reviewer
  source: Fictional design review  # required unless assumed
  date: 2026-11-21
- id: A-03
  statement: The example runtime supports the neutral deployment.
  status: corrected
  owner: D. Reviewer
  source: Fictional review
  date: 2026-11-20
  correction: The fictional runtime runs on the invented platform.  # required when corrected
  affects:
    - ADR-0002                     # an ADR id, or a member path
```

`affects` accepts the id of an ADR as `ADR-0003` (resolved with the architecture
pack's `get_known_adr_ids`) or a member path written as in the manifest. A
reference that resolves to neither is an error.

## The workflow

```bash
# v0.1 before a meeting: scaffold the package from existing drafts
uv run docforge initiative new order-move \
  --title "Order service platform move" \
  --owner "A. Architect" \
  --from workspace/presentation/order-move \
  --from workspace/sad/order-move \
  --from workspace/adr/0001-keep-the-broker \
  --from workspace/adr/0002-runtime-choice

# What is in the package, what is stale and what needs attention
uv run docforge initiative status order-move

# Build and validate every member in package order
uv run docforge initiative build order-move
uv run docforge initiative validate order-move

# After the meeting: record what was confirmed or corrected, then bump
uv run docforge initiative bump order-move --minor -m "Assumptions after the review"

# Publish every member and the package, with clean copies for sending
uv run docforge initiative publish order-move --share
```

`--keep-going` makes `build` and `validate` continue with the remaining members
after the first failure. Without it they stop there, and the failure is the only
thing to fix.

`publish` rebuilds only the members whose artifacts are missing or stale, so a
package built before `bump` only rebuilds the documents whose version changed.

`bump` raises the semantic version (`--major`, `--minor` or `--patch`), writes it
into the frontmatter `version` field of every member whose type has one
(presentations and ADRs have no such field and are left alone), and appends a
changelog entry with the date, version, notes, assumptions whose status changed
since the last entry and members whose draft changed by hash. The hashes and
assumption statuses are recorded in `.initiative-state.json` next to the
manifest, which is an implementation detail and safe to delete only if you accept
that the next entry lists every member again.

## Validation rules

Errors block `validate` and `publish`:

| Code | Rule |
| --- | --- |
| `initiative_manifest_invalid` | The manifest does not match the JSON schema. |
| `initiative_assumptions_invalid` | The register does not match its schema, or an id repeats. |
| `initiative_member_not_buildable` | A member path is missing, outside the project, or has no readable `draft.md`. |
| `initiative_member_duplicate` | Two entries point at the same draft. |
| `initiative_assumption_affects_unknown` | An `affects` reference is neither a known ADR id nor a member path. |

Warnings describe something to review, and never block:

| Code | Rule |
| --- | --- |
| `initiative_member_version_mismatch` | A member declares a different frontmatter version. |
| `initiative_member_status_ahead` | A member is further along its lifecycle than the package. |
| `initiative_assumption_correction_unreflected` | A corrected assumption affects an ADR whose draft has not changed since the correction date, judged by `.initiative-state.json`. |
| `initiative_member_stale` | A member build is missing or older than its draft. |

Member validation findings keep their usual codes (`unresolved_placeholders`,
`missing_artifact`, `section_missing`, and so on).

## The release

`published/initiative/<slug>/v<N>/` contains:

- `initiative.json`: version, status, language and, per member, its release path,
  artifact paths and SHA-256 hashes; the combined PDF and the annex files.
- `initiative.yaml`, `assumptions.yaml` and `CHANGELOG.md`: the package as
  published.
- `assumptions.pdf` and `assumptions.docx`: the register rendered with the
  `generic` pack as a short annex, in English or Spanish.
- `<slug>.pdf`: every member PDF in package order, each starting on its own
  pages, with one PDF bookmark per member.
- `share/` with `--share`: the clean copies of every member artifact and of the
  combined PDF, produced by the delivery API (speaker notes, comments and tool
  metadata removed).
- `SHA256SUMS.txt`: checksums of every file above.

Member releases are the normal `published/<domain>/<slug>/v<N>/` folders. An
unchanged member reuses its latest release instead of creating an empty new one.

## Later

Not in this unit:

- shared facts referenced across documents;
- cross-document contradiction checks;
- an MCP surface for initiatives.

## Automating it

Every command accepts `--json` and writes one result envelope with the usual
`command`, `ok`, `data`, `problems` and `artifacts` fields. Command names are
`initiative new`, `initiative status`, `initiative build`, `initiative validate`,
`initiative bump` and `initiative publish`.
