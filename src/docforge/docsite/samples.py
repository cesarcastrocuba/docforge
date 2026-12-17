"""Build every sample under ``examples/`` and collect what the site shows.

``python -m docforge.docsite samples`` builds and validates each sample in
place (its outputs are git-ignored), then copies the files and the first-page
preview into ``<out>/samples/<path>/`` and writes ``<out>/samples/samples.json``.
The site generator only reads that manifest, so a site build never runs
LibreOffice.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from docforge.renderers.viewer_renderer import NO_VIEWER
from docforge.site.build import front_matter

REPO = Path(__file__).resolve().parents[3]
EXAMPLES = REPO / "examples"
SKIP = ("resources", "previews", "qmd")
CORE = "core"


@dataclass
class Sample:
    """One invented sample draft and the files its build produced."""

    path: str  # relative to examples/, e.g. "architecture/adr/0001-use-postgresql"
    package: str  # pack name, or "core" for the samples of core features
    doc_type: str
    title: str
    template: str = ""
    files: Dict[str, str] = field(default_factory=dict)  # label -> path under samples/
    previews: List[str] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)
    # The document as Quarto Markdown, read by the site to make the sample's own page.
    page: str = ""
    # The PDF's page count, shown under its first page.
    pages: int = 0
    # DesignForge's viewer (``samples/<path>/viewer/``) for the documents that have one: a deck's
    # slides and a pack's items such as cards (DF-DEC-008). Empty for every other document.
    viewer: str = ""

    @property
    def source_url(self) -> str:
        from docforge.docsite.links import github_url

        return github_url(f"examples/{self.path}/draft.md")


def discover(examples: Path = EXAMPLES) -> List[Sample]:
    """Every ``draft.md`` under ``examples/``, with its package and type."""
    from docforge.packs import load_packs

    packs = {pack.name for pack in load_packs()}
    found = []
    for draft in sorted(examples.rglob("draft.md")):
        relative = draft.parent.relative_to(examples)
        if any(part in SKIP for part in relative.parts):
            continue
        meta, _ = front_matter(draft.read_text(encoding="utf-8"))
        top = relative.parts[0]
        found.append(
            Sample(
                path=relative.as_posix(),
                package=top if top in packs else CORE,
                doc_type=str(meta.get("doc_type") or "generic"),
                title=str(meta.get("title") or relative.name),
                template=str(meta.get("template") or ""),
            )
        )
    return found


LABELS = {
    "draft.pdf": "PDF",
    "draft.docx": "Word",
    "draft.pptx": "PowerPoint",
    "draft.share.pptx": "PowerPoint (share)",
    "draft.share.pdf": "PDF (share)",
    "draft.condensed.pptx": "PowerPoint (condensed)",
    "draft.condensed.pdf": "PDF (condensed)",
}


def collect(sample: Sample, out: Path, examples: Path = EXAMPLES) -> None:
    folder = examples / sample.path
    target = out / "samples" / sample.path
    target.mkdir(parents=True, exist_ok=True)
    for name, label in LABELS.items():
        if (folder / name).is_file():
            shutil.copy2(folder / name, target / name)
            sample.files[label] = f"samples/{sample.path}/{name}"
    qmd = folder / "qmd" / "draft.qmd"
    if qmd.is_file():
        from docforge.site.build import section_refs

        text = qmd.read_text(encoding="utf-8")
        if (folder / "draft.md").is_file():
            text = section_refs(text, (folder / "draft.md").read_text(encoding="utf-8"))
        (target / "document.qmd.src").write_text(text, encoding="utf-8")
        sample.page = f"samples/{sample.path}/document.qmd.src"
        for assets in ("images", "figures"):
            if (folder / assets).is_dir():
                shutil.copytree(folder / assets, target / assets, dirs_exist_ok=True)
        files = folder / "qmd" / "draft_files"
        if files.is_dir():
            shutil.copytree(files, target / "draft_files", dirs_exist_ok=True)
    if (target / "draft.pdf").is_file():
        sample.pages = page_count(target / "draft.pdf")
    viewer = folder / "draft.viewer"
    if (viewer / "index.html").is_file():
        # Its downloads point at ``../draft.pdf``, which sits beside it here too.
        shutil.copytree(viewer, target / "viewer", dirs_exist_ok=True)
        sample.viewer = f"samples/{sample.path}/viewer/"
    previews = sorted((folder / "previews").glob("*.png")) if (folder / "previews").is_dir() else []
    for png in previews[:3]:
        shutil.copy2(png, target / png.name)
        sample.previews.append(f"samples/{sample.path}/{png.name}")


def page_count(pdf: Path) -> int:
    """How many pages *pdf* has (0 when it cannot be read)."""
    import pypdf

    try:
        return len(pypdf.PdfReader(str(pdf)).pages)
    except Exception:  # noqa: BLE001 - a PDF pypdf cannot read shows no count
        return 0


def build_samples(out: Path, log=print, only: Optional[str] = None) -> List[Sample]:
    from docforge import api

    samples = [s for s in discover() if only is None or s.path.startswith(only)]
    for sample in samples:
        folder = EXAMPLES / sample.path
        log(f"· {sample.path}")
        built = api.build(folder)
        sample.problems += [str(p) for p in getattr(built, "problems", []) if getattr(p, "severity", "") == "error"]
        # The Quarto export, for the sample's page on the site (before validation,
        # whose page previews a later build would clear).
        exported = api.build(folder, ["qmd"])
        sample.problems += [str(p) for p in getattr(exported, "problems", []) if getattr(p, "severity", "") == "error"]
        # The viewer, for the documents that have one; any other answers NO_VIEWER.
        stale = folder / "draft.viewer"
        if stale.is_dir():
            shutil.rmtree(stale)
        viewed = api.build(folder, ["viewer"])
        sample.problems += [
            str(p) for p in getattr(viewed, "problems", [])
            if getattr(p, "severity", "") == "error" and NO_VIEWER not in str(p)
        ]
        checked = api.validate(folder)
        sample.problems += [
            f"{p.rule}: {p.message}" for p in checked.problems if p.severity == "error"
        ]
        collect(sample, out)
    manifest = out / "samples" / "samples.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps([asdict(s) for s in samples], indent=2) + "\n", encoding="utf-8")
    write_match(out)
    bad = [s for s in samples if s.problems]
    for sample in bad:
        log(f"✗ {sample.path}: " + "; ".join(sample.problems))
    log(f"{len(samples)} samples, {len(bad)} with errors → {manifest}")
    return samples


def write_match(out: Path, examples: Path = EXAMPLES) -> Optional[Path]:
    """``docforge match --json`` for every sample application (a CV beside its ``offer.md``).

    A sample project is ``examples/<pack>/`` with ``workspace/<type>/<slug>/offer.md``;
    the result is keyed by that pack, then by the application slug.
    """
    import subprocess
    import sys

    results: Dict[str, Dict[str, list]] = {}
    command = str(Path(sys.executable).with_name("docforge"))
    for offer in sorted(examples.glob("*/workspace/*/*/offer.md")):
        project = offer.parents[3]
        slug = offer.parent.name
        run = subprocess.run(
            [command, "match", slug, "--json"], cwd=project, capture_output=True, text=True, check=True
        )
        results.setdefault(project.name, {})[slug] = json.loads(run.stdout)["data"]["requirements"]
    target = out / "samples" / "match.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return target


def load_match(out: Path) -> Dict[str, Dict[str, list]]:
    path = out / "samples" / "match.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _type_display_label(doc_type: str) -> str:
    """The type's name as its page in the docs gives it ("CV" from "# CV (`curriculum`)")."""
    import re

    from docforge.docsite.build import DOCS, type_path, type_title

    page = DOCS / type_path(doc_type)
    if page.is_file():
        first = page.read_text(encoding="utf-8").splitlines()[0]
        name = re.sub(r"\s*\(`[^`]+`\)\s*$", "", first.lstrip("# ")).strip()
        if name:
            return name
    return type_title(doc_type)


def disambiguate_titles(samples: List[Sample]) -> List[Sample]:
    """Make every displayed title unique: a title two samples share gets its type's name first.

    Two Career samples are both "Sam Rivera"; they show as "CV — Sam Rivera" and
    "Cover letter — Sam Rivera". The core names no package's types to do it.
    """
    from collections import Counter

    counts = Counter(s.title for s in samples)
    for sample in samples:
        if counts[sample.title] > 1:
            prefix = f"{_type_display_label(sample.doc_type)} — "
            if not sample.title.startswith(prefix):
                sample.title = f"{prefix}{sample.title}"
    return samples


def load_samples(out: Path) -> List[Sample]:
    manifest = out / "samples" / "samples.json"
    if not manifest.is_file():
        raise FileNotFoundError(
            f"{manifest} is missing; run `python -m docforge.docsite samples` first"
        )
    samples = [Sample(**item) for item in json.loads(manifest.read_text(encoding="utf-8"))]
    return disambiguate_titles(samples)
