"""Create, inspect, build, validate and bump an initiative package."""

from __future__ import annotations

from datetime import date as _date
from pathlib import Path
from typing import Any, Iterable

from docforge.build_state import artifact_problems
from docforge.initiative.manifest import (
    DEFAULT_ASSUMPTIONS,
    DEFAULT_CHANGELOG,
    initiative_directory,
    load_initiative,
    normalise_member_path,
    resolve_affects,
    write_manifest,
)
from docforge.initiative.models import (
    Initiative,
    InitiativeError,
    Issue,
    Member,
    MemberStatus,
    RunReport,
    StatusReport,
)
from docforge.initiative.state import (
    assumption_statuses,
    load_state,
    member_hashes,
    write_state,
)
from docforge.initiative.versions import (
    apply_version,
    bump_version,
    status_rank,
)

ASSUMPTION_STATUSES = ("assumed", "confirmed", "corrected", "retired")


def _relative(path: Path, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except (OSError, ValueError):
        return Path(path).as_posix()


def _buildable_draft(root: Path, value: str) -> Path:
    declared = normalise_member_path(value)
    absolute = (Path(root) / declared).resolve()
    draft = absolute / "draft.md" if absolute.is_dir() else absolute
    if not absolute.is_relative_to(Path(root).resolve()):
        raise InitiativeError(
            "initiative_member_invalid",
            f"'{value}' must stay inside the project root.",
        )
    if not draft.is_file():
        raise InitiativeError(
            "initiative_member_invalid",
            f"'{value}' is not a buildable draft: expected a directory with draft.md.",
        )
    return absolute


def create_initiative(
    root: Path,
    slug: str,
    *,
    title: str,
    owner: str,
    date: str,
    language: str = "en",
    status: str = "draft",
    member_paths: Iterable[str] = (),
) -> Initiative:
    """Scaffold the folder, the manifest and an empty assumptions register."""
    from docforge.scaffold import validate_slug

    root = Path(root).resolve()
    slug = validate_slug(slug)
    if not title.strip():
        raise InitiativeError("initiative_title_invalid", "The package title cannot be empty.")
    if not owner.strip():
        raise InitiativeError("initiative_owner_invalid", "The package owner cannot be empty.")
    if status not in ("draft", "review", "approved"):
        raise InitiativeError(
            "initiative_status_invalid",
            f"Unknown status '{status}'. Use draft, review or approved.",
        )
    if language not in ("en", "es"):
        raise InitiativeError(
            "initiative_language_invalid",
            f"Unknown language '{language}'. Use en or es.",
        )
    try:
        _date.fromisoformat(date)
    except ValueError as error:
        raise InitiativeError(
            "initiative_date_invalid",
            f"'{date}' is not a date of the form YYYY-MM-DD.",
        ) from error
    directory = initiative_directory(root, slug)
    if directory.exists():
        raise InitiativeError(
            "initiative_exists",
            f"Refusing to overwrite existing initiative directory: {_relative(directory, root)}",
        )
    members = []
    seen: set[str] = set()
    for value in member_paths:
        _buildable_draft(root, value)
        declared = normalise_member_path(value)
        if declared in seen:
            raise InitiativeError(
                "initiative_member_duplicate",
                f"'{declared}' is listed more than once.",
            )
        seen.add(declared)
        members.append({"path": declared})
    manifest: dict[str, Any] = {
        "title": title,
        "version": "0.1.0",
        "status": status,
        "owner": owner,
        "date": date,
        "language": language,
        "members": members,
        "assumptions": DEFAULT_ASSUMPTIONS,
        "changelog": DEFAULT_CHANGELOG,
    }
    directory.mkdir(parents=True, exist_ok=False)
    write_manifest(directory / "initiative.yaml", manifest)
    (directory / DEFAULT_ASSUMPTIONS).write_text("[]\n", encoding="utf-8")
    (directory / DEFAULT_CHANGELOG).write_text("# Changelog\n", encoding="utf-8")
    initiative = load_initiative(root, slug)
    hashes, _ = member_hashes(initiative.members, {})
    for record in hashes.values():
        record["changed_on"] = date
    write_state(
        initiative.state_path,
        {
            "version": initiative.version,
            "assumptions": assumption_statuses(initiative.assumptions),
            "members": hashes,
        },
    )
    return initiative


def _artifact_state(member: Member, root: Path) -> tuple[str, list[dict[str, str]]]:
    if member.ir is None or member.draft is None:
        return "unknown", []
    problems = artifact_problems(
        member.draft,
        member.draft.parent,
        root=root,
        formats=member.ir.profile.default_formats,
    )
    if not problems:
        return "fresh", problems
    rules = {problem["rule"] for problem in problems}
    if rules == {"missing_artifact"}:
        return "missing", problems
    return "stale", problems


def _member_validation(member: Member) -> tuple[str, int, int, list[Issue]]:
    if member.ir is None or member.draft is None:
        return "unknown", 0, 0, []
    from docforge import api

    try:
        result = api.validate(member.draft, generate_previews=False)
    except api.DocforgeError as error:
        return (
            "error",
            1,
            0,
            [
                Issue(
                    code=error.code,
                    severity="error",
                    message=error.message,
                    file=member.path,
                )
            ],
        )
    issues = [
        Issue(
            code=problem.code,
            severity=problem.severity,
            message=problem.message,
            file=problem.file,
            line=problem.line,
        )
        for problem in result.problems
    ]
    errors = sum(issue.severity == "error" for issue in issues)
    warnings = sum(issue.severity == "warning" for issue in issues)
    state = "error" if errors else "warning" if warnings else "ok"
    return state, errors, warnings, issues


def status_initiative(root: Path, slug: str) -> StatusReport:
    """A table of members and their build/validation state, plus the assumptions."""
    initiative = load_initiative(root, slug)
    members: list[MemberStatus] = []
    for member in initiative.members:
        build, _ = _artifact_state(member, initiative.root)
        validate, errors, warnings, _ = _member_validation(member)
        members.append(
            MemberStatus(
                member=member,
                build=build,
                validate=validate,
                errors=errors,
                warnings=warnings,
            )
        )
    counts = {name: 0 for name in ASSUMPTION_STATUSES}
    for item in initiative.assumptions:
        counts[item.status] = counts.get(item.status, 0) + 1
    return StatusReport(
        initiative=initiative,
        members=members,
        assumptions=counts,
        issues=initiative.issues,
    )


def build_initiative(
    root: Path, slug: str, *, keep_going: bool = False
) -> RunReport:
    """Build every member in order, stopping at the first failure by default."""
    from docforge import api

    initiative = load_initiative(root, slug)
    issues: list[Issue] = []
    results: list[dict[str, Any]] = []
    failed = False
    for member in initiative.members:
        if failed:
            results.append({"path": member.path, "ok": False, "skipped": True})
            continue
        if member.draft is None or member.ir is None:
            issues.append(
                Issue(
                    code="initiative_member_not_buildable",
                    severity="error",
                    message=f"{member.path} is not a buildable draft.",
                    file=member.path,
                )
            )
            results.append({"path": member.path, "ok": False, "skipped": False})
            failed = not keep_going
            continue
        try:
            result = api.build(member.draft)
        except api.DocforgeError as error:
            issues.append(
                Issue(
                    code=error.code,
                    severity="error",
                    message=error.message,
                    file=member.path,
                )
            )
            results.append({"path": member.path, "ok": False, "skipped": False})
            failed = not keep_going
            continue
        problems = [
            Issue(
                code=problem.code,
                severity=problem.severity,
                message=problem.message,
                file=problem.file,
                line=problem.line,
            )
            for problem in result.problems
        ]
        issues.extend(problem for problem in problems if problem.severity == "error")
        entry = {
            "path": member.path,
            "ok": result.ok,
            "formats": result.data.get("formats", []),
        }
        results.append(entry)
        if not result.ok:
            failed = not keep_going
    return RunReport(initiative=initiative, issues=issues, results=results)


def _consistency_issues(initiative: Initiative) -> list[Issue]:
    issues: list[Issue] = []
    package_status = status_rank(initiative.status)
    state = load_state(initiative.state_path)
    recorded: Any = state.get("members") if isinstance(state.get("members"), dict) else {}

    for member in initiative.members:
        if member.ir is None:
            continue
        if member.version is not None and member.version != initiative.version:
            issues.append(
                Issue(
                    code="initiative_member_version_mismatch",
                    severity="warning",
                    message=(
                        f"{member.path} declares version {member.version}, but the "
                        f"package is {initiative.version}."
                    ),
                    file=member.path,
                )
            )
        member_rank = status_rank(member.status)
        if (
            package_status is not None
            and member_rank is not None
            and member_rank > package_status
        ):
            issues.append(
                Issue(
                    code="initiative_member_status_ahead",
                    severity="warning",
                    message=(
                        f"{member.path} is '{member.status}', ahead of the package's "
                        f"'{initiative.status}'."
                    ),
                    file=member.path,
                )
            )
        _, problems = _artifact_state(member, initiative.root)
        if problems:
            rules = ", ".join(sorted({problem["rule"] for problem in problems}))
            issues.append(
                Issue(
                    code="initiative_member_stale",
                    severity="warning",
                    message=f"{member.path} needs a rebuild ({rules}).",
                    file=member.path,
                )
            )

    for assumption in initiative.assumptions:
        if assumption.status != "corrected":
            continue
        for reference in assumption.affects:
            affected, error = resolve_affects(initiative, reference)
            if error is not None or affected is None or not _has_record_prefix(affected):
                continue
            record = recorded.get(affected.path)
            changed_on = record.get("changed_on") if isinstance(record, dict) else ""
            if not changed_on or str(changed_on) < assumption.date:
                issues.append(
                    Issue(
                        code="initiative_assumption_correction_unreflected",
                        severity="warning",
                        message=(
                            f"{assumption.id} was corrected on {assumption.date} but "
                            f"{affected.path} has not changed since "
                            f"{changed_on or 'an unknown date'}."
                        ),
                        file=affected.path,
                    )
                )
    return issues


def validate_initiative(
    root: Path, slug: str, *, keep_going: bool = False
) -> RunReport:
    """Validate the manifest, the register, every member and their consistency."""
    from docforge import api

    initiative = load_initiative(root, slug)
    issues = list(initiative.issues)
    issues.extend(_consistency_issues(initiative))

    for assumption in initiative.assumptions:
        for reference in assumption.affects:
            _, error = resolve_affects(initiative, reference)
            if error is not None:
                issues.append(
                    Issue(
                        code="initiative_assumption_affects_unknown",
                        severity="error",
                        message=f"{assumption.id}: {error}",
                        file=_relative(
                            initiative.assumptions_path
                            or initiative.directory / DEFAULT_ASSUMPTIONS,
                            initiative.root,
                        ),
                    )
                )

    results: list[dict[str, Any]] = []
    package_invalid = any(issue.severity == "error" for issue in issues)
    for member in initiative.members:
        if package_invalid and not keep_going:
            results.append({"path": member.path, "ok": False, "skipped": True})
            continue
        if member.draft is None or member.ir is None:
            results.append({"path": member.path, "ok": False, "skipped": False})
            if not keep_going:
                package_invalid = True
            continue
        try:
            result = api.validate(member.draft, generate_previews=False)
            member_issues = [
                Issue(
                    code=problem.code,
                    severity=problem.severity,
                    message=problem.message,
                    file=problem.file,
                    line=problem.line,
                )
                for problem in result.problems
            ]
        except api.DocforgeError as error:
            member_issues = [
                Issue(
                    code=error.code,
                    severity="error",
                    message=error.message,
                    file=member.path,
                )
            ]
        issues.extend(member_issues)
        ok = not any(issue.severity == "error" for issue in member_issues)
        results.append({"path": member.path, "ok": ok, "skipped": False})
        if not ok and not keep_going:
            package_invalid = True
    return RunReport(initiative=initiative, issues=issues, results=results)


def _changelog_entry(
    version: str,
    date: str,
    message: str,
    assumptions: list[str],
    members: list[str],
) -> str:
    assumption_line = ", ".join(assumptions) if assumptions else "none"
    member_line = ", ".join(members) if members else "none"
    return (
        f"## {version} - {date}\n\n"
        f"{message}\n\n"
        f"Changed assumptions: {assumption_line}\n"
        f"Changed members: {member_line}\n"
    )


def bump_initiative(
    root: Path, slug: str, *, part: str, message: str, date: str
) -> dict[str, Any]:
    """Raise the package version, write it to members and append a changelog entry."""
    try:
        _date.fromisoformat(date)
    except ValueError as error:
        raise InitiativeError(
            "initiative_date_invalid",
            f"'{date}' is not a date of the form YYYY-MM-DD.",
        ) from error
    initiative = load_initiative(root, slug)
    errors = initiative.errors
    if errors:
        raise InitiativeError(
            "initiative_invalid",
            "; ".join(issue.message for issue in errors)
            + ". Run 'docforge initiative validate' first.",
        )
    new_version = bump_version(initiative.version, part)

    previous = load_state(initiative.state_path)
    _, changed_members = member_hashes(initiative.members, previous)
    previous_assumptions: Any = (
        previous.get("assumptions")
        if isinstance(previous.get("assumptions"), dict)
        else {}
    )
    changed_assumptions: list[str] = []
    for item in initiative.assumptions:
        old = previous_assumptions.get(item.id)
        if old != item.status:
            if old is None:
                changed_assumptions.append(f"{item.id} (new: {item.status})")
            else:
                changed_assumptions.append(f"{item.id} ({old} -> {item.status})")

    for member in initiative.members:
        apply_version(initiative, member, new_version)

    manifest = dict(initiative.raw)
    manifest["version"] = new_version
    write_manifest(initiative.manifest_path, manifest)

    reloaded = load_initiative(root, slug)
    hashes, _ = member_hashes(reloaded.members, previous)
    for record in hashes.values():
        if not record["changed_on"]:
            record["changed_on"] = date
    write_state(
        reloaded.state_path,
        {
            "version": new_version,
            "assumptions": assumption_statuses(reloaded.assumptions),
            "members": hashes,
        },
    )

    changelog = reloaded.changelog_path or (reloaded.directory / DEFAULT_CHANGELOG)
    existing = changelog.read_text(encoding="utf-8") if changelog.is_file() else "# Changelog\n"
    entry = _changelog_entry(
        new_version, date, message, changed_assumptions, changed_members
    )
    changelog.write_text(existing.rstrip() + "\n\n" + entry, encoding="utf-8")

    return {
        "slug": slug,
        "from": initiative.version,
        "to": new_version,
        "version": new_version,
        "date": date,
        "members": changed_members,
        "assumptions": changed_assumptions,
        "changelog": _relative(changelog, initiative.root),
    }


def _has_record_prefix(member) -> bool:
    """Is the member a numbered record whose type declares a reference prefix?"""
    from docforge.packs import PackError, pack_for

    if not member.doc_type:
        return False
    try:
        return pack_for(member.doc_type).record_prefix(member.doc_type) is not None
    except PackError:
        return False
