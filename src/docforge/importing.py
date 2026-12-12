"""``docforge import``: an existing document as a DocForge draft (platform N R7, R8, R12).

Every import ends the same way, whatever the source format:

1. the source becomes DocForge Markdown (headings, lists, tables, code, links)
   and its images are copied into ``draft_files/``;
2. the draft gets the front matter the type's scaffold writes, with the
   source's title (and date, when the type takes one);
3. a required section of the type that the source lacks is added as a heading
   with a ``[TODO: ...]`` placeholder, which ``validate`` reports until it is
   filled. Nothing is invented;
4. ``provenance.yaml`` beside the draft records the source file, its format,
   hash and import date, which sections came from it and which were added.

Formats: Markdown and Quarto (R7) here; Word, HTML and PowerPoint (R8) in
:mod:`docforge.importing_office`.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from docforge.packs import pack_hook
from docforge.profiles import deck_types

PROVENANCE_FILE = "provenance.yaml"
FILES_DIR = "draft_files"
MARKDOWN_SUFFIXES = (".md", ".markdown")
QUARTO_SUFFIXES = (".qmd",)
_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*(\{#[^}]*\})?\s*#*\s*$")
_IMAGE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?:\s+\"[^\"]*\")?\)(?P<attrs>\{[^}]*\})?")
_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
_CALLOUT = re.compile(
    r"^:::+\s*\{\.callout-(?P<kind>note|tip|warning|important|caution)(?P<rest>[^}]*)\}\s*$"
)
_SHORTCODE = re.compile(r"\{\{<\s*(?P<name>[\w-]+)[^>]*>\}\}")
_FOOTNOTE_DEF = re.compile(r"^\[\^(?P<id>[^\]]+)\]:\s*(?P<text>.+)$")
from docforge.callouts import TITLES as _CALLOUT_TITLES  # noqa: E402


class ImportError_(ValueError):
    """The source cannot be imported; the message is user-facing."""


@dataclass
class Converted:
    """A source turned into DocForge Markdown, before the type is applied."""

    body: str
    title: Optional[str] = None
    meta: Dict[str, object] = field(default_factory=dict)
    # (name inside draft_files/, bytes)
    images: List[Tuple[str, bytes]] = field(default_factory=list)
    notes: List[Tuple[str, str]] = field(default_factory=list)  # (code, message)


@dataclass
class ImportResult:
    draft: Path
    provenance: Path
    images: List[Path]
    notes: List[Tuple[str, str]]
    imported_sections: List[str]
    added_sections: List[str]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique(name: str, taken: set) -> str:
    stem, dot, suffix = name.rpartition(".")
    if not dot:
        stem, suffix = name, ""
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", stem).strip("-") or "image"
    candidate = f"{stem}.{suffix}" if suffix else stem
    number = 2
    while candidate in taken:
        candidate = f"{stem}-{number}.{suffix}" if suffix else f"{stem}-{number}"
        number += 1
    taken.add(candidate)
    return candidate


def _split_front(text: str) -> Tuple[Dict[str, object], str]:
    match = _FRONT.match(text)
    if match is None:
        return {}, text
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        meta = {}
    return (meta if isinstance(meta, dict) else {}), text[match.end():]


def convert_markdown(source: Path, quarto: bool = False) -> Converted:
    """Markdown or Quarto as DocForge Markdown; local images are collected."""
    meta, body = _split_front(source.read_text(encoding="utf-8-sig"))
    converted = Converted(body="", meta=meta)
    title = meta.get("title")
    converted.title = str(title) if title else None
    taken: set = set()
    copied: Dict[str, str] = {}
    out: List[str] = []
    fence: Optional[str] = None
    callouts: List[str] = []
    footnotes: Dict[str, str] = {}
    lines = body.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        opened = _FENCE.match(line)
        if fence is not None:
            out.append(("> " if callouts else "") + line)
            if opened and opened.group(2).startswith(fence[0]) and len(opened.group(2)) >= len(fence) and not opened.group(3).strip():
                fence = None
            continue
        if opened:
            info = opened.group(3).strip()
            if quarto and info.startswith("{"):
                # An executable cell: kept as plain code, never run.
                cell = re.match(r"\{\s*([\w+-]*)", info)
                language = (cell.group(1) if cell else "") or "text"
                converted.notes.append(("import_unsupported", f"executable {language} cell kept as a code block"))
                line = f"{opened.group(1)}{opened.group(2)}{language}"
            fence = opened.group(2)
            out.append(("> " if callouts else "") + line)
            continue
        if quarto:
            callout = _CALLOUT.match(line.strip())
            if callout:
                kind = callout.group("kind")
                if re.search(r"(^|\s)\.review(\s|$)", callout.group("rest")):
                    kind = "review"  # the Handbook's review callout is a note with .review
                titled = re.search(r'title="([^"]*)"', callout.group("rest"))
                label = titled.group(1) if titled else ""
                if label == _CALLOUT_TITLES.get(kind, kind.title()):
                    label = ""
                out.append(f"> [!{kind.upper()}]" + (f" {label}" if label else ""))
                callouts.append(kind)
                continue
            if callouts and re.fullmatch(r":::+\s*", line.strip()):
                callouts.pop()
                out.append("")
                continue
            shortcode = _SHORTCODE.search(line)
            if shortcode:
                converted.notes.append(("import_unsupported", f"Quarto shortcode '{shortcode.group('name')}' kept as a code block"))
                out.extend(["```text", line, "```"])
                continue
        footnote = _FOOTNOTE_DEF.match(line)
        if footnote:
            footnotes[footnote.group("id")] = footnote.group("text").strip()
            continue

        def image(match: re.Match) -> str:
            src = match.group("src")
            alt = match.group("alt")
            attrs = match.group("attrs") or ""
            if re.match(r"^[a-z][a-z0-9+.-]*:", src) or src.startswith("//"):
                converted.notes.append(("import_remote_image", f"image '{src}' is not downloaded; download it into {FILES_DIR}/"))
                return match.group(0)
            path = (source.parent / src).resolve()
            if not path.is_file():
                converted.notes.append(("import_missing_image", f"image '{src}' was not found beside the source"))
                return match.group(0)
            if src not in copied:
                name = unique(path.name, taken)
                converted.images.append((name, path.read_bytes()))
                copied[src] = name
            figure_id = re.search(r"#([\w:-]+)", attrs)
            fig_alt = re.search(r'fig-alt="([^"]*)"', attrs)
            text = f"![{alt}]({FILES_DIR}/{copied[src]})"
            if figure_id:
                text += f"{{#{figure_id.group(1)}}}"
            if fig_alt:
                text += f" <!-- fig-alt: {fig_alt.group(1)} -->"
            return text

        line = _IMAGE.sub(image, line)
        out.append(("> " if callouts else "") + line if line or callouts else line)
    text = "\n".join(out).strip() + "\n"
    if footnotes:
        # Footnotes are kept as a notes section: a source registry entry needs
        # facts the footnote does not hold, so none is invented.
        text += "\n# Notes {#sec-notes}\n\n" + "\n".join(
            f"{number}. {note}" for number, note in enumerate(footnotes.values(), start=1)
        ) + "\n"
        text = re.sub(r"\[\^([^\]]+)\]", lambda m: f"<sup>{list(footnotes).index(m.group(1)) + 1}</sup>" if m.group(1) in footnotes else m.group(0), text)
        converted.notes.append(("import_footnotes", f"{len(footnotes)} footnote(s) kept as a Notes section; register sources with 'docforge validate sources'"))
    converted.body = text
    if converted.title is None:
        for line in text.splitlines():
            heading = _HEADING.match(line)
            if heading and len(heading.group(1)) == 1:
                converted.title = heading.group(2).strip()
                break
    return converted


def headings(body: str) -> List[Tuple[int, str, Optional[str]]]:
    """``(level, title, id)`` of every heading outside fenced code."""
    found = []
    fence = None
    for line in body.splitlines():
        opened = _FENCE.match(line)
        if fence is not None:
            if opened and opened.group(2).startswith(fence[0]):
                fence = None
            continue
        if opened:
            fence = opened.group(2)
            continue
        match = _HEADING.match(line)
        if match:
            anchor = match.group(3)
            found.append((len(match.group(1)), match.group(2).strip(), anchor[2:-1].split()[0] if anchor else None))
    return found


def missing_sections(body: str, doc_type: str, language: str, root: Path) -> List[Tuple[str, str, str]]:
    """``(id, title, hint)`` of each required section of the type the body lacks."""
    from docforge.profiles import get_profile

    try:
        profile = get_profile(doc_type, root)
    except Exception:  # an unknown type is reported by the scaffold step
        return []
    present = headings(body)
    titles = {title.casefold() for _, title, _ in present}
    ids = {anchor for _, _, anchor in present if anchor}
    missing = []
    for section in profile.sections or []:
        if not section.required or section.id in ("cover", "toc"):
            continue
        names = {value.casefold() for value in section.title.values() if value}
        if f"sec-{section.id}" in ids or section.id in ids or names & titles:
            continue
        title = section.title.get(language) or section.title.get("en") or section.id
        hint = section.hint.get(language) or section.hint.get("en") or title
        missing.append((section.id, title, hint))
    return missing


def _language(root: Path, meta: Dict[str, object], language: Optional[str]) -> str:
    if language:
        return language
    value = meta.get("lang") or meta.get("language")
    return str(value)[:2] if value else "en"


def convert(source: Path) -> Tuple[Converted, str]:
    """The source as DocForge Markdown, and its format name."""
    suffix = source.suffix.lower()
    if suffix in MARKDOWN_SUFFIXES:
        return convert_markdown(source), "markdown"
    if suffix in QUARTO_SUFFIXES:
        return convert_markdown(source, quarto=True), "quarto"
    from docforge import importing_office

    if suffix in importing_office.SUFFIXES:
        return importing_office.convert(source), importing_office.SUFFIXES[suffix]
    raise ImportError_(
        f"cannot import '{source.name}': use a .md, .qmd, .docx, .html or .pptx file"
    )


def import_document(
    source: Path,
    doc_type: str,
    root: Path,
    to: Optional[Path] = None,
    slug: Optional[str] = None,
    language: Optional[str] = None,
) -> ImportResult:
    """Write a DocForge draft folder from ``source``; see the module docstring."""
    from docforge.scaffold import ScaffoldError, create_document_scaffold

    if not source.is_file():
        raise ImportError_(f"File not found at {source}")
    slide_types = deck_types(root)
    if source.suffix.lower() == ".pptx" and doc_type not in slide_types:
        raise ImportError_(f"a PowerPoint file becomes a deck: use --type {' or '.join(slide_types)}")
    converted, format_name = convert(source)
    lang = _language(root, converted.meta, language)
    slug = slug or re.sub(r"[^a-z0-9]+", "-", source.stem.lower()).strip("-") or "imported"

    if to is not None:
        to = Path(to)
        if (to / "draft.md").exists():
            raise ImportError_(f"Refusing to overwrite existing draft: {to / 'draft.md'}")
    try:
        import_scaffold = pack_hook(doc_type, "import_scaffold", root)
        if import_scaffold is not None:
            created = import_scaffold(doc_type, root, slug, converted.title or slug, lang)
        else:
            created = create_document_scaffold(root, slug, doc_type, language=lang)
    except ScaffoldError as error:
        raise ImportError_(str(error)) from error
    scaffold = next(path for path in created if path.name == "draft.md")
    front_text = _FRONT.match(scaffold.read_text(encoding="utf-8"))
    front = yaml.safe_load(front_text.group(1)) if front_text else {}
    if to is not None and to.resolve() != scaffold.parent.resolve():
        # Every file the scaffold wrote moves with the draft.
        to.mkdir(parents=True, exist_ok=True)
        base = scaffold.parent
        for path in created:
            destination = to / path.relative_to(base)
            destination.parent.mkdir(parents=True, exist_ok=True)
            path.replace(destination)
        for folder_left in sorted({p.parent for p in created}, key=lambda p: len(p.parts), reverse=True):
            while folder_left != base.parent:
                try:
                    folder_left.rmdir()
                except OSError:
                    break
                folder_left = folder_left.parent
        target = to / "draft.md"
    else:
        target = scaffold
    folder = target.parent

    if converted.title:
        front["title"] = converted.title
    from docforge.packs import frontmatter_model

    try:
        accepted = set(frontmatter_model(doc_type, root).model_fields)
    except Exception:
        accepted = set()
    source_date = converted.meta.get("date")
    if source_date and "date" in accepted:
        front["date"] = str(source_date)

    imported = [title for _, title, _ in headings(converted.body)]
    added = missing_sections(converted.body, doc_type, lang, root)
    body = converted.body.rstrip() + "\n"
    for section_id, title, hint in added:
        body += f"\n# {title} {{#sec-{section_id}}}\n\n[TODO: {hint}]\n"

    images: List[Path] = []
    if converted.images:
        (folder / FILES_DIR).mkdir(exist_ok=True)
        for name, data in converted.images:
            path = folder / FILES_DIR / name
            path.write_bytes(data)
            images.append(path)

    target.write_text(
        "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True) + "---\n\n" + body,
        encoding="utf-8",
    )
    try:
        shown = str(source.resolve().relative_to(root.resolve()))
    except ValueError:
        shown = source.name
    record = {
        "imports": [
            {
                "source": shown,
                "format": format_name,
                "sha256": sha256(source),
                "imported_on": date.today().isoformat(),
                "sections": imported,
                "added_sections": [title for _, title, _ in added],
                "images": [f"{FILES_DIR}/{path.name}" for path in images],
                "notes": [message for _, message in converted.notes],
            }
        ]
    }
    provenance = folder / PROVENANCE_FILE
    provenance.write_text(yaml.safe_dump(record, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return ImportResult(
        draft=target,
        provenance=provenance,
        images=images,
        notes=list(converted.notes),
        imported_sections=imported,
        added_sections=[title for _, title, _ in added],
    )


def read_provenance(folder: Path) -> List[Dict[str, object]]:
    """The import records of a draft folder (R12), or an empty list."""
    path = Path(folder) / PROVENANCE_FILE
    if not path.is_file():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return []
    records = data.get("imports") if isinstance(data, dict) else None
    return [r for r in records or [] if isinstance(r, dict)]
