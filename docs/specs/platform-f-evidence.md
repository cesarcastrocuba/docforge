# Platform F: a generic evidence layer, with sources, citations and checked claims for every doc type

Wave 2 of the "DocForge as a generic deterministic document toolkit" plan. Copy this file to
`docs/specs/platform-f-evidence.md`.

**Already in main:**
- the API (`docforge.api`, `--json`);
- data binding (`docforge.data`: phase C, PR #39, may still be landing; rebase on main before you finish).

## Problem today

Evidence exists only for CV and cover letters (`validate/evidence.py`). Every figure, date, company and
technology must appear in `resources/curriculum/profile.md`. Decks have only a free-text `Source:` line
(`validate/deck.py`). Proposals, reports and architecture documents have nothing, yet they are exactly where
an unsupported number or a made-up citation does damage. The user's rule for all documents: never invent
figures, dates, names or quotes.

## 1. Sources registry

- **Location:** frontmatter `sources:`, a path to a YAML file, or the project-level `resources/sources.yaml`
  when present. Both may be used; ids must be unique across them.
- **Format:**

  ```yaml
  - id: gartner-2025-cloud        # [a-z0-9-]+, stable, never reused
    title: "Forecast: Public Cloud Services, Worldwide"
    publisher: Gartner
    date: 2025-11-19
    url: https://example.com/report   # optional
    file: material/gartner.pdf        # optional local copy, relative to the draft
    facts:                            # optional: the exact statements this source supports
      - "public cloud spending will reach $723 billion in 2025"
  ```

- **Retired ids:** a `retired:` list holds removed ids, following the handbooks-hub checklists convention with
  `retired-ids.txt`. Using a retired id is an error.

## 2. Citations in drafts

- **Syntax:** `[@gartner-2025-cloud]`, or `[@id, p. 12]` with a locator. Pandoc-like syntax, so it is
  familiar.
- **Rendering:** a numbered reference `[1]`, plus a generated "References" / "Referencias" section at the
  end of the document (or before the annexes when an `# Anexos` / `# Annexes` heading exists).
  - Numbered in order of first use.
  - Style: `Publisher (Year). *Title*. URL`.
  - Works in DOCX, PDF and TXT.
  - In PPTX, a slide's citations become its `Source:` line, so decks stop writing sources by hand. The
    existing manual `Source:` keeps working.
- **No change without citations:** a draft without citations or `sources` must render byte-identically to
  today. Prove it with a before/after build of a fixture per doc type.

## 3. Checks (in `validate`, as `ValidationIssue`s with line numbers)

- `citation_unknown` (error): an id that is not in the registry.
- `citation_retired` (error): an id in the `retired` list.
- `source_file_missing` (error): a `file:` that does not exist.
- `source_unused` (warning): a registered source that is never cited. Project-level sources are exempt; only
  the draft's own file counts.
- `claim_unsupported`:
  - Applies in a sentence that contains a figure (a number with a unit, currency or %, as
    `validate/evidence.py` already recognises) and no citation.
  - Severity comes from a new profile setting `evidence_mode: off | warn | strict`, which maps to off,
    warning or error.
  - Defaults: `proposal` warn, `presentation` warn, `generic` off.
  - Curriculum and cover letter keep their existing profile check and are not changed. Reuse their number
    recognition; do not duplicate it.
- **Figures from data:** a figure produced by a `{{ }}` data variable, or in a data table (phase C), counts
  as supported, because the data file is its source. Mark the expanded spans so the check can skip them,
  or run the check on the pre-expansion Markdown.
- `citation_fact_mismatch` (warning):
  - When the cited source lists `facts`, the cited sentence's figures must appear in one of them, normalised
    with `normalize_number`.
  - It is deterministic: there is no fuzzy semantic matching.

## 4. Commands and API

- `docforge sources list [target]`: the registry with its usage counts. With `--json`, use the phase A
  envelope through a new `api.sources(target)`.
- `docforge sources check [target]`: only the citation and source checks.
- Platform B integration: when `provenance.collect_inputs` exists in main, add the sources files and any
  `file:` copies to it. It is in main once PR #38 lands; if it has not landed when you finish, list this in
  your report.

## Docs

- README section "Sources and citations", with an example.
- `docs/json-output.md` gains the new problem codes.

## Tests

`tests/test_evidence_sources.py`:
- the registry loads (draft file, project file and the merge of both, including duplicate ids as an error);
- the citation syntax with a locator;
- numbering in order of first use;
- the generated References section in DOCX, PDF HTML and TXT, in es and en;
- PPTX `Source:` from citations;
- each check code, with its line, across `evidence_mode` levels;
- data-bound figures count as supported;
- a draft with no citations renders byte-identically;
- CV evidence behaviour is unchanged (the existing tests stay green).

Use fictitious sources only (example.com URLs). The full `uv run pytest -q` must pass.

## Report

Write `report-platform-f.md` in the worktree root (not committed). It must cover:
- the files changed;
- decisions and deviations;
- the byte-identical evidence;
- the final pytest line.

Do not commit or push.
