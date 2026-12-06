# DocForge hub (`docforge hub`)

DocForge has three kinds of site, built with Quarto from the same template and
linked to each other by the switcher at the top left of every page:

| Site | Repository | What it shows |
| --- | --- | --- |
| DocForge | `docforge` | The core, the packages, every document type (Architecture by phase), diagrams, the tech stack, guides, the command reference and one sample per type |
| Hub | `docforge-hub` | Only the catalog: the released example repositories, grouped by package |
| Example sites | one per repository, such as `docforge-solutions-architecture` | Worked cases: overview, cases, the standards each document follows, sources and downloads |

The sites' addresses are in `src/docforge/design/sites.yaml`; the navbar,
sidebar and footer come from `docforge.design.portal`, so the three cannot drift
apart. Each package's display name and colour are in its `pack.yaml` (`site.title`,
`site.colour`).

The hub lives in its own repository, `docforge-hub`, and uses these commands of
the installed DocForge.

## Search engines and link previews

Every site is set up for search engines and for the preview a chat or social
network shows when a link is shared, as the Handbook Hub is. The shared template
writes, for each site:

| What | Where it comes from |
| --- | --- |
| `site-url` and a canonical URL on every page | The site's address in `src/docforge/design/sites.yaml` |
| `sitemap.xml` | Written by Quarto from `site-url`, one entry per page |
| `robots.txt` | Allows every crawler and names the sitemap |
| `llms.txt` | A summary and linked list for language models: packages, types and guides on the DocForge site; repositories on the hub; cases and documents on an example site |
| Page description | The site's description by default; on the DocForge site, each page's first paragraph |
| Open Graph and Twitter card | Title, description and a 1200×630 image per site, with its alternative text |
| Favicon | `src/docforge/design/social/favicon.svg` |

The images and the favicon live in `src/docforge/design/social/` and are copied
into each site's theme folder. Redraw them after a change of look with
`uv run --with playwright python scripts/generate_social_images.py`.

## Catalog (R9)

`catalog/catalog.json` lists every **released** example repository:

```json
{"schema_version": 1, "updated": "2026-12-03", "repositories": [ ... ]}
```

Each entry is the repository's own `catalog-entry.json` (written by
`docforge site build` and attached to its release), plus what only the release
knows: `repository`, `site_url` and `release` (`version`, `url`,
`published_at`). Add or replace one with:

```bash
docforge hub add path/to/catalog-entry.json \
  --repository https://github.com/<owner>/<repo> \
  --site-url https://<owner>.github.io/<repo>/ \
  --version v1.0.0 --release-url https://github.com/<owner>/<repo>/releases/tag/v1.0.0
```

An entry without a release, or one that lists a document type this DocForge
does not know, is refused, so the portal never links to unreleased work.
`docforge hub check` validates the whole catalog against the JSON Schema in
`docforge.hub.catalog`; the hub's CI runs it on every pull request.

## Catalog page

`docforge hub build` writes `_quarto.yml` and one page, `site/index.qmd`;
`quarto render` makes the website. The page has:

- the number of repositories and documents and the DocForge version;
- filter chips per package and a search box, both in the browser;
- one section per package with repositories, its heading linking to the
  package page on the DocForge site;
- a card per repository: a cover in the package colour that opens its site, the
  release, date, DocForge version and licence, the summary, the document types,
  download, GitHub and release notes links;
- a note naming the packages without a repository yet, pointing to their
  samples on the DocForge site;
- how to add a repository.

The document type pages, the diagram gallery and the vendor guidance are on the
DocForge site. The footer shows the catalog date and the DocForge version. The
build makes no network request.

The DocForge site lists, on each type page, the released documents of that
type. It reads them from `src/docforge/docsite/worked-examples.json`, an offline
copy refreshed from the hub's catalog:

```bash
uv run python -m docforge.docsite refresh-examples --catalog ../docforge-hub/catalog/catalog.json
```

The hub's type data still comes from DocForge's documentation, extracted into
the packaged `reference.json`. After changing a pack page, the README's vendor
guidance or an icon pack's `SOURCE.md`, run `docforge hub reference --write` in
the DocForge repository; a test fails while the file is out of date.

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
types index, the diagram gallery and the samples page, and puts generated facts
on each package and type page: templates, commands, samples and worked
examples. A link to a file outside `docs/` becomes its GitHub address.
`.github/workflows/pages.yml` builds and deploys it on GitHub-hosted runners.

## Shared visual style

The three sites look like the Handbook Hub because they use its code, not a
copy of it. DocForge depends on `handbook-toolkit`, pinned in `pyproject.toml`
to a commit of a `toolkit-vX.Y.Z` tag of the hub repository, as the handbooks
pin it in their `requirements.txt`.

- **Theme.** `docforge hub build`, `docforge site build` and the DocForge site
  build stage the toolkit's generators as the Handbook Hub does: the Bootstrap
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
  render` in this repository, or the `uv tool install` the hub and example
  workflows use.
- **DocForge's layer.** `src/docforge/design/handbook/docforge.css` holds only
  what the Handbook has no equivalent for: the switcher between the three
  sites, the caution callout, the package colours and the DocForge components.
  The documents (Word, PDF, PowerPoint) read the same tokens from the toolkit.

Upgrading the look is a reviewed pull request that moves the pin to a newer
toolkit tag. A test checks every contrast pair at WCAG AA in both schemes, and
that the staged files equal the toolkit's generators byte for byte.

## Pinning DocForge (`docforge.lock`)

The hub and every example repository build with one exact DocForge, as the
handbooks pin their toolkit. `docforge.lock` holds the version, the source and
the full commit SHA of the DocForge tag that carries that version, with the tag
named in a comment:

```
# DocForge tag v0.1.0 at <full commit SHA>.
version = 0.1.0
source = git+https://github.com/cesarcastrocuba/docforge
ref = <full commit SHA>
```

`docforge lock check`, `docforge site check` and `docforge hub check` fail when
the ref is a branch, the version is not exact, or the installed DocForge is not
the pinned one. Upgrading is a reviewed pull request:
`docforge lock pin --tag vX.Y.Z` resolves the tag's commit and rewrites the
lock; the repository is then rebuilt and released.
