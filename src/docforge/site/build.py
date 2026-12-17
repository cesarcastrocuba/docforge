"""``docforge site build``: documents, downloads and pages of an example repository.

Platform O R2, R3 and R3b. For each case under ``cases/``:

1. every document is built in every format its type supports, plus Markdown,
   Quarto and HTML, and validated; any error stops the build;
2. every output, every diagram (SVG, PNG, PDF, Mermaid and its YAML), each
   case and the whole repository are written to ``site/downloads/`` as flat
   file names, the way a GitHub release holds them, with ``downloads.json``
   (case, document, format, size, SHA-256, DocForge version) and
   ``SHA256SUMS``;
3. the Quarto pages are written under ``site/``: the cases, one page per case
   and per document with its download buttons, and an index by type.

Links point to ``--release-url`` when given (the release the site is built
for), else to the files under ``site/downloads/``.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from docforge.design.seo import write_lastmod_sources

SITE = "site"
DOWNLOADS = "downloads"
MANIFEST = "downloads.json"
CHECKSUMS = "SHA256SUMS"
# Folders a build writes next to a draft; never documents of their own.
OUTPUT_FOLDERS = {"md", "qmd", "previews", "data", "model"}
DOCUMENT_SUFFIXES = (".docx", ".pdf", ".pptx", ".txt", ".html")
EXPORT_FORMATS = ("md", "qmd", "html")
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
FORMAT_LABELS = {
    "docx": "DOCX",
    "pdf": "PDF",
    "pptx": "PPTX",
    "txt": "TXT",
    "html": "HTML",
    "md": "Markdown",
    "qmd": "Quarto",
    "source": "DocForge source (draft.md)",
    "svg": "SVG",
    "png": "PNG",
    "mermaid": "Mermaid (lossy)",
    "drawio": "draw.io",
    "yaml": "DocForge YAML",
    "zip": "ZIP",
}
# The Markdown and Quarto exports come with their figures, so they download as zips.
ZIP_LABELS = {"md": "Markdown with figures (zip)", "qmd": "Quarto project (zip)"}


def type_order() -> List[str]:
    """Reading order of a case when site.yaml gives none, as the packs declare it."""
    from docforge.packs import site_order

    return site_order()


class SiteError(RuntimeError):
    pass


@dataclass
class Download:
    file: str
    case: str
    document: Optional[str]
    kind: str  # document | diagram | case | repository
    format: str
    label: str = ""
    figure: Optional[int] = None
    size: int = 0
    sha256: str = ""


@dataclass
class Document:
    case: str
    folder: Path
    slug: str  # unique inside the case, e.g. "adr-0001-use-a-queue"
    title: str
    doc_type: str
    meta: dict
    figures: int = 0
    formats: List[str] = field(default_factory=list)
    downloads: List[Download] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.case}--{self.slug}"


@dataclass
class Case:
    slug: str
    folder: Path
    title: str
    summary: str
    body: str
    documents: List[Document] = field(default_factory=list)
    source: dict = field(default_factory=dict)
    download: Optional[Download] = None


def front_matter(text: str):
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end > 0:
            return yaml.safe_load(text[4:end]) or {}, text[end + 4 :].lstrip("\n")
    return {}, text


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def discover(repo: Path) -> List[Case]:
    """Every case and its documents, in reading order."""
    cases_dir = repo / "cases"
    cases: List[Case] = []
    if not cases_dir.is_dir():
        return cases
    for folder in sorted(p for p in cases_dir.iterdir() if p.is_dir()):
        case_file = folder / "case.md"
        meta, body = front_matter(case_file.read_text(encoding="utf-8")) if case_file.is_file() else ({}, "")
        heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        title = meta.get("title") or (heading.group(1).strip() if heading else folder.name)
        case = Case(folder.name, folder, title, meta.get("summary", ""), body,
                    source=meta.get("source") if isinstance(meta.get("source"), dict) else {})
        for draft in sorted(folder.rglob("draft.md")):
            relative = draft.parent.relative_to(folder)
            if any(part in OUTPUT_FOLDERS for part in relative.parts) or not relative.parts:
                continue
            fm, _ = front_matter(draft.read_text(encoding="utf-8"))
            site_meta: dict = {}
            if (draft.parent / "site.yaml").is_file():
                site_meta = yaml.safe_load((draft.parent / "site.yaml").read_text(encoding="utf-8")) or {}
            doc_type = site_meta.get("type") or fm.get("doc_type", "generic")
            # A document inside another one (an ADR under its SAD's adr/) drops
            # the parent's folder from its slug: "adr-0021-…", not "sad-adr-0021-…".
            parts = list(relative.parts)
            while len(parts) > 1 and (folder.joinpath(*relative.parts[: len(relative.parts) - len(parts) + 1]) / "draft.md").is_file():
                parts = parts[1:]
            case.documents.append(
                Document(
                    case=folder.name,
                    folder=draft.parent,
                    slug=_slug("-".join(parts)),
                    title=site_meta.get("title") or fm.get("title") or relative.name,
                    doc_type=doc_type,
                    meta=site_meta,
                )
            )
        order = type_order()
        case.documents.sort(
            key=lambda d: (
                d.meta.get("order", 1000),
                order.index(d.doc_type) if d.doc_type in order else len(order),
                d.slug,
            )
        )
        cases.append(case)
    return cases


def _formats(document: Document) -> List[str]:
    from docforge.project import find_project_root
    from docforge.renderers.base import parse_draft_markdown

    draft = document.folder / "draft.md"
    ir = parse_draft_markdown(draft, root=find_project_root(document.folder))
    formats = list(ir.profile.default_formats)
    extra = list(EXPORT_FORMATS) + ([] if "pptx" in formats else ["txt"])
    return formats + [fmt for fmt in extra if fmt not in formats]


def build_documents(repo: Path, cases: List[Case], log=print) -> List[str]:
    """Build and validate every document; return the problems that stop the site."""
    from docforge.api import build, validate

    stopping: List[str] = []
    for case in cases:
        for document in case.documents:
            name = f"{case.slug}/{document.slug}"
            document.formats = _formats(document)
            built = build(document.folder, document.formats)
            # A deck's page shows its slides as pictures: validate draws them from the PDF.
            checked = validate(document.folder, generate_previews="pptx" in document.formats)
            for problem in [*built.problems, *checked.problems]:
                if problem.severity == "error":
                    stopping.append(f"{name}: {problem.code}: {problem.message}")
            log(f"{'ok ' if built.ok and checked.ok else 'ERR'} {name}")
    return stopping


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


SHARED_FILES = ("NOTICE.md", "LICENSE", "LICENSE-CODE", "resources/sources.yaml")


def _shared_files(repo: Path) -> Dict[str, Path]:
    """The licences, the attribution and the source list, under their own names."""
    return {name: repo / name for name in SHARED_FILES if (repo / name).is_file()}


def _zip(target: Path, entries: Dict[str, Path]) -> None:
    """A reproducible zip: sorted entries, fixed dates."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, entries[name].read_bytes())


def _tree(folder: Path, prefix: str) -> Dict[str, Path]:
    return {
        f"{prefix}/{path.relative_to(folder).as_posix()}": path
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


REQUIRED_FIGURE_FORMATS = ("svg", "png", "pdf")


def _diagram_files(document: Document, scratch: Path) -> List[Dict[str, Path]]:
    """Per drawn figure, its files by format (svg, png, pdf, mermaid, yaml…)."""
    from diagramforge.exports import FORMATS
    from diagramforge.model import find_diagram_blocks

    from docforge.api import diagram

    draft = document.folder / "draft.md"
    out = scratch / document.key
    figures: Dict[int, Dict[str, Path]] = {}
    for fmt in FORMATS:
        result = diagram(draft, check=False, output=out / fmt, to=fmt)
        for artifact in result.artifacts:
            match = re.search(r"-diagram-(\d+)\.[a-z]+$", artifact)
            if match:
                figures.setdefault(int(match.group(1)), {})[fmt] = out / fmt / Path(artifact).name
    blocks = {block.index + 1: block for block in find_diagram_blocks(draft.read_text(encoding="utf-8"))}
    ordered = []
    for number in sorted(figures):
        source = out / "yaml" / f"diagram-{number}.yaml"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(blocks[number].source, encoding="utf-8")
        files = figures[number]
        files["yaml"] = source
        # Every figure draws; an export some types lack (a units chart has no
        # Mermaid form) is simply not offered.
        assert all(fmt in files for fmt in REQUIRED_FIGURE_FORMATS), (document.key, number, sorted(files))
        ordered.append(files)
    return ordered


def write_downloads(repo: Path, cases: List[Case], version: str) -> List[Download]:
    """Every download under site/downloads/, its manifest and its checksums."""
    from diagramforge.exports import SUFFIXES

    downloads_dir = repo / SITE / DOWNLOADS
    if downloads_dir.exists():
        shutil.rmtree(downloads_dir)
    downloads_dir.mkdir(parents=True)
    scratch = repo / SITE / ".scratch"
    if scratch.exists():
        shutil.rmtree(scratch)
    every: List[Download] = []
    repository_entries: Dict[str, Path] = {}

    def add(path_or_bytes, name: str, item: Download) -> Download:
        target = downloads_dir / name
        if isinstance(path_or_bytes, Path):
            shutil.copyfile(path_or_bytes, target)
        else:
            _zip(target, path_or_bytes)
        item.file, item.size, item.sha256 = name, target.stat().st_size, _sha256(target)
        every.append(item)
        return item

    for case in cases:
        case_entries: Dict[str, Path] = {}
        if (case.folder / "case.md").is_file():
            case_entries[f"{case.slug}/case.md"] = case.folder / "case.md"
        for extra in ("assumptions.yaml", "model"):
            path = case.folder / extra
            if path.is_file():
                case_entries[f"{case.slug}/{extra}"] = path
            elif path.is_dir():
                case_entries.update(_tree(path, f"{case.slug}/{extra}"))
        for document in case.documents:
            folder, key = document.folder, document.key
            inside = f"{case.slug}/{document.slug}"
            for output in sorted(folder.iterdir()):
                built_now = output.suffix[1:] in (document.formats or [s[1:] for s in DOCUMENT_SUFFIXES])
                if output.is_file() and output.name.startswith("draft") and output.suffix in DOCUMENT_SUFFIXES and built_now:
                    variant = output.name[len("draft") : -len(output.suffix)]  # "" or ".condensed"
                    fmt = output.suffix[1:]
                    label = FORMAT_LABELS[fmt] + (f" ({variant.strip('.')})" if variant else "")
                    name = f"{key}{variant}{output.suffix}"
                    document.downloads.append(add(output, name, Download(name, case.slug, document.slug, "document", fmt, label)))
                    case_entries[f"{inside}/{document.slug}{variant}{output.suffix}"] = output
            for fmt in ("md", "qmd"):
                if (folder / fmt).is_dir():
                    tree = _tree(folder / fmt, document.slug)
                    item = Download("", case.slug, document.slug, "document", fmt, ZIP_LABELS[fmt])
                    document.downloads.append(add(tree, f"{key}--{fmt}.zip", item))
                    case_entries.update(_tree(folder / fmt, f"{inside}/{fmt}"))
            source = Download("", case.slug, document.slug, "document", "source", FORMAT_LABELS["source"])
            document.downloads.append(add(folder / "draft.md", f"{key}--source.md", source))
            case_entries[f"{inside}/draft.md"] = folder / "draft.md"
            for child in sorted(folder.iterdir()):
                if child.is_dir() and child.name == "data":
                    case_entries.update(_tree(child, f"{inside}/data"))
            for number, files in enumerate(_diagram_files(document, scratch), 1):
                for fmt, path in files.items():
                    suffix = ".yaml" if fmt == "yaml" else SUFFIXES[fmt]
                    name = f"{key}--figure-{number}{suffix}"
                    item = Download("", case.slug, document.slug, "diagram", fmt, FORMAT_LABELS[fmt], figure=number)
                    document.downloads.append(add(path, name, item))
                    case_entries[f"{inside}/figures/figure-{number}{suffix}"] = path
                document.figures = number
        repository_entries.update(case_entries)
        # A case travels alone: it carries the licences, the attribution and
        # the sources its figures trace to (R5, R6).
        for name, path in _shared_files(repo).items():
            case_entries[name] = path
        case.download = add(case_entries, f"{case.slug}.zip", Download("", case.slug, None, "case", "zip", "Whole case (zip)"))
    repository_entries.update(_shared_files(repo))
    if (repo / "README.md").is_file():
        repository_entries["README.md"] = repo / "README.md"
    add(repository_entries, "all-cases.zip", Download("", "", None, "repository", "zip", "All cases (zip)"))
    shutil.rmtree(scratch, ignore_errors=True)
    manifest = {
        "docforge": version,
        "files": [
            {
                "file": item.file,
                "case": item.case or None,
                "document": item.document,
                "kind": item.kind,
                "format": item.format,
                "figure": item.figure,
                "size": item.size,
                "sha256": item.sha256,
                "docforge": version,
            }
            for item in every
        ],
    }
    (downloads_dir / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (downloads_dir / CHECKSUMS).write_text(
        "".join(f"{item.sha256}  {item.file}\n" for item in sorted(every, key=lambda i: i.file)),
        encoding="utf-8",
    )
    return every


# --- Pages -------------------------------------------------------------------


def _link(name: str, depth: int, release_url: Optional[str], base: str = "") -> str:
    """A download's link from a page ``depth`` folders below ``site/`` (``base="site/"``: the root)."""
    if release_url:
        return release_url.rstrip("/") + "/" + name
    return base + "../" * depth + f"{DOWNLOADS}/{name}"


def _buttons(items: List[Download], depth: int, release_url: Optional[str], base: str = "") -> str:
    links = " ".join(
        f"[{item.label}]({_link(item.file, depth, release_url, base)}){{.btn .btn-sm .btn-outline-primary}}"
        for item in items
    )
    return f'::: {{.downloads}}\n{links}\n:::\n'


def _yaml_header(values: dict) -> str:
    return "---\n" + yaml.safe_dump(values, allow_unicode=True, sort_keys=False) + "---\n\n"


_MD_LINK = re.compile(r"\]\(([^)\s#]+?/)?draft\.md(#[^)\s]*)?\)")


def _page_links(body: str, document: Document, pages: Dict[Path, str]) -> str:
    """A link to another document's draft.md becomes a link to its page."""

    def swap(match):
        folder = (document.folder / (match.group(1) or "")).resolve()
        page = pages.get(folder)
        return f"]({page}{match.group(2) or ''})" if page else match.group(0)

    return _MD_LINK.sub(swap, body)


_SECTION_ID = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*\{#(sec-[\w-]+)[^}]*\}[ \t]*$", re.MULTILINE)
_SECTION_REF = re.compile(r"\[@(sec-[\w-]+)\]|(?<![\w@/#\[-])@(sec-[\w-]+)")
_HEADING = re.compile(r"^(#{1,6})[ \t]+([^{\n]+?)[ \t]*$", re.MULTILINE)
_FENCE = re.compile(r"^```.*?^```[^\n]*$", re.MULTILINE | re.DOTALL)


def section_refs(body: str, draft: str) -> str:
    """Make a draft's ``@sec-`` references work on a page made from its export.

    The md and qmd exports drop the ``{#sec-...}`` ids from the headings but
    keep the references, which Quarto then prints as ``?@sec-...``. Each id
    from the draft goes back on the heading with the same title, and each
    reference becomes a link that reads as the section's title, so it works
    without section numbers."""
    titles: Dict[str, str] = {}
    anchors: Dict[str, str] = {}
    for match in _SECTION_ID.finditer(_FENCE.sub("", draft)):
        title, anchor = match.group(1).strip(), match.group(2)
        titles.setdefault(anchor, title)
        anchors.setdefault(title, anchor)
    if not titles:
        return body

    def heading(match):
        text = match.group(2).strip()
        anchor = anchors.pop(text, None)  # one heading per id
        return f"{match.group(1)} {text} {{#{anchor}}}" if anchor else match.group(0)

    def reference(match):
        anchor = match.group(1) or match.group(2)
        title = titles.get(anchor)
        return f"[{title}](#{anchor})" if title else match.group(0)

    parts, last = [], 0
    for fence in _FENCE.finditer(body):  # code blocks keep their text as written
        prose = body[last:fence.start()]
        prose = _HEADING.sub(heading, prose)
        parts += [_SECTION_REF.sub(reference, prose), fence.group(0)]
        last = fence.end()
    prose = _HEADING.sub(heading, body[last:])
    parts.append(_SECTION_REF.sub(reference, prose))
    return "".join(parts)


_GITHUB_BLOB = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/blob/[^/]+/(.+?)\.(?:qmd|md)$")
_GITHUB_REPO = re.compile(r"^https://github\.com/([^/]+)/([^/]+)(?:/(?:blob|tree)/.*)?$")


def source_web_url(source: dict, page: bool = True) -> str:
    """Where a case's source is read: the book's web page rather than its Markdown on GitHub.

    ``source.site_url`` (for example a section's anchor) wins. A GitHub link to a book chapter,
    ``github.com/<owner>/<repo>/blob/<ref>/<path>.qmd``, becomes that chapter on the book's GitHub
    Pages site, ``<owner>.github.io/<repo>/<path>.html``, which is how the books publish; with
    ``page=False``, the book's home. Any other link is kept.
    """
    if not source:
        return ""
    if source.get("site_url"):
        site = str(source["site_url"])
        if page:
            return site
    url = str(source.get("url") or "")
    match = _GITHUB_BLOB.match(url)
    if match and page:
        owner, repo, path = match.groups()
        return f"https://{owner}.github.io/{repo}/{path}.html"
    match = _GITHUB_REPO.match(url)
    if match:
        owner, repo = match.groups()
        return f"https://{owner}.github.io/{repo}/"
    return url


def _source_line(source: dict, section=None) -> str:
    """'Derived from <title>, section A.1.' with a link, or nothing."""
    if not source or not source.get("title"):
        return ""
    title = f"*{source['title']}*"
    if source_web_url(source):
        title = f"[{title}]({source_web_url(source)})"
    section = section or source.get("section")
    return f"Derived from {title}" + (f", section {section}." if section else ".")


def _standards_line(repo: Path, document: Document) -> str:
    """"Follows: arc42 9.1, C4 model" from the type's profile; empty for a type without one."""
    from docforge.profiles import ProfileError, get_profile

    try:
        standards = get_profile(document.doc_type, repo).standards
    except ProfileError:
        return ""
    if not standards:
        return ""
    names = ", ".join(f"[{item.name}]({item.url})" if item.url else item.name for item in standards)
    return f"**Follows** {names} (alignment, not a certification)."


# ----------------------------------------------------------------- presentation

PHASE_MARKS = ("note", "tip", "important", "warning", "caution", "review")


def type_phase(doc_type: str) -> tuple:
    """The type's phase in its package (``("Design", "var(--callout-tip-accent)")``); colour by phase."""
    from docforge.packs import load_packs

    for pack in load_packs():
        if doc_type not in pack.doc_types:
            continue
        phases = list(pack.site.phases) if pack.site and pack.site.phases else []
        for index, phase in enumerate(phases):
            if doc_type in phase.types:
                return phase.title, f"var(--callout-{PHASE_MARKS[index % len(PHASE_MARKS)]}-accent)"
        return pack.display_title, "var(--accent-solid)"
    return "", "var(--accent-solid)"


def phase_of(doc_type: str) -> str:
    """The type's phase in a phased package ("Design"); empty in a package without phases."""
    from docforge.packs import load_packs

    for pack in load_packs():
        if doc_type in pack.doc_types and pack.site:
            return next((phase.title for phase in pack.site.phases if doc_type in phase.types), "")
    return ""


def type_role(doc_type: str) -> str:
    """The role that usually writes the type (``site.roles`` of its pack); empty when the pack names none."""
    from docforge.packs import load_packs

    for pack in load_packs():
        if doc_type in pack.doc_types and pack.site:
            return pack.site.roles.get(doc_type, "")
    return ""


def _first_page(document: Document, target: Path) -> Optional[str]:
    """A PNG of the document's first page (from its PDF), for the case's document map."""
    import subprocess

    pdf = document.folder / "draft.pdf"
    tool = shutil.which("pdftoppm")
    if not pdf.is_file() or tool is None:
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [tool, "-png", "-singlefile", "-f", "1", "-l", "1", "-scale-to", "520", str(pdf), str(target.with_suffix(""))],
        capture_output=True,
    )
    return target.name if result.returncode == 0 and target.is_file() else None


def _page_viewer(document: Document, target: Path, release_url: Optional[str]) -> Optional[str]:
    """Every page of a document's PDF in DesignForge's viewer (``DF-DEC-007``), beside its page.

    Decks keep their slides on the page itself; a document without a PDF or poppler has none.
    """
    pdf = document.folder / "draft.pdf"
    if not pdf.is_file() or shutil.which("pdftoppm") is None or "pptx" in (document.formats or _formats(document)):
        return None
    from docforge.renderers.viewer_renderer import write_pdf_viewer

    labels = {"pdf": "PDF", "docx": "Word"}
    downloads = [
        {"href": _link(item.file, 2, release_url), "format": Path(item.file).suffix.lstrip("."), "label": labels[Path(item.file).suffix.lstrip(".")]}
        for item in document.downloads
        if item.kind == "document" and Path(item.file).suffix.lstrip(".") in labels
    ]
    language = str(document.meta.get("language") or document.meta.get("lang") or "en")
    write_pdf_viewer(pdf, target, title=document.title, language=language, downloads=downloads)
    return f"{target.name}/"


def _size(size: int) -> str:
    if size <= 0:
        return ""
    return f"{size / 1048576:.1f} MB" if size >= 1048576 else f"{max(1, round(size / 1024))} KB"


def read_url(repo: Path, document: Document) -> str:
    """The document's Markdown on the repository's read branch (the registry's ``read_branch``), or ""."""
    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    me = _listed_site(repo, entry)
    branch, repository = me.get("read_branch"), me.get("repository", "").rstrip("/")
    if not (branch and repository):
        return ""
    try:
        folder = document.folder.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return ""
    return f"{repository}/blob/{branch}/{folder}/draft.md"


def _download_menu(document: Document, release_url: Optional[str], read: str = "") -> str:
    """One "Download" menu for a document page: a link to its Markdown on GitHub (when the
    repository publishes one), its files, then each figure's diagram files.

    A native ``<details>``, so it opens with the keyboard and without a script.
    """
    files = [d for d in document.downloads if d.kind == "document"]
    if not files:
        return ""

    def link(item: Download, text: str) -> str:
        size = _size(item.size)
        return (f'<a href="{_esc(_link(item.file, 1, release_url))}" download>{_esc(text)}</a>'
                + (f' <span class="df-download-size">{size}</span>' if size else ""))

    rows = (f'<li><a href="{_esc(read)}">Read on GitHub</a> <span class="df-download-size">Markdown</span></li>'
            if read else "")
    rows += "".join(f"<li>{link(item, item.label)}</li>" for item in files)
    figures = []
    for number in range(1, document.figures + 1):
        items = [d for d in document.downloads if d.kind == "diagram" and d.figure == number]
        if items:
            figures.append(f"<li><span>Figure {number}</span> "
                           + " · ".join(link(item, item.label) for item in items) + "</li>")
    diagrams = (f'<p class="df-download-group">Diagram files</p><ul class="df-download-figures">{"".join(figures)}</ul>'
                if figures else "")
    return (f'<details class="df-download"><summary>Download</summary><div class="df-download-menu">'
            f'<p class="df-download-group">Document</p><ul>{rows}</ul>{diagrams}</div></details>')


def _doc_actions(document: Document, release_url: Optional[str], read: str = "") -> str:
    """The page's "View pages" link (when the document has a viewer) beside its Download menu."""
    menu = _download_menu(document, release_url, read)
    viewer = document.meta.get("_viewer")
    if not viewer:
        return menu
    view = (f'<a class="df-view-pages" href="{_esc(viewer)}"><i class="bi bi-file-earmark-richtext" aria-hidden="true"></i>'
            "View pages</a>")
    return f'<div class="df-doc-actions">{view}{menu}</div>'


def _esc(value) -> str:
    from html import escape

    return escape(str(value), quote=True).replace("\n", "&#10;")


def _standard_names(repo: Path, doc_type: str) -> List[str]:
    from docforge.profiles import ProfileError, get_profile

    try:
        return [item.name for item in get_profile(doc_type, repo).standards]
    except ProfileError:
        return []


def _document_page(
    repo: Path, case: Case, document: Document, release_url: Optional[str], pages: Optional[Dict[Path, str]] = None
) -> str:
    qmd = document.folder / "qmd" / "draft.qmd"
    meta, body = front_matter(qmd.read_text(encoding="utf-8"))
    files_dir = document.folder / "qmd" / "draft_files"
    page_files = f"{document.slug}_files"
    if files_dir.is_dir():
        target = repo / SITE / case.slug / page_files
        shutil.copytree(files_dir, target, dirs_exist_ok=True)
    body = body.replace("](draft_files/", f"]({page_files}/")
    body = _page_links(body, document, pages or {})
    draft = document.folder / "draft.md"
    if draft.is_file():
        body = section_refs(body, draft.read_text(encoding="utf-8"))
        # Each drawn diagram shows as Preview | YAML tabs on the page (not in the downloads).
        from diagramforge.model import DiagramError

        from docforge.renderers.base import DraftError, parse_draft_markdown
        from docforge.renderers.text_exports import diagram_sources, site_figure_tabs

        try:
            body = site_figure_tabs(body, diagram_sources(parse_draft_markdown(draft)))
        except (DraftError, DiagramError) as error:
            raise SiteError(f"{draft}: {error}") from error
    if "pptx" in (document.formats or _formats(document)):
        body = _deck_body(repo, case, document, body)
    # The body sits in a div named after its type, so a type's page can be styled on its own
    # (principles read as cards with small labels: owner review, 2026-12-09).
    body = f"::: {{.df-doc-{document.doc_type}}}\n\n{body.strip()}\n\n:::\n"
    # Diagram files are in the page's one Download menu, not in a row of buttons under each
    # figure (owner review, round 3: the buttons made the page look like a storefront).
    header = {"title": meta.get("title", document.title)}
    if meta.get("subtitle"):
        header["subtitle"] = meta["subtitle"]
    if meta.get("lang"):
        header["lang"] = meta["lang"]
    position = case.documents.index(document) + 1 if document in case.documents else 0
    phase, colour = type_phase(document.doc_type)
    shows = document.meta.get("shows") or []
    standards = _standard_names(repo, document.doc_type)
    relative = document.folder.relative_to(repo).as_posix()
    source = case.source or {}
    section = document.meta.get("section") or source.get("section")
    derived = ""
    if source.get("title"):
        name = _esc(source["title"])
        if source_web_url(source):
            name = f'<a href="{_esc(source_web_url(source))}"><i>{name}</i></a>'
        derived = f"Derived from {name}" + (f", section {_esc(section)}." if section else ".")
    card = (
        f'<section class="df-doc-head" style="--type: {colour}">'
        f'<p class="df-doc-kicker"><a href="index.html">{_esc(case.title)}</a> · document {position} of {len(case.documents)}</p>'
        f'<div class="df-doc-tags"><a class="df-type-tag" href="{_esc(docforge_type_url(document.doc_type))}">{_esc(document.doc_type)}</a>'
        + (f"<span>{_esc(phase)}</span>" if phase else "")
        + "".join(f"<span>{_esc(name)}</span>" for name in standards)
        + "</div>"
        + (f'<p class="df-doc-summary">{_esc(str(document.meta.get("summary")).strip())}</p>' if document.meta.get("summary") else "")
        + (("<p class=\"df-doc-label\">What this example shows</p><ul>" + "".join(f"<li>{_esc(item)}</li>" for item in shows) + "</ul>") if shows else "")
        + _doc_actions(document, release_url, read_url(repo, document))
        + f'<p class="df-doc-foot">{derived} Built with <code>docforge build {_esc(relative)}/</code>'
        + (" · standards followed for alignment, not certification." if standards else ".")
        + "</p></section>"
    )
    intro = ["```{=html}\n" + card + "\n```"]
    # A top heading that repeats the title would show it twice; a first
    # section, such as a SAD's "Introduction and Goals", stays.
    from docforge.renderers.text_exports import page_headings, without_title_heading

    # The page title is the only h1: a document's top-level sections become h2 (HTML structure).
    body = page_headings(without_title_heading(body, str(header["title"])))
    return _yaml_header(header) + "\n\n".join(intro) + "\n\n" + body


def _deck_body(repo: Path, case: Case, document: Document, body: str) -> str:
    """A deck's page: each slide as the picture the PDF shows, its title as a heading, its notes folded.

    The pictures are the slide previews ``validate`` draws. Without them, or when their count
    does not match the slides, the page keeps the text of each slide.
    """
    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.text_exports import (
        deck_slides,
        source_markdown,
        speaker_notes,
    )

    previews = sorted((document.folder / "previews").glob("draft_slide-*.png"))
    draft = document.folder / "draft.md"
    if not previews or not draft.is_file():
        return body
    ir = parse_draft_markdown(draft)
    slides = deck_slides(source_markdown(ir))
    if len(slides) != len(previews):
        return body
    folder = f"{document.slug}_slides"
    target = repo / SITE / case.slug / folder
    target.mkdir(parents=True, exist_ok=True)
    parts = []
    for number, (slide, png) in enumerate(zip(slides, previews, strict=False), 1):
        shutil.copy2(png, target / f"slide-{number:02d}.png")
        title = re.sub(r"\[@[^\]]+\]", "", slide.title).strip()
        alt = _esc(f"Slide {number}: {title}" if title else f"Slide {number}")
        heading = "" if number == 1 else f"## {title}\n\n" if title else ""
        kicker = f"[{slide.kicker}]{{.df-slide-kicker}}\n\n" if slide.kicker and number > 1 else ""
        notes = f"\n\n{speaker_notes(slide.notes, 'qmd')}" if slide.notes else ""
        image = (f'```{{=html}}\n<figure class="df-slide"><img src="{folder}/slide-{number:02d}.png" alt="{alt}" '
                 f'loading="lazy"><figcaption>Slide {number} of {len(slides)}</figcaption></figure>\n```')
        parts.append(f"{kicker}{heading}{image}{notes}")
    return "\n\n".join(parts) + "\n"


def _cell(value) -> str:
    """One table cell: a list joins with commas, a pipe or line break cannot split the row."""
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(item) for item in value)
    return " ".join(str(value or "").split()).replace("|", "\\|")


def _assumptions_table(case: Case) -> str:
    """The case's assumptions.yaml as a table, so a reader sees every invented figure."""
    path = case.folder / "assumptions.yaml"
    if not path.is_file():
        return ""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = data.get("assumptions") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        return ""
    rows = "\n".join(
        f"| {_cell(entry.get('value'))} | {_cell(entry.get('why'))} | {_cell(entry.get('used_in'))} |"
        for entry in entries
        if isinstance(entry, dict)
    )
    return (
        "## Assumptions\n\nFigures the source does not give. Each one is illustrative; the documents "
        "mark it where it appears.\n\n| Figure | Why it is assumed | Used in |\n| --- | --- | --- |\n" + rows
    )


def _case_page(case: Case, release_url: Optional[str], repo: Optional[Path] = None, number: int = 1) -> str:
    """The case: a hero, the full brief, the document map in reading order, assumptions, download."""
    body = re.sub(r"\A#\s+.*\n+", "", case.body).strip()
    # The document map is the case's one "Documents" section; a hand-written one would repeat it.
    body = re.sub(r"(?ms)^##\s+Documents\s*\n.*?(?=^##\s|\Z)", "", body).strip()
    types = list(dict.fromkeys(d.doc_type for d in case.documents))
    standards = list(dict.fromkeys(name for t in types for name in (_standard_names(repo, t) if repo else [])))
    actions = '<a class="btn btn-primary" href="#documents">The documents</a>'
    if case.download:
        actions += f'<a class="btn btn-outline-primary" href="{_esc(_link(case.download.file, 1, release_url))}">Download the case</a>'
    source = case.source or {}
    derived = ""
    if source.get("title"):
        name = _esc(source["title"])
        if source_web_url(source):
            name = f'<a href="{_esc(source_web_url(source))}"><i>{name}</i></a>'
        derived = f'<p class="df-case-source">Derived from {name}' + (f", section {_esc(source['section'])}" if source.get("section") else "") + ".</p>"
    from docforge.design.home import cover_hue

    hero = (
        '<section class="df-case-hero">'
        f'<div class="cover" style="background: {cover_hue(number - 1)}"><span class="cover-kicker">Case {number}</span><span class="cover-title">{_esc(case.title)}</span>'
        f'<span class="cover-foot">{len(case.documents)} documents</span></div>'
        f'<div class="df-case-copy"><p class="hero-eyebrow">Worked case {number}</p><h1 class="df-case-title">{_esc(case.title)}</h1>'
        f'<p class="hero-lede">{_esc(case.summary)}</p>'
        f'<ul class="hero-facts"><li><b>{len(case.documents)}</b>documents</li><li><b>{len(types)}</b>document types</li>'
        f'<li><b>{len(standards)}</b>standards</li></ul>'
        f'<div class="df-doc-tags">{"".join(f"<span>{_esc(s)}</span>" for s in standards)}</div>'
        f'<p class="hero-actions">{actions}</p>{derived}</div></section>'
    )
    cards = []
    for index, document in enumerate(case.documents, 1):
        phase, colour = type_phase(document.doc_type)
        image = document.meta.get("_cover")
        picture = (f'<img src="{_esc(image)}" alt="" loading="lazy">' if image
                   else f'<span class="df-doc-blank">{_esc(document.doc_type)}</span>')
        cards.append(
            f'<a class="df-doc" href="{_esc(document.slug)}.html" style="--type: {colour}">'
            f'<span class="df-doc-page">{picture}</span><span class="df-doc-body">'
            f'<span class="df-doc-step">{index:02d}</span><b>{_esc(document.title)}</b>'
            f'<span class="df-doc-tags"><span class="df-type-tag">{_esc(document.doc_type)}</span>'
            + (f"<span>{_esc(phase)}</span>" if phase else "")
            + f'</span><span class="df-doc-text">{_esc(str(document.meta.get("summary", "")).strip())}</span></span></a>'
        )
    parts = ["```{=html}\n" + hero + "\n```"]
    if body:
        parts.append("## The brief {#brief}\n\n" + body)
    parts.append("## Documents {#documents}\n\nIn reading order: each one builds on the ones before it.\n\n"
                 "```{=html}\n<div class=\"df-docmap\">" + "".join(cards) + "</div>\n```")
    assumptions = _assumptions_table(case)
    if assumptions:
        parts.append(assumptions)
    # The hero holds the case's download; a second one at the foot repeated it.
    from docforge.docsite.build import page_description

    # Search engines show about 160 characters; the full summary stays in the hero.
    header = {"title": case.title, "description": page_description(case.summary or ""), "title-block-style": "none",
              "body-classes": "df-portal df-case-page"}
    return _yaml_header(header) + "\n\n".join(parts) + "\n"


def _overview(repo: Path) -> str:
    """The README's opening paragraphs, up to its first ``##`` section."""
    readme = repo / "README.md"
    if not readme.is_file():
        return ""
    text = readme.read_text(encoding="utf-8")
    text = re.sub(r"\A#\s+.*\n+", "", text)
    return text.split("\n## ", 1)[0].strip()


def docforge_type_url(doc_type: str) -> str:
    """The type's page on the DocForge site."""
    from docforge.design.portal import type_url

    return type_url(doc_type)


def _standards_table(repo: Path, cases: List[Case]) -> str:
    """Every document type the repository uses, its standard and the cases that use it."""
    from docforge.catalog.reference import load_reference
    from docforge.profiles import ProfileError, get_profile

    titles = {name: item["title"] for name, item in load_reference()["types"].items()}
    used: Dict[str, List[str]] = {}
    for case in cases:
        for document in case.documents:
            users = used.setdefault(document.doc_type, [])
            if case.title not in users:
                users.append(case.title)
    known = type_order()
    rows = []
    for doc_type in sorted(used, key=lambda t: (known.index(t) if t in known else 99, t)):
        try:
            profile = get_profile(doc_type, repo)
        except ProfileError:
            continue
        standards = "; ".join(item.name for item in profile.standards) or "DocForge's own structure"
        rows.append(
            f"| [{_cell(titles.get(doc_type, doc_type))}]({docforge_type_url(doc_type)}) `{doc_type}` | "
            f"{_cell(phase_of(doc_type) or '—')} | {_cell(type_role(doc_type) or '—')} | "
            f"{_cell(standards)} | {_cell(', '.join(used[doc_type]))} |"
        )
    if not rows:
        return ""
    # Phase and role: when a type is written and by whom, as a guide (owner review, round 3).
    return (
        "## Standards {#standards}\n\nEvery document follows the standard its DocForge type names, "
        "so a type reads the same way in every case. The phase is when in an initiative the type is "
        "written; the role is who usually writes it, as a guide, since anyone may write any type. Each "
        "type links to its page on the DocForge site.\n\n"
        "| Document type | Phase | Usually written by | Standard | Cases |\n| --- | --- | --- | --- | --- |\n"
        + "\n".join(rows)
    )


def _sources_section(repo: Path, cases: List[Case]) -> str:
    """One line per source title, with every section the cases take from it."""
    order: List[str] = []
    urls: Dict[str, str] = {}
    sections: Dict[str, List[str]] = {}
    for case in cases:
        source = case.source or {}
        title = source.get("title")
        if not title:
            continue
        if title not in order:
            order.append(title)
            sections[title] = []
        # Cases cite different chapters of one book: link the book's web home.
        urls.setdefault(title, source_web_url(source, page=False))
        section = source.get("section")
        if section and str(section) not in sections[title]:
            sections[title].append(str(section))
    if not order:
        return ""
    lines = []
    for title in order:
        name = f"[*{title}*]({urls[title]})" if urls[title] else f"*{title}*"
        lines.append(f"- {name}" + (f", sections {', '.join(sections[title])}" if sections[title] else ""))
    tail = " Attribution and provenance are in `NOTICE.md`." if (repo / "NOTICE.md").is_file() else ""
    return (
        "## Sources\n\nThe cases are derived from:\n\n" + "\n".join(lines)
        + "\n\nFigures a source does not give are listed in each case's assumptions and marked illustrative." + tail
    )


def _home_page(repo: Path, cases: List[Case], everything: Optional[Download], release_url: Optional[str]) -> str:
    """The site's home, at the root of the site (``index.qmd``), so the root is a real page."""
    from html import escape

    base = f"{SITE}/"

    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    from docforge.design.home import cover_card, cover_hue

    cards = []
    for index, case in enumerate(cases, 1):
        types = list(dict.fromkeys(document.doc_type for document in case.documents))
        tags = "".join(f'<span class="df-tag">{escape(name)}</span>' for name in types)
        case_page = f"{base}{escape(case.slug)}/index.html"
        download = (f'<a href="{escape(_link(case.download.file, 0, release_url, base))}">Download</a>'
                    if case.download else "")
        body = (
            f'<h3><a href="{case_page}">{escape(case.title)}</a></h3>'
            f"<p>{escape(case.summary)}</p><div class=\"df-tags\">{tags}</div>"
            f'<div class="df-links"><a href="{case_page}">Read the case</a>{download}</div>'
        )
        phases = [p for p in dict.fromkeys(phase_of(t) for t in types) if p]
        cards.append(cover_card(
            href=case_page, kicker=f"Case {index}", title=case.title, foot=f"{len(case.documents)} documents",
            body=body, colour=cover_hue(index - 1),
            attrs=f' data-types="{escape(" ".join(types))}" data-phases="{escape("|".join(phases))}"',
        ))
    from docforge.design.home import (
        Cover,
        Door,
        doors,
        feature_cards,
        front_matter,
        site_hero,
    )

    documents = sum(len(case.documents) for case in cases)
    type_count = len({d.doc_type for case in cases for d in case.documents})
    covers = [
        Cover(f"Case {index}", case.title, f"{len(case.documents)} documents", cover_hue(index - 1))
        for index, case in enumerate(cases[:3], 1)
    ]
    title = entry.get("title", "Examples")
    # DesignForge's shared full-width hero and doors (DF-DEC-005), as on the books' web home and
    # the DocForge site; the case pages and documents keep the look they were published with.
    top = site_hero(
        pill="Worked cases · built with DocForge",
        title=title,
        accent="",
        lede=entry.get("summary", ""),
        actions=[("Read the first case", f"{base}{cases[0].slug}/index.html" if cases else "#cases"),
                 ("By document type", f"{base}types.html")],
        facts=[(str(len(cases)), "cases"), (str(documents), "documents"), (str(type_count), "document types")],
        covers=covers,
    )
    routes = doors([
        Door(f"{base}overview.html", "New readers", "Start here",
             "What the cases are and how to read one.", "Read the overview", "door"),
        Door("#cases", "Architects", "Read a case",
             "The brief, then every document as a web page.", "Browse the cases", "chapter"),
        Door("#download", "Teams", "Download",
             "Word, PDF, PowerPoint and the sources of every case.", "Get the files", "download"),
    ])
    hero = top + routes
    # The README's opening is the Overview page; the home goes straight to the cases.
    parts = ["```{=html}\n" + hero + "\n```"]
    used = list(dict.fromkeys(d.doc_type for c in cases for d in c.documents))
    known = type_order()
    every_type = sorted(used, key=lambda t: (known.index(t) if t in known else len(known), t))
    # Two filters, as on the DocForge site's samples page: the phase of an initiative, then the type.
    # A phase shows only its types (owner review, round 3).
    phase_order = [p for p in dict.fromkeys(phase_of(t) for t in every_type) if p]
    phase_chips = ['<button type="button" aria-pressed="true" data-phase="">All phases</button>'] + [
        f'<button type="button" aria-pressed="false" data-phase="{escape(p)}">{escape(p)}</button>' for p in phase_order
    ]
    chips = ['<button type="button" aria-pressed="true" data-type="">All types</button>'] + [
        f'<button type="button" aria-pressed="false" data-type="{escape(t)}" data-phase-of="{escape(phase_of(t))}">'
        f"{escape(t)}</button>" for t in every_type
    ]
    script = (
        "<script>(()=>{let phase='',type='';const cards=[...document.querySelectorAll('.df-cards .df-card')];"
        "const press=(sel,b)=>document.querySelectorAll(sel).forEach(o=>o.setAttribute('aria-pressed',String(o===b)));"
        "const apply=()=>{let n=0;cards.forEach(c=>{c.hidden=(phase&&!c.dataset.phases.split('|').includes(phase))"
        "||(type&&!c.dataset.types.split(' ').includes(type));if(!c.hidden)n++;});"
        "document.getElementById('df-case-count').textContent=`Showing ${n} of ${cards.length} cases`;};"
        "document.querySelectorAll('.df-phase-filter button').forEach(b=>b.addEventListener('click',()=>{"
        "press('.df-phase-filter button',b);phase=b.dataset.phase;"
        "document.querySelectorAll('.df-type-filter button[data-phase-of]').forEach(t=>{t.hidden=Boolean(phase)&&t.dataset.phaseOf!==phase;});"
        "if(type&&document.querySelector(`.df-type-filter button[data-type=\"${type}\"]`).hidden){type='';"
        "press('.df-type-filter button',document.querySelector('.df-type-filter button[data-type=\"\"]'));}apply();}));"
        "document.querySelectorAll('.df-type-filter button').forEach(b=>b.addEventListener('click',()=>{"
        "press('.df-type-filter button',b);type=b.dataset.type;apply();}));})();</script>"
    )
    toolbar = (
        ('<div class="df-chips df-phase-filter" role="group" aria-label="Filter cases by phase">'
         + "".join(phase_chips) + "</div>" if len(phase_order) > 1 else "")
        + '<div class="df-chips df-type-filter" role="group" aria-label="Filter cases by document type">'
        + "".join(chips) + f'</div><p id="df-case-count" class="df-meta" aria-live="polite">Showing {len(cases)} of {len(cases)} cases</p>'
    )
    parts.append("## Cases {#cases}\n\n```{=html}\n" + toolbar + "<div class=\"df-cards\">" + "".join(cards) + "</div>" + script + "\n```")
    for section in (_standards_table(repo, cases), _sources_section(repo, cases)):
        if section:
            parts.append(section)
    if everything:
        parts.append("## Download {#download}\n\n" + _buttons([everything], 0, release_url, base))
    parts.append("```{=html}\n" + feature_cards("Every case", "What every case gives", [
        ("chapter", "A full brief", "The client, the problem, the requirements and what is asked of the architect."),
        ("editions", "Readable documents", "Every document is a web page here; Word, PDF and PowerPoint are downloads."),
        ("check", "Standards followed", "Each document follows the standard of its DocForge type and is validated."),
        ("shield", "Verified release", "Every file of a release is listed with its SHA-256 checksum."),
    ]) + "\n```")
    # The old address of the home, site/index.html, redirects here.
    return front_matter(title, entry.get("summary", ""), aliases=[f"{base}index.html"]) + "\n\n".join(p for p in parts if p) + "\n"


def _pack_of_family(family: str) -> str:
    from docforge.packs import load_packs

    return next((p.name for p in load_packs() if p.family and p.family.id == family), "")


def _listed_site(repo: Path, entry: dict) -> dict:
    """This repository's entry in the registry's sites: by folder name, else the first site of its package."""
    from docforge.design.portal import example_sites

    known = {e["name"]: e for e in example_sites()}
    return known.get(repo.resolve().name) or next(iter(example_sites(_pack_of_family(entry.get("family", "")))), {})


def site_url_of(repo: Path) -> str:
    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    return _listed_site(repo, entry).get("url") or entry.get("site_url", "")


def site_config(repo: Path, cases: List[Case]) -> str:
    """The example site's ``_quarto.yml``, through the shared portal template."""
    from docforge.design.portal import Footer, licence_fact, quarto_config
    from docforge.site.template import docforge_version

    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    me = _listed_site(repo, entry)
    repository = me.get("repository", "")
    facts = [f"DocForge {docforge_version()}"]
    documents = licence_fact(repo, "Documents")
    if documents:
        facts.append(documents)
    if (repo / "LICENSE-CODE").is_file() and "MIT License" in (repo / "LICENSE-CODE").read_text(encoding="utf-8")[:200]:
        facts.append("Build files: MIT")
    # The overview is a page of its own: the toolkit drops a first entry that links the home.
    sidebar_contents: List = [{"href": f"{SITE}/overview.qmd", "text": "Overview"}]
    sidebar_contents.append(
        {
            "section": "Cases",
            "contents": [
                {
                    "section": case.title,
                    "contents": [{"href": f"site/{case.slug}/index.qmd", "text": "The case"}]
                    + [f"site/{case.slug}/{d.slug}.qmd" for d in case.documents],
                }
                for case in cases
            ],
        }
    )
    sidebar_contents.append({"href": "site/types.qmd", "text": "By document type"})
    title = entry.get("title", "Examples")
    site_url = me.get("url") or entry.get("site_url", "")
    return quarto_config(
        current="examples",
        title=title,
        render=["index.qmd", "site/**/*.qmd"],
        resources=["site/downloads/**", "site/*/*.viewer/**"],
        nav=[
            {"text": "Cases", "href": "index.qmd", "icon": "briefcase"},
            {"text": "By document type", "href": "site/types.qmd", "icon": "list-ul"},
        ],
        footer=Footer(f"{title}: worked cases built with DocForge.", facts, repository),
        repository=repository,
        sidebar={"style": "floating", "search": False, "collapse-level": 1, "contents": sidebar_contents},
        site_url=site_url,
        description=entry.get("summary", ""),
    )


def site_llms(repo: Path, cases: List[Case], site_url: str) -> str:
    """The example site's llms.txt: each case page, then each document page."""
    from coreforge.site import Link, llms_txt

    from docforge.design.portal import sites

    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    base = site_url.rstrip("/") + "/site"
    sections = [("Cases", [Link(c.title, f"{base}/{c.slug}/index.html", c.summary) for c in cases])]
    for case in cases:
        sections.append(
            (case.title, [Link(d.title, f"{base}/{case.slug}/{d.slug}.html", d.doc_type) for d in case.documents])
        )
    sections.append(("Optional", [Link("DocForge", sites()["docforge"]["url"], "the tool and its document types")]))
    return llms_txt(entry.get("title", "Examples"), entry.get("summary", "Worked cases built with DocForge."), sections)


def _overview_page(repo: Path, cases: List[Case]) -> str:
    """What the examples are, how to read a case, and every case in one table."""
    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    parts = []
    overview = _overview(repo)
    if overview:
        parts.append(overview)
    parts.append(
        "## How to read a case\n\nEach case opens with its brief: the client, the problem, the requirements "
        "and what is asked of the architect. Its documents follow in reading order, each one building on the "
        "ones before it, and each reads as a page here; Word, PDF and PowerPoint are downloads. Figures the "
        "source does not give are listed in the case's assumptions."
    )
    rows = "\n".join(
        f"| {index} | [{_cell(case.title)}]({case.slug}/index.qmd) | {_cell(case.summary)} | {len(case.documents)} | "
        f"{_cell(', '.join(dict.fromkeys(f'`{d.doc_type}`' for d in case.documents)))} |"
        for index, case in enumerate(cases, 1)
    )
    parts.append("## The cases\n\n| # | Case | Problem | Documents | Types |\n| --- | --- | --- | --- | --- |\n" + rows)
    header = {"title": "Overview", "description": entry.get("summary", "") or "The worked cases of this site."}
    return _yaml_header(header) + "\n\n".join(parts) + "\n"


def _types_page(cases: List[Case]) -> str:
    by_type: Dict[str, List[str]] = {}
    for case in cases:
        for document in case.documents:
            by_type.setdefault(document.doc_type, []).append(
                f"[{document.title}]({case.slug}/{document.slug}.qmd) ({case.title})"
            )
    known = type_order()
    order = sorted(by_type, key=lambda t: (known.index(t) if t in known else 99, t))
    rows = "\n".join(f"| `{t}` | {'<br>'.join(by_type[t])} |" for t in order)
    return _yaml_header({"title": "By document type"}) + "| Type | Examples |\n| --- | --- |\n" + rows + "\n"


def write_pages(repo: Path, cases: List[Case], downloads: List[Download], release_url: Optional[str]) -> List[Path]:
    site = repo / SITE
    written = []
    everything = next((d for d in downloads if d.kind == "repository"), None)
    pages = {
        repo / "_quarto.yml": site_config(repo, cases),
        repo / "index.qmd": _home_page(repo, cases, everything, release_url),
        site / "types.qmd": _types_page(cases),
        site / "overview.qmd": _overview_page(repo, cases),
    }
    from docforge.design.portal import write_root_files

    url = site_url_of(repo)
    written.extend(write_root_files(repo, url, site_llms(repo, cases, url)))
    targets = {
        document.folder.resolve(): (f"{document.slug}.qmd", case.slug)
        for case in cases
        for document in case.documents
    }
    for case in cases:
        for document in case.documents:
            cover = _first_page(document, site / case.slug / f"{document.slug}-page-1.png")
            if cover:
                document.meta["_cover"] = cover
            viewer = _page_viewer(document, site / case.slug / f"{document.slug}.viewer", release_url)
            if viewer:
                document.meta["_viewer"] = viewer
        pages[site / case.slug / "index.qmd"] = _case_page(case, release_url, repo, cases.index(case) + 1)
        local = {
            folder: name if owner == case.slug else f"../{owner}/{name}"
            for folder, (name, owner) in targets.items()
        }
        for document in case.documents:
            pages[site / case.slug / f"{document.slug}.qmd"] = _document_page(
                repo, case, document, release_url, local
            )
    for path, text in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    written.append(write_lastmod_sources(repo, lastmod_sources(repo, cases)))
    from docforge.design.web import write_theme

    # R11: the site takes the Handbook Hub's look from the pinned tokens.
    written.extend(write_theme(repo, "site/_theme"))
    _catalog(repo, cases, downloads, release_url)
    return written


def lastmod_sources(repo: Path, cases: List[Case]) -> Dict[str, List[str]]:
    """The tracked files each page comes from, so its sitemap date is that of its content.

    A document page comes from the document's folder, a case page from the case's folder, and
    the pages that list every case (home, overview, by type) from ``cases/`` and the README.
    """

    def relative(path: Path) -> str:
        return path.resolve().relative_to(repo.resolve()).as_posix()

    everything = [relative(case.folder) for case in cases] + ["README.md"]
    sources: Dict[str, List[str]] = {
        "index.html": everything,
        f"{SITE}/overview.html": everything,
        f"{SITE}/types.html": everything,
    }
    for case in cases:
        sources[f"{SITE}/{case.slug}/index.html"] = [relative(case.folder)]
        for document in case.documents:
            sources[f"{SITE}/{case.slug}/{document.slug}.html"] = [relative(document.folder)]
    return sources


def _catalog(repo: Path, cases: List[Case], downloads: List[Download], release_url: Optional[str]) -> None:
    """The catalog entry DocForge lists on its Examples page (R9), with the release's links."""
    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    from docforge.site.template import docforge_version

    # The DocForge that built this release, not the one the file was written with.
    entry["docforge"] = docforge_version()
    entry["cases"] = [
        {
            "slug": case.slug,
            "title": case.title,
            "summary": case.summary,
            "download": _link(case.download.file, 0, release_url) if case.download else None,
            "documents": [
                {"slug": d.slug, "title": d.title, "type": d.doc_type, "figures": d.figures}
                for d in case.documents
            ],
        }
        for case in cases
    ]
    everything = next((d for d in downloads if d.kind == "repository"), None)
    entry["download"] = _link(everything.file, 0, release_url) if everything else None
    text = json.dumps(entry, indent=2) + "\n"
    # Beside the pages, and among the release's files for `docforge catalog add`.
    (repo / SITE / "catalog-entry.json").write_text(text, encoding="utf-8")
    (repo / SITE / DOWNLOADS / "catalog-entry.json").write_text(text, encoding="utf-8")
    index = json.dumps(cases_index(repo, cases, release_url), indent=2) + "\n"
    (repo / SITE / CASES_INDEX).write_text(index, encoding="utf-8")
    (repo / SITE / DOWNLOADS / CASES_INDEX).write_text(index, encoding="utf-8")


CASES_INDEX = "cases-index.json"
CASES_INDEX_SCHEMA = "docforge.cases-index/1"


def case_sections(source: dict) -> List[str]:
    """The source sections a case declares: ``"A.1"``, ``"18.1.4, 18.2.3"`` or a YAML list."""
    section = (source or {}).get("section")
    if section is None:
        return []
    items = section if isinstance(section, list) else re.split(r"[,;]", str(section))
    return [str(item).strip() for item in items if str(item).strip()]


def cases_index(repo: Path, cases: List[Case], release_url: Optional[str]) -> dict:
    """Which case develops which section of its source book, and the page that shows it.

    A book's toolkit reads this file (HandbookForge ``xref lock``) to link each worked example to
    its case, so the book never copies the site's addresses by hand. The sections come from each
    ``case.md``'s ``source.section``; the addresses from the site's URL in the registry.
    """
    from docforge.site.template import docforge_version

    entry = {}
    if (repo / "catalog-entry.json").is_file():
        entry = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    site_url = site_url_of(repo)
    base = site_url.rstrip("/") + "/" if site_url else ""
    return {
        "schema": CASES_INDEX_SCHEMA,
        "title": entry.get("title", "Examples"),
        "site_url": site_url,
        "release_url": release_url or "",
        "docforge": docforge_version(),
        "cases": [
            {
                "slug": case.slug,
                "title": case.title,
                "summary": case.summary,
                "url": f"{base}{SITE}/{case.slug}/index.html",
                "source": {
                    "title": str((case.source or {}).get("title", "")),
                    "url": str((case.source or {}).get("url", "")),
                    "sections": case_sections(case.source),
                },
            }
            for case in cases
        ],
    }


def site_build(
    repo: Path,
    release_url: Optional[str] = None,
    documents_only: bool = False,
    log=print,
) -> dict:
    """Build the documents, then (unless ``documents_only``) downloads and pages."""
    from docforge.site.template import docforge_version

    repo = Path(repo).resolve()
    if not (repo / "docforge.lock").is_file():
        raise SiteError(f"{repo} has no docforge.lock; create the repository with `docforge init-repo`")
    cases = discover(repo)
    stopping = build_documents(repo, cases, log=log)
    if stopping:
        raise SiteError("Validation errors stop the site:\n" + "\n".join(stopping))
    summary = {"cases": len(cases), "documents": sum(len(c.documents) for c in cases)}
    if documents_only:
        return summary
    # Pages and downloads of an earlier build must not survive a renamed document.
    shutil.rmtree(repo / SITE, ignore_errors=True)
    downloads = write_downloads(repo, cases, docforge_version())
    pages = write_pages(repo, cases, downloads, release_url)
    summary.update(downloads=len(downloads), pages=len(pages))
    return summary
