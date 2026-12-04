# Career workflow

Every step of the [Career package](index.md), from your raw record to a released
application. Clean copies to send are described in [Sharing documents](../../guides/sharing.md).

## 1. Ingest your record
Drop your baseline CVs, certificates, or notes into `resources/curriculum/raw/` and run:
```bash
uv run docforge ingest --domain curriculum
```
`resources/curriculum/profile.md` is the hand-written summary you draft from. It carries a `sources` map in its YAML frontmatter; `ingest` warns (without failing) when a source is new, changed, or missing compared with that map. Use `--force` to re-extract every source even when its hash is unchanged. The manifest is left untouched when nothing changed.

`validate` and `publish` fail when a draft states a figure, date, company or technology that is not in the profile. Data listed under "Limits" or "Por confirmar" does not count as evidence. `docforge lint <dir>` reviews style and only warns; `docforge voice <files> --lang es` measures texts you wrote without AI into `resources/voice.md`, which calibrates it.

## 2. Create the drafts for an offer
Copy `resources/contact.example.yaml` to `resources/contact.yaml` and fill in your details (required: `name`, `email`, `phone`; optional: `location`, `linkedin`, `github`). Then scaffold both documents for an offer:
```bash
uv run docforge new <offer-slug> --company "Acme Corp" --role "Staff Architect" --lang en
```

This creates `workspace/curriculum/<offer-slug>/draft.md` and `workspace/cover_letter/<offer-slug>/draft.md` with complete frontmatter and `[TODO]` markers. It never overwrites an existing draft.

English is the default language: `new`, `deck` and `voice` use `--lang en` unless you pass `--lang es`, and a draft whose frontmatter has no `language:` is treated as English. Every document type has English and Spanish headings and labels; a draft is written in one language.

Each application also has one offer description at `workspace/curriculum/<offer-slug>/offer.md`, which also serves the cover letter. When drafting, read only `resources/curriculum/profile.md` and that offer file. Do not load the whole `normalized/` directory; consult a raw original only when a specific fact is missing. You can also create a draft by hand under `workspace/curriculum/<offer-slug>/draft.md`:
```yaml
---
title: "Jane Doe"
subtitle: "Senior Cloud Architect"
doc_type: "curriculum"
template: "modern"
target_company: "Acme Corp"
target_role: "Staff Architect"
max_pages: 2
contact:
  email: "jane@example.com"
  phone: "+34 600 000 000"
  location: "Madrid, Spain"
---

## Perfil Profesional
...
```

## 3. Build, validate and publish
```bash
# Compile to DOCX and PDF
uv run docforge build workspace/curriculum/<offer-slug>/

# Run quality checks (placeholder detection, page counts, PNG snapshots)
uv run docforge validate workspace/curriculum/<offer-slug>/

# Publish immutable version (v1, v2...)
uv run docforge publish workspace/curriculum/<offer-slug>/ --notes "First tailored release"  # domain comes from doc_type; --force republishes unchanged content

# Or build, validate and publish the CV and cover letter together (all or nothing)
uv run docforge release <offer-slug> --notes "Tailored release"

# Show the latest version and stale-build state for every application
uv run docforge status
```

All commands locate the project root by walking up from the current directory, so they give the same result from the root or any subdirectory. Explicit `--templates` and `--dir` options take priority.

## 4. Compare, track and prepare

```bash
# List offer requirements: covered in the CV, profile-only evidence, or absent
uv run docforge match acme-cloud

# Append a sent-version/status event; omit options to read the history
uv run docforge track acme-cloud --sent v6 --to "Acme recruiting" --status interview --date 2026-11-08 --notes "Call arranged"
uv run docforge track acme-cloud

# Read-only unified diff; omit --domain to compare both available documents
uv run docforge diff acme-cloud v5 v6 --domain curriculum

# Optional plain-text export for application forms (defaults remain docx,pdf)
uv run docforge build workspace/curriculum/acme-cloud/ -f docx,pdf,txt

# Generate interview questions and supporting profile-line citations
uv run docforge prep acme-cloud
```

`match` finds the application's `offer.md` with the same lookup used by writing
checks. It lists offer bullets and requirement lines, including their technical
terms, using deterministic lexical comparisons rather than semantic inference or
an ATS score. Numbers must match too. A CV mention means wording coverage, not
independent verification; use `validate` for the evidence gate. Profile evidence
excludes **Limits** and **Por confirmar**; terms in Limits are marked **NOT
CLAIMABLE** even if the CV mentions them. Negated statements do not count as
coverage. A missing profile is reported without failing; a missing offer or CV
is an error. Review compound requirements and paraphrases manually.

`track` appends events to `published/applications.yaml`, a mapping from offer slugs
to ordered lists containing `sent`, `date`, `to`, `status` and optional `notes`.
The version must exist in the CV or cover-letter releases. Dates default to today
and must use a valid `YYYY-MM-DD` value. Status is free text. `status` also shows
the last recorded sent version and application state. These commands record an
event; they do not send documents or contact anyone.

`diff` compares the published `draft.md` files without changing them. Missing
versions are errors; a domain with no releases is skipped when no domain is
selected. `curriculum` and `cover_letter` are the supported domains.

TXT exports contain the same document text with readable headings and real text
bullets, without Markdown formatting. Their source and content hashes are stored
in `.build.json`. `publish` and `release` include a TXT export under the final file
name only when it exists and both hashes match; stale or manually edited exports
are omitted. Rebuild with `-f docx,pdf,txt` to refresh one. Workspace TXT files are
gitignored; `offer.md` remains trackable.

`validate` now warns about likely English/Spanish language mismatches, mixed
standard headings and mixed written month names. Prose detection requires at
least 50 words and a strong stopword signal, so short or technical texts are not
guessed. Language warnings never block publication. Numeric dates and shared
month abbreviations do not identify a language.

The bundled DOCX themes now vary as well as PDF themes: `modern` retains Calibri
and its existing sizes/colors; `executive` uses Liberation Sans, different sizes
and a dark green accent. Both preserve one-column text, Word headings and real
lists. DOCX appearance comes from explicit `BlockStyle` variants, not from an
arbitrary HTML/CSS import. A new custom theme needs its own DOCX variant.

`prep` writes `workspace/curriculum/<slug>/interview-prep.md` from CV claims with
figures or proper names. It quotes supporting profile lines and adds fixed
questions, without an LLM. Unverified/limited claims are flagged as unsupported,
never filled in. It requires a profile and never overwrites the file unless
`--force` is supplied; it does not change the CV or letter.

## Names at the start of a sentence

The evidence gate also reviews capitalized clause-initial words when they are
not ordinary words in the draft language's local Hunspell dictionary, or are
capitalized elsewhere inside the draft. Existing technical-name rules still
apply. Hunspell's native library handles inflections; no Python dependency or
network lookup is involved. The DevContainer includes `hunspell-en-us` and
`hunspell-es`. On other hosts these dictionaries and the Hunspell shared library
are optional: unavailable dictionary support produces warnings for the additional
initial-name checks, while existing evidence errors remain errors. A dictionary
is a lexical hint, not a guarantee that every ambiguous brand name is recognized.

## Phrase synonyms in offer matching

`match` recognizes the packaged groups in `src/docforge/synonyms.yaml`, including
CI/CD, English/Spanish solution architecture and microservices terminology, and
Azure DevOps aliases. An equivalent phrase can cover a requirement through the
CV or verified profile sections. Output names the phrases used with
`Matched synonym: <present phrase> ↔ <requirement phrase>`. Other missing skills,
negated claims and numeric requirements are still checked.

Extend these groups in `resources/synonyms.yaml`:

```yaml
groups:
  - [CI/CD, automated delivery]
  - [service integration, integración de servicios]
```

Overlapping groups merge transitively; multiword phrases match complete tokens,
ignoring case and accents. Each group needs at least two distinct non-empty
strings. YAML is loaded with `yaml.safe_load` and validated with pydantic; unknown
fields, non-string aliases and malformed groups produce a clear file/field error.
These equivalences affect **only `match`**. They do not add profile evidence,
change a CV, or relax the evidence gate; Limits and unconfirmed sections remain
excluded from backing claims. Review broad equivalences before adding them.
