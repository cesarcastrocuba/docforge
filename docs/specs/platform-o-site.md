# Platform O (phase 21): example repositories and the DocForge hub

Branch `platform-o`, from `main` after platform N (phase 20a). Status: **proposed**.

## Why

DocForge builds many document types: 22 architecture types, CVs, cover letters, proposals and
decks. The only way to see one today is to install the tool and build it.

This phase publishes worked examples in the same shape as the Handbook Hub:

| Handbook platform | DocForge platform | Role |
| --- | --- | --- |
| `handbooks-hub` | `docforge-hub` | Catalog and portal that list every example repository |
| `handbook-solutions-architecture` | `docforge-solutions-architecture` | One repository per document family, with its worked cases |
| Book template | `docforge init-repo` | The template every example repository starts from |
| `handbook-toolkit` | `docforge` | The tool, its checks and its outputs |

DocForge itself stays independent. The two repositories and the template are built on its
general outputs (phase 20a: `md`, `qmd`, `html`, diagrams as images). Neither DocForge nor its
example repositories depend on the Handbook Hub. Linking the two platforms is a later,
separate integration.

Delivery is split into three units:

- **21a** is the repository template (R1–R3);
- **21b** is `docforge-solutions-architecture` (R4–R7);
- **21c** is `docforge-hub` (R8–R10).

The shared visual style (R11) applies to all three.

## Use cases

| # | Who | Wants |
| --- | --- | --- |
| S1 | Someone choosing a tool | to see which documents DocForge makes and how they look |
| S2 | An architect | to see the full set of documents for one case: SAD, ADRs, threat model, interface spec and readiness review, consistent with each other |
| S3 | An architect | to find "how do I write a migration plan" and land on a worked one, with its source |
| S4 | A presenter | to see a case's stakeholder deck and download the PPTX and PDF |
| S5 | A new user | to start their own repository the same way, with one command |
| S6 | A reader of the Solutions Architecture Handbook | to see a handbook case turned into the documents it describes |
| S7 | Anyone | to download a document, a single diagram or a whole case in the format they need (R3b) |

## 21a Repository template

### R1 `docforge init-repo`

`docforge init-repo <path> --family <family> [--title …]` writes a new example repository:

```
<repo>/
  README.md               what the repository holds, how to build it, the licence
  NOTICE.md               licences and provenance
  LICENSE                 CC BY-SA 4.0 for the documents
  LICENSE-CODE            MIT for the build files
  docforge.lock           the DocForge version the examples are built with
  catalog-entry.json      what docforge-hub reads (R9)
  _quarto.yml             the repository's website
  cases/
    <case>/
      case.md             the scenario, its requirements and the documents it holds
      model/              a shared infrastructure model (phase 17), when the case has one
      <type>/             one DocForge folder per document: draft, data files, site.yaml
  .github/workflows/
    ci.yml                build and validate every document on each pull request
    release.yml           on a tag: build, publish the site to Pages, attach downloads
```

- `site.yaml` in each document folder holds title, type, summary, tags and "what this example
  shows".
- Families: `architecture` first; `career` and `decks` later.

### R2 Build and checks

- `make build` (or `docforge build cases/`) builds every document in every format its type
  supports: DOCX, PDF, PPTX, MD, QMD and HTML.
- `make check` runs `docforge validate` on every document. It also runs cross-document checks
  inside a case:
  - every ADR the SAD lists exists;
  - every diagram view of the case uses the case model;
  - every figure in a data table has a source (R6).
- Any validation error fails CI, so nothing broken is published.

### R3 Site

- The repository's Quarto website is generated from the `qmd` outputs and `site.yaml`:
  - a home page with the cases;
  - one page per case: the scenario and its documents in reading order;
  - one page per document: the HTML rendering, the source draft, the downloads and the
    command that built it;
  - an index by document type.
- Quarto is needed only to publish the site. Building the documents does not need it.

### R3b Downloads in every format

Following the Handbook Hub's editions, which have one button per edition and immutable release
assets, every case page and document page offers its outputs for download.

| Level | Downloads |
| --- | --- |
| Document | Every format its type supports: DOCX, PDF, MD (with its `draft_files/`, as a zip), QMD (same), HTML, TXT and the DocForge source draft. A deck adds PPTX, PDF and the condensed variant. |
| Diagram | Each figure of a document: SVG, PNG (1600 px), PDF, draw.io, Mermaid (marked lossy) and the DocForge YAML. Shown under the figure as a row of format buttons. |
| Case | One zip with every document and diagram of the case in every format, plus `case.md` and the model. |
| Repository | One zip of all cases. |

- **Where the files live.** The release workflow attaches them to the GitHub release of the
  tag. The site links to those release assets, so a link always points at the version it was
  built from and never changes afterwards. The site of the latest release links to the latest
  assets, and each older release keeps its own.
- **Manifest.** Each release carries `downloads.json`, which lists every file with:
  - its case, document, format and size;
  - its SHA-256;
  - the DocForge version that built it.

  The site's buttons and the hub's catalog both read this manifest. The release also carries a
  `SHA256SUMS` file.
- **Checks.** Before publishing, CI checks that:
  - every button on the site points to a file in the manifest;
  - every file in the manifest exists, opens in its format and matches its checksum.

  The checks are DOCX and PPTX unzip, PDF page count, SVG parse, PNG header, draw.io XML parse
  and the Mermaid header.
- **No tool traces.** As with documents that are sent out, the downloaded DOCX, PPTX and PDF
  carry clean metadata (author and title from the case, no tool name). The DocForge source and
  the YAML are offered separately, for readers who want them.
- **Hub catalog.** The catalog entry (R9) records the release's download links, so
  `docforge-hub` can offer the case zips directly from its type pages.

## 21b `docforge-solutions-architecture`

### R4 Cases

The cases come from the worked cases in Appendix A of the Solutions Architecture Handbook. Each
case holds the documents that an architect would produce for it. Together, the five cases cover
all 22 architecture types.

| Case | Handbook source | Documents |
| --- | --- | --- |
| `checkout` Resilient checkout with external payment | A.1, A.4, A.5 | `sad`, `adr` (asynchronous payment with an outbox), `threat-model`, `interface-spec`, `readiness` |
| `erp-integration` Legacy ERP integration through an integration platform | A.6 | `migration-plan`, `roadmap`, `arch-review`, `arch-contract` |
| `multi-region-saas` Multi-region SaaS resilience | A.2 | `reference-arch`, `bcdr`, `risk-register`, `tco` |
| `telemetry` Streaming telemetry platform | A.3 | `data-architecture`, `tech-eval`, `lld`, `postmortem` |
| `multi-tenant-saas` Multi-tenant SaaS end to end | A.7 | `arch-vision`, `principles`, `capability-map`, `app-portfolio`, `rfc` |
| `cloud-migration` Moving a workload from AWS to Azure | 18.1.4, 18.2.4, 17.11.2 | `migration-plan`, `adr` (replatform rather than rebuild), `tco` (both estates during the move), `risk-register` |

- Each case also has a short stakeholder deck (full and condensed variants). The deck is built
  from the case's own documents.
- The cases also cover every diagram type, the three styles and each vendor icon pack:

  | Case | Diagram types | Style and icons |
  | --- | --- | --- |
  | `checkout` | `c4-context`, `c4-container`, `c4-component`, `sequence` (payment and timeout), `dataflow` (threat model trust boundaries) | `classic`, Azure in the deployment view |
  | `erp-integration` | `swimlane` (order process today and target), `deployment` from an `infra-model` with today, target and transition views | `outline` |
  | `multi-region-saas` | `infra-model` with level 1, 2 and 3 views and a `focus` view, `deployment` | `cloud`, AWS |
  | `telemetry` | `dataflow`, `sequence` (replay), `deployment` | `cloud`, Google Cloud |
  | `multi-tenant-saas` | `capability-map`, `units`, `c4-container` | `cloud`, Kubernetes |
  | `cloud-migration` | `infra-model` with today, transition and target views across two clouds, `units` (workloads per cloud at each wave) | `cloud`, Azure; AWS once its icon terms are accepted |

  Each case also uses the newer options where they fit: `bundles`, `merge_reverse`,
  `spacing: auto`, `contrast: aa`, `alt`, metadata, and one diagram imported from Mermaid or
  D2. A coverage check in CI lists every document type, diagram type, style and icon pack,
  and fails if one has no example.
- The other families have their own repositories later: `docforge-career` (CV and cover
  letter, for a fictional person) and `docforge-proposals` (proposal and generic documents).
- **Sixth case (added 2026-12-03):** `cloud-migration` is not in Appendix A. It follows the
  handbook's migration assessment (18.1.4) and exit planning (18.2.4, 17.11.2) for an invented
  European company that moves one workload from AWS `eu-west-1` (Ireland) to Azure West Europe.
  Every case is placed in Europe.
- **First batch:** `checkout` and `erp-integration`, 9 documents and 2 decks. One is a
  greenfield design and the other a legacy integration, so the pair shows the range. The other
  three cases follow in later batches.
- The documents of a case agree with each other:
  - one model per case for the diagrams (levels 1–3 and today, target and transition views);
  - the SAD's ADR index lists the case's ADRs;
  - the risk register and the threat model name the same threats.

### R5 Licence and provenance

- The handbook content is CC BY-SA 4.0. The examples derived from it are CC BY-SA 4.0 as well,
  with attribution to the handbook and its release tag in `NOTICE.md` and in each case's
  `case.md`.
- The build files are MIT, as in the handbook.
- Nothing comes from DocForge's private `workspace/`, `resources/` or `published/`. The DocForge
  repository itself keeps its invented test fixtures and does not copy these examples.

### R6 Figures

- Every figure in a document traces to its source, through the DocForge evidence and
  provenance checks (platforms B and F). The sources are:
  - the handbook passage, for numbers such as 500 order submissions per second or a p99
    acknowledgement within 2 seconds;
  - or an entry in the case's `assumptions.yaml`.
- `assumptions.yaml` lists every figure the handbook does not give, such as TCO costs, roadmap
  dates and risk scores. Each entry is marked *illustrative*, and the author approves it before
  it is used. No figure is invented in a draft.
- Illustrative figures are labelled as such wherever they are printed.

### R7 Acceptance for 21b

- Each first-batch document validates with no errors, and its previews are reviewed by eye.
- Each case's cross-document checks pass.
- The site builds and deploys to Pages from a tag.
- Each document page links back to the handbook section it comes from.

## 21c `docforge-hub`

### R8 Portal

- A Quarto website with:
  - a home page: what DocForge is, the families, and the example repositories;
  - one page per document type, with its purpose, required sections and checks, and links to
    every example of that type in any repository;
  - a diagram gallery: one card per diagram feature, with the YAML beside the drawing;
  - a guidance page: the checks and the vendor guidance they follow (Azure Well-Architected,
    the AWS networking conventions, the vendor icon terms).

### R9 Catalog

- `catalog/catalog.json` lists each example repository from its `catalog-entry.json`. An entry
  holds:
  - the repository, family, title and current release;
  - the cases and their document types;
  - the site URL.
- A JSON Schema validates entries, and CI rejects an entry that does not match it.
- The hub reads released entries only, so the portal never links to unreleased work.

### R10 Publication

- The hub's site rebuilds when the catalog changes or when DocForge releases. Its footer shows
  the DocForge version and the catalog date.

## R11 Shared visual style

- When the Handbook Hub's design contract is published, the DocForge platform adopts it.
  `docforge-hub`, the example repositories, and the HTML and Quarto outputs of phase 20a then
  look like `handbooks-hub` and its books.
- The source is the hub's token document: `tools/src/handbook_toolkit/design/tokens.json`,
  under MIT, with its schema and contrast checks. DocForge takes a pinned copy of it, recorded
  with the hub version it came from, and maps it to its own brand tokens (platform E). Updating
  the copy is a reviewed change, never an automatic sync.
- Until then the platform uses DocForge's current brand tokens, so 21a and 21b do not wait on
  the hub.
- Contrast stays at WCAG AA or better in light and dark themes on every surface. It is checked
  in CI, as the hub does.

## Constraints

- No network access during a document build. Only the site deploy publishes.
- The site build reports its time and runs in its own workflow, not on every DocForge pull
  request.
- The examples are rebuilt with the DocForge version in `docforge.lock`. A DocForge upgrade is
  a pull request in the example repository, so any change to an output is reviewed.

## Acceptance

- S1–S6 can each be done on the published sites.
- Every page passes an automated check for links, alt text, contrast and heading order, on
  desktop and phone widths.
- `docforge init-repo` produces a repository whose CI passes on its first push.
