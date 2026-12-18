# Learning pack (`learning`)

The `learning` pack turns a handbook into study material without a language model. A book writes
its study data once per edition with HandbookForge (`handbookforge study --edition <version>`,
schema `handbookforge.study/1`): the glossary, the callouts every chapter carries (When to
Use, Key Takeaway, Common Pitfall, Decision & Trade-off, Review Checklist), each with the section
it comes from, and each chapter's ready-made cards and quiz questions (`handbookforge.practice`), so
the book's site and DocForge show the same ones. DocForge reads that file and builds the same Word, PDF and site outputs as for any
other document. Every card and question quotes the edition and cites its section, linked to the
book's site when `book_url` is set; nothing is paraphrased or invented, and the same edition and
seed always give the same document. Six types: flashcards and a quiz to practise, a study
guide, a briefing and an executive summary to read, and an infographic to see a chapter at a
glance, drawn as a DesignForge poster (`designforge.poster`, `DF-DEC-012`).

## How to run it

| Step | Command | Result |
| --- | --- | --- |
| 1. Study data | `handbookforge study --edition <version> -o study.json` in the book | The edition's glossary and callouts |
| 2. Scaffold | `uv run docforge new <slug> --type <type>` | `workspace/<type>/<slug>/draft.md` |
| 3. Write | copy `study.json` beside the draft, choose `chapters`, write the short introduction | Every section marked `[TODO]` until written |
| 4. Build | `uv run docforge build workspace/<type>/<slug>/` | Word and PDF in the Handbook style |
| 5. Check | `uv run docforge validate …` | The study file, its edition and the chapters |
| 6. Publish | `uv run docforge publish workspace/<type>/<slug>/` | An immutable version with checksums |

## Phases

- **Review**: terms, pitfalls and decisions of a book's chapters, one card at a time (`flashcards`).
- **Self-test**: multiple-choice questions with an answer key that cites each section (`quiz`).
- **Read and brief**: a chapter's guidance gathered into a study guide, a meeting briefing or a one-table summary of the book (`study-guide`, `briefing`, `executive-summary`).
- **See at a glance**: a chapter on a one-page poster in one of five models: its sections as a road, its key takeaway as a cycle, a decision as a comparison, a worked example as a timeline or a ladder of levels (`infographic`).

## Shared frontmatter

| Field | Meaning |
| --- | --- |
| `study` | The book's `study.json`, beside the draft or from the project root (required) |
| `chapters` | Chapter numbers to cover; all chapters when empty |
| `book`, `edition` | Shown on the cover; `edition` must match the study file's |
| `book_url` | The book's site (`https://`); each section reference links to it |

## Generated content

| Type | Markers |
| --- | --- |
| `flashcards` | `<!-- flashcards -->`: one table per chapter (kind, front, back, section) |
| `quiz` | `<!-- quiz -->`: the questions; `<!-- quiz-answers -->`: the answer key |
| `study-guide` | `<!-- study-guide -->`: per chapter, when to use it, takeaway, outline, terms, pitfalls, decisions, checklist |
| `briefing` | `<!-- briefing -->`: per chapter, the takeaway and the first `items` decisions, pitfalls and review questions |
| `executive-summary` | `<!-- executive-summary -->`: one row per chapter with its takeaway, when to read it and the decisions it frames |
| `infographic` | `<!-- infographic -->`: per chapter, one A3 landscape page per poster `model` (see below), every element linked to its section |

## Infographic posters

HandbookForge writes each chapter's posters into the study file (`chapters[].posters`, `HF-DEC-014`):
`road`, `cycle` and `compare` from the chapter's callouts, and `timeline` and `levels` when the book's
`study.yaml` names the section they come from, every text quoted from that section. DocForge draws
them with DesignForge's poster component, the same markup and stylesheet as the book's study page,
one sheet per chapter and model.

| `model` | The poster |
| --- | --- |
| (empty) | The chapter's own default, usually `road` |
| `road` | One stop per section: what it teaches and the decision it frames |
| `cycle` | The key takeaway clause by clause, each tagged with its section |
| `compare` | The chapter's first decision: its options side by side, when to choose each |
| `timeline` | A worked example's phases on one axis, with its figures |
| `levels` | A ladder of levels from one section, with what each requires |

`model` takes one name or a list (`model: [road, timeline]`), one sheet each; a chapter without that
poster is skipped. A study file written before HandbookForge's posters still draws the earlier
DiagramForge figures (`decisions`, default 0, adds that many `compare` tables). The Word version keeps
the posters' text, without drawings.

## In the browser

`uv run docforge build <folder> --formats pdf,docx,viewer` also writes `draft.viewer/`, a page that
works on its own (DesignForge's viewer, `DF-DEC-007`). Flashcards show one card at a time: flip it
with a click or Space, mark it known (`2`) or to repeat (`1`, back to the end of the pile), shuffle
with `S`. A quiz takes one answer per question, shows the right option and a link to the section,
and ends with the score and the sections to reread. The PDF and Word built in the same run are the
downloads. No answer leaves the reader's browser.

The reports and the infographic have no viewer: they are read as web pages (`--formats html`, or
their page on a DocForge site), with the PDF and Word as downloads. With `book_url` set, the cards
and quiz viewers have a References button (`R`) that lists the chapters' sections on the book's site;
when the study file carries each section's opening text (`sections[].text`), a section reference
opens a preview panel with that text and a link to read the section in the book (`DF-DEC-011`).
