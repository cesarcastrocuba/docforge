# DocForge hub (`docforge hub`)

The hub is the portal of the example repositories (platform O, phase 21c). It
lives in its own repository, `docforge-hub`, and uses these commands of the
installed DocForge.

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

## Portal (R8, R10)

`docforge hub build` writes `_quarto.yml` and the pages under `site/`;
`quarto render` makes the website:

| Page | Content |
| --- | --- |
| Home | What DocForge is, the families, and the released repositories with their release |
| Document types | One page per type: purpose, the standards it follows, sections, checks, and every released example of that type |
| Diagram gallery | One card per diagram feature, the drawing with its YAML |
| Guidance | The vendor diagram guidance the checks follow and the icon terms DocForge quotes per pack |

The footer shows the DocForge version and the catalog date. The build makes no
network request.

The type pages come from DocForge's documentation, extracted into the packaged
`reference.json`. After changing a pack page, the README's vendor guidance or
an icon pack's `SOURCE.md`, run `docforge hub reference --write` in the
DocForge repository; a test fails while the file is out of date. Links into the
DocForge repository become plain text, because the portal is public.

## Shared visual style (R11)

The hub and every example site take their web style from a pinned copy of the
Handbook Hub's design tokens, `src/docforge/design/handbook/tokens.json`, with
its origin in `PROVENANCE.md` next to it. `docforge hub build` and
`docforge site build` write `site/_theme/light.scss` and `dark.scss` from it,
and `_quarto.yml` layers them over Bootstrap's themes. A test checks every
contrast pair, from the copy's own list and the pairs the theme draws (links,
navbar, buttons, code), at WCAG AA in both schemes. Updating the copy is a
reviewed pull request; nothing syncs it automatically.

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
