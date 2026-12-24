# Claude Code Configuration & Guidelines

Please refer to universal agent instructions in [AGENTS.md](./AGENTS.md).

Render draft diagrams with `uv run docforge diagram <draft.md>` (add `--check` to validate only).

## Fast Workflow for Claude Code

When the user asks to tailor or produce documents:
1. Run `uv run docforge doctor` if testing the environment.
2. Ingest raw CV materials: `uv run docforge ingest --domain curriculum`. If it warns that `resources/curriculum/profile.md` is out of date, update the profile before drafting.
3. Read only `resources/curriculum/profile.md` and the offer at `workspace/curriculum/<job-offer-slug>/offer.md`. Do not load all of `resources/curriculum/normalized/`; consult a raw original only when a specific fact is missing.
4. Create/Edit `workspace/curriculum/<job-offer-slug>/draft.md`, following the Writing Rules in [AGENTS.md](./AGENTS.md). Before a cover letter, ask the user for a real episode and why this company; never invent either.
5. Run `uv run docforge build workspace/curriculum/<job-offer-slug>/`.
6. Run `uv run docforge validate workspace/curriculum/<job-offer-slug>/`. Fix any placeholder or evidence errors, then run `uv run docforge lint workspace/curriculum/<job-offer-slug>/` and review its suggestions.
7. Run `uv run docforge publish workspace/curriculum/<job-offer-slug>/`.

## Fast Workflow for Presentations (`presentation`)

When creating or modifying presentations:
1. Scaffold: `uv run docforge deck <slug> --topic "..." [--from file1 ...] [--lang es] [--slides N]`.
2. Read `brief.md` and `material/` (if present).
   - With material: use only what the material substantiates.
   - With a topic only: research before authoring, cite sources on slides with `Source:`, and do not invent figures, dates, names, or quotes.
3. Author `draft.md`: one idea per slide, conclusion-driven titles, detail in speaker notes (`Note:`), and select layout (`<!-- layout: title|section|content|two-column|image|closing -->`). A `content` slide may hold one diagram block, alone on the slide. Add `variants: [full, condensed]` to build the dense one-sheet-per-part version (`draft.condensed.pptx`/`.pdf`) from the same draft.
4. Build: `uv run docforge build workspace/presentation/<slug>/` (compiles PPTX and PDF via LibreOffice); add `--formats pptx,pdf,viewer` for `draft.viewer/`, the deck in a web page with thumbnails and notes).
5. Validate: `uv run docforge validate workspace/presentation/<slug>/` to check overflow, evidence, and generate previews.
6. Review previews under `workspace/presentation/<slug>/previews/` and ensure no text clipping.
7. Publish: `uv run docforge publish workspace/presentation/<slug>/`.

## Fast Workflow for Architecture Documents

1. Scaffold with `uv run docforge new <slug> --type <type>`. Types: `adr`, `sad`, `rfc`, `tech-eval`, `tco`, `roadmap`, `arch-review`, `interface-spec`, `principles`, `capability-map`, `lld`, `readiness`, `migration-plan`, `bcdr`, `arch-vision`, `arch-contract`, `app-portfolio`, `data-architecture`, `postmortem`, `reference-arch`, `risk-register`, `domain-model`, `quality-scenarios`, `gap-analysis`, `value-stream`, `tech-debt-register`, `tech-standards`, `business-case`, `api-guidelines`, `operating-model`. `adr` and `rfc` get numbered folders (`workspace/<type>/NNNN-<slug>/`).
2. Fill in the sections. An ADR's decision outcome must name one of its considered options. An ADR follows MADR 4.0.0. A SAD follows the twelve arc42 sections in order: the system context goes in section 3 as a `c4-context` diagram, the level 1 building blocks in section 5 as a `c4-container` diagram, and `<!-- adr-index -->` in section 9 expands to the table of ADRs.
3. Types with generated tables (`tech-eval`, `tco`, `roadmap`, `arch-review`, `capability-map`, `principles`, `interface-spec`, `lld`, `readiness`, `migration-plan`, `bcdr`, `arch-vision`, `arch-contract`, `app-portfolio`, `data-architecture`, `postmortem`, `reference-arch`, `risk-register`, `domain-model`, `quality-scenarios`, `gap-analysis`, `value-stream`, `tech-debt-register`, `tech-standards`, `business-case`, `api-guidelines`, `operating-model`) read a data file or contract named in the frontmatter; fill it with real figures from the user or their sources, never invented ones.
4. Build, then validate, then publish the folder, as in the other workflows. See [docs/packs/architecture/index.md](docs/packs/architecture/index.md) and [docs/guides/long-documents.md](docs/guides/long-documents.md).

## Fast Workflow for Security Documents

1. Scaffold with `uv run docforge new <slug> --type <type>`. Types (pack `security`): `threat-model`, `control-matrix`, `security-requirements`, `detection-spec`, `ir-playbook`, `exercise-plan`, `incident-report`, `disclosure-policy`.
2. Fill in the sections and the data files named in the frontmatter (`data.threats`, `data.controls`, `data.requirements`, `data.cases`, `data.steps`, `data.objectives`, `data.injects`, `data.timeline`, `data.notifications`, `data.timelines`) with real facts from the user or their sources, never invented ones. Standards ids are checked: ATT&CK technique ids, ISO/IEC 27001:2022 Annex A ids, CSF 2.0 subcategories, ASVS ids, NIS2 and GDPR notification deadlines, RFC 9116 fields.
3. Build, then validate, then publish the folder. See [docs/packs/security/index.md](docs/packs/security/index.md).

## Fast Workflow for AI Documents

1. Scaffold with `uv run docforge new <slug> --type <type>`. Types (pack `ai`): `ai-impact-assessment`, `agent-mandate`.
2. Fill in the sections and the data files named in the frontmatter (`data.parties`, `data.impacts`, `data.measures`; `data.actions`, `data.limits`, `data.effects`) with real facts from the user or their sources, never invented ones. A test, an interview or an exercise that has not taken place is written as planned.
3. Build, then validate, then publish the folder. See [docs/packs/ai/index.md](docs/packs/ai/index.md).

## Fast Workflow for Study Material (`learning`)

1. In the book, write the edition's study data: `handbookforge study --edition <version> -o study.json`.
2. Scaffold with `uv run docforge new <slug> --type <type>` (`flashcards`, `quiz`, `study-guide`, `briefing`, `executive-summary`, `infographic`), and copy `study.json` beside the draft.
3. Set `chapters`, `edition` (must match the study file) and `book_url`; write only the short framing sections. Cards, questions and report content are generated from the book's own words, never written by hand or by a model.
4. Build (add `--formats pdf,docx,viewer` for `draft.viewer/`, the cards or quiz in a web page), then validate, then publish the folder. See [docs/packs/learning/index.md](docs/packs/learning/index.md).
