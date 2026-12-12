#!/usr/bin/env python3
"""Build every pack fixture and record the artifact hashes in baseline.json.

The baseline proves that moving the built-in document types into packs does not
change a single byte of the generated DOCX, PDF or PPTX files.

Run it from the repository root::

    uv run python scripts/generate_pack_baseline.py

It builds in a temporary project, so no file under workspace/ or published/ is
ever read or written.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "packs"
BASELINE = FIXTURES / "baseline.json"

# Fixture folder -> doc_type and the workspace slug used for the build.
FIXTURE_DOC_TYPES = {
    "curriculum": ("curriculum", "baseline-curriculum"),
    "cover_letter": ("cover_letter", "baseline-cover-letter"),
    "proposal-modern": ("proposal", "baseline-proposal-modern"),
    "proposal-two-column": ("proposal", "baseline-proposal-two-column"),
    "presentation": ("presentation", "baseline-presentation"),
    "generic": ("generic", "baseline-generic"),
}


# A PDF is hashed by its content, not its bytes. LibreOffice stamps the wall clock
# of the conversion into the file, derives the file identifier and checksum from
# it, and writes the embedded fonts in an order that changes from one run to the
# next. So the digest walks the object graph from the catalog and the document
# information, resolves every reference to the content it points to and hashes
# that: pages, content streams (decoded), fonts, images and metadata all have to
# match, but object numbers, their order in the file, the file identifier and the
# creation and modification dates do not count.
_VOLATILE_INFO_KEYS = {"/CreationDate", "/ModDate", "/DocChecksum"}


def _pdf_content_digest(path: Path) -> str:
    from pypdf import PdfReader
    from pypdf.generic import (
        ArrayObject,
        DictionaryObject,
        IndirectObject,
        StreamObject,
    )

    reader = PdfReader(str(path))
    done: dict = {}
    in_progress: set = set()

    def canon(obj) -> bytes:
        if isinstance(obj, IndirectObject):
            key = (obj.idnum, obj.generation)
            if key in done:
                return done[key]
            if key in in_progress:
                return b"<cycle>"
            in_progress.add(key)
            value = canon(obj.get_object())
            in_progress.discard(key)
            done[key] = b"<" + hashlib.sha256(value).hexdigest().encode() + b">"
            return done[key]
        if isinstance(obj, DictionaryObject):
            parts = [b"<<"]
            for name in sorted(obj.keys()):
                if name in _VOLATILE_INFO_KEYS:
                    continue
                parts += [name.encode(), b" ", canon(obj.raw_get(name)), b" "]
            if isinstance(obj, StreamObject):
                parts += [b"stream ", hashlib.sha256(obj.get_data()).hexdigest().encode()]
            return b"".join(parts) + b">>"
        if isinstance(obj, ArrayObject):
            return b"[" + b" ".join(canon(item) for item in obj) + b"]"
        return type(obj).__name__.encode() + b":" + repr(obj).encode()

    root = reader.trailer.raw_get("/Root")
    info = reader.trailer.raw_get("/Info") if "/Info" in reader.trailer else None
    content = canon(root) + b"|" + (canon(info) if info is not None else b"")
    return hashlib.sha256(content).hexdigest()


def digest(path: Path) -> str:
    """Hash an artifact; a PDF by its content, ignoring what a converter varies."""
    if path.suffix.lower() == ".pdf":
        return _pdf_content_digest(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install_project_templates(project: Path) -> None:
    """Give the project the built-in templates, however they are packaged today."""
    bundled = REPO_ROOT / "templates"
    destination = project / "templates"
    if bundled.is_dir():
        shutil.copytree(bundled, destination)
    else:
        # After the move the built-ins live in packs and resolve without a project copy.
        destination.mkdir(parents=True, exist_ok=True)


def build_fixture(root: Path, name: str, source: Path) -> dict:
    from docforge import api

    doc_type, slug = FIXTURE_DOC_TYPES[name]
    directory = root / "workspace" / doc_type / slug
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    shutil.copy2(source, draft)

    result = api.build(draft)
    if not result.ok:
        messages = "; ".join(problem.message for problem in result.problems)
        raise SystemExit(f"{name}: build failed: {messages}")

    entry = {"doc_type": doc_type, "fixture": name, "formats": {}}
    for artifact in sorted(directory.iterdir()):
        if artifact.suffix.lstrip(".") in ("docx", "pdf", "pptx"):
            entry["formats"][artifact.suffix.lstrip(".")] = digest(artifact)
    if not entry["formats"]:
        raise SystemExit(f"{name}: the build produced no artifact")
    return entry


def main() -> None:
    fixtures = {}
    with tempfile.TemporaryDirectory(prefix="docforge-packs-baseline-") as tmp:
        project = Path(tmp) / "project"
        (project / "workspace").mkdir(parents=True)
        install_project_templates(project)
        for name, (_, _) in FIXTURE_DOC_TYPES.items():
            fixtures[name] = build_fixture(project, name, FIXTURES / name / "draft.md")

    payload = {
        "note": (
            "Hashes of the artifacts built from tests/fixtures/packs/<fixture>/draft.md. "
            "Regenerate with scripts/generate_pack_baseline.py only when the output is "
            "meant to change."
        ),
        "fixtures": fixtures,
    }
    BASELINE.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {BASELINE.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
