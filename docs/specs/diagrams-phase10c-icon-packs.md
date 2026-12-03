# Diagrams phase 10c: the icon model, icon packs and `docforge icons`

Part of [phase 10](diagrams-phase10-cloud-icons.md). Branch `diagrams-10c-icons`, from
`diagrams-10`. Runs in parallel with 10a and 10b: do not touch layout, routing or the
emitters' drawing code. Rendering icons is 10d; this phase gives 10d a resolved icon to draw.

Read the **Licensing decision** in the phase 10 plan first. It is a hard rule: **no vendor
icon file (SVG, PNG or archive) is ever committed**, not even in tests.

## Model

- `icon: Optional[str]` on `Element`, `Boundary` and `DeploymentNode`. Format
  `<pack>/<name>`, lower case, `[a-z0-9-]`, e.g. `gcp/gke`, `azure/kubernetes-services`,
  `aws/eks`, `k8s/pod`, `generic/user`.
- Optional diagram-level `icons:` pinning a release per pack:
  `icons: {azure: "V25", gcp: "2026-11"}`. Without a pin the newest synced release is used,
  and the build records which one (see Provenance).
- Validation (in `validate.py` / `deployment.check_deployment`, and through the API):
  - unknown pack or unknown name → **error**, with up to three suggestions from the index
    (names and aliases, closest first);
  - known id whose pack is not synced on this machine → **warning** "icon pack azure is not
    installed; run `docforge icons sync azure`", and the diagram renders without the icon;
  - a pin to a release that is not synced → warning, same fallback.
- `diagram_to_yaml`, `deployment_to_yaml` and `--print-layout` keep `icon` and `icons`.
- The Mermaid and D2 importers leave `icon` unset (10d maps D2 icons).

## Packs as data

```
src/docforge/diagrams/icons/
  __init__.py          # public API below
  packs/<pack>/pack.yaml   # committed: source URL, release, terms summary, archive layout
  packs/<pack>/index.yaml  # committed: DocForge ids -> file inside the vendor archive
  packs/<pack>/SOURCE.md   # committed: URL, release, date read, the terms quoted
  packs/generic/           # committed: DocForge's own simple icons (user, browser, phone,
                           # server, database, queue, cloud, internet), drawn for DocForge
```

- `index.yaml` entries: `id`, `file` (path inside the archive), `title` (the vendor's product
  name, drawn next to the icon), `aliases` (other names and abbreviations), `category`,
  `technologies` (strings authors write in `technology:`, used by 10d themes).
- Packs: `azure` (Azure Public Service Icons, the V25 archive linked from
  learn.microsoft.com/azure/architecture/icons), `aws` (AWS Architecture Icons asset package,
  linked from aws.amazon.com/architecture/icons), `gcp` (Google Cloud icons,
  cloud.google.com/icons), `k8s` (kubernetes/community icons), `generic` (ours, committed).
- Index scope: the services an architect draws most, at least 60 for azure, aws and gcp each
  (compute, containers, serverless, storage, databases, messaging and streaming, networking
  including VPN/gateways/firewall/DNS/load balancers/private endpoints, identity, security and
  key management, monitoring, AI), plus the group icons used for frames (account or
  subscription, region, VPC/VNet, subnet, availability zone, resource group). Verify every
  `file` against the real archive layout: download each archive once into your scratch
  directory (outside the repository), build the index from it, then delete the download.
  Never copy an icon into the repository.
- `generic` icons are simple original SVGs (strokes and circles, 24×24 viewBox) written for
  DocForge; they are the fallback the cloud style uses for elements without a vendor icon.

## Cache and sync

- Cache root: `$DOCFORGE_ICON_DIR`, else `$XDG_CACHE_HOME/docforge/icons`, else
  `~/.cache/docforge/icons`. Layout `<root>/<pack>/<release>/` with the SVGs extracted under
  their DocForge ids (`gke.svg`), a PNG fallback per icon (`gke@2x.png`, 128 px square box,
  transparent background, aspect ratio kept), and `manifest.json` (pack, release, source URL,
  archive SHA-256, per-icon SHA-256 of the SVG and PNG, date synced).
- PNG fallback: render the SVG with WeasyPrint to PDF and convert with `pdftocairo -png
  -transp -singlefile -scale-to 128` (both are already available; add no dependency). If a
  tool is missing, sync still stores the SVG and warns that DOCX/PPTX will lack the fallback.
- `docforge icons sync <pack> [--from <zip>] [--release <r>] [--accept-terms]`:
  downloads the archive from `pack.yaml`'s URL (or reads `--from`), prints the vendor terms
  from `SOURCE.md`, and refuses without `--accept-terms` the first time per pack (remember
  acceptance in the cache). Extracts only indexed icons. Idempotent. Network only here, never
  during build or validate.
- `docforge icons list [<pack>] [--search <text>]`: ids, titles, synced or not.
- `docforge icons status`: packs, releases synced, cache path, terms accepted.
- `docforge icons show <id>`: the resolved file paths, title, pack and release.
- Every command supports `--json` (Result/Problem envelope, like the rest of the CLI) and has
  an API function in `docforge.api`.

## Public API for 10d

```python
@dataclass(frozen=True)
class ResolvedIcon:
    id: str            # "gcp/gke"
    title: str         # "Google Kubernetes Engine"
    pack: str
    release: str
    svg: bytes         # the vendor SVG, unmodified
    png: bytes | None  # the fallback, None if not generated
    width: float       # intrinsic aspect from the SVG viewBox
    height: float
    sha256: str        # of svg

def resolve_icon(icon_id: str, pins: Mapping[str, str] | None = None) -> ResolvedIcon | None
def icon_problems(icon_id: str, pins=None) -> list[Problem]   # used by validation
def find_icons(text: str, pack: str | None = None) -> list[IndexEntry]  # used by themes
```

## Provenance

When a document build resolves icons, the release `manifest.json` (Platform B) records, per
icon used, `id`, `pack`, `release`, `sha256`. `docforge verify` reports a mismatch if the
cache now holds a different file for the same release.

## Acceptance

- Tests run with a fake pack built from synthetic SVGs in a temporary cache
  (`DOCFORGE_ICON_DIR`) and a synthetic zip; no network in tests (mark one opt-in test
  `@pytest.mark.network` that syncs the real `generic`-free azure archive, skipped by default).
- Tests: model validation (unknown id with suggestions, missing pack warning, pin), YAML
  round trip, sync from a zip (extraction, PNG fallback when tools exist, manifest, terms
  gate, idempotence), list/status/show with `--json`, provenance record.
- A check in the test suite that fails if any file under `src/` or `tests/` looks like a
  vendor icon (an SVG whose path is under `packs/azure|aws|gcp|k8s`), so the licensing rule
  is enforced by CI.
- Docs: `docs/diagram-icons.md` (how to sync, ids, pins, terms, cache, offline use with
  `--from`), linked from README and `docs/specs/diagrams.md`.
- Run only the tests you add and `tests/test_diagram*` while iterating; the full suite once
  at the end, alone (about 50 minutes; never two at once).

## Report

Write `REPORT.md` in the worktree root: files, index counts per pack, how each archive was
verified (URL, release, date, SHA-256), tests, anything left.
