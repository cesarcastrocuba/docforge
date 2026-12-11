# Icons in diagrams

DocForge diagrams accept a vendor service icon per element, boundary and
deployment node. The icons are **data, not files**: the repository ships an index
per pack and `docforge icons sync` copies only the icons you ask for into your
cache, after you accept the vendor's terms.

```yaml
type: c4-container
icons: {azure: V25}
elements:
  - {id: aks, kind: container, label: Orders, technology: Kubernetes,
     description: Runs the order services, icon: azure/aks}
boundaries:
  - {id: platform, label: Platform, contains: [aks], icon: azure/subscriptions}
```

An icon id is `<pack>/<name>` in lower case. The index also accepts an alias or
the vendor file name in lower case with dashes, so `azure/kubernetes-services`
resolves to the canonical `azure/aks`. A diagram keeps the spelling its author
used; `docforge icons show` reports the canonical id. The optional diagram-level
`icons:` map pins one release per pack; without a pin the newest synced release
is used, and the release manifest records which one.

## Commands

```bash
# List every indexed icon and whether it is synced
uv run docforge icons list
uv run docforge icons list azure --search kubernetes

# Where the cache is, which releases are synced, whether terms are accepted
uv run docforge icons status

# The resolved SVG and PNG paths, title, pack, release and hash
uv run docforge icons show azure/aks

# Download one pack and extract only its indexed icons
uv run docforge icons sync azure
```

Every command takes `--json` and returns the usual `Result`/`Problem` envelope.
Each one has a matching function in `docforge.api`: `icons_sync`, `icons_list`,
`icons_status` and `icons_show`.

## Terms, cache and offline use

The first `sync` of a pack prints the vendor terms from
`diagramforge/icons/packs/<pack>/SOURCE.md` (in DiagramForge) and refuses without
`--accept-terms`. Acceptance is remembered in the cache:

```bash
uv run docforge icons sync azure --accept-terms
```

Only that command reaches the network; build and validate never do. If you
already have the archive, or you are offline, pass it:

```bash
uv run docforge icons sync azure --from ~/Downloads/Azure_Public_Service_Icons_V25.zip
uv run docforge icons sync gcp --from ./gcp-icons.zip --release 2026-11
```

The cache root is `$DOCFORGE_ICON_DIR`, else `$XDG_CACHE_HOME/docforge/icons`,
else `~/.cache/docforge/icons`. A synced pack looks like this:

```
<root>/azure/V25/aks.svg            # the vendor file, byte for byte
<root>/azure/V25/aks@2x.png         # 128 px PNG fallback for Word and PowerPoint
<root>/azure/V25/manifest.json      # release, source, archive and per-icon hashes
<root>/azure/terms.json             # the accepted terms for this pack
```

`sync` is idempotent: the same archive leaves the manifest untouched. A different
archive for the same release re-extracts and rewrites it.

## Packs

| Pack | Release | Index | Source |
| --- | --- | --- | --- |
| `azure` | V25 | 127 icons | <https://learn.microsoft.com/en-us/azure/architecture/icons/> |
| `aws` | 2026-07-31 | 101 icons | <https://aws.amazon.com/architecture/icons/> |
| `gcp` | legacy-2026-11 | 114 icons | <https://cloud.google.com/icons> |
| `k8s` | main | 34 icons | <https://github.com/kubernetes/community/tree/main/icons> |
| `generic` | 1.0 | 14 icons, committed | DocForge's own drawings |

`generic` ships with DocForge: `generic/user`, `generic/browser`,
`generic/phone`, `generic/server`, `generic/database`, `generic/queue`,
`generic/cloud`, `generic/internet`, plus the group fallbacks
`generic/account`, `generic/region`, `generic/network`, `generic/subnet`,
`generic/zone` and `generic/resource-group`. They are the fallback the cloud
style uses for an element or group without a vendor icon. Each has a committed
`@2x.png` fallback next to its SVG, so Word and PowerPoint draw the same icons.

Each pack folder holds `pack.yaml` (source URL, release, terms), `index.yaml`
(ids, titles, aliases, categories, technologies and the exact file inside the
vendor archive) and `SOURCE.md` (the terms quoted). **No vendor icon file is
committed, not even in tests.** CI fails if one appears under `src/` or
`tests/`.

## Drawing

In `style: classic` and `style: outline` an icon sits **inside** the C4 shape,
above the label, so the box keeps its C4 meaning and the diagram still reads in
greyscale. The icon box is fixed at 24 pt and the shape grows by 24 + 4 pt; every
box in the same grid row grows with it, as a wrapped label does. The icon and
the label are centred as one unit. In `classic` the icon sits on a white rounded
tile so a multi-colour vendor icon stays visible on the dark fill; `outline`
needs no tile. A boundary or a deployment node draws a 16 pt icon on the left of
its header label, which moves right to make room.

## Cloud style

`style: cloud` (or `diagram_style: cloud` in the draft) draws the vendor
architecture look for `deployment`, `c4-container` and `c4-context`: the service
icon at 40 pt is the element, with its name and technology under it and no C4
box. Deployment nodes and boundaries become nested, rounded group frames with a
16 pt header icon and a top-left label; a known vendor group icon also brings
the border colour and dash published with that pack's group icons. A relation
with `step: <n>` draws a numbered circle in the accent colour and a key under
the figure, `1  Label (technology)`. The C4 styles ignore `step` but the check
still warns when the numbers are not 1..n without gaps.

```yaml
type: deployment
style: cloud
elements:
  - {id: web, kind: container, label: Web, technology: Kubernetes}
nodes:
  - {id: region, label: West Europe, technology: Azure region, icon: azure/region, contains: [web]}
relations:
  - {from: web, to: db, label: Writes orders, step: 1}
```


The icon is fitted to its own aspect ratio inside its box (a 32 × 16 icon is
drawn 24 × 12, centred), and is never cropped, rotated or recoloured. The element
label remains the product or element name, next to the icon, as the vendor terms
require.

The three emitters draw the same `SceneIcon`:

- **SVG:** the vendor SVG is inlined as a nested `<svg>` with its own `viewBox`;
  every internal `id`, gradient and `url(#…)` reference is prefixed per
  occurrence, so two icons never share an id.
- **Word and PowerPoint:** a picture whose main `a:blip` embed is the PNG
  fallback, with the SVG in the `asvg:svgBlip` extension. Without a PNG fallback
  the icon is skipped and the build warns; LibreOffice is not proof, so verify
  Word and PowerPoint with a probe document.
- **Legend:** the key gains an **Icons:** row listing each icon used, with its
  title, in the order it first appears. The label is plain text, with no line
  symbol of its own.

Media file names derive from the icon's SHA-256, so the same input and the same
cache produce the same bytes.

## Themes

`icon_theme` maps a `technology:` string to an icon through the pack index,
without naming an icon on every element:

```yaml
icon_theme: azure            # one pack
icon_theme: [azure, generic] # priority order
elements:
  - {id: orders, kind: container, label: Orders, technology: Kubernetes}
  - {id: legacy, kind: container, label: Legacy, technology: Go, icon: none}
```

The same field is accepted in the draft front matter, where it becomes the
default for every diagram; a diagram's own `icon_theme` wins. The whole
technology string is matched case-insensitively against the index's
`technologies` and `aliases` first, then the longest alias contained in the
string. An explicit `icon:` always wins, and `icon: none` opts one element out.

`docforge diagram <draft> --print-layout` prints each element with the canonical
icon it resolved to, so the author can freeze the choice in the YAML.

## D2

The D2 importer reads `id.icon: <url>` and maps the URL by its file name against
the pack indexes, so the common icon CDNs for AWS, Azure, Google Cloud and
Kubernetes work without a separate mapping table. A URL it cannot map is
ignored with a note that names the line.

## Validation

`docforge validate`, `docforge diagram` and the API check every icon:

- an unknown pack or name is an **error**, with up to three full ids taken from
  the index's names, aliases and vendor file names, closest first (for example
  "did you mean 'gcp/gke'?"). A name that belongs to another pack is named:
  "unknown icon 'azure/gke'; 'gke' is a Google Cloud icon: gcp/gke";
- a known icon whose pack is not synced is a **warning**: "icon pack azure is
  not installed; run `docforge icons sync azure`", and the diagram renders
  without the icon;
- a pin to a release that is not synced is a **warning** with the same fallback.

`docforge icons list` shows what is available, and `docforge icons show` explains
one id.

## Provenance

When a release is published, `manifest.json` records every icon it used:

```json
"icons": [{"id": "azure/aks", "pack": "azure", "release": "V25", "sha256": "..."}]
```

`docforge verify` compares each record with the cache and reports an icon whose
release is missing or whose bytes changed, so a diagram can be reproduced with
the exact artwork it was published with.
