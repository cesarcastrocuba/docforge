"""Publishing manager: handles immutable versioned releases (v1, v2...) with manifest metadata."""

from __future__ import annotations
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional

from docforge.build_state import artifact_problems, load_build_record
from docforge.ingest.extractors import compute_file_sha256
from docforge.models.document import DocumentIR
from docforge.project import find_project_root
from docforge.renderers.base import (
    document_author,
    document_display_title,
    draft_date,
    final_output_stem,
    parse_draft_markdown,
)


class DuplicateReleaseError(RuntimeError):
    """The draft has not changed since the latest published version."""


@dataclass
class ReleasePlan:
    """What a release would do, computed before touching the filesystem."""

    draft_file: Path
    ir: DocumentIR
    domain: str
    offer_slug: str
    published_dir: Path
    release_dir: Path
    version: int
    build_info: Dict[str, Optional[str]]


def existing_versions(published_dir: Path) -> List[int]:
    if not published_dir.is_dir():
        return []
    return [
        int(path.name[1:])
        for path in published_dir.iterdir()
        if path.is_dir() and re.match(r"^v\d+$", path.name)
    ]


_existing_versions = existing_versions


def latest_release(base_dir: Path, domain: str, offer_slug: str) -> Optional[Path]:
    """Return the highest published version for one offer, if any."""
    published_dir = Path(base_dir) / "published" / domain / offer_slug
    versions = _existing_versions(published_dir)
    return published_dir / f"v{max(versions)}" if versions else None


class ReleaseManager:
    """Manages versioned immutable publishing under published/<domain>/<slug>/v<N>/."""

    def __init__(self, base_dir: Optional[Path] = None):
        # The CLI passes the discovered project root; direct callers keep the old default.
        self.base_dir = Path(base_dir) if base_dir is not None else (find_project_root() or Path("."))

    def plan_release(
        self,
        draft_file: Path,
        domain: Optional[str] = None,
        force: bool = False,
    ) -> ReleasePlan:
        """Compute the next release without creating or copying anything."""
        if not draft_file.exists():
            raise FileNotFoundError(f"Draft file not found: {draft_file}")

        ir = parse_draft_markdown(draft_file, root=self.base_dir)
        domain = domain or ir.frontmatter.doc_type
        offer_slug = draft_file.resolve().parent.name
        published_dir = self.base_dir / "published" / domain / offer_slug
        versions = _existing_versions(published_dir)
        build_info = self._build_info(draft_file)

        latest = max(versions, default=None)
        if latest is not None and not force:
            if self._matches_release(draft_file, published_dir / f"v{latest}", build_info):
                raise DuplicateReleaseError(
                    f"{draft_file} is identical to v{latest}. Change it, or use --force to publish anyway."
                )

        next_version = max(versions, default=0) + 1
        return ReleasePlan(
            draft_file=draft_file,
            ir=ir,
            domain=domain,
            offer_slug=offer_slug,
            published_dir=published_dir,
            release_dir=published_dir / f"v{next_version}",
            version=next_version,
            build_info=build_info,
        )

    def check_release(
        self,
        draft_file: Path,
        domain: Optional[str] = None,
        force: bool = False,
    ) -> Path:
        """Validate that a release can happen (including duplicates) without publishing it."""
        return self.plan_release(draft_file, domain=domain, force=force).release_dir

    def publish_release(
        self,
        draft_file: Path,
        domain: Optional[str] = None,
        notes: Optional[str] = None,
        force: bool = False,
        share: bool = False,
    ) -> Path:
        """Publish validated draft and its artifacts to an auto-incremented release version.

        The domain defaults to the draft's doc_type. Content identical to the latest
        version is rejected unless force is set.
        """
        plan = self.plan_release(draft_file, domain=domain, force=force)
        ir = plan.ir
        plan.published_dir.mkdir(parents=True, exist_ok=True)
        release_dir = plan.release_dir
        release_dir.mkdir(parents=True, exist_ok=False)

        # Copy source markdown
        target_md = release_dir / draft_file.name
        shutil.copy2(draft_file, target_md)

        # Images, diagram imports and data files the draft reads, at the same
        # relative paths, so the release can be rebuilt on its own.
        from docforge.provenance import release_assets

        for relative in release_assets(draft_file, ir):
            if relative.parts[0] in ("published", ".previews", "previews"):
                continue
            destination = release_dir / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(draft_file.parent / relative, destination)

        # TXT is optional. Ignore an old or manually modified export rather than publishing it.
        stem = draft_file.stem
        final_stem = final_output_stem(ir.frontmatter, ir.profile)
        copied_files = [target_md.name]
        extensions = [f".{fmt}" for fmt in ir.profile.default_formats]
        if not artifact_problems(draft_file, draft_file.parent, root=self.base_dir, formats=("txt",)):
            extensions.append(".txt")
        for ext in extensions:
            art = draft_file.parent / f"{stem}{ext}"
            if art.exists():
                dest = release_dir / f"{final_stem}{ext}"
                shutil.copy2(art, dest)
                copied_files.append(dest.name)

        shared_files: List[str] = []
        if share:
            from docforge.delivery import ShareError, share_copy

            date = draft_date(ir)
            author = document_author(ir.frontmatter, ir.profile)
            title = document_display_title(ir.frontmatter, ir.profile)
            share_dir = release_dir / "share"
            try:
                for ext in extensions:
                    if ext not in (".docx", ".pptx", ".pdf"):
                        continue
                    art = draft_file.parent / f"{stem}{ext}"
                    if not art.exists():
                        continue
                    destination = share_dir / f"{final_stem}{ext}"
                    share_copy(
                        art,
                        destination,
                        author=author,
                        title=title,
                        date=date,
                        language=ir.frontmatter.language,
                    )
                    shared_files.append(destination.relative_to(release_dir).as_posix())
            except ShareError as error:
                shutil.rmtree(release_dir, ignore_errors=True)
                raise error

        # Write release metadata
        release_meta = {
            "version": f"v{plan.version}",
            "domain": plan.domain,
            "offer_slug": plan.offer_slug,
            "document_title": ir.frontmatter.title,
            "document_type": ir.frontmatter.doc_type,
            "target_company": getattr(ir.frontmatter, "target_company", None),
            "target_role": getattr(ir.frontmatter, "target_role", None),
            "published_at_utc": datetime.now(timezone.utc).isoformat(),
            "notes": notes or ir.frontmatter.version_notes or f"Release version v{plan.version}",
            "files": copied_files,
            "build": plan.build_info,
        }
        if share:
            release_meta["share"] = sorted(shared_files)

        meta_path = release_dir / "release.json"
        meta_path.write_text(json.dumps(release_meta, indent=2, ensure_ascii=False), encoding="utf-8")

        from docforge.provenance import write_release_manifest, write_sha256sums
        write_release_manifest(release_dir, draft_path=draft_file, ir=ir, root=self.base_dir)
        write_sha256sums(release_dir)

        return release_dir

    def _build_info(self, draft_file: Path) -> Dict[str, Optional[str]]:
        """Hashes that identify the content of a release."""
        pdf_entry = load_build_record(draft_file.parent).get(draft_file.stem, {}).get("pdf", {})
        return {
            "draft_sha256": compute_file_sha256(draft_file),
            "template_sha256": pdf_entry.get("template_sha256"),
        }

    def _matches_release(self, draft_file: Path, release_dir: Path, build_info: Dict[str, Optional[str]]) -> bool:
        """Compare by source because a rebuilt DOCX embeds the draft file's date."""
        released_draft = release_dir / draft_file.name
        if not released_draft.exists() or compute_file_sha256(released_draft) != build_info["draft_sha256"]:
            return False
        try:
            released = json.loads((release_dir / "release.json").read_text(encoding="utf-8")).get("build", {})
        except (OSError, ValueError):
            released = {}
        released_template = released.get("template_sha256")
        current_template = build_info["template_sha256"]
        return released_template is None or current_template is None or released_template == current_template
