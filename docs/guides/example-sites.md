# Example sites

DocForge has two kinds of site, built with Quarto from the same template: the
DocForge site itself, and one example site per pack that has worked cases.
The DocForge site lists the example sites on its Examples page; each example
site links back with **DocForge** and **More examples** on the right of its
navbar, and every footer links the other sites.

| Site | Address | Repository | What it shows |
| --- | --- | --- | --- |
| DocForge | <https://cesarcastrocuba.github.io/docforge/> | [`docforge`](https://github.com/cesarcastrocuba/docforge) | The core, the packs, every document type (Architecture by phase), diagrams, the tech stack, guides, the command reference, one sample per type, and the Examples page that lists the example sites |
| Solutions architecture cases | <https://cesarcastrocuba.github.io/docforge-solutions-architecture/> | [`docforge-solutions-architecture`](https://github.com/cesarcastrocuba/docforge-solutions-architecture) | Worked solution architecture cases: overview, cases, the standards each document follows, sources and downloads |
| Software architecture cases | <https://cesarcastrocuba.github.io/docforge-software-architecture/> | [`docforge-software-architecture`](https://github.com/cesarcastrocuba/docforge-software-architecture) | Worked software architecture cases, from the *Software Architecture* handbook |
| Enterprise architecture cases | <https://cesarcastrocuba.github.io/docforge-enterprise-architecture/> | [`docforge-enterprise-architecture`](https://github.com/cesarcastrocuba/docforge-enterprise-architecture) | Worked enterprise architecture cases, from the *Enterprise Architecture* handbook |

An example site holds the documents of one pack. The footer names it after
that pack, or by its own title when several sites share a pack, as the
three architecture sites do. A repository finds its own entry by its folder name. Other packs, such as
Career, get their own example site when there are worked cases for them.

The sites' titles and addresses come from CoreForge's repository registry (the copy that ships
with the pinned CoreForge, `coreforge.repos.packaged_registry()`); the navbar,
sidebar and footer come from `docforge.design.portal`, so the sites cannot drift
apart. Each pack's display name and colour are in its `pack.yaml` (`site.title`,
`site.colour`).

## Search engines and link previews

Every site is set up for search engines and for the preview a chat or social
network shows when a link is shared, as the Handbook Hub is. The shared template
writes, for each site:

| What | Where it comes from |
| --- | --- |
| `site-url` and a canonical URL on every page | The site's address in CoreForge's registry |
| `sitemap.xml` | Written by Quarto from `site-url`, one entry per page |
| `robots.txt` | Allows every crawler and names the sitemap |
| `llms.txt` | A summary and linked list for language models: packs, types and guides on the DocForge site; cases and documents on an example site |
| Page description | The site's description by default; on the DocForge site, each page's first paragraph |
| Open Graph and Twitter card | Title, description and a 1200×630 image per site, with its alternative text |
| Favicon | `src/docforge/design/social/favicon.svg` |

The images and the favicon live in `src/docforge/design/social/` and are copied
into each site's theme folder. The two cards are DesignForge's common social card
(`designforge.social`, the same layout as the Handbook Hub's); redraw them after a change of look:

```
uv run --with pillow python -m designforge.social --title DocForge \
  --line "Markdown in, checked Word, PDF" --line "and PowerPoint out." \
  --url cesarcastrocuba.github.io/docforge --out src/docforge/design/social/og-docforge.png
uv run --with pillow python -m designforge.social --title "DocForge examples" \
  --line "Whole scenarios, from the problem" --line "to the documents that record it." \
  --url cesarcastrocuba.github.io/docforge/examples.html --out src/docforge/design/social/og-examples.png
```

## Catalog (R9)

`catalog/catalog.json` in the DocForge repository lists every **released**
example repository; the DocForge site's [Examples](https://cesarcastrocuba.github.io/docforge/examples.html) page is
written from it, one section per pack.

```json
{"schema_version": 1, "updated": "2026-12-07", "repositories": [ ... ]}
```

Each entry is the repository's own `catalog-entry.json` (written by
`docforge site build` and attached to its release), plus what only the release
knows: `repository`, `site_url` and `release` (`version`, `url`,
`published_at`). In the DocForge repository, add or replace one with:

```bash
docforge catalog add path/to/catalog-entry.json \
  --repository https://github.com/<owner>/<repo> \
  --site-url https://<owner>.github.io/<repo>/ \
  --version v1.0.0 --release-url https://github.com/<owner>/<repo>/releases/tag/v1.0.0
```

An entry without a release, or one that lists a document type this DocForge
does not know, is refused, so the site never links to unreleased work.
`docforge catalog check` validates the whole catalog against the JSON Schema in
`docforge.catalog.catalog`. A new example site also needs its entry in
CoreForge's registry (`sdlc/repos.json`, kind `cases`, with `pack` and `companion_of`), so the footers
link it once DocForge pins that CoreForge release. When its release publishes the cases as
Markdown on a branch (`read` in the DocForge example repositories), the entry's
`read_branch` names it, and each document page's Download menu then opens with
"Read on GitHub".

### Where a case's source link goes

A case's `source.url` may point to the book's Markdown on GitHub
(`github.com/<owner>/<repo>/blob/<ref>/<path>.qmd`). The site and the read
branch link the reader to that chapter on the book's web edition instead,
`<owner>.github.io/<repo>/<path>.html`, and the home's Sources list links the
book's web home. To land on a section, give `source.site_url` with its anchor;
it wins over the derived link.

### The cases index, for the books

`docforge site build` also writes `site/cases-index.json`, published on the site
and attached to every release beside `catalog-entry.json`. It lists each case
with its page on the site and the sections of its source book that the case
develops, taken from the `source.section` of the case's `case.md` (one section,
several separated by commas, or a YAML list):

```json
{"schema": "docforge.cases-index/1", "title": "…", "site_url": "https://…/",
 "release_url": "https://…/releases/download/v1.0.4/", "docforge": "0.6.0",
 "cases": [{"slug": "annual-sale", "title": "The annual sale", "summary": "…",
            "url": "https://…/site/annual-sale/index.html",
            "source": {"title": "…", "url": "…", "sections": ["19.6"]}}]}
```

A book links its worked examples to their cases from this file: HandbookForge's
`handbookforge xref lock` reads the latest release's copy for each case site the
hub's book registry names as the book's companion. Keep `source.section` to the
numbers of the book's current edition; moving a case to another section is a
change of this file that the book's next lock picks up.

The DocForge site lists, on each type page, the released documents of that
type. It reads them from `src/docforge/docsite/worked-examples.json`, an offline
copy refreshed from the catalog:

```bash
uv run python -m docforge.docsite refresh-examples --catalog catalog/catalog.json
```

The Handbook Hub's catalog is the one source of which case sites are published
and at which release (hub `HUB-DEC-068`, catalog schema 1.4, `case_sites`). The
DocForge site's Pages build, on every push and once a day, runs

```bash
uv run python -m docforge.docsite sync-hub
```

which rewrites `catalog/catalog.json` from the hub: one entry per listed case
site, read from that release's `catalog-entry.json`, and then the worked-examples
copy. A release that cannot be read keeps its current entry. So a new case-site
release shows on the Examples page once the hub lists it, without a DocForge
change; `docforge catalog add` stays for a local preview, and the committed
catalog is the offline snapshot of the last sync.

The type data comes from DocForge's documentation, extracted into the packaged
`reference.json`. After changing a pack page, the README's vendor guidance or an
icon pack's `SOURCE.md`, run `docforge catalog reference --write`; a test fails
while the file is out of date.

## The DocForge site

The DocForge site is built from this repository, not with a `docforge`
command:

```bash
uv run python -m docforge.docsite samples   # build and validate every sample (LibreOffice)
uv run python -m docforge.docsite build     # write _docsite/
uv run python -m docforge.docsite check     # every link and page resolves
uv run quarto render _docsite                 # docforge must be on PATH: see below
uv run docforge site audit _docsite/_site    # one h1 per page, headings in order, search metadata
```

It mirrors `docs/` (without `docs/specs/`), adds the home page, the document
types index, the Examples page and a page per sample, and puts generated facts
on each pack and type page: templates, commands, samples and worked
examples. A link to a file outside `docs/` becomes its GitHub address.
`.github/workflows/pages.yml` builds and deploys it on GitHub-hosted runners.

## Shared visual style

The sites look like the Handbook Hub because they use the same code, not a
copy of it. DocForge depends on `designforge`, pinned in `pyproject.toml`
to the commit of a `vX.Y.Z` tag of the DesignForge repository, which holds
the Handbook theme and site chrome for every forge (`CF-DEC-005`,
`DF-DEC-002`); HandbookForge uses the same release. Below, "the toolkit"
means DesignForge.

- **Theme.** `docforge site build` and the DocForge site build stage the look with DesignForge's `designforge.quarto` (since DocForge 0.8.0), the same staging the books and the Handbook Hub use: the Bootstrap
  defaults (`handbook-light.scss`, `handbook-dark.scss`), the token preamble,
  the book layout, the reading controls and the portal layout under
  `_theme/html/`, the Inter and Handbook Mono web fonts, and the reading scripts
  (search palette, theme and page transitions, reading navigation, table
  scrollers).
- **Chrome.** Every `_quarto.yml` names `docforge site chrome` as its
  post-render command. After Quarto renders, it writes the toolkit's site chrome
  into the pages: the marked sidebar with its counts and progress, the phone
  bars with Back and Next, the phone drawer with the navbar links, keyboard
  scrollers for wide tables and the search index for pages opened from disk.
  `docforge` must therefore be on `PATH` when Quarto renders: `uv run quarto
  render` in this repository, or the `uv tool install` the example workflows
  use.
- **Search metadata.** The same step completes what Quarto leaves out of
  `<head>` and the sitemap, with CoreForge's `coreforge.site` as the Handbook
  Hub portal does: `og:url`, `og:type` and JSON-LD on every page (`WebSite` on
  the home page, a `BreadcrumbList` elsewhere), and a sitemap `lastmod` that is
  the date of the last commit that changed the page's sources rather than the
  render time. The site build lists those sources in `_lastmod.json` (a case
  page: its case folder; a document page: its document folder; the home,
  overview and type pages: every case and the README; a DocForge docs page:
  its file under `docs/`); a page not listed gets no `lastmod`. Title,
  description, canonical link, Open Graph image and Twitter Card come from
  `_quarto.yml`.
- **DocForge's layer.** `src/docforge/design/handbook/docforge.css` holds only
  what the Handbook has no equivalent for: the caution callout, the pack colours, slides and principles on a page, and the DocForge components.
  The documents (Word, PDF, PowerPoint) read the same tokens from the toolkit.

Upgrading the look is a reviewed pull request that moves the pin to a newer
toolkit tag. A test checks every contrast pair at WCAG AA in both schemes, and
that the staged files equal the toolkit's generators byte for byte.

## Pinning DocForge (`docforge.lock`)

Every example repository builds with one exact DocForge, as the
handbooks pin their toolkit. `docforge.lock` holds the version, the source and
the full commit SHA of the DocForge tag that carries that version, with the tag
named in a comment:

```
# DocForge tag v0.1.0 at <full commit SHA>.
version = 0.1.0
source = git+https://github.com/cesarcastrocuba/docforge
ref = <full commit SHA>
```

`docforge lock check` and `docforge site check` fail when
the ref is a branch, the version is not exact, or the installed DocForge is not
the pinned one. Upgrading is a reviewed pull request:
`docforge lock pin --tag vX.Y.Z` resolves the tag's commit and rewrites the
lock; the repository is then rebuilt and released.

## Releasing an example repository

The release workflow of an example repository is a short caller of DocForge's
`.github/workflows/reusable-cases-release.yml`, pinned by the same commit as
`docforge.lock` (`docforge init-repo` writes it, and `docforge lock pin` moves
the lock and the call together):

```yaml
jobs:
  release:
    permissions:
      contents: write # tag, release assets and the read branch
      pages: write # deploy the site
      id-token: write # deploy-pages and the origin seal prove the run's identity
      attestations: write # store the origin seal of every download
    uses: cesarcastrocuba/docforge/.github/workflows/reusable-cases-release.yml@<full commit SHA> # vX.Y.Z
    with:
      tag: ${{ inputs.tag || github.ref_name }}
```

A pushed tag `vX.Y.Z`, or a run started by hand from `main` with a new tag, then
builds every document, the downloads and the pages, attaches the downloads to the
release one by one, publishes the GitHub edition on the orphan `read` branch and
deploys the site. The GitHub edition is `docforge site read-edition . OUTPUT
--tag vX.Y.Z`: each document as Markdown with its diagrams at its own path, so
the links between documents work on github.com, and a README per case and for
the repository. The CI workflow writes it too, so a case that cannot be read on
GitHub fails before the release.

Before the downloads are attached, the release seals each of them with a GitHub
build-provenance attestation (DocForge 0.17.0, `DOC-DEC-004`): the seal records the
repository, workflow and commit that built the file, so a reader can check a
downloaded document with `gh attestation verify FILE --repo OWNER/REPO`. It needs
no key; the run's identity signs it, which is why the caller grants
`attestations: write` beside `id-token: write` (`docforge lock pin` adds the line
to a caller that lacks it).

The CI workflow's "Site build" job runs the release's site steps on every pull
request, without the tag, the uploads and the deployment: `docforge site build`
with a release URL, `docforge site check`, `quarto render` and `docforge site
audit _site`. A change that would break the release's site therefore fails its
pull request (CoreForge `CF-DEC-015`); the repository's `main` ruleset requires
the check. `docforge init-repo` writes this job into new example repositories.
