"""MCP resource providers for DocForge."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from docforge.profiles import load_profiles

FALLBACK_WRITING_RULES = """## Writing Rules

These rules apply to every CV and cover letter. Never add data the profile does not support.

1. **Facts before adjectives.** Prefer what happened, with its scale and outcome, over how good it was.
2. **Evidence is enforced.** `validate` and `publish` fail on any figure, month and year, company, technology or contact detail in a draft that is not in `profile.md`. If it is true, add it to the profile with the user's confirmation. Never move an item out of "Por confirmar" or "Limits" without it. A term from "Limits" may appear only in a sentence that denies it. Use `evidence_allow` in the frontmatter only for wording that is not a claim, such as a translated job title; each use is shown as a warning.
3. **Ask for what only the user knows.** Before drafting a cover letter, ask for one real episode and why this company. Never invent them or fill them in from the offer.
4. **Do not rewrite from scratch.** Start each new version from the latest draft and change only what the offer or the user requires.
5. **Style is reviewed, not scored.** Run `uv run docforge lint <workspace_dir>`, which only warns. It uses `resources/voice.md` when available. Do not add an AI detector or chase a score.
6. **Keep the evidence check on.** Never disable it for CVs or cover letters in a project profile, or change a draft's `doc_type` to avoid it.
7. **The user has the last word.** End every document by asking the user to read it aloud and make their corrections."""

DIAGRAM_TYPES_SUMMARY = """# DocForge Diagram Grammar & Types

DocForge supports declarative diagrams embedded directly in Markdown drafts or as standalone YAML files.

## Supported Diagram Types

- `c4-context`: High-level system context diagram showing people, the system in scope, and external systems.
- `c4-container`: Containers within the system boundary (applications, datastores, APIs).
- `c4-component`: Components inside a single container.
- `deployment`: Infrastructure nodes, deployment environments, and hosted containers.
- `sequence`: Actor-to-system or service-to-service message interaction sequences.
- `swimlane`: Swimlane workflow diagrams with lanes and stages.
- `dataflow`: Process dataflow and transformation pipelines.
- `capability-map`: Nested L1-L3 business capabilities coloured by a 1-5 heat scale.
- `context-map`: DDD bounded contexts coloured by subdomain type, related by Evans's context-mapping patterns.
- `layered-view`: ArchiMate-style layers (strategy, business, application, technology, physical) with ArchiMate relationships.
- `class-diagram`: UML 2.5.1 class notation (compartments, visibility, association, aggregation, composition, generalization, realization, dependency, multiplicities).
- `er-diagram`: entity-relationship diagram in Information Engineering (crow's foot) notation, with primary and foreign keys.
- `state-machine`: UML 2.5.1 behavior state machine (initial, final and choice pseudostates; entry/do/exit; `trigger [guard] / effect` transitions).
- `module-dependencies`: module uses relation as a graph or, with `view: dsm`, a dependency structure matrix (row depends on column); cycles and upward layer dependencies are flagged.
- `value-stream`: value stream stages from the triggering stakeholder to the value item, with enabling capabilities.

## Top-Level Fields

- `type`: (required) One of the supported diagram types.
- `title`: (optional) Caption displayed below the diagram figure.
- `style`: (optional) `classic` (filled boxes), `outline` (transparent shapes with coloured border) or `cloud` (vendor icons, group frames and numbered steps for deployment, c4-container and c4-context).
- `legend`: (optional) `auto` (automatic key) or `none`.
- `orientation`: (optional) `auto`, `portrait`, or `landscape`.
- `elements`: (required for C4 and deployment) List of nodes and containers.
- `boundaries`: (optional) Groups containing element IDs.
- `relations`: (optional) Links (`from`, `to`, `label`, `technology`).

## Element Kinds & Shapes

- `kind`: `person`, `system`, `container`, `component`, `node`, `database`, `queue`.
- `shape`: `web-browser`, `mobile-app`, `folder`, `bucket`, `terminal`.
- `external`: `true` or `false` (external systems styled in grey).

## Sequence Diagram Fields

- `participants`: List of actor and component names.
- `messages`: List of interactions (`from`, `to`, `label`).
- `fragments`: Optional loop, alt, or opt blocks enclosing messages."""


def get_profiles_resource(root: Optional[Path] = None) -> str:
    profiles = load_profiles(root)
    lines = ["# DocForge Document Profiles\n"]
    for name, prof in profiles.items():
        lines.append(f"## Profile: `{name}`")
        lines.append(f"- Default formats: {', '.join(prof.default_formats)}")
        lines.append(f"- Default template: {prof.default_template}")
        req = (
            ", ".join(prof.required_frontmatter)
            if prof.required_frontmatter
            else "none"
        )
        lines.append(f"- Required frontmatter: {req}")
        lines.append("- Checks:")
        checks_dict = (
            prof.checks.model_dump()
            if hasattr(prof.checks, "model_dump")
            else prof.checks.__dict__
        )
        for check, enabled in checks_dict.items():
            lines.append(f"  - `{check}`: {enabled}")
        lines.append("")
    return "\n".join(lines)


def get_writing_rules_resource(root: Optional[Path] = None) -> str:
    if root is not None:
        agents_path = root / "AGENTS.md"
        if agents_path.is_file():
            content = agents_path.read_text(encoding="utf-8")
            start = content.find("## Writing Rules")
            if start != -1:
                end = content.find("\n## ", start + 16)
                if end != -1:
                    return content[start:end].strip()
                return content[start:].strip()
    return FALLBACK_WRITING_RULES


def get_diagram_types_resource(root: Optional[Path] = None) -> str:
    return DIAGRAM_TYPES_SUMMARY
