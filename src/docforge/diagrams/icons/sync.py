"""``docforge icons sync``: download a pack archive into the icon cache.

The vendor's terms are printed and must be accepted the first time per pack.
Only the indexed icons are extracted, each under its DocForge id, with a PNG
fallback for Word and PowerPoint. This is the only place DocForge reaches the
network, and only when the user asks for it.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Optional, Tuple

from docforge.diagrams.icons.catalog import (
    PackInfo,
    SyncResult,
    icon_size_from_svg,
    cache_root,
    load_index,
    load_pack,
    record_terms,
    release_manifest,
    source_document,
    terms_accepted,
    terms_path,
)

RELEASE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
PNG_SIZE = 128


class IconPackError(ValueError):
    """The pack cannot be synced as asked; the message is for the end user."""


class IconTermsError(IconPackError):
    """The vendor terms have not been accepted yet."""

    def __init__(self, pack: str, terms: str):
        self.pack = pack
        self.terms = terms
        super().__init__(
            f"the {pack} icon terms have not been accepted; read them and run "
            f"`docforge icons sync {pack} --accept-terms`\n\n{terms}"
        )


def _read_terms(info: PackInfo, packs_dir: Optional[Path]) -> str:
    path = source_document(info.name, packs_dir)
    if path is not None:
        try:
            return path.read_text(encoding="utf-8").strip()
        except OSError:
            pass
    return info.terms.strip()


def _safe_member(name: str) -> bool:
    path = Path(name)
    return not path.is_absolute() and ".." not in path.parts and bool(path.parts)


def _archive_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "docforge-icons/1.0 (+https://github.com/docforge)"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        with destination.open("wb") as handle:
            shutil.copyfileobj(response, handle)


def _manifest_is_current(
    manifest: Optional[dict], release: str, archive_sha: str, directory: Path, icons
) -> bool:
    if not isinstance(manifest, dict):
        return False
    if manifest.get("release") != release:
        return False
    if manifest.get("archive_sha256") != archive_sha:
        return False
    recorded = manifest.get("icons") or {}
    for entry in icons:
        path = directory / f"{entry.name}.svg"
        if not path.is_file():
            return False
        record = recorded.get(entry.name) or {}
        if record.get("svg_sha256") != hashlib.sha256(path.read_bytes()).hexdigest():
            return False
    return True


def _png_fallback(svg: bytes, target: Path, work: Path) -> Tuple[bool, Optional[str]]:
    """Render the SVG to a 128 px PNG with WeasyPrint and pdftocairo."""
    if shutil.which("pdftocairo") is None:
        return False, "pdftocairo is missing; DOCX and PPTX will lack the PNG icon fallback"
    try:
        import weasyprint
    except ImportError:
        return False, "WeasyPrint is missing; DOCX and PPTX will lack the PNG icon fallback"

    width, height = icon_size_from_svg(svg)
    longest = max(width, height) or 1.0
    page_width = max(1, round(width / longest * PNG_SIZE))
    page_height = max(1, round(height / longest * PNG_SIZE))
    encoded = base64.b64encode(svg).decode("ascii")
    page = (
        "<html><head><style>"
        f"@page {{ margin: 0; size: {page_width}px {page_height}px; }}"
        "html, body { margin: 0; padding: 0; background: transparent; }"
        "img { display: block; width: 100%; height: 100%; }"
        "</style></head><body>"
        f'<img src="data:image/svg+xml;base64,{encoded}">'
        "</body></html>"
    )
    pdf_path = work / f"{target.stem}.pdf"
    base = work / target.stem
    try:
        weasyprint.HTML(string=page).write_pdf(str(pdf_path))
        completed = subprocess.run(
            [
                "pdftocairo",
                "-png",
                "-transp",
                "-singlefile",
                "-scale-to",
                str(PNG_SIZE),
                str(pdf_path),
                str(base),
            ],
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return False, f"PNG fallback failed for {target.stem}: {error}"
    produced = base.with_suffix(".png")
    if completed.returncode != 0 or not produced.is_file():
        detail = completed.stderr.decode("utf-8", "replace").strip().splitlines()
        reason = detail[-1] if detail else f"exit {completed.returncode}"
        return False, f"PNG fallback failed for {target.stem}: {reason}"
    target.write_bytes(produced.read_bytes())
    return True, None


def sync_pack(
    pack: str,
    *,
    source: Optional[Path] = None,
    release: Optional[str] = None,
    accept_terms: bool = False,
    root: Optional[Path] = None,
    packs_dir: Optional[Path] = None,
) -> SyncResult:
    """Extract the indexed icons of ``pack`` into the cache. Idempotent."""
    info = load_pack(pack, packs_dir)
    if info is None:
        from docforge.diagrams.icons.catalog import available_packs

        names = ", ".join(available_packs(packs_dir)) or "(none)"
        raise IconPackError(f"unknown icon pack '{pack}'; known icon packs: {names}")

    icons = load_index(pack, packs_dir)
    cache = Path(root) if root is not None else cache_root()
    terms = _read_terms(info, packs_dir)

    if info.committed:
        return SyncResult(
            pack=pack,
            release=info.release,
            changed=False,
            icon_count=len(icons),
            png_count=0,
            cache_root=cache,
            terms=terms,
            committed=True,
            warnings=(f"pack '{pack}' ships with DocForge; there is nothing to sync",),
        )

    if not terms_accepted(pack, cache):
        if not accept_terms:
            raise IconTermsError(pack, terms)

    wanted_release = release or info.release
    if not RELEASE_PATTERN.fullmatch(wanted_release):
        raise IconPackError(
            f"release '{wanted_release}' must be letters, digits, '.', '_' or '-'"
        )

    with tempfile.TemporaryDirectory(prefix="docforge-icons-") as temp:
        work = Path(temp)
        if source is not None:
            archive = Path(source)
            if not archive.is_file():
                raise IconPackError(f"archive not found at {archive}")
        else:
            if not info.source_url:
                raise IconPackError(
                    f"pack '{pack}' has no download URL; pass --from <zip>"
                )
            archive = work / f"{pack}.zip"
            try:
                _download(info.source_url, archive)
            except OSError as error:
                raise IconPackError(
                    f"cannot download {info.source_url}: {error}; pass --from <zip> "
                    "to use an archive you downloaded yourself"
                ) from error

        archive_sha = _archive_sha256(archive)
        directory = cache / pack / wanted_release
        manifest_path = directory / "manifest.json"
        current = release_manifest(pack, wanted_release, cache)
        if _manifest_is_current(current, wanted_release, archive_sha, directory, icons):
            if accept_terms:
                record_terms(pack, info.source_url, cache)
            return SyncResult(
                pack=pack,
                release=wanted_release,
                changed=False,
                icon_count=len(icons),
                png_count=sum(
                    1 for entry in icons if (directory / f"{entry.name}@2x.png").is_file()
                ),
                cache_root=cache,
                manifest_path=manifest_path,
                terms=terms,
            )

        try:
            archive_file = zipfile.ZipFile(archive)
        except (OSError, zipfile.BadZipFile) as error:
            raise IconPackError(f"{archive} is not a readable zip archive: {error}") from error

        with archive_file:
            names = set(archive_file.namelist())
            missing = [entry.file for entry in icons if entry.file not in names]
            if missing:
                shown = ", ".join(missing[:3])
                more = f" and {len(missing) - 3} more" if len(missing) > 3 else ""
                raise IconPackError(
                    f"the archive does not contain {shown}{more}; the pack index "
                    "does not match this release"
                )
            directory.mkdir(parents=True, exist_ok=True)
            svg_records = {}
            for entry in icons:
                data = archive_file.read(entry.file)
                target = directory / f"{entry.name}.svg"
                target.write_bytes(data)
                svg_records[entry.name] = hashlib.sha256(data).hexdigest()

        warnings = []
        png_count = 0
        png_warning: Optional[str] = None
        for entry in icons:
            svg = (directory / f"{entry.name}.svg").read_bytes()
            ok, warning = _png_fallback(svg, directory / f"{entry.name}@2x.png", work)
            if ok:
                png_count += 1
            elif png_warning is None:
                png_warning = warning
        if png_warning:
            warnings.append(png_warning)

        icon_records = {}
        for entry in icons:
            record = {"svg_sha256": svg_records[entry.name], "png_sha256": None}
            png_path = directory / f"{entry.name}@2x.png"
            if png_path.is_file():
                record["png_sha256"] = hashlib.sha256(png_path.read_bytes()).hexdigest()
            icon_records[entry.name] = record

        from datetime import datetime, timezone

        manifest = {
            "pack": pack,
            "release": wanted_release,
            "source_url": info.source_url,
            "archive": archive.name,
            "archive_sha256": archive_sha,
            "synced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "icons": icon_records,
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    if accept_terms:
        record_terms(pack, info.source_url, cache)
    return SyncResult(
        pack=pack,
        release=wanted_release,
        changed=True,
        icon_count=len(icons),
        png_count=png_count,
        cache_root=cache,
        manifest_path=manifest_path,
        warnings=tuple(warnings),
        terms=terms,
    )


__all__ = [
    "IconPackError",
    "IconTermsError",
    "PNG_SIZE",
    "RELEASE_PATTERN",
    "sync_pack",
    "terms_path",
]
