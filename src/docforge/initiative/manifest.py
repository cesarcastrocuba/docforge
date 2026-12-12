"""Load and validate ``workspace/initiative/<slug>/initiative.yaml``."""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Optional

import yaml
from jsonschema import Draft202012Validator

from docforge.initiative.models import (
    Assumption,
    Initiative,
    InitiativeError,
    Issue,
    Member,
)

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"
MANIFEST_NAME = "initiative.yaml"
DEFAULT_ASSUMPTIONS = "assumptions.yaml"
DEFAULT_CHANGELOG = "CHANGELOG.md"


def _schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def _pointer(error) -> str:
    parts = [str(part) for part in error.absolute_path]
    text = ".".join(parts)
    return text or "(root)"


def schema_issues(
    data: Any, schema_name: str, filename: str, file: Optional[str] = None
) -> list[Issue]:
    """Every schema violation, in a stable order, with a readable location."""
    validator = Draft202012Validator(
        _schema(schema_name), format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    errors = sorted(
        validator.iter_errors(data),
        key=lambda error: (list(map(str, error.absolute_path)), error.message),
    )
    return [
        Issue(
            code=(
                "initiative_manifest_invalid"
                if schema_name == "initiative"
                else f"initiative_{schema_name}_invalid"
            ),
            severity="error",
            message=f"{filename}: {_pointer(error)}: {error.message}",
            file=file,
        )
        for error in errors
    ]


def _iso_dates(value: Any) -> Any:
    """PyYAML reads an unquoted date as ``datetime.date``; the schema wants a string."""
    if isinstance(value, dict):
        return {
            key: item.isoformat()
            if key == "date" and isinstance(item, (date, datetime))
            else _iso_dates(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_iso_dates(item) for item in value]
    return value


def normalise_member_path(value: str) -> str:
    """A project-relative posix path, without ``./`` noise."""
    text = str(value).replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    return PurePosixPath(text).as_posix()


def initiative_directory(root: Path, slug: str) -> Path:
    return Path(root) / "workspace" / "initiative" / slug


def load_manifest(
    root: Path, slug: str
) -> tuple[Path, dict[str, Any], list[Issue]]:
    """Read the manifest and report shape problems without hiding a usable mapping."""
    directory = initiative_directory(root, slug)
    path = directory / MANIFEST_NAME
    if not path.is_file():
        raise InitiativeError(
            "initiative_not_found",
            f"No initiative manifest at {path}. Run 'docforge initiative new {slug} --title ...' first.",
        )
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise InitiativeError(
            "initiative_manifest_invalid",
            f"Cannot read {path}: {error}",
        ) from error
    raw = _iso_dates(raw)
    if not isinstance(raw, dict):
        issue = Issue(
            code="initiative_manifest_invalid",
            severity="error",
            message=f"{MANIFEST_NAME}: expected a mapping of fields to values",
            file=_relative(path, root),
        )
        return path, {}, [issue]
    issues = schema_issues(raw, "initiative", MANIFEST_NAME, _relative(path, root))
    return path, raw, issues


def _relative(path: Path, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except (OSError, ValueError):
        return Path(path).as_posix()


def write_manifest(path: Path, raw: dict[str, Any]) -> Path:
    """Write the manifest in a stable, human-readable order."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            raw,
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
        ),
        encoding="utf-8",
    )
    return path


def resolve_members(
    root: Path, raw: dict[str, Any], manifest_file: str
) -> tuple[list[Member], list[Issue]]:
    """Turn manifest entries into buildable drafts, reporting what cannot be one."""
    from docforge.renderers.base import parse_draft_markdown

    root = Path(root).resolve()
    entries = raw.get("members")
    if not isinstance(entries, list):
        return [], []
    members: list[Member] = []
    issues: list[Issue] = []
    seen: dict[Path, str] = {}
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            continue
        declared = normalise_member_path(entry["path"])
        role = entry.get("role") if isinstance(entry.get("role"), str) else None
        absolute = (root / declared).resolve()
        label = f"members.{index}.path"
        if Path(declared).is_absolute() or not absolute.is_relative_to(root):
            issues.append(
                Issue(
                    code="initiative_member_not_buildable",
                    severity="error",
                    message=(
                        f"{label}: '{entry['path']}' must stay inside the project root"
                    ),
                    file=manifest_file,
                )
            )
            continue
        if not absolute.exists():
            issues.append(
                Issue(
                    code="initiative_member_not_buildable",
                    severity="error",
                    message=f"{label}: '{declared}' does not exist",
                    file=manifest_file,
                )
            )
            members.append(Member(path=declared, absolute=absolute, role=role))
            continue

        draft = absolute / "draft.md" if absolute.is_dir() else absolute
        if not draft.is_file():
            issues.append(
                Issue(
                    code="initiative_member_not_buildable",
                    severity="error",
                    message=f"{label}: '{declared}' has no draft.md",
                    file=manifest_file,
                )
            )
            members.append(Member(path=declared, absolute=absolute, role=role))
            continue
        resolved = draft.resolve()
        if resolved in seen:
            issues.append(
                Issue(
                    code="initiative_member_duplicate",
                    severity="error",
                    message=(
                        f"{label}: '{declared}' points at the same draft as "
                        f"'{seen[resolved]}'"
                    ),
                    file=manifest_file,
                )
            )
        else:
            seen[resolved] = declared

        member = Member(path=declared, absolute=absolute, role=role, draft=draft)
        try:
            ir = parse_draft_markdown(draft, root=root)
        except Exception as error:  # A broken draft is one finding, not a crash.
            member.parse_error = str(error)
            issues.append(
                Issue(
                    code="initiative_member_not_buildable",
                    severity="error",
                    message=f"{label}: '{declared}' is not a buildable draft: {error}",
                    file=manifest_file,
                )
            )
        else:
            member.ir = ir
            member.doc_type = ir.frontmatter.doc_type
            member.title = ir.frontmatter.title
            raw_frontmatter = ir.raw_frontmatter or {}
            version = raw_frontmatter.get("version")
            status = raw_frontmatter.get("status")
            member.version = str(version) if version is not None else None
            member.status = str(status) if status is not None else None
        members.append(member)
    return members, issues


def load_assumptions(
    root: Path, raw: dict[str, Any], directory: Path
) -> tuple[list[Assumption], Optional[Path], list[Issue]]:
    """Read the optional register, returning only entries the schema accepted."""
    declared = raw.get("assumptions")
    configured = bool(declared)
    path = directory / (str(declared) if configured else DEFAULT_ASSUMPTIONS)
    if configured and not path.resolve().is_relative_to(directory.resolve()):
        return (
            [],
            path,
            [
                Issue(
                    code="initiative_assumptions_invalid",
                    severity="error",
                    message=f"assumptions: '{declared}' must stay inside the initiative folder",
                    file=_relative(directory / MANIFEST_NAME, root),
                )
            ],
        )
    if not path.is_file():
        if configured:
            return (
                [],
                path,
                [
                    Issue(
                        code="initiative_assumptions_invalid",
                        severity="error",
                        message=f"assumptions: '{declared}' does not exist",
                        file=_relative(directory / MANIFEST_NAME, root),
                    )
                ],
            )
        return [], None, []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        return (
            [],
            path,
            [
                Issue(
                    code="initiative_assumptions_invalid",
                    severity="error",
                    message=f"Cannot read {path}: {error}",
                    file=_relative(path, root),
                )
            ],
        )
    data = _iso_dates(data)
    if data is None:
        data = []
    issues = schema_issues(
        data, "assumptions", path.name, _relative(path, root)
    )
    if issues:
        return [], path, issues
    assumptions = [
        Assumption(
            id=item["id"],
            statement=item["statement"],
            status=item["status"],
            owner=item["owner"],
            date=item["date"],
            source=item.get("source"),
            correction=item.get("correction"),
            affects=[str(value) for value in item.get("affects", [])],
        )
        for item in data
    ]
    duplicates = sorted(
        {item.id for item in assumptions if [a.id for a in assumptions].count(item.id) > 1}
    )
    if duplicates:
        issues.append(
            Issue(
                code="initiative_assumptions_invalid",
                severity="error",
                message=f"{path.name}: duplicate assumption id(s): {', '.join(duplicates)}",
                file=_relative(path, root),
            )
        )
    return assumptions, path, issues


def load_initiative(root: Path, slug: str) -> Initiative:
    """Load every part of a package; findings stay on the object for validate/status."""
    root = Path(root).resolve()
    manifest_path, raw, issues = load_manifest(root, slug)
    directory = manifest_path.parent
    members, member_issues = resolve_members(
        root, raw, _relative(manifest_path, root)
    )
    assumptions, assumptions_path, assumption_issues = load_assumptions(
        root, raw, directory
    )
    issues = [*issues, *member_issues, *assumption_issues]

    changelog_name = raw.get("changelog") if isinstance(raw.get("changelog"), str) else None
    changelog_path = directory / (changelog_name or DEFAULT_CHANGELOG)
    if not changelog_path.resolve().is_relative_to(directory.resolve()):
        issues.append(
            Issue(
                code="initiative_manifest_invalid",
                severity="error",
                message=(
                    f"changelog: '{changelog_name}' must stay inside the initiative folder"
                ),
                file=_relative(manifest_path, root),
            )
        )
        changelog_path = directory / DEFAULT_CHANGELOG
    return Initiative(
        root=root,
        slug=slug,
        directory=directory,
        manifest_path=manifest_path,
        raw=raw,
        issues=issues,
        members=members,
        assumptions=assumptions,
        assumptions_path=assumptions_path,
        changelog_path=changelog_path,
    )


def known_record_ids(initiative: Initiative, doc_type: str) -> set[int]:
    """Numbers of a numbered type this package can refer to.

    The pack that owns the type lists the project's records through its
    ``known_record_ids`` hook (docs/packs/pack-api.md); the members' own numbers
    count too.
    """
    from docforge.packs import PackError, pack_for, pack_hook

    known: set[int] = set()
    try:
        field = pack_for(doc_type, initiative.root).id_field(doc_type)
    except PackError:
        field = None
    try:
        hook = pack_hook(doc_type, "known_record_ids", initiative.root)
        if hook is not None:
            known.update(hook(doc_type, initiative.root, None))
            for member in initiative.members:
                if member.draft is not None:
                    known.update(hook(doc_type, initiative.root, member.draft.parent))
    except Exception:  # The owning pack is optional for a project.
        pass
    if field:
        known.update(
            number
            for number in (member.record_number(field) for member in initiative.members)
            if number is not None
        )
    return known


def _record_reference(initiative: Initiative, reference: str):
    """``(prefix, doc_type, number)`` for a reference such as ``ADR-0003``, or None."""
    from docforge.packs import record_prefixes

    prefixes = record_prefixes(initiative.root)
    if not prefixes:
        return None
    pattern = "|".join(re.escape(prefix) for prefix in prefixes)
    match = re.match(rf"^({pattern})-(\d{{1,4}})$", reference.strip(), re.IGNORECASE)
    if match is None:
        return None
    prefix = next(item for item in prefixes if item.lower() == match.group(1).lower())
    return prefix, prefixes[prefix], int(match.group(2))


def resolve_affects(
    initiative: Initiative, reference: str
) -> tuple[Optional[Member], Optional[str]]:
    """Resolve a record reference such as ``ADR-0003``, or a member path.

    Returns ``(member, error)``. The member is None when the reference names a
    known record that is not one of this package's members.
    """
    from docforge.packs import pack_for

    record = _record_reference(initiative, reference)
    if record:
        prefix, doc_type, number = record
        if number not in known_record_ids(initiative, doc_type):
            return None, f"assumption affects unknown {prefix}: {reference}"
        field = pack_for(doc_type, initiative.root).id_field(doc_type)
        for member in initiative.members:
            if field and member.record_number(field) == number:
                return member, None
        return None, None
    normalised = normalise_member_path(reference)
    for member in initiative.members:
        if normalise_member_path(member.path) == normalised:
            return member, None
    return None, f"assumption affects unknown member: {reference}"
