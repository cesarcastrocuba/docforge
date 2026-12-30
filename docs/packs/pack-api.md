# Pack API

The core of DocForge does not know any concrete pack. Everything a pack adds
beyond profiles, templates and scaffolds reaches the core through the
declarations and hooks on this page, and the core finds them the same way for a
built-in pack, a project pack under `packs/` and an installed pack. See
[packs.md](authoring.md) for the pack layout and discovery order.

## Version

```yaml
pack_api: 1
```

`pack_api` is the version of this contract that the pack was written for. A
pack that leaves it out is read as version 1. A pack that asks for a version
the installed DocForge does not support fails to load with a message that
names the pack and both versions. The version goes up only when a declaration
or hook changes in a way an existing pack would notice; adding an optional one
does not change it.

## Declarations in `pack.yaml`

All of them are optional.

### `numbered`

Document types whose drafts live in `NNNN-<slug>` folders. The short form maps
a type to its id field; the long form also gives the prefix of a reference to a
record, such as `ADR-0003`.

```yaml
numbered:
  adr: {field: adr_id, prefix: ADR}
  rfc: rfc_id
```

With a `prefix`:

- an initiative's assumption may say `affects: [ADR-0003]`;
- the initiative's outline titles a member `ADR-0003: <title>`;
- a corrected assumption warns when the record it affects was not changed after
  the correction.

Known numbers come from the pack's `known_record_ids` hook when it has one,
plus the numbers of the initiative's members.

### `family`

The family a pack's types belong to in the catalog and in example repositories.

```yaml
family:
  id: architecture
  title: Architecture
  repositories: true   # example repositories may use this family
  new_command: true    # the type page suggests `docforge new <slug> --type <type>`
  diagram_packs: [architecture, infrastructure, data]
```

The catalog groups repositories by family in the order the packs load. `docforge site
init --family` and the catalog schema accept the families with
`repositories: true`. `diagram_packs` names the DiagramForge packs the family's documents draw
besides `generic`, on the pack page and in `docforge site coverage`; without it, the diagram pack
named like the family (`PLAT-DEC-014`).

### `site`

How the sites show the pack: its name, colour and menu icon (a
[Bootstrap Icons](https://icons.getbootstrap.com/) name), its types grouped by phase,
the role that usually writes each type, and the reading order of a case's
documents when its `site.yaml` gives none.

```yaml
site:
  title: Architecture
  colour: "#0B5D5F"
  icon: building
  diagrams: true
  phases:
    - title: Design
      summary: How one solution is built and why.
      types: [sad, adr]
  roles:
    sad: Solution architect
    adr: Software or application architect
  order: [arch-vision, principles, capability-map, sad, adr]
```

`phases` groups the types on the DocForge site and drives the phase filter of
an example site; `roles` fills the "Usually written by" column of its
Standards table. Both name only the pack's own types. `diagrams: true` puts
the diagram types on the pack's overview page. A role is a guide:
anyone may write any type.

The core joins the orders of all packs in load order. A type that no pack
orders comes after every ordered type, in name order.

### `purposes`

One sentence for each type that has no reference page under
`docs/packs/<pack>-<type>.md`. The DocForge site shows it as the type's purpose.

```yaml
purposes:
  proposal: A technical and commercial proposal for a client.
```

## Hooks in `hooks.py`

A pack may ship `hooks.py` beside `pack.yaml`. The core calls each function
only when the pack defines it and owns the document type in question.

| Function | Called by | Returns |
|---|---|---|
| `data_columns(doc_type)` | `docforge data check` | The names the type's data checks read, as a set of strings, or `None` when the type has no data contract. A declared column outside the set, and not used in the draft, is reported. |
| `known_record_ids(doc_type, root, base)` | initiatives | The record numbers of a numbered type that the project knows, as a set of integers. `base` is the folder of the draft being checked, or `None` for the project. |
| `scaffold_defaults(doc_type, slug, company, role, language)` | `docforge new`, for a type without `scaffolds/<type>.md` | `{"title": ..., "frontmatter": {...}}`. The title replaces the default one; each frontmatter value is set unless the company or role already set that key. |
| `review_depth(doc_type, markdown)` | `docforge lint` | `(rule, message)` pairs, reported as warnings: what a review board would still ask of the draft. The architecture pack uses it for thin ADRs, SADs, RFCs, threat models, interface specs and readiness reviews. |
| `viewer_items(doc_type, frontmatter, draft_path, root)` | `docforge build --formats viewer`, for a draft that is not a deck | `{"mode": ..., "items": [...]}`: a DesignForge viewer mode and its items (`designforge.viewer/1`), or `None`. `frontmatter` is a dict; the paths are strings or `None`. The learning pack gives `cards` for flashcards and `quiz` for a quiz. Return `None` for a type that is read as a web page: it gets no viewer (DesignForge `DF-DEC-008`). |
| `import_scaffold(doc_type, root, slug, topic, language)` | `docforge import`, before the generic scaffold | The paths it created, as a list; one of them is the `draft.md` the import fills. The presentation pack uses it to start a deck with its `brief.md`. |

Hooks get plain values, never core objects, so a pack written against
`pack_api: 1` keeps working while the core changes inside.

## The boundary

`tests/test_pack_boundary.py` reads every core module (everything under
`src/docforge/` outside `src/docforge/packs/<name>/`) and fails when one:

- imports a module from a pack folder; or
- holds a string that is exactly the name of a built-in pack or one of its
  document types, such as `"adr"` or `"curriculum"`.

`generic` is the core's own fallback pack and is allowed. The test lists the
few remaining exceptions by file, each with the reason. See the next section.

## Known exceptions

Slide drafts are a core format: the PPTX renderer, `docforge validate` and the
deck variants read them for any type whose profile turns on `checks.deck`.
Authoring belongs to the presentation pack: `docforge deck` comes from its
`commands.py` and `docforge import` reaches its `import_scaffold` hook.

Some CLI defaults name a pack because the public CLI shows them, such as
`--domain curriculum` and `--family architecture`.

Two names are not couplings, though the test sees them:

- `capability-map` is also a diagram type, so `diagrams/` may name it.
- `api.py` lists the profile check flags, one of which is `checks.proposal`.

Some core capabilities read fields that a pack's types use, such as
`target_company`, `target_role` and `client`. The profile flags `checks.ats`,
`checks.evidence`, `letter`, `cover_page` and `checks.proposal` turn these
capabilities on, and any pack may set them. They name fields, not packs.
