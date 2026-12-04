# Career package (`curriculum`)

For one person applying to one job offer. You keep your career record once;
for each offer DocForge helps you write a CV and a cover letter that say only
what the record supports, and checks that an applicant tracking system (ATS)
can read them.

> **Your record stays yours.** Your raw CVs, profile, offers and applications
> live in your own project folders (`resources/`, `workspace/`, `published/`),
> which the repository ignores. The public samples use an invented person.

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Ingest your record | `uv run docforge ingest --domain curriculum` | `resources/curriculum/normalized/` and a manifest; a warning when `profile.md` is out of date |
| 2. Add the offer | write `workspace/curriculum/<offer>/offer.md` | The offer that the CV and the letter answer |
| 3. Draft both documents | `uv run docforge new <offer> --company "…" --role "…"` | `workspace/curriculum/<offer>/draft.md` and `workspace/cover_letter/<offer>/draft.md` |
| 4. Compare with the offer | `uv run docforge match <offer>` | Each requirement: covered by the CV, only in the profile, or absent; no score |
| 5. Check | `validate`, `lint`, `ats-check` | Evidence, ATS readability and style warnings |
| 6. Release both | `uv run docforge release <offer>` | CV and letter published together, or neither |
| 7. Follow up | `track`, `status`, `prep` | Sent versions and replies; interview questions with citations |

Every step in detail: [Workflow](workflow.md).

## Document types

| Type | What it is | Templates | Checks |
| --- | --- | --- | --- |
| [CV](types/curriculum.md) (`curriculum`) | A CV tailored to one offer, from the ingested record | `modern`, `executive` | Evidence, ATS, language, style |
| [Cover letter](types/cover_letter.md) (`cover_letter`) | A letter for one offer, from a real episode and the reason for that company | `modern` | Evidence, ATS, language, style |

## The rules a draft follows

1. **Evidence is enforced.** `validate` and `publish` fail on any figure, month
   and year, company, technology or contact detail that is not in
   `resources/curriculum/profile.md`. Items under "Limits" or "Por confirmar"
   do not count as evidence.
2. **Only you know some things.** A cover letter needs one real episode and
   the reason for this company; DocForge never invents them.
3. **Style is reviewed, not scored.** `lint` only warns, calibrated by
   `docforge voice` on texts you wrote yourself.

## Commands

| Command | What it does |
| --- | --- |
| `ingest --domain curriculum` | Turns raw CVs, certificates and notes into normalized Markdown |
| `new <offer>` | Creates the CV and the letter drafts for one offer |
| `match <offer>` | Lists offer requirements against the CV wording and profile facts |
| `ats-check <offer>` | Checks that the PDF and DOCX read cleanly in an ATS |
| `voice <files>` | Measures your own writing into `resources/voice.md` |
| `release <offer>` | Builds, validates and publishes both documents, or neither |
| `share` | Writes clean copies without tool metadata |
| `status`, `track` | Latest release per application; sent versions and replies |
| `diff` | Differences between published versions |
| `prep <offer>` | Interview questions with the profile lines behind each CV claim |

## More

- [Workflow](workflow.md): every step and option.
- [ATS checklist](ats-checklist.md): what `ats-check` and `validate` look for.
- [Samples and worked cases](../../concepts/samples-and-cases.md).
