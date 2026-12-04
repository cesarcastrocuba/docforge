# Cover letter (`cover_letter`)

A cover letter for one offer, written from a real episode and the reason for
that company. It lives in `workspace/cover_letter/<offer>/draft.md` and reads
the same `offer.md` as the CV.

## Template

`modern`, matching the CV.

## What only you can write

Before drafting, write down one real episode that shows what the offer asks for,
and why this company. DocForge never fills them in from the offer.

## Checks

The same evidence check as the CV: every figure, date, company, technology and
contact detail must be in `resources/curriculum/profile.md`.

| Code | Level | When |
| --- | --- | --- |
| `evidence_number` | error | A figure is not in the profile |
| `evidence_name` | error | A company or technology is not in the profile |
| `evidence_forbidden` | error | A claim the profile lists under Limits |

`release <offer>` publishes the letter together with the CV, or neither.
