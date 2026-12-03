"""Clean copies of built documents for sharing outside the project.

The build already writes honest metadata, but a document sent to a reviewer
should carry no speaker notes, no comments, no writer template and no tool
provenance. :func:`share_copy` produces that copy and :func:`inspect_traces`
reports what a file still reveals, without changing it.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from lxml import etree

from docforge.renderers.package_meta import (
    APP_XML,
    CORE_XML,
    DEFAULT_AUTHOR_NAMES,
    NS_APP,
    NS_CP,
    NS_DC,
    NS_DCTERMS,
    drop_thumbnail,
    finalize_pdf,
    has_thumbnail,
    names_a_tool,
    office_counts,
    read_package,
    remove_parts,
    render_app_xml,
    resolve_part,
    template_years,
    tool_names_in,
    write_core_metadata,
    write_package,
)

OOXML_FORMATS = ("docx", "pptx")


class ShareError(ValueError):
    """A document cannot be shared as asked; the message is meant for the user."""

    def __init__(self, message: str, code: str = "share_failed"):
        super().__init__(message)
        self.code = code


@dataclass
class ShareReport:
    source: Path
    output: Path
    format: str
    removed: List[str]
    metadata: Dict[str, str]


def _local(element) -> str:
    return etree.QName(element).localname


def _parse(data: bytes):
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True))


def _serialize(root) -> bytes:
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _text(root, namespace: str, tag: str) -> str:
    element = root.find(f"{{{namespace}}}{tag}")
    return (element.text or "").strip() if element is not None else ""


def _referenced_parts(files: Dict[str, bytes], excluding: tuple[str, ...] = ()) -> set[str]:
    referenced: set[str] = set()
    for rels_name, data in files.items():
        if not rels_name.endswith(".rels") or rels_name.startswith(excluding):
            continue
        root = _parse(data)
        for relation in root:
            if (relation.get("TargetMode") or "").lower() == "external":
                continue
            referenced.add(resolve_part(rels_name, relation.get("Target") or ""))
    return referenced


def _tracked_changes(files: Dict[str, bytes]) -> bool:
    for name, data in files.items():
        if not (name.startswith("word/") and name.endswith(".xml")):
            continue
        root = _parse(data)
        if any(_local(element) in ("ins", "del") for element in root.iter()):
            return True
    return False


def _count_elements(files: Dict[str, bytes], names: Iterable[str], tags: set[str]) -> int:
    total = 0
    for name in names:
        root = _parse(files[name])
        total += sum(1 for element in root.iter() if _local(element) in tags)
    return total


def _plural(count: int, singular: str, plural: str) -> str:
    return f"{count} {singular if count == 1 else plural}"


def _docx_share(
    files: Dict[str, bytes], report: ShareReport, *, date: datetime, language: Optional[str]
) -> None:
    if _tracked_changes(files):
        raise ShareError(
            "This DOCX holds tracked changes. Accept or reject them in Word before sharing it.",
            code="share_tracked_changes",
        )

    comments = {name for name in files if name.startswith("word/comments")}
    comment_count = _count_elements(files, comments, {"comment"})
    people = {name for name in files if name == "word/people.xml"}
    custom = {
        name
        for name in files
        if name.startswith("customXml/") or name == "docProps/custom.xml"
    }

    if comment_count:
        report.removed.append(f"comments ({comment_count})")
    if people:
        report.removed.append("comment authors")
    if custom:
        report.removed.append("custom XML properties")
    if has_thumbnail(files):
        report.removed.append("template thumbnail")

    remove_parts(files, comments | people | custom)
    drop_thumbnail(files)
    _finalize_office_share(files, report, date=date, language=language)


def _pptx_share(
    files: Dict[str, bytes],
    report: ShareReport,
    *,
    date: datetime,
    language: Optional[str],
    keep_notes: bool,
) -> None:
    notes = {
        name
        for name in files
        if name.startswith("ppt/notesSlides/") or name.startswith("ppt/notesMasters/")
    }
    note_slides = {
        name
        for name in files
        if name.startswith("ppt/notesSlides/notesSlide") and name.endswith(".xml")
    }
    if not keep_notes:
        if note_slides:
            report.removed.append(f"speaker notes ({_plural(len(note_slides), 'slide', 'slides')})")
        if notes:
            referenced = _referenced_parts(
                files, excluding=("ppt/notesSlides/", "ppt/notesMasters/")
            )
            if "ppt/theme/theme2.xml" not in referenced:
                notes.add("ppt/theme/theme2.xml")
            remove_parts(files, notes)
            presentation = files.get("ppt/presentation.xml")
            if presentation is not None:
                root = _parse(presentation)
                for element in list(root):
                    if _local(element) == "notesMasterIdLst":
                        root.remove(element)
                files["ppt/presentation.xml"] = _serialize(root)

    comments = {
        name
        for name in files
        if name.startswith("ppt/comments/")
        or name in ("ppt/commentAuthors.xml", "ppt/authors.xml")
    }
    comment_count = _count_elements(files, comments, {"cm", "comment"})
    authors = {name for name in comments if name in ("ppt/commentAuthors.xml", "ppt/authors.xml")}
    if comment_count:
        report.removed.append(f"comments ({comment_count})")
    if authors:
        report.removed.append("comment authors")
    if comments:
        remove_parts(files, comments)

    if has_thumbnail(files):
        report.removed.append("template thumbnail")
    drop_thumbnail(files)
    _finalize_office_share(files, report, date=date, language=language)


def _finalize_office_share(
    files: Dict[str, bytes],
    report: ShareReport,
    *,
    date: datetime,
    language: Optional[str],
) -> None:
    write_core_metadata(
        files,
        title=report.metadata["title"],
        author=report.metadata["author"],
        date=date,
        language=language,
    )
    files[APP_XML] = render_app_xml(
        kind=report.format,
        counts=office_counts(files, report.format),
        application=None,
    )


def _pdf_details(path: Path) -> tuple[dict, Optional[bytes]]:
    import pypdf

    reader = pypdf.PdfReader(str(path))
    metadata = {str(key): str(value) for key, value in (reader.metadata or {}).items()}
    xmp = None
    catalog = reader.trailer.get("/Root", {})
    reference = catalog.get("/Metadata") if hasattr(catalog, "get") else None
    if reference is not None:
        try:
            xmp = reference.get_object().get_data()
        except Exception:  # A malformed XMP stream must not block sharing.
            xmp = None
    return metadata, xmp


def _pdf_share(
    source: Path,
    output: Path,
    report: ShareReport,
    *,
    date: datetime,
    language: Optional[str],
) -> None:
    existing, xmp = _pdf_details(source)
    xmp_named_tool = bool(xmp and names_a_tool(xmp.decode("utf-8", "ignore")))
    shutil.copy2(source, output)
    removed = finalize_pdf(
        output,
        title=report.metadata["title"],
        author=report.metadata["author"],
        date=date,
        language=language,
        subject=existing.get("/Subject"),
        remove_annotations=("Text", "Popup"),
    )
    if removed:
        report.removed.append(f"comment annotations ({removed})")
    if xmp_named_tool:
        report.removed.append("tool names in XMP")
    if existing.get("/Title"):
        report.metadata["title"] = existing["/Title"]
    if existing.get("/Subject"):
        report.metadata["subject"] = existing["/Subject"]


def share_copy(
    source: Path,
    output: Path,
    *,
    author: str,
    title: str,
    date: datetime,
    language: Optional[str] = None,
    keep_notes: bool = False,
) -> ShareReport:
    """Write a clean copy of a built DOCX, PPTX or PDF.

    Speaker notes (PPTX), comments and their authors, custom XML properties
    (DOCX), template thumbnails and tool metadata are removed. A DOCX with
    tracked changes is refused rather than silently accepted or rejected.
    """
    source = Path(source)
    output = Path(output)
    if not source.is_file():
        raise ShareError(f"File not found: {source}", code="file_not_found")
    if source.resolve() == output.resolve():
        raise ShareError("The clean copy cannot overwrite its source.", code="share_same_file")
    kind = source.suffix.lower().lstrip(".")
    if kind not in ("docx", "pptx", "pdf"):
        raise ShareError(
            f"Cannot share a {source.suffix or 'file without extension'}; use DOCX, PPTX or PDF.",
            code="share_unsupported_format",
        )
    output.parent.mkdir(parents=True, exist_ok=True)

    metadata = {
        "title": title,
        "author": author,
        "created": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "modified": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if language:
        metadata["language"] = language
    report = ShareReport(source=source, output=output, format=kind, removed=[], metadata=metadata)

    if kind == "pdf":
        _pdf_share(source, output, report, date=date, language=language)
        return report

    if source.read_bytes()[:2] != b"PK":
        raise ShareError(
            f"{source.name} is not a valid {kind.upper()} package.", code="share_invalid_package"
        )
    files = read_package(source)
    if kind == "docx":
        _docx_share(files, report, date=date, language=language)
    else:
        _pptx_share(files, report, date=date, language=language, keep_notes=keep_notes)
    write_package(output, files)
    return report


# Trace inspection ----------------------------------------------------------


def _office_traces(path: Path) -> List[str]:
    files = read_package(path)
    traces: List[str] = []

    app = files.get(APP_XML)
    if app is not None:
        root = _parse(app)
        application = _text(root, NS_APP, "Application")
        if application and names_a_tool(application):
            traces.append(f"app.xml names a tool: {application}")
        template = _text(root, NS_APP, "Template")
        if template:
            traces.append(f"app.xml keeps a template path: {template}")
        if _text(root, NS_APP, "Company") or _text(root, NS_APP, "Manager"):
            traces.append("app.xml keeps a company or manager")

    core = files.get(CORE_XML)
    if core is not None:
        root = _parse(core)
        for namespace, tag, label in (
            (NS_DC, "creator", "author"),
            (NS_CP, "lastModifiedBy", "last modified by"),
        ):
            value = _text(root, namespace, tag)
            if value.lower() in DEFAULT_AUTHOR_NAMES:
                traces.append(f"core properties use a default {label}: {value}")
        for namespace, tag in (
            (NS_DC, "description"),
            (NS_DC, "subject"),
            (NS_CP, "keywords"),
            (NS_CP, "category"),
        ):
            value = _text(root, namespace, tag)
            if names_a_tool(value):
                traces.append(f"core properties name a tool: {value}")
        years = sorted(
            {
                str(year)
                for tag in ("created", "modified")
                for year in (1970, 2013)
                if str(year) in _text(root, NS_DCTERMS, tag)
            }
        )
        if years:
            traces.append("template dates: " + ", ".join(years))

    if has_thumbnail(files):
        traces.append("template thumbnail still embedded")

    if path.suffix.lower() == ".pptx":
        notes = [
            name
            for name in files
            if name.startswith("ppt/notesSlides/notesSlide") and name.endswith(".xml")
        ]
        if notes:
            traces.append(f"speaker notes ({_plural(len(notes), 'slide', 'slides')})")
        comments = {
            name
            for name in files
            if name.startswith("ppt/comments/")
            or name in ("ppt/commentAuthors.xml", "ppt/authors.xml")
        }
        count = _count_elements(files, comments, {"cm", "comment"})
        if count:
            traces.append(f"comments ({count})")
        if any(name in comments for name in ("ppt/commentAuthors.xml", "ppt/authors.xml")):
            traces.append("comment authors")
    else:
        comments = {name for name in files if name.startswith("word/comments")}
        count = _count_elements(files, comments, {"comment"})
        if count:
            traces.append(f"comments ({count})")
        if any(name == "word/people.xml" for name in files):
            traces.append("comment authors")
        if any(name.startswith("customXml/") or name == "docProps/custom.xml" for name in files):
            traces.append("custom XML properties")
        if _tracked_changes(files):
            traces.append("tracked changes present")
    return traces


def _pdf_traces(path: Path) -> List[str]:
    metadata, xmp = _pdf_details(path)
    traces: List[str] = []
    for key, label in (("/Producer", "Producer"), ("/Creator", "Creator")):
        value = metadata.get(key, "")
        if names_a_tool(value):
            traces.append(f"PDF {label} names a tool: {value}")
    author = metadata.get("/Author", "")
    if author.lower() in DEFAULT_AUTHOR_NAMES:
        traces.append(f"PDF Author is a default author: {author}")
    for key in ("/CreationDate", "/ModDate"):
        if template_years(metadata.get(key)):
            traces.append(f"template dates: {metadata[key]}")
    if xmp:
        found = tool_names_in(xmp.decode("utf-8", "ignore"))
        if found:
            traces.append("XMP names a tool: " + ", ".join(found))

    import pypdf

    reader = pypdf.PdfReader(str(path))
    count = 0
    for page in reader.pages:
        for reference in page.get("/Annots") or []:
            subtype = str(reference.get_object().get("/Subtype", "")).lstrip("/")
            if subtype in ("Text", "Popup"):
                count += 1
    if count:
        traces.append(f"comment annotations ({count})")
    return traces


def inspect_traces(path: Path) -> List[str]:
    """Everything a DOCX, PPTX or PDF still reveals about how it was written."""
    path = Path(path)
    if not path.is_file():
        raise ShareError(f"File not found: {path}", code="file_not_found")
    kind = path.suffix.lower().lstrip(".")
    if kind in OOXML_FORMATS:
        if path.read_bytes()[:2] != b"PK":
            raise ShareError(
                f"{path.name} is not a valid {kind.upper()} package.",
                code="share_invalid_package",
            )
        return _office_traces(path)
    if kind == "pdf":
        return _pdf_traces(path)
    raise ShareError(
        f"Cannot inspect a {path.suffix or 'file without extension'}; use DOCX, PPTX or PDF.",
        code="share_unsupported_format",
    )
