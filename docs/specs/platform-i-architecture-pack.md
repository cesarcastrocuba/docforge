# Platform I: the architecture pack (ADR and SAD)

Wave 3, the last phase. Copy to `docs/specs/platform-i-architecture-pack.md`.

Builds on what is already in main:
- G, domain packs: `src/docforge/packs/`, `pack.yaml`, `fields.py`, scaffolds, `docs/packs.md`;
- H, the long-document core: document control, TOC and lists, caption numbering, cross-references, annexes, glossary, section skeletons with `sections:` in profiles;
- C4, data-flow and deployment diagrams;
- data binding, sources and citations, and brand tokens.

Read `docs/packs.md` and `docs/specs/platform-h-long-documents.md` first.

## Goal

A new built-in pack, `architecture`, with no core edits. If you find you need one, stop and explain it in the
report, because a needed core edit is a gap in G or H. The pack lets an architect produce two documents:
- Architecture Decision Records (ADRs);
- a Solution/Software Architecture Document (SAD) whose views are DocForge diagrams.

## 1. Doc type `adr`

- **Fields** (`fields.py`):
  - `adr_id` (int, required);
  - `status`: `proposed | accepted | rejected | deprecated | superseded`;
  - `date` (required);
  - `deciders` (list);
  - `supersedes` and `superseded_by` (ADR ids);
  - `tags`.
- **Sections:** the MADR-style skeleton with es/en titles. Required: context and problem, decision drivers, considered options, decision outcome, consequences (positive and negative). Optional: pros and cons per option, links.
- **Rendering:**
  - a compact one- or two-page layout with no cover and no TOC;
  - a status badge in the header, with colours from brand tokens, one role per status; add the roles to the pack's brand defaults, not to core tokens, if G supports pack tokens; otherwise use existing roles and say so.
- **Checks:**
  - `adr_superseded_link`: an error when `status: superseded` lacks `superseded_by`;
  - `adr_option_chosen`: an error when the decision outcome names no option listed under considered options. Match the option headings, not fuzzily.
- **Scaffold:** `docforge new <slug> --type adr` picks the next free `adr_id` from `workspace/adr/*/draft.md` and writes `workspace/adr/NNNN-<slug>/draft.md`.

## 2. Doc type `sad`

- **Fields:** `system`, `version`, `status`, `owner`, `document_control` (from H).
- **Profile:** cover, document control, TOC to level 3, list of figures, list of tables, `caption_numbering: chapter`, glossary allowed, annexes allowed. All of it comes from H's settings.
- **Sections:** es/en titles, with arc42 influence kept to these generic names:
  1. introduction and goals (required);
  2. stakeholders;
  3. context and scope (required);
  4. constraints;
  5. quality attributes and scenarios (required);
  6. solution strategy;
  7. architecture views (required):
     - context (C4 L1);
     - containers (C4 L2);
     - components (optional);
     - deployment;
     - runtime and data flow (optional);
  8. cross-cutting concepts;
  9. architecture decisions (required);
  10. risks and technical debt;
  11. conclusions;
  12. glossary;
  13. annexes.
- **Checks:**
  - `sad_view_missing` (error): the context view must contain at least one `c4-context` diagram, and the containers view at least one `c4-container` diagram.
  - `sad_view_uncaptioned` (warning): a view diagram without a caption id.
- **ADR index:** in the decisions section, `<!-- adr-index -->` expands to a table of the ADRs in `workspace/adr/`: id, title linked by name, status, date. Expand it in the pack's preprocessing hook if G provides one; otherwise generate it in the scaffold and document the limitation.
  - `adr_reference_unknown` (error): a reference `ADR-0007` to an id that does not exist.
- **Scaffold:** `docforge new <slug> --type sad` writes the skeleton with an example C4 context and container diagram block in each view. The blocks are fictitious and must validate.

## 3. Docs and example

- **`docs/packs/architecture.md`:** the doc types, fields, sections, checks, and an end-to-end example:
  - `new` with an ADR;
  - `new` with a SAD;
  - `build`;
  - `validate`;
  - `publish`.
- **`examples/architecture/`:** one fictitious SAD, "Fictional Retail Platform", with:
  - two ADRs;
  - the diagrams;
  - a data-bound cost table from phase C;
  - a cited source from phase F, when it is in main.

  Build it to DOCX and PDF and inspect the previews.

## Tests

`tests/test_architecture_pack.py`:
- pack discovery;
- frontmatter fields;
- ADR id allocation;
- each check code;
- the ADR index;
- SAD skeleton validity: the generated scaffold validates with no errors apart from empty-section warnings;
- the example builds;
- es and en.

The full suite stays green.

## Report

Write `report-platform-i.md` in the worktree root (not committed). It must cover:
- the files;
- any core gap found;
- the preview PNG paths: the ADR page, the SAD cover, the TOC with lists, a view page with a numbered C4 figure, and the ADR index;
- the final pytest line.

Do not commit or push.
