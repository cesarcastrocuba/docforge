---
name: docforge-workflow
description: "Prepare, ingest, tailor, build, validate, and publish Word and PDF documents using DocForge deterministically."
---

# DocForge Agent Workflow Skill

Use this skill whenever generating resumes (CVs), cover letters, or customized documents from source materials.

## Workflow Execution Steps

### 1. Ingest Raw Sources (0 LLM Tokens)
When the user adds new documents to `resources/curriculum/raw/` (e.g. PDFs, DOCX files, notes):
```bash
uv run docforge ingest --domain curriculum
```
Do not read the whole `normalized/` directory. The drafting source is the hand-written `resources/curriculum/profile.md`. `ingest` warns when the profile's `sources` map no longer matches the manifest (changed, new, or disappeared files); if it does, review the sources and update the profile before drafting. Use `--force` only when you need to re-extract every source despite unchanged hashes.

### 2. Read the Offer and Craft the Draft
Read only:
- `resources/curriculum/profile.md`
- `workspace/<domain>/<job-offer-slug>/offer.md`

Consult a raw original in `resources/curriculum/raw/` only when a specific fact needed for the draft is missing from the profile or the offer. One `offer.md` under `workspace/curriculum/<job-offer-slug>/` also serves the cover letter.

Before drafting a cover letter, ask the user for one real episode and why this company. Never invent them. Follow the Writing Rules in `AGENTS.md`: facts before adjectives, no rewriting from scratch, and finish by asking the user to read the document aloud and correct it. `validate` fails on any figure, date, company, technology or contact detail missing from `profile.md`; run `docforge lint` for style suggestions.

Then create `workspace/<domain>/<job-offer-slug>/draft.md` (for example `workspace/curriculum/<job-offer-slug>/draft.md`).

Always specify complete YAML frontmatter:
- `title`: Applicant Name / Author
- `subtitle`: Target Headline
- `doc_type`: `curriculum` or `cover_letter`
- `target_company`: Name of target company
- `target_role`: Name of role
- `max_pages`: (1 for cover letters, 1 or 2 for CVs)
- `contact`: `email`, `phone`, `location`, `linkedin`, `github`

### 3. Build Artifacts
Compile the Markdown into `.docx` and `.pdf`:
```bash
uv run docforge build workspace/curriculum/<job-offer-slug>/
```

### 4. Validate & Quality Gate
Run deterministic verification:
```bash
uv run docforge validate workspace/curriculum/<job-offer-slug>/
```
Fix any unresolved placeholders or page overflows reported before continuing.

### 5. Publish Release
Publish an immutable version (`v1`, `v2`, ...):
```bash
uv run docforge publish workspace/curriculum/<job-offer-slug>/ --notes "Release description"
```
The output will reside permanently under `published/<doc_type>/<job-offer-slug>/v<N>/`, with final file names derived from the frontmatter (or `output_name`). Publishing fails if the build is out of date, or if nothing changed since the latest version (use `--force` to override that).

## Presentation Workflow (`presentation`)

Use when generating PowerPoint (`.pptx`) and PDF presentations from materials or a topic.

1. **Scaffold**:
   ```bash
   uv run docforge deck <slug> --topic "..." [--from source.pdf --from source.docx] [--lang es] [--slides 6]
   ```
2. **Read sources**: Read `brief.md` and `material/` (if present).
   - With material: state only facts, numbers, and dates found in `material/` or `brief.md`.
   - With a topic only: research before writing, cite sources with `Source:`, and never invent metrics.
3. **Draft**: Edit `workspace/presentation/<slug>/draft.md`.
   - Slides separated by `---`.
   - Layout per slide: `<!-- layout: title|section|content|two-column|image|closing -->` (default: `content`).
   - Speaker notes after `Note:`.
   - One idea per slide, conclusion-driven titles, details in speaker notes.
4. **Build & Validate**:
   ```bash
   uv run docforge build workspace/presentation/<slug>/
   uv run docforge validate workspace/presentation/<slug>/
   ```
5. **Review Previews & Publish**: Inspect `workspace/presentation/<slug>/previews/*.png` to confirm no text is clipped, then publish:
   ```bash
   uv run docforge publish workspace/presentation/<slug>/
   ```
