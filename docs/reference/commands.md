# Command reference

Generated from `docforge --help` by `scripts/generate_command_reference.py`; do not edit by hand.
Every command also accepts `--help`.

| Command | What it does |
| --- | --- |
| [`doctor`](#docforge-doctor) | Diagnose the system environment, installed binaries, and Python packages. |
| [`ingest`](#docforge-ingest) | Deterministically ingest raw documents (PDF, DOCX, PPTX, TXT) into normalized Markdown. |
| [`convert`](#docforge-convert) | Convert a document to Markdown without needing a DocForge project. |
| [`new`](#docforge-new) | Create a draft from a pack scaffold; without --type, the CV and cover letter for one offer. |
| [`deck`](#docforge-deck) | Scaffold a presentation draft and material under workspace/presentation/<slug>/. |
| [`import`](#docforge-import) | Turn an existing document into a DocForge draft, adding the type's missing sections as placeholders. |
| [`build`](#docforge-build) | Compile Markdown draft with YAML frontmatter into DOCX, PDF, or PPTX documents. |
| [`diagram`](#docforge-diagram) | Render diagram blocks to SVG, PNG, PDF, draw.io or Mermaid, print an automatic layout, or import diagrams. |
| [`validate`](#docforge-validate) | Validate draft markdown, check unresolved placeholders, verify page limits and PNG snapshots. |
| [`lint`](#docforge-lint) | Point out writing habits worth a second look. Only warns, and never blocks publishing. |
| [`voice`](#docforge-voice) | Measure your own writing into resources/voice.md, which calibrates 'lint'. |
| [`ats-check`](#docforge-ats-check) | Check PDF and DOCX ATS readability locally, without generating previews. |
| [`publish`](#docforge-publish) | Publish validated draft and artifacts to immutable versioned directory (v1, v2...). |
| [`share`](#docforge-share) | Write clean copies of built documents, or check a file for traces left by its writer. |
| [`release`](#docforge-release) | Build, validate and publish the CV and cover letter together, or publish neither. |
| [`verify`](#docforge-verify) | Rebuild a published version in a temporary directory and verify against manifest.json. |
| [`status`](#docforge-status) | Show each application's latest release and whether its build is stale. |
| [`match`](#docforge-match) | Compare offer requirements with CV wording and supported profile facts, without a score. |
| [`track`](#docforge-track) | Append an application event, or show its history when no options are supplied. |
| [`diff`](#docforge-diff) | Show unified, read-only differences between published draft versions. |
| [`prep`](#docforge-prep) | Create deterministic interview questions and profile citations for CV claims. |
| [`mcp`](#docforge-mcp) | Run an MCP server over stdio for AI agent tool integration. |
| [`init-repo`](#docforge-init-repo) | Write a new example repository: cases, licences, Quarto site, CI and release workflows. |
| [`icons`](#docforge-icons) | List, inspect and sync the optional cloud icon packs (never committed). |
| [`sources`](#docforge-sources) | List source registries and check citations. |
| [`data`](#docforge-data) | Check the data files a draft declares. |
| [`site`](#docforge-site) | Build and check the site and downloads of an example repository. |
| [`catalog`](#docforge-catalog) | Check and update the catalog of example repositories (the DocForge site's Examples page). |
| [`lock`](#docforge-lock) | Check and pin docforge.lock: the exact DocForge a repository builds with. |
| [`packs`](#docforge-packs) | List and inspect the installed domain packs. |
| [`brand`](#docforge-brand) | Validate, initialize and preview design tokens. |
| [`initiative`](#docforge-initiative) | Version and publish a set of documents together: deck, blueprint, ADRs. |

## `docforge doctor`

Diagnose the system environment, installed binaries, and Python packages.

| Argument or option | Meaning |
| --- | --- |
| `--json` | Emit one structured JSON result |

## `docforge ingest`

Deterministically ingest raw documents (PDF, DOCX, PPTX, TXT) into normalized Markdown.

| Argument or option | Meaning |
| --- | --- |
| `--domain`, `-d` | Domain under resources/ (e.g. curriculum) |
| `--dir` | Project root directory (default: discovered root) |
| `--force` | Re-extract every source even if its hash is unchanged |
| `--ocr` | Perform OCR on pages without a text layer |
| `--ocr-lang` | Languages for OCR (default: spa+eng) |
| `--structured` | Extract structure (headings, tables) from PDF |

## `docforge convert`

Convert a document to Markdown without needing a DocForge project.

| Argument or option | Meaning |
| --- | --- |
| `source` | required argument |
| `--output`, `-o` | Output Markdown path (default: <name>.md beside the source) |
| `--force` | Overwrite the output if it already exists |
| `--ocr` | Perform OCR on pages without a text layer |
| `--ocr-lang` | Languages for OCR (default: spa+eng) |
| `--structured` | Extract structure (headings, tables) from PDF |

## `docforge new`

Create a draft from a pack scaffold; without --type, the CV and cover letter for one offer.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--company`, `-c` | Target company |
| `--role`, `-r` | Target role |
| `--lang`, `-l` | Document language (en, es, ...); default: en |
| `--type`, `-t` | Document type from a pack (proposal, adr, sad, generic, ...) |
| `--kind` | Variant of the type, e.g. contract for --type arch-contract |

## `docforge deck`

Scaffold a presentation draft and material under workspace/presentation/<slug>/.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--topic`, `-t` | Topic for the presentation |
| `--from`, `-f` | Source material files to extract |
| `--lang`, `-l` | Language code (default: en) |
| `--slides`, `-s` | Desired number of slides |
| `--ocr` | Perform OCR on pages without a text layer |
| `--ocr-lang` | Languages for OCR (default: spa+eng) |
| `--structured` | Extract structure (headings, tables) from PDF |

## `docforge import`

Turn an existing document into a DocForge draft, adding the type's missing sections as placeholders.

| Argument or option | Meaning |
| --- | --- |
| `source` | required argument |
| `--type` | Document type of the draft, such as adr, sad or deck |
| `--to` | Folder for the draft (default: workspace/<type>/<slug>/) |
| `--slug` | Slug of the draft folder (default: the file name) |
| `--lang` | Language of the draft (default: the source's, else en) |
| `--json` | Emit one structured JSON result |

## `docforge build`

Compile Markdown draft with YAML frontmatter into DOCX, PDF, or PPTX documents.

| Argument or option | Meaning |
| --- | --- |
| `target_path` | required argument |
| `--formats`, `-f` | Comma-separated formats (docx, pdf, txt, pptx, md, qmd, html, viewer) |
| `--templates`, `-t` | Templates directory (default: <project root>/templates) |
| `--diagrams` | Diagrams in the md export: svg, mermaid or both |
| `--no-notes` | Leave speaker notes out of the md, qmd and html exports |
| `--json` | Emit one structured JSON result |

## `docforge diagram`

Render diagram blocks to SVG, PNG, PDF, draw.io or Mermaid, print an automatic layout, or import diagrams.

| Argument or option | Meaning |
| --- | --- |
| `target_path` | required argument |
| `import_target` | optional argument |
| `compare_image` | optional argument |
| `--output`, `-o` | Directory for the SVG files (default: previews/ beside a draft), or the YAML file written by an import |
| `--check` | Only validate the diagrams; write no files |
| `--print-layout` | Print each diagram with its automatic layout filled in, ready to freeze by hand |
| `--suggest` | Print each grid diagram with an 'at' added to every element the tool placed |
| `--write` | With --suggest, write the placed 'at' values into the file |
| `--fenced` | Wrap the imported YAML in a ```diagram fenced block |
| `--type` | Diagram type for an import (default: c4-container, or the C4 header) |
| `--variant` | Deck variant whose slide region the diagram is measured against |
| `--report` | Print a quality report per diagram block (text size, crossings, bends, pills, space); writes nothing |
| `--baseline` | With --report, show each metric's change against a saved --report --json |
| `--to` | Export format: svg, png, pdf, drawio or mermaid |
| `--width` | PNG width in pixels (default 1600, at most 4000) |
| `--no-source` | Leave the diagram YAML out of exported SVG and PNG files |
| `--recognise` | With 'import': read a PNG or JPG with no source as a draft (needs the 'vision' extra) |
| `--json` | Emit one structured JSON result |

## `docforge validate`

Validate draft markdown, check unresolved placeholders, verify page limits and PNG snapshots.

| Argument or option | Meaning |
| --- | --- |
| `target_path` | required argument |
| `--json` | Emit one structured JSON result |

## `docforge lint`

Point out writing habits worth a second look. Only warns, and never blocks publishing.

| Argument or option | Meaning |
| --- | --- |
| `target_path` | required argument |
| `--json` | Emit one structured JSON result |

## `docforge voice`

Measure your own writing into resources/voice.md, which calibrates 'lint'.

| Argument or option | Meaning |
| --- | --- |
| `sources` | required argument |
| `--lang`, `-l` | Language of these texts (en, es); default: en |

## `docforge ats-check`

Check PDF and DOCX ATS readability locally, without generating previews.

| Argument or option | Meaning |
| --- | --- |
| `target_path` | required argument |
| `--json` | Emit one structured JSON result |

## `docforge publish`

Publish validated draft and artifacts to immutable versioned directory (v1, v2...).

| Argument or option | Meaning |
| --- | --- |
| `target_path` | required argument |
| `--domain`, `-d` | Domain category (default: the draft's doc_type) |
| `--notes`, `-n` | Release notes |
| `--force` | Publish even if identical to the latest version |
| `--share` | Also write clean copies for sending under share/ |
| `--json` | Emit one structured JSON result |

## `docforge share`

Write clean copies of built documents, or check a file for traces left by its writer.

| Argument or option | Meaning |
| --- | --- |
| `target` | optional argument |
| `--out`, `-o` | Destination folder (default: <draft dir>/share/) |
| `--keep-notes` | Keep PowerPoint speaker notes in the clean copy |
| `--check` | Report traces in one DOCX, PPTX or PDF without changing it |
| `--json` | Emit one structured JSON result |

## `docforge release`

Build, validate and publish the CV and cover letter together, or publish neither.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--notes`, `-n` | Release notes |
| `--force` | Publish even if identical to the latest version |
| `--json` | Emit one structured JSON result |

## `docforge verify`

Rebuild a published version in a temporary directory and verify against manifest.json.

| Argument or option | Meaning |
| --- | --- |
| `target` | required argument |
| `--version`, `-v` | Release version (e.g. v1) |
| `--domain`, `-d` | Domain category (curriculum, proposal, etc.) |
| `--json` | Emit one structured JSON result |

## `docforge status`

Show each application's latest release and whether its build is stale.

| Argument or option | Meaning |
| --- | --- |
| `--json` | Emit one structured JSON result |

## `docforge match`

Compare offer requirements with CV wording and supported profile facts, without a score.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--json` | Emit one structured JSON result |

## `docforge track`

Append an application event, or show its history when no options are supplied.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--sent` | Published version sent, e.g. v6 |
| `--to` | Company or recipient |
| `--status` | Application state (free text) |
| `--date` | Sent date, YYYY-MM-DD (default: today) |
| `--notes` | Optional history note |
| `--json` | Emit one structured JSON result |

## `docforge diff`

Show unified, read-only differences between published draft versions.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `before` | required argument |
| `after` | required argument |
| `--domain` | curriculum or cover_letter; default: both |
| `--json` | Emit one structured JSON result |

## `docforge prep`

Create deterministic interview questions and profile citations for CV claims.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--force` | Replace existing interview-prep.md |
| `--json` | Emit one structured JSON result |

## `docforge mcp`

Run an MCP server over stdio for AI agent tool integration.

| Argument or option | Meaning |
| --- | --- |
| `--root` | Project root directory (defaults to current project root or cwd) |
| `--allow-publish` | Expose publish and release tools in the MCP server |

## `docforge init-repo`

Write a new example repository: cases, licences, Quarto site, CI and release workflows.

| Argument or option | Meaning |
| --- | --- |
| `path` | required argument |
| `--family` | architecture, career or decks |
| `--title` | Repository title |
| `--summary` | One-sentence summary |
| `--ref` | DocForge git ref to pin in docforge.lock |
| `--holder` | Copyright holder for LICENSE-CODE |
| `--force` | Write into a folder that is not empty |

## `docforge icons`

List, inspect and sync the optional cloud icon packs (never committed).

### `docforge icons list`

List the indexed icons and say which ones are synced.

| Argument or option | Meaning |
| --- | --- |
| `pack` | optional argument |
| `--search` | Filter by id, title, alias or technology |
| `--json` | Emit one structured JSON result |

### `docforge icons show`

Show the resolved files, title, pack and release of one icon.

| Argument or option | Meaning |
| --- | --- |
| `icon_id` | required argument |
| `--json` | Emit one structured JSON result |

### `docforge icons status`

Show the cache path, the synced releases and the terms accepted.

| Argument or option | Meaning |
| --- | --- |
| `--json` | Emit one structured JSON result |

### `docforge icons sync`

Download one icon pack into the cache and extract only its indexed icons.

| Argument or option | Meaning |
| --- | --- |
| `pack` | required argument |
| `--from` | Read this zip instead of downloading the vendor archive |
| `--release` | Release name to store the icons under (default: the pack's) |
| `--accept-terms` | Accept the vendor's terms for this pack |
| `--json` | Emit one structured JSON result |

## `docforge sources`

List source registries and check citations.

### `docforge sources check`

Check citation ids, retired ids, source files and unused draft sources.

| Argument or option | Meaning |
| --- | --- |
| `target` | optional argument |
| `--json` | Emit one structured JSON result |

### `docforge sources list`

Show the merged source registry and how often each source is cited.

| Argument or option | Meaning |
| --- | --- |
| `target` | optional argument |
| `--json` | Emit one structured JSON result |

## `docforge data`

Check the data files a draft declares.

### `docforge data check`

Show each data file, sheet, rows and columns, and the column problems, before a build.

| Argument or option | Meaning |
| --- | --- |
| `target` | required argument |
| `--json` | Emit one structured JSON result |

## `docforge site`

Build and check the site and downloads of an example repository.

### `docforge site audit`

Check the HTML structure and search metadata of every rendered page: one h1, no skipped heading level, lang, title, description, canonical, og:title, image alt.

| Argument or option | Meaning |
| --- | --- |
| `folder` | optional argument |
| `--no-canonical` | Skip the canonical URL and og:title checks (a site without site-url) |

### `docforge site build`

Build every document, then the downloads (manifest, checksums, zips) and the Quarto pages.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |
| `--release-url` | Base URL of the release assets the pages link to |
| `--documents-only` | Build and validate the documents; write no downloads or pages |

### `docforge site check`

Check every download against the manifest and every download link on the pages.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |
| `--release-url` | Base URL the pages link to |

### `docforge site chrome`

Write the Handbook site chrome (sidebar, phone bars, table scrollers, search index) and the search metadata Quarto leaves out (og:url, og:type, JSON-LD, sitemap dates) into rendered pages.

| Argument or option | Meaning |
| --- | --- |
| `folder` | optional argument |

### `docforge site clean`

Remove the generated site/ folder.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |

### `docforge site coverage`

List the document types, diagram types, styles and icon packs the examples of the repository's family show; fail on a gap.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |

### `docforge site read-edition`

Write the GitHub edition: each document as Markdown with its diagrams, a README per case.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |
| `output` | required argument |
| `--tag` | Release tag the edition belongs to |
| `--site` | Website with the downloads; default from GITHUB_REPOSITORY |

## `docforge catalog`

Check and update the catalog of example repositories (the DocForge site's Examples page).

### `docforge catalog add`

Add or replace a released repository in the catalog; an unreleased entry is refused.

| Argument or option | Meaning |
| --- | --- |
| `entry` | required argument |
| `--catalog` | The catalog file (run in the DocForge repository) |
| `--repository` | Repository URL |
| `--site-url` | Published site URL |
| `--version` | Release version, e.g. v1.0.0 |
| `--release-url` | Release page URL |
| `--published-at` | Release date, YYYY-MM-DD |

### `docforge catalog check`

Validate the catalog against its schema and the installed document types.

| Argument or option | Meaning |
| --- | --- |
| `catalog` | optional argument |

### `docforge catalog reference`

Extract the type pages' text from DocForge's docs (maintainers; run in the DocForge repository).

| Argument or option | Meaning |
| --- | --- |
| `--docs` | DocForge's docs folder |
| `--write` | Rewrite the packaged reference.json |

## `docforge lock`

Check and pin docforge.lock: the exact DocForge a repository builds with.

### `docforge lock check`

Fail unless the lock pins an exact version and commit, and that version is installed.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |

### `docforge lock pin`

Pin the lock to a DocForge tag: its version and the full SHA of its commit.

| Argument or option | Meaning |
| --- | --- |
| `repo` | optional argument |
| `--tag` | DocForge release tag, e.g. v0.1.0 |
| `--sha` | The tag's commit, when the network is unavailable |

## `docforge packs`

List and inspect the installed domain packs.

| Argument or option | Meaning |
| --- | --- |
| `--json` | Emit one structured JSON result |

### `docforge packs show`

Print every file of one pack.

| Argument or option | Meaning |
| --- | --- |
| `name` | required argument |
| `--json` | Emit one structured JSON result |

## `docforge brand`

Validate, initialize and preview design tokens.

### `docforge brand check`

Check token structure, role references and WCAG contrast rules.

| Argument or option | Meaning |
| --- | --- |
| `path` | optional argument |

### `docforge brand init`

Copy the default tokens to resources/brand/tokens.json for editing.

### `docforge brand preview`

Write HTML, PDF, DOCX, PPTX and both diagram theme samples.

| Argument or option | Meaning |
| --- | --- |
| `path` | optional argument |
| `--out` | Directory for swatches and Office samples |

## `docforge initiative`

Version and publish a set of documents together: deck, blueprint, ADRs.

### `docforge initiative build`

Build every member in package order.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--keep-going` | Continue with the remaining members after a failure |
| `--json` | Emit one structured JSON result |

### `docforge initiative bump`

Raise the package version, write it to members and append a changelog entry.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--major` | Raise the major version |
| `--minor` | Raise the minor version |
| `--patch` | Raise the patch version |
| `-m`, `--message` | Changelog notes |
| `--date` | Changelog date (YYYY-MM-DD); defaults to today |
| `--json` | Emit one structured JSON result |

### `docforge initiative new`

Scaffold an initiative folder, manifest and empty assumptions register.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--title` | Package title |
| `--owner` | Owner of the initiative |
| `--status` | draft, review or approved |
| `--lang` | en or es |
| `--date` | Package date (YYYY-MM-DD); defaults to today |
| `--from` | Existing draft folder to add as a member (repeatable) |
| `--json` | Emit one structured JSON result |

### `docforge initiative publish`

Build, validate and publish every member, then write the combined package.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--share` | Also write the clean delivery copies |
| `--json` | Emit one structured JSON result |

### `docforge initiative status`

Show members, their builds and validations, and assumptions by status.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--json` | Emit one structured JSON result |

### `docforge initiative validate`

Validate the manifest, assumptions, every member and their consistency.

| Argument or option | Meaning |
| --- | --- |
| `slug` | required argument |
| `--keep-going` | Continue with the remaining members after a failure |
| `--json` | Emit one structured JSON result |
