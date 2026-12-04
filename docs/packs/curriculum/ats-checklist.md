# ATS checklist: check how a CV reads before you apply

Run `uv run docforge ats-check <folder>` on a built draft (`draft.md`,
`draft.pdf`, `draft.docx`); the path to `draft.md` works too. An error returns
exit code 1 and blocks `validate` and therefore `publish`. Warnings let you go on
but need a human look. `ats-check` neither builds nor writes previews. All of
DocForge's analysis is local: it uses no commercial parser and sends no document
anywhere.

## Local checks

| Check | Rule |
|---|---|
| Reading | `pdftotext` (Poppler, required) and `python-docx` must recover at least 98 % of the draft's visible words, in order. This includes the name, subtitle and contact; it excludes YAML keys, version notes and link targets that are not visible text. Case, ligatures, punctuation and words broken across lines are normalized. |
| PDF | Extractable text on every page, embedded fonts with a Unicode map, a tagged structure tree, no encryption and no JavaScript. |
| DOCX | No content in tables, text boxes, headers or footers; headings with Word styles and lists with real numbering definitions. |
| Contact | Email, a phone number of 7–15 digits and LinkedIn detectable within the first 120 words of each format. Declared values must match. A URL with non-ASCII characters: warning. |
| Sections | An explicit Spanish and English dictionary; unknown headings, or no standard experience section: warning. |
| Positions | Company, job title and dates for each position. Use `### Company | Job Title` followed by the dates. The separators ` – `, ` at ` and ` en ` are also accepted; for summarized experience, a bullet `Company | Job Title | Location | 2010–2015`. |
| Dates | Written month and year, `YYYY-MM`, `YYYY/MM`, `MM/YYYY`, or year only; `Present`/`Actualidad` as an open end. Mixing month/year formats is an error; mixing yearly and monthly precision is a warning, useful for summarized older experience. |
| File | Each PDF and DOCX needs an ASCII file name without spaces and at most 2,000,000 bytes. |
| Forbidden text | Error on invisible formatting or zero-width characters, words mixing Latin with Greek or Cyrillic letters, mathematical or full-width letters used as homoglyphs, or excessive repetition. Seven consecutive repetitions of a phrase of up to six words are suspicious, as is a word of four or more letters repeated at least fifteen times and making up more than 12 % of the tokens. |
| Hidden text | Error on explicitly hidden HTML, DOCX hidden properties, white text or text of 1 pt or less, or PDF text with invisible rendering, near-zero opacity or a size of 1 pt or less. |

The checks apply to the CV (`curriculum`). Cover letters (`cover_letter`) get
the same reading, contact, structure and file checks, without sections or
positions. `generic` documents get no ATS checks.

The renderer uses `HTML.write_pdf(..., pdf_tags=True)` for CVs and letters; the
option is confirmed in the installed WeasyPrint 70.0 and in its
[official documentation](https://doc.courtbouillon.org/weasyprint/v70.0/api_reference.html).
Tagging is not a PDF/UA certification and does not guarantee that an ATS reads
the content correctly.

These rules are conservative: white text on a dark background also needs a
design review. The hidden-text, homoglyph and keyword-stuffing detectors are
heuristics; they are not an audit against every possible obfuscation. The 98 %
match allows small extraction differences but does not certify every field. A
two-column document can keep its words and lose their associations: the
autofill test is still needed.

## Manual test per platform, without applying

This section is a procedure for the owner of the data, **not something DocForge
runs**. Uploading a file already sends data to the platform, even if you never
press submit. Do not run this test with personal data without authorization; use
a copy with invented data instead.

1. Pick an employer portal that uses the platform and one specific file (name,
   version and SHA-256). Test PDF and DOCX separately if the portal accepts both;
   do not mix the results with an earlier profile or application.
2. Open the form and go only as far as the upload and the autofill. Steps and
   fields depend on the employer's configuration. If it offers no parsing, or
   requires submitting to see it, record **not verifiable** and stop.
3. Before correcting anything, compare the visible fields with the document:
   name, email, phone prefix and number, LinkedIn, location, company/title/dates
   of **each** position, education and languages. A field that is not shown is
   **not exposed**, not "correct".
4. Record omissions, splits, merges and misread dates in the log below. Do not
   press `Submit`, `Submit Application`, `Enviar candidatura` or any equivalent
   button. Close or discard the draft if the portal allows it.

| Platform | How far to go and what to look at |
|---|---|
| Workday | In the employer's portal, open `Apply` and choose `Autofill with Resume` if it appears. Upload the new file and reach the information and experience fields. Check especially that it does not reuse the last application or a saved profile. Stop before submitting. [Official application settings](https://doc.workday.com/admin-guide/en-us/human-capital-management/recruiting/job-applications/ijz1499291475964.html). |
| Greenhouse | Open the job's form. If it offers `Autofill my application`, upload the CV and look at the proposed values; it may require MyGreenhouse. Do not use a saved CV's data to validate another file. If the form only attaches the document, record parsing as not verifiable. Stop before submitting. [Official candidate FAQ](https://support.greenhouse.io/hc/en-us/articles/43418495049499-MyGreenhouse-FAQ-for-Candidates). |
| Lever | In the form, use `Attach Resume/CV` or the equivalent upload control. Review the fields it fills in, especially name, email and links. Experience may not be shown in the form; do not infer its result. Stop before `Submit application`. [Resume parsing in Lever](https://help.lever.co/s/article/Understanding-Resume-Parsing), [upload documentation](https://hire.lever.co/developer/documentation). |
| Taleo | Open the employer's Career Section. Look for the `Resume Upload` step, if Resume Parsing is enabled. Upload the file and review personal information, education and experience when shown. Do not choose the final submission. If there is only an attachment without import, record not verifiable. [Official flow configuration](https://docs.oracle.com/en/cloud/saas/taleo-enterprise/24d/otcug/implementing-career-section.pdf). |
| iCIMS | Enter the employer's portal and the profile step; upload the CV before typing the other fields so you can see the parsing. Review the proposed profile and stop before submitting the application. A profile may be saved even without an application. [Official candidate guide](https://community.icims.com/s/article/Candidate-Guide-to-the-iCIMS-Talent-Platform). |

## Results log

Keep the log with real data outside any public repository. Do not copy personal
values into issues: describe the kind of error or use invented examples. Do not
mark a platform as tested without having seen its autofill.

```text
Date and reviewer:
Platform / employer / job URL:
File / version / SHA-256 / format:
Earlier profile used: yes/no (if yes, explain possible contamination)
Result: correct / errors / not verifiable
Field: name / email / phone / LinkedIn / position N / education / other
Expected (anonymized):
Detected (anonymized):
Error: omitted / split / merged / wrong date / other
Fields not exposed:
Proposed action:
Application submitted: NO
Draft discarded: yes/no/not available
```

When there is a difference, tell a problem in the document apart from a
limitation of the portal. Repeat only with the corrected file and keep its
identification to compare results.
