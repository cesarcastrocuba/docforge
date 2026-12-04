# Automate DocForge with Python or JSON

Use the Python API to receive typed results, or add `--json` to the commands below.
Both interfaces run the same operations and quality gates.

```bash
uv run docforge validate workspace/generic/example --json
```

```python
from docforge import api

try:
    result = api.build("workspace/generic/example", formats=["docx", "pdf"])
except api.DocforgeError as error:
    print(error.code, error.message)
else:
    payload = result.model_dump(mode="json")
```

## Result envelope

JSON mode writes exactly one JSON document to stdout. It never writes Rich tables,
progress messages or YAML beside that document. Third-party stdout is suppressed.
Validation findings return a result; operational failures raise `DocforgeError`
in Python and become an unsuccessful result in JSON mode.

```json
{
  "command": "validate",
  "ok": false,
  "data": {"checks": ["markdown_syntax", "unresolved_placeholders", "diagrams", "artifact_freshness"]},
  "problems": [
    {
      "code": "unresolved_placeholders",
      "severity": "error",
      "message": "Found 1 unresolved placeholder(s): ['[TODO]']",
      "file": "workspace/generic/example/draft.md",
      "line": null,
      "ids": []
    }
  ],
  "artifacts": []
}
```

`ok` is false when the operation fails or any problem has severity `error`.
Warnings and information alone do not fail an operation. Problems always contain
`code`, `severity` (`error`, `warning`, `info`), `message`, `file`, `line` and
`ids`. `file` and `line` are null when unavailable, and `ids` is empty unless the
rule names diagram elements, relations or frames. Lines are one-based. Existing
document validators often identify a draft but do not expose a precise source
line.

`artifacts` lists files written by the operation, including build records and
validation previews. Paths in `file`, `artifacts` and release directories are
relative to the discovered project root. Outside a project they are relative to
the current working directory; `..` may identify an external input. Human-only
rendering facts attached to the Python result are excluded from serialization.

## Commands and data

Python names use underscores; the envelope uses CLI command names.
All functions return `api.Result` and never invoke the CLI or print terminal text.
Paths accept strings or `pathlib.Path` objects.

| CLI / Python | `data` | Notes |
| --- | --- | --- |
| `build` / `build(target, formats=None, *, template_dir=None)` | `formats: [str]`, `pages: {format: count}` | Defaults to the document profile's formats; accepts a list or comma-separated string. Only known page counts appear. Artifacts include successful outputs and `.build.json`. |
| `validate` / `validate(target, *, generate_previews=True)` | `checks: [str]` | Lists validation gates run, including profile-enabled gates. Syntax failure stops the remaining checks. Previews are artifacts. |
| `lint` / `lint(target)` | `{}` | Style findings are warnings. |
| `ats-check` / `ats_check(target)` | `files: [{file, format, exists, bytes, pages}]` | One entry for PDF and DOCX. Unknown facts are null; problems contain readability failures. |
| `sources` / `sources(target=None, *, check=False)` | `sources: [{id, title, publisher, date, url, file, facts, origin, used}], retired: [id]` | Merges the draft registry with `resources/sources.yaml`. `check=True` runs citation/source checks only. `target=None` uses the project registry. |
| `diagram` / `diagram(draft, check=True, ...)` | `diagrams: [{index, type, title, orientation}]` | One-based indices; orientation resolves to portrait or landscape with the draft template's geometry. The Python default checks only; CLI default renders SVGs. Invalid diagrams produce problems. |
| `match` / `match(slug)` | `requirements: [{text, status, terms}]` | Status is `covered`, `profile_only`, `absent` or `not_claimable`. Limits remain unclaimable. |
| `status` / `status()` | `applications: [{slug, latest, stale, sent, state}]` | One row per slug; `latest` maps domains to versions or null. Missing artifacts count as stale. Invalid drafts also produce errors. History fields are null when absent. |
| `publish` / `publish(target, *, domain=None, notes=None, force=False, share=False)` | `version`, `directory`, `share` (when `--share`) | Runs validation before publishing. Findings that prevent publication leave data empty. Every release includes `manifest.json` and a `SHA256SUMS.txt` checksum list. With `share=True`, clean copies are written under `share/` and listed in the manifest and checksums. |
| `share` / `share(target=None, *, out=None, keep_notes=False, check=None)` | copies: `output: str`, `files: [{source, output, format, removed, metadata}]`; check: `file`, `traces: [str]`, `clean: bool` | Without `check`, refuses a missing or stale build and writes clean DOCX/PPTX/PDF copies. With `check`, reports traces without changing the file; each trace is an error problem with code `share_trace`. |
| `verify` / `verify(target, version=None, domain=None)` | `release`, `has_manifest`, `artifacts: [{name, status, details}]`, `inputs: [{path, status}]` | Read-only rebuild of a published release. `target` is a release directory or a published slug. Checksums are merged with the manifest verdict. A failing artifact is an error `artifact_different`; an input changed since the release is an info `input_changed`. Legacy releases without a manifest are valid and report `has_manifest: false`. |
| `release` / `release(slug, *, notes=None, force=False)` | `version`, `directory`, `releases: [{version, directory}]` | Builds and validates both documents before publishing either. Top-level fields identify the curriculum release; `releases` identifies both, which can have different version numbers. Failed publication rolls back created releases. |
| `doctor` / `doctor()` | `binaries: {name: facts}`, `packages: {name: facts}`, `plugins: [{kind, ...}]`, `fonts`, `python_version` | Missing requirements are errors; missing optional tools and plugin warnings are warnings. |
| `track` / `track(slug, *, sent=None, to=None, status=None, date=None, notes=None)` | `history: [event]` | No options reads history. Recording requires sent, to and status, and lists `published/applications.yaml` as an artifact. |
| `diff` / `diff(slug, a, b, domain=None)` | `diff: [line]` | Unified diff lines preserve newline characters; read-only. |
| `prep` / `prep(slug, force=False)` | `{}` | The written interview preparation path is in artifacts. |
| `packs` / `packs(name=None)` | `packs: [{name, version, description, doc_types, default_doc_type, application, resources, source, detail, path, files?}]` | Lists the discovered domain packs. With `name`, returns only that pack and its `files`. Source is `project`, `entry-point` or `built-in`. |

Existing command options retain their meaning in JSON mode. For diagram imports,
pass `diagram("import", import_target=..., output=..., fenced=..., diagram_type=...)`;
`data.yaml` contains the import and `diagrams` is empty. Import notes are informational
problems. `print_layout=True` (CLI `--print-layout`) adds `data.layouts`, a list of
computed YAML strings, without writing SVGs. `output` controls the SVG directory
or imported YAML destination. These modes also emit only the result envelope.

`--json` applies to these sixteen commands. Scaffolding and ingestion commands
(`new`, `deck`, `voice`, `ingest`, `convert`) keep their existing interface.
The `docforge initiative` subcommands (`new`, `status`, `build`, `validate`,
`bump`, `publish`) also accept `--json` and emit the same envelope; their
`data` shapes are described in [initiatives](../guides/initiatives.md).

## Stable problem codes

Validation issues use their existing `ValidationIssue.rule` unchanged; diagram
issues use `DiagramProblem.rule` unchanged. This includes `unresolved_placeholders`,
`markdown_syntax`, `callout_unknown`, `missing_artifact`, `stale_artifact`, `max_pages_exceeded`,
`evidence_name`, `evidence_number`, the `ats_*` and `style_*` rules, and `diagram_*` rules such
as `diagram_too_wide` and `diagram_layout_mixed`. Messages are descriptive text;
automations should branch on codes and severity instead of matching messages.

Legacy check labels without a machine identifier are converted to snake_case:
`Legacy Check Name` becomes `legacy_check_name`, `PageLimit` becomes `page_limit`.
An empty label becomes `validation`. No current validation rule needed a renamed
code. `validation_problems` and `diagram_problem` are the single mapping helpers.

The API adds these codes:

| Code | Meaning |
| --- | --- |
| `draft_not_found`, `file_not_found` | Required draft or source file is absent. |
| `project_not_found` | A project is required to choose templates or publish. |
| `render_failed`, `render_warning` | A renderer reported a failure or warning. |
| `plugin_warning` | A renderer/extractor plugin reported a warning. |
| `profile_unavailable` | Match could not inspect profile-only evidence. |
| `invalid_draft` | Status could not parse a draft. |
| `diagram_style` | The draft's diagram style is invalid. |
| `pack_error`, `unknown_pack` | A pack cannot be loaded, or `packs show` named one that does not exist. |
| `diagram_import_missing`, `diagram_import_note` | Import source is absent, or the importer supplied a note. |
| `diagram_syntax` | Diagram scene/layout construction failed. |
| `track_options` | Recording options are incomplete. |
| `citation_unknown`, `citation_retired` | A cited id is absent or retired. |
| `source_file_missing`, `source_unused` | A source copy is absent, or a draft source is never cited. |
| `claim_unsupported`, `citation_fact_mismatch` | A figure lacks a citation, or a cited figure is not in the source facts. |
| `source_duplicate`, `sources_missing`, `sources_parse` | The registry has a duplicate id, is absent, or cannot be parsed. |
| `release_rolled_back` | Publishing failed after release creation; created releases were removed. |
| `share_trace` | `share --check` found a writer trace in the file. |
| `share_tracked_changes` | A DOCX with tracked changes cannot be shared until they are accepted or rejected. |
| `share_target_missing`, `share_no_artifacts`, `share_unsupported_format`, `share_same_file` | Sharing needs a draft, a built artifact, a supported format and a different destination. |
| `release_not_found` | Verify could not find the requested published release. |
| `artifact_different` | Verify found an artifact whose bytes differ from the release or its checksum, or a missing file. |
| `input_changed` | An input changed or disappeared since the release. Informational; it does not fail verification. |
| `<operation>_failed` | Operational filesystem, draft, profile, rendering or application error; operation is the Python function name. |

The last family consists of `build_failed`, `validate_failed`, `lint_failed`,
`ats_check_failed`, `diagram_failed`, `match_failed`, `status_failed`,
`publish_failed`, `share_failed`, `release_failed`, `doctor_failed`, `track_failed`,
`diff_failed`, `sources_failed`, `verify_failed` and `prep_failed`. Duplicate
publication is `publish_failed`. Findings, including missing compiled artifacts,
remain validation problems rather than exceptions.

## Exit codes

| Code | JSON mode |
| --- | --- |
| `0` | `ok: true`. |
| `1` | `ok: false`, including operational failure. |
| `2` | CLI usage error, such as a missing argument or unknown option. Typer's normal usage diagnostic applies; no result envelope is promised. |

Without `--json`, the existing human presentation and exit behavior remain.
In particular, human `doctor` and `status` remain diagnostic commands; JSON mode
uses the envelope's error verdict to determine its exit code.
