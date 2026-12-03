"""``docforge site check``: the downloads and the pages' links (platform O R3b).

Every file in ``downloads.json`` must exist, match its SHA-256 and open in its
format; ``SHA256SUMS`` must agree with the manifest; and every download link on
a page must name a file in the manifest.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import List
from xml.etree import ElementTree

from docforge.site.build import CHECKSUMS, DOWNLOADS, MANIFEST, SITE

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_LINK = re.compile(r"\]\(([^)\s]+)\)")


def _opens(path: Path, fmt: str) -> str | None:
    """None when the file opens in its format, else the reason it does not."""
    data = path.read_bytes()
    try:
        if fmt in ("docx", "pptx", "zip"):
            with zipfile.ZipFile(path) as archive:
                bad = archive.testzip()
                if bad:
                    return f"damaged entry {bad}"
                if fmt != "zip" and "[Content_Types].xml" not in archive.namelist():
                    return "not an Office package"
        elif fmt == "pdf":
            if not data.startswith(b"%PDF") or b"%%EOF" not in data[-1024:]:
                return "not a complete PDF"
            if shutil.which("pdfinfo"):
                info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True)
                pages = re.search(r"^Pages:\s+(\d+)", info.stdout, re.MULTILINE)
                if info.returncode or not pages or int(pages.group(1)) < 1:
                    return "a PDF with no pages"
        elif fmt == "svg":
            if not ElementTree.fromstring(data).tag.endswith("svg"):
                return "not an SVG"
        elif fmt == "png":
            if not data.startswith(PNG_MAGIC):
                return "not a PNG"
        elif fmt == "drawio":
            if ElementTree.fromstring(data).tag != "mxfile":
                return "not a draw.io file"
        elif fmt == "mermaid":
            from docforge.diagrams.mermaid_export import HEADER

            if HEADER not in data.decode("utf-8").splitlines()[:5]:
                return "no Mermaid export header"
        else:
            data.decode("utf-8")
    except (zipfile.BadZipFile, ElementTree.ParseError, UnicodeDecodeError) as error:
        return str(error)
    return None


def site_check(repo: Path, release_url: str | None = None) -> List[str]:
    """Every problem found; an empty list means the site may be published."""
    repo = Path(repo)
    from docforge.lock import lock_problems

    lock = lock_problems(repo)
    folder = repo / SITE / DOWNLOADS
    manifest_path = folder / MANIFEST
    if not manifest_path.is_file():
        return lock + [f"{manifest_path} is missing; run `docforge site build` first"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems: List[str] = list(lock)
    names = set()
    for item in manifest["files"]:
        name = item["file"]
        names.add(name)
        path = folder / name
        if not path.is_file():
            problems.append(f"{name}: listed in the manifest but missing")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            problems.append(f"{name}: SHA-256 does not match the manifest")
        if path.stat().st_size != item["size"]:
            problems.append(f"{name}: size does not match the manifest")
        fmt = "zip" if name.endswith(".zip") else item["format"]
        reason = _opens(path, "md" if fmt == "source" else fmt)
        if reason:
            problems.append(f"{name}: does not open as {item['format']}: {reason}")
    sums = {}
    if (folder / CHECKSUMS).is_file():
        for line in (folder / CHECKSUMS).read_text(encoding="utf-8").splitlines():
            digest, _, name = line.partition("  ")
            sums[name] = digest
    else:
        problems.append(f"{CHECKSUMS} is missing")
    for item in manifest["files"]:
        if sums and sums.get(item["file"]) != item["sha256"]:
            problems.append(f"{item['file']}: {CHECKSUMS} disagrees with the manifest")
    for page in sorted((repo / SITE).rglob("*.qmd")):
        for target in _LINK.findall(page.read_text(encoding="utf-8")):
            if release_url and target.startswith(release_url):
                name = target[len(release_url.rstrip("/")) + 1 :]
            elif f"{DOWNLOADS}/" in target and "://" not in target:
                name = target.rsplit(f"{DOWNLOADS}/", 1)[1]
            elif "/releases/download/" in target:
                name = target.rsplit("/", 1)[1]
            else:
                if "://" not in target and not target.startswith("#"):
                    local = (page.parent / target.split("#")[0]).resolve()
                    if not local.exists():
                        problems.append(f"{page.relative_to(repo)}: broken link {target}")
                continue
            if name not in names:
                problems.append(f"{page.relative_to(repo)}: links {name}, which the manifest does not list")
    return problems
