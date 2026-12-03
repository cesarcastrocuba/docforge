# Platform G: domain packs (the core stops knowing what a CV is)

Wave 3. Copy to `docs/specs/platform-g-packs.md`.

**Already in main:**
- the API (`docforge.api`, `--json`);
- provenance (`provenance.py`);
- data binding (`data.py`).

**Possibly in main when you start:**
- brand tokens (E);
- MCP (D);
- evidence and sources (F).

Rebase on `origin/main` before you finish.

## Goal

A pack is the unit of domain knowledge. The core (IR, renderers, diagrams, data, brand, evidence,
provenance, publishing, API) stays generic. Each domain declares:
- its document types;
- its frontmatter fields;
- its profiles and checks;
- its templates and scaffolds;
- its own commands.

New domains, including third-party ones, plug in without core edits.

## Hard rule: no visible change

The four existing domains move into packs with byte-identical output.
- **Fixture:** add `tests/fixtures/packs/` with one fictitious draft per doc type: curriculum, cover_letter, proposal (both templates), presentation, generic.
- **Before:** build every fixture on `origin/main` before you change anything, and keep the hashes in `tests/fixtures/packs/baseline.json`.
- **Test:** rebuilding gives the same DOCX, PDF and PPTX bytes; builds are already reproducible since phase B.
- **CLI:** every existing CLI command, flag and human output stays the same. The existing test suite is the guard.

## 1. Pack layout

`src/docforge/packs/<name>/` for the built-ins: `curriculum` (curriculum and cover_letter), `presentation`, `proposal`, `generic`.

```
pack.yaml          # name, version, description, doc_types, default doc type, resources dir
profiles/<doc_type>.yaml   # moved from src/docforge/profiles/*.yaml, unchanged content
templates/<doc_type>/...   # moved from templates/ (keep templates/ in a project as the override location)
scaffolds/<doc_type>.md    # what `docforge new` / `deck` write today, as Jinja templates
fields.py          # optional: a pydantic model of the doc types' extra frontmatter fields
commands.py        # optional: register(app) adds Typer commands (curriculum: match, track, prep, ingest)
checks.py          # optional: extra validation checks registered with the validator
```

- **`pack.yaml`** example:

  ```yaml
  name: proposal
  version: 1.0.0
  description: Commercial and technical proposals
  doc_types: [proposal]
  resources: resources/proposal
  ```

- **Frontmatter:** `DocumentFrontmatter` keeps only the generic fields: title, subtitle, author, doc_type, language, template, diagram_style, output_name, version_notes, contact, max_pages, data, custom, and whatever E or F added.
  - The domain fields move to the pack's `fields.py`: target_company, target_role, evidence_allow (curriculum); client, reference, date, valid_until (proposal); slides, topic (presentation).
  - **Validation:** the frontmatter validates against the generic model merged with the doc type's pack fields.
  - **Unknown fields:** still errors (`extra="forbid"` behaviour), with the same messages.
  - **Compatibility:** `ir.frontmatter.client` and the other moved fields must keep working (one merged model per doc type, created with `pydantic.create_model`), so renderers and templates change minimally.
  - **`date`:** used by provenance as well, so keep it generic.

## 2. Registry and discovery

- **Module:** `docforge.packs` provides `load_packs()`, `pack_for(doc_type)` and `doc_types()`.
- **Sources:** the built-ins, plus the Python entry points group `docforge.packs`, plus a project's `packs/<name>/` folder.
- **Conflicts:** a duplicate doc type is an error naming both packs.
- **Lookup order:** project pack, then entry point, then built-in. It is the same rule as profiles today (project `profiles/<type>.yaml` deep-merged over the built-in) and it must keep working.
- **`docforge packs`:**
  - lists the packs, their versions, doc types and source;
  - `docforge packs show <name>` prints its files;
  - both accept `--json` through a new `api.packs()`.

## 3. Wiring

The following consult the registry instead of hard-coded names:
- `profiles.profile_for`;
- template resolution;
- `docforge new`, `docforge deck` (presentation pack) and the doc-type checks in validate;
- the domain lists in publish and status.

The curriculum commands (`match`, `track`, `prep`, `ingest`) are registered by the curriculum pack's
`commands.py`. Keep the CLI order test (`tests/test_code_layout.py`) passing by keeping registration order
stable.

Also add a minimal example third-party pack under `tests/fixtures/packs/example_pack/` (doc type
`memo`), loaded through a project `packs/` folder in a test. It proves that a new domain needs no core
edits.

## Docs

- `docs/packs.md`: anatomy, discovery order, writing a pack, entry point snippet for `pyproject.toml`.
- README: a short section.

## Tests

- `tests/test_packs.py`: registry, discovery order, duplicate doc-type error, merged frontmatter validation (a moved field is accepted for its doc type and rejected for another), `docforge packs --json`, the example memo pack building a DOCX and a PDF.
- The baseline byte-identical test.
- The full suite stays green.

## Report

Write `report-platform-g.md` in the worktree root (not committed). It must cover:
- the moved files, as a map;
- the decisions taken;
- the byte-identical evidence;
- the final pytest line.

Do not commit or push.
