# Diagrams phase 10: layout quality, official cloud icons and a cloud style

Status: **implemented** (branch `diagrams-10`). Each sub-phase has its own spec:

| Phase | Spec | Scope | Depends on |
|---|---|---|---|
| 10a | [diagrams-phase10a-labels.md](diagrams-phase10a-labels.md) | Labels, frames and the visual check | — |
| 10b | [diagrams-phase10b-placement.md](diagrams-phase10b-placement.md) | Fewer crossings, compact deployment layout, page fit | — |
| 10c | [diagrams-phase10c-icon-packs.md](diagrams-phase10c-icon-packs.md) | `icon:` model, icon packs, `docforge icons`, licensing | — |
| 10d | [diagrams-phase10d-icon-rendering.md](diagrams-phase10d-icon-rendering.md) | Icons inside C4 shapes in SVG, DOCX and PPTX; themes; D2 | 10c |
| 10e | [diagrams-phase10e-cloud-style.md](diagrams-phase10e-cloud-style.md) | `style: cloud`, the Azure Architecture Center / AWS look | 10a, 10b, 10d |

10a, 10b and 10c run in parallel. 10a and 10b both touch `deployment.py`, in different
functions (10a: scene building and label placement; 10b: `_arrange` and positions); they
merge in that order.

## Why

Architects compare DocForge's deployment diagrams with the Azure Architecture Center and the
AWS Solutions Library, which use the vendors' official icons. DocForge draws plain C4 boxes.
In real use the larger cost was layout. A measured test bed (a private migration blueprint,
four diagrams, rendered without manual `at:`) showed:

- **Context diagram, auto layout:** two relation labels drawn on top of each other in the
  centre, four lines crossing between the first and second row.
- **Container diagram, auto layout:** two relation lines crossing in the middle of their
  labels; the system boundary grew around one column only, so the elements read out of order.
- **Deployment diagram:** relation labels paint over deployment-node borders (the frame
  edge is cut where a label sits on it), a relation runs through a node's header text,
  a diagonal line crosses a node frame, and about a third of the page is empty vertical gap
  between the cloud nodes.

The manual grids fix the C4 diagrams, at the cost of hand-placing every element.

## Two looks from one model

Authors describe the architecture once and choose how to draw it:

| | `style: classic` / `outline` (C4) | `style: cloud` (vendor look) |
|---|---|---|
| Main mark | Box with name, `[type: technology]`, description | The service icon, with the name under it |
| Grouping | Boundaries and deployment nodes as frames | Nested group frames (account or subscription, region, network, subnet), each with a small icon and label in its top-left corner |
| Flow | Labelled arrows | Arrows with numbered step markers, the steps explained under the figure |
| Audience | Architecture and business | Infrastructure, operations, cloud reviewers |

In C4 styles an icon sits inside the box, above the label, so C4 semantics survive and the
diagram still reads in greyscale. In the cloud style the icon is the element.

## What exists elsewhere (checked 2026-11-26)

| Project | Approach | Licence | Notes |
|---|---|---|---|
| mingrammer/diagrams | Python + Graphviz, official icons for AWS, Azure, GCP, K8s | MIT | De facto standard; most diagram MCP servers wrap it |
| patrickchugh/terravision | Terraform or JSON to diagram, MCP, official icons | AGPL-3.0 | Reference only; do not vendor its code |
| awslabs/diagram-as-code | YAML to AWS-style diagrams | Apache-2.0 | AWS only; good model for group frames |
| d2lang/d2 | Diagram language with `icon:` by URL | MPL-2.0 | DocForge already imports D2, without icons |
| structurizr | C4 as code with icon themes | Apache-2.0 | Themes map element tags to icons |

Conclusion: keep DocForge's own layout and renderers (SVG, native DOCX and PPTX shapes); add
icons as data, and borrow ideas (Structurizr's tag-to-icon themes, D2's `icon:` field,
diagram-as-code's group frames), not dependencies. No Graphviz in the core.

## Licensing decision

Read on 2026-11-27:

- **Microsoft** (learn.microsoft.com/azure/architecture/icons): "Microsoft permits the use of
  these icons in architectural diagrams, training materials, or documentation. You can copy,
  distribute, and display the icons only for the permitted use unless granted explicit
  permission by Microsoft." Do not crop, flip, rotate, distort or change the shape; put the
  product name near the icon.
- **AWS** (aws.amazon.com/architecture/icons): customers and partners may use the toolkits to
  create architecture diagrams and put icons in whitepapers, presentations, data sheets and
  posters. The icons are AWS copyright; no explicit permission to bundle them in a tool.
  Same do-not-modify rules.
- **Google Cloud** (cloud.google.com/icons): offered for architecture diagrams. A licence for
  the artwork was not confirmed on Google's own pages.

Therefore:

1. The repository ships **no vendor icon files**. It ships each pack's own index data
   (DocForge ids, aliases, technology names, the file name inside the vendor archive) and
   `SOURCE.md` with the URL, release, date and the terms above.
2. `docforge icons sync <pack>` downloads the vendor archive (or reads one the user
   downloaded, `--from <zip>`) into the user's cache. The user accepts the vendor's terms
   there; the command prints them and requires `--accept-terms` the first time.
3. Documents DocForge renders may contain icons: that is the permitted use.
4. Renderers keep the icon's aspect ratio and never crop, rotate or recolour it, and the
   product name is always drawn next to the icon.
5. Tests use small synthetic SVG icons written for the test suite, never vendor files.

## Open questions (resolved)

- Icon inside the C4 shape or replacing it? Inside in C4 styles; replacing it in `cloud`.
- One icon size? Fixed per style (C4: 24 pt; cloud: 40 pt), never scaled with the element.
- Do Word's SVG pictures render reliably? Word needs the PNG fallback; verify with a probe
  document and screenshots from Word before calling 10d done (LibreOffice is not proof).
