"""Publish an initiative and the package that carries its documents together."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from docforge.build_state import artifact_problems
from docforge.ingest.extractors import compute_file_sha256
from docforge.initiative import delivery
from docforge.initiative.assumptions import render_assumptions_markdown
from docforge.initiative.combined import combine_pdfs
from docforge.initiative.manifest import load_initiative
from docforge.initiative.models import (
    Initiative,
    InitiativeError,
    Issue,
    Member,
)
from docforge.initiative.workflow import validate_initiative
from docforge.provenance import write_sha256sums
from docforge.publish.manager import (
    DuplicateReleaseError,
    ReleaseManager,
    existing_versions,
    latest_release,
)


@dataclass
class PublishReport:
    initiative: Initiative
    directory: Path
    release: str
    members: list[dict[str, Any]] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def _relative(path: Path, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except (OSError, ValueError):
        return Path(path).as_posix()


def _sha(path: Path) -> str:
    return compute_file_sha256(path)


def _manifest_datetime(initiative: Initiative) -> datetime:
    try:
        return datetime.fromisoformat(initiative.date)
    except ValueError as error:
        raise InitiativeError(
            "initiative_date_invalid",
            f"initiative.yaml date '{initiative.date}' is not a valid date.",
        ) from error


def _set_annex_widths(path: Path) -> None:
    """Give the annex table explicit widths; the DOCX builder divides columns evenly."""
    import io
    import zipfile

    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    from docforge.initiative.assumptions import COLUMN_WIDTHS
    from docforge.renderers.base import zip_entry_datetime

    document = Document(str(path))
    changed = False
    for table in document.tables:
        if len(table.columns) != len(COLUMN_WIDTHS):
            continue
        section = document.sections[0]
        available = (section.page_width or 0) - (section.left_margin or 0) - (section.right_margin or 0)
        widths = [int(available * percentage / 100) for percentage in COLUMN_WIDTHS]
        table.autofit = False
        layout = table._tbl.tblPr.find(qn("w:tblLayout"))
        if layout is None:
            layout = OxmlElement("w:tblLayout")
            table._tbl.tblPr.append(layout)
        layout.set(qn("w:type"), "fixed")
        for row in table.rows:
            for cell, width in zip(row.cells, widths, strict=False):
                cell.width = width
        for column, width in zip(table.columns, widths, strict=False):
            column.width = width
        changed = True
    if not changed:
        return
    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)
    stamp = zip_entry_datetime().timetuple()[:6]
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(path, "w") as target:
        for item in sorted(source.infolist(), key=lambda entry: entry.filename):
            info = zipfile.ZipInfo(item.filename, date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            target.writestr(info, source.read(item.filename))


def _build_annex(initiative: Initiative, release_dir: Path) -> list[Path]:
    """Render the register as a short generic-pack DOCX and PDF."""
    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.registry import RendererRegistry

    with tempfile.TemporaryDirectory(prefix="docforge-initiative-") as temporary:
        draft = Path(temporary) / "draft.md"
        draft.write_text(render_assumptions_markdown(initiative), encoding="utf-8")
        ir = parse_draft_markdown(draft, root=initiative.root)
        results = RendererRegistry().render_all(
            ir=ir,
            formats=["docx", "pdf"],
            output_dir=release_dir,
            base_stem="assumptions",
            template_dir=initiative.root / "templates",
        )
    failures = [result for result in results if not result.success]
    if failures:
        raise InitiativeError(
            "initiative_annex_failed",
            "Cannot render the assumptions annex: "
            + "; ".join(
                f"{result.format}: {result.error_message}" for result in failures
            ),
        )
    docx_path = release_dir / "assumptions.docx"
    _set_annex_widths(docx_path)
    return [docx_path, release_dir / "assumptions.pdf"]


def _member_pdf(release_dir: Path) -> Path:
    candidates = sorted(
        path
        for path in release_dir.iterdir()
        if path.is_file() and path.suffix.lower() == ".pdf"
    )
    if not candidates:
        raise InitiativeError(
            "initiative_member_pdf_missing",
            f"No PDF in {release_dir}; every member needs one for the combined PDF.",
        )
    return candidates[0]


def _member_display_title(member: Member) -> str:
    """The title a reader sees, not the bare frontmatter value.

    Other renderers use ``document_display_title``. A numbered record whose type
    declares a reference prefix also needs its number in the outline, as its
    HTML title does, so the bookmark reads ``<PREFIX>-0001: Keep the broker``.
    """
    from docforge.renderers.base import document_display_title

    if member.ir is None:
        return member.title or member.path
    shown = document_display_title(member.ir.frontmatter, member.ir.profile)
    prefix, number = _record_label(member)
    if prefix and number is not None:
        front = member.ir.frontmatter.title.strip()
        if re.match(rf"^{re.escape(prefix)}[-\s]?\d+", front, re.IGNORECASE):
            return front
        return f"{prefix}-{number:04d}: {front}"
    return shown


def _record_label(member: Member):
    """``(prefix, number)`` of a member whose type declares a reference prefix."""
    from docforge.packs import PackError, pack_for

    if not member.doc_type:
        return None, None
    try:
        pack = pack_for(member.doc_type)
    except PackError:
        return None, None
    prefix = pack.record_prefix(member.doc_type)
    field = pack.id_field(member.doc_type)
    if not prefix or not field:
        return None, None
    return prefix, member.record_number(field)


def _publish_members(
    initiative: Initiative, notes: str
) -> tuple[list[dict[str, Any]], list[tuple[str, Path]]]:
    manager = ReleaseManager(base_dir=initiative.root)
    published: list[dict[str, Any]] = []
    pdfs: list[tuple[str, Path]] = []
    for member in initiative.members:
        draft = member.draft
        ir = member.ir
        if draft is None or ir is None:
            raise InitiativeError(
                "initiative_member_not_buildable",
                f"{member.path} is not a buildable draft.",
            )
        domain = ir.frontmatter.doc_type
        try:
            release_dir = manager.publish_release(draft, notes=notes)
        except DuplicateReleaseError:
            latest = latest_release(
                initiative.root, domain, draft.resolve().parent.name
            )
            if latest is None:
                raise
            release_dir = latest
        files = [
            path
            for path in sorted(release_dir.iterdir())
            if path.is_file() and path.name != "SHA256SUMS.txt"
        ]
        pdf = _member_pdf(release_dir)
        title = _member_display_title(member)
        published.append(
            {
                "path": member.path,
                "role": member.role,
                "type": domain,
                "title": title,
                "version": member.version,
                "release": _relative(release_dir, initiative.root),
                "pdf": _relative(pdf, initiative.root),
                "files": [
                    {"file": _relative(path, initiative.root), "sha256": _sha(path)}
                    for path in files
                ],
            }
        )
        pdfs.append((title, pdf))
    return published, pdfs


def _share_members(
    initiative: Initiative,
    members: list[dict[str, Any]],
    share_dir: Path,
) -> list[dict[str, Any]]:
    author = initiative.owner
    moment = _manifest_datetime(initiative)
    shared: list[dict[str, Any]] = []
    used: set[str] = set()
    for index, member in enumerate(members, start=1):
        release_dir = initiative.root / member["release"]
        for artifact in sorted(release_dir.iterdir()):
            if not artifact.is_file():
                continue
            if artifact.suffix.lower() not in (".docx", ".pptx", ".pdf"):
                continue
            name = artifact.name
            if name in used:
                name = f"{index:02d}-{name}"
            used.add(name)
            output = share_dir / name
            report = delivery.share_copy(
                artifact,
                output,
                author=author,
                title=str(member["title"]),
                date=moment,
                language=initiative.language,
                keep_notes=False,
            )
            shared.append(
                {
                    "file": _relative(output, initiative.root),
                    "from": _relative(artifact, initiative.root),
                    "removed": list(getattr(report, "removed", []) or []),
                    "metadata": dict(getattr(report, "metadata", {}) or {}),
                }
            )
    return shared


def _ensure_built(initiative: Initiative) -> list[Issue]:
    """Rebuild only the members whose artifacts are missing or stale."""
    from docforge import api

    issues: list[Issue] = []
    for member in initiative.members:
        if member.draft is None or member.ir is None:
            issues.append(
                Issue(
                    code="initiative_member_not_buildable",
                    severity="error",
                    message=f"{member.path} is not a buildable draft.",
                    file=member.path,
                )
            )
            continue
        problems = artifact_problems(
            member.draft,
            member.draft.parent,
            root=initiative.root,
            formats=member.ir.profile.default_formats,
        )
        if not problems:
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
            continue
        issues.extend(
            Issue(
                code=problem.code,
                severity=problem.severity,
                message=problem.message,
                file=problem.file,
                line=problem.line,
            )
            for problem in result.problems
            if problem.severity == "error"
        )
    return issues


def publish_initiative(
    root: Path, slug: str, *, share: bool = False
) -> PublishReport:
    """Build, validate and publish every member, then write the package release."""
    root = Path(root).resolve()
    if share and not delivery.is_available():
        raise InitiativeError(
            "share_unavailable",
            "Clean delivery is not available in this installation (docforge.delivery "
            "is missing). Update DocForge or publish without --share.",
        )
    initiative = load_initiative(root, slug)
    build_issues = _ensure_built(initiative)
    if build_issues:
        raise InitiativeError(
            "initiative_build_failed",
            "; ".join(issue.message for issue in build_issues[:3]),
        )
    checked = validate_initiative(root, slug, keep_going=True)
    if not checked.ok:
        raise InitiativeError(
            "initiative_validation_failed",
            "; ".join(issue.message for issue in checked.issues[:3]),
        )

    initiative = load_initiative(root, slug)
    base = root / "published" / "initiative" / slug
    release_number = max(existing_versions(base), default=0) + 1
    release_dir = base / f"v{release_number}"

    notes = f"Initiative {initiative.title} {initiative.version}"
    members, pdfs = _publish_members(initiative, notes)

    release_dir.mkdir(parents=True, exist_ok=False)
    try:
        shutil.copy2(initiative.manifest_path, release_dir / "initiative.yaml")
        assumptions_copy: str | None = None
        changelog_copy: str | None = None
        if initiative.assumptions_path is not None and initiative.assumptions_path.is_file():
            target = release_dir / initiative.assumptions_path.name
            shutil.copy2(initiative.assumptions_path, target)
            assumptions_copy = target.name
        if initiative.changelog_path is not None and initiative.changelog_path.is_file():
            target = release_dir / initiative.changelog_path.name
            shutil.copy2(initiative.changelog_path, target)
            changelog_copy = target.name

        annex = _build_annex(initiative, release_dir)
        combined = combine_pdfs(
            pdfs,
            release_dir / f"{slug}.pdf",
            title=f"{initiative.title} v{initiative.version}",
            author=initiative.owner,
            date=_manifest_datetime(initiative),
        )

        share_records: list[dict[str, Any]] = []
        if share:
            share_dir = release_dir / "share"
            share_dir.mkdir()
            try:
                share_records = _share_members(initiative, members, share_dir)
                shared_combined = share_dir / combined.name
                report = delivery.share_copy(
                    combined,
                    shared_combined,
                    author=initiative.owner,
                    title=f"{initiative.title} v{initiative.version}",
                    date=_manifest_datetime(initiative),
                    language=initiative.language,
                    keep_notes=False,
                )
                share_records.append(
                    {
                        "file": _relative(shared_combined, initiative.root),
                        "from": _relative(combined, initiative.root),
                        "removed": list(getattr(report, "removed", []) or []),
                        "metadata": dict(getattr(report, "metadata", {}) or {}),
                    }
                )
            except delivery.DeliveryUnavailable as error:
                raise InitiativeError("share_unavailable", str(error)) from error

        payload = {
            "slug": slug,
            "title": initiative.title,
            "version": initiative.version,
            "status": initiative.status,
            "owner": initiative.owner,
            "date": initiative.date,
            "language": initiative.language,
            "members": members,
            "combined_pdf": {
                "file": _relative(combined, initiative.root),
                "sha256": _sha(combined),
            },
            "annex": {
                "docx": _relative(annex[0], initiative.root),
                "pdf": _relative(annex[1], initiative.root),
                "sha256": {
                    "docx": _sha(annex[0]),
                    "pdf": _sha(annex[1]),
                },
            },
            "assumptions": assumptions_copy,
            "changelog": changelog_copy,
            "share": share_records,
        }
        (release_dir / "initiative.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        write_sha256sums(release_dir)
    except Exception:
        shutil.rmtree(release_dir, ignore_errors=True)
        raise

    files = [
        _relative(path, root)
        for path in sorted(release_dir.rglob("*"))
        if path.is_file()
    ]
    return PublishReport(
        initiative=initiative,
        directory=release_dir,
        release=f"v{release_number}",
        members=members,
        files=files,
        issues=checked.issues,
    )
