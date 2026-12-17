"""The viewer: a document in the browser, through DesignForge's viewer (``DF-DEC-007``).

``docforge build <deck> --formats viewer`` writes ``<stem>.viewer/``: one PNG per slide, taken
from the PDF of the same PPTX (so the browser shows exactly what PowerPoint shows), a viewer
manifest with each slide's title, words and speaker notes, and DesignForge's stand-alone viewer page
(``DF-DEC-007``). The words come from the draft, so a search or a screen reader gets the text that
the picture shows. The PPTX and PDF built in the same run are offered as downloads.

A type whose pack defines the ``viewer_items`` hook (the learning pack's flashcards and quiz) is
shown as text instead: the hook gives the viewer mode (``cards``, ``quiz``) and the items, and the
Word and PDF built in the same run are the downloads.

Any other document is shown page by page (viewer mode ``pages``): one PNG per page of its PDF, with
the page's words for search and screen readers, and the PDF and Word as downloads. A pack hook may
still give the References panel (``related``) without giving items.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from docforge.models.document import DocumentIR, RenderResult
from docforge.renderers.base import BaseRenderer

# Slide pictures: 1600 px wide is sharp on a laptop and in full screen, and keeps a deck light.
SLIDE_WIDTH = 1600
# Document pages: 1240 px is an A4 page at 150 dpi, sharp on screen and light to load.
PAGE_WIDTH = 1240
_PDFTOPPM_TIMEOUT = 300
_PAGE = re.compile(r"-(\d+)\.png$")


def _slide_words(slide: Any) -> str:
    """What a slide says, in reading order, without Markdown markers."""
    from docforge.deck import plain_text

    parts: List[str] = []
    for value in (slide.kicker, slide.title, slide.subtitle):
        if value:
            parts.append(plain_text(str(value)))
    items = list(slide.body) + [item for column in slide.columns for item in column]
    parts.extend(plain_text(item.text) for item in items if item.text)
    for row in slide.table_rows:
        parts.append(" | ".join(plain_text(cell) for cell in row))
    parts.extend(alt for alt, _path in slide.images if alt)
    return "\n".join(part.strip() for part in parts if part and part.strip())


def deck_items(ir: DocumentIR) -> List[Dict[str, str]]:
    """Title, words and notes of each slide of the full deck, in the order the PDF shows them."""
    from docforge.deck import parse_deck_slides, plain_text, prepare_variant_slides
    from docforge.project import find_project_root
    from docforge.sources import deck_markdown

    root = find_project_root(ir.source_file.parent) if ir.source_file else None
    slides = prepare_variant_slides(
        parse_deck_slides(deck_markdown(ir, root), line_offset=ir.body_line_offset, strict=False),
        "full",
    )
    items = []
    for slide in slides:
        item = {"title": plain_text(slide.title or ""), "text": _slide_words(slide)}
        if slide.notes:
            item["notes"] = slide.notes.strip()
        items.append(item)
    return items


def slide_pictures(pdf: Path, out_dir: Path, width: int = SLIDE_WIDTH, prefix: str = "slide") -> List[Path]:
    """One PNG per PDF page in *out_dir*, named ``slide-01.png``, ``slide-02.png``..."""
    pdftoppm = shutil.which("pdftoppm")
    if pdftoppm is None:
        raise RuntimeError("pdftoppm (poppler-utils) is required to draw the slides for the viewer.")
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in out_dir.glob("*.png"):
        stale.unlink()
    with tempfile.TemporaryDirectory(prefix="docforge-viewer-") as tmp:
        subprocess.run(
            [pdftoppm, "-png", "-scale-to-x", str(width), "-scale-to-y", "-1", str(pdf), str(Path(tmp) / "page")],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=_PDFTOPPM_TIMEOUT,
        )
        pages = sorted(
            (int(match.group(1)), path)
            for path in Path(tmp).glob("page-*.png")
            if (match := _PAGE.search(path.name))
        )
        written = []
        for number, path in pages:
            target = out_dir / f"{prefix}-{number:02d}.png"
            shutil.move(str(path), str(target))
            written.append(target)
    return written


def _png_size(path: Path) -> tuple[int, int]:
    header = path.read_bytes()[:24]
    return int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")


def viewer_manifest(
    ir: DocumentIR, pictures: List[Path], out_dir: Path, downloads: List[Dict[str, str]]
) -> Dict[str, Any]:
    """The DesignForge viewer manifest for the slides in *pictures*."""
    fm = ir.frontmatter
    words = deck_items(ir)
    if len(words) != len(pictures):
        # A deck whose PDF pages and Markdown slides disagree keeps its pictures; text is dropped.
        words = [{"title": "", "text": ""} for _ in pictures]
    items = []
    for number, (picture, said) in enumerate(zip(pictures, words, strict=True), start=1):
        width, height = _png_size(picture)
        item: Dict[str, Any] = {
            "image": picture.relative_to(out_dir).as_posix(),
            "width": width,
            "height": height,
        }
        item.update({key: value for key, value in said.items() if value})
        item.setdefault("title", f"Slide {number}")
        items.append(item)
    width, height = items[0]["width"], items[0]["height"]
    manifest: Dict[str, Any] = {
        "schema": "designforge.viewer/1",
        "mode": "slides",
        "title": fm.title or "Presentation",
        "language": (fm.language or "en").replace("_", "-"),
        "aspect": "16:9" if abs(width / height - 16 / 9) < 0.02 else f"{width}:{height}",
        "generator": _generator(),
        "items": items,
    }
    if downloads:
        manifest["downloads"] = downloads
    return manifest


def page_words(pdf: Path) -> List[str]:
    """The words of each PDF page, in order (empty when the PDF has no text layer)."""
    import pypdf

    words = []
    for page in pypdf.PdfReader(str(pdf)).pages:
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001 - a page pypdf cannot read keeps its picture
            text = ""
        words.append(re.sub(r"[ \t]+", " ", text).strip())
    return words


def pages_manifest(
    pdf: Path,
    pictures: List[Path],
    out_dir: Path,
    *,
    title: str,
    language: str = "en",
    downloads: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """The DesignForge viewer manifest (mode ``pages``) for the pages of *pdf* in *pictures*."""
    language = (language or "en").replace("_", "-")
    label = "Página" if language.startswith("es") else "Page"
    words = page_words(pdf)
    if len(words) != len(pictures):
        words = ["" for _ in pictures]
    items = []
    for number, (picture, text) in enumerate(zip(pictures, words, strict=True), start=1):
        width, height = _png_size(picture)
        item: Dict[str, Any] = {
            "image": picture.relative_to(out_dir).as_posix(),
            "width": width,
            "height": height,
            "title": f"{label} {number}",
        }
        if text:
            item["text"] = text
        items.append(item)
    width, height = items[0]["width"], items[0]["height"]
    return {
        "schema": "designforge.viewer/1",
        "mode": "pages",
        "title": title,
        "language": language,
        "aspect": f"{width}:{height}",
        "generator": _generator(),
        "items": items,
        **({"downloads": downloads} if downloads else {}),
    }


def write_pdf_viewer(
    pdf: Path,
    out_dir: Path,
    *,
    title: str,
    language: str = "en",
    downloads: Optional[List[Dict[str, str]]] = None,
    related: Optional[List[Dict[str, Any]]] = None,
) -> int:
    """Write DesignForge's viewer for the pages of *pdf* into *out_dir*; return the page count.

    Used by ``--formats viewer`` for a document and by DocForge's site for each sample's pages.
    """
    from designforge import viewer

    if out_dir.exists():
        shutil.rmtree(out_dir)
    pictures = slide_pictures(pdf, out_dir / "pages", width=PAGE_WIDTH, prefix="page")
    if not pictures:
        raise RuntimeError("the PDF has no pages")
    manifest = pages_manifest(pdf, pictures, out_dir, title=title, language=language, downloads=downloads)
    if related:
        manifest["related"] = related
    viewer.write_viewer(out_dir, manifest)
    return len(pictures)


def _generator() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return f"DocForge {version('docforge')}"
    except PackageNotFoundError:  # pragma: no cover - source checkout without install
        return "DocForge"


def pack_viewer(ir: DocumentIR) -> Optional[Dict[str, Any]]:
    """The viewer mode and items a pack gives for the draft's type, or None."""
    from docforge.packs import pack_hook
    from docforge.project import find_project_root

    fm = ir.frontmatter
    doc_type = getattr(fm, "doc_type", "") or ""
    root = find_project_root(ir.source_file.parent) if ir.source_file else None
    hook = pack_hook(doc_type, "viewer_items", root)
    if hook is None:
        return None
    values = fm.model_dump() if hasattr(fm, "model_dump") else dict(vars(fm))
    return hook(doc_type, values, str(ir.source_file) if ir.source_file else None, str(root) if root else None)


class ViewerRenderer(BaseRenderer):
    """A document as a folder for the browser: slides, pack items (cards, quiz) or pages."""

    # The PDF built earlier in the same run, when there is one (set by the registry).
    source_pdf: Optional[Path] = None

    @property
    def target_format(self) -> str:
        return "viewer"

    def render(self, ir: DocumentIR, output_path: Path, template_dir: Path) -> RenderResult:
        from docforge.renderers.text_exports import is_deck

        if not is_deck(ir):
            given = pack_viewer(ir)
            if given and given.get("items"):
                return self._render_items(ir, output_path, given)
            return self._render_pages(ir, output_path, template_dir, (given or {}).get("related"))
        out_dir = output_path
        index = out_dir / "index.html"
        try:
            from designforge import viewer

            with tempfile.TemporaryDirectory(prefix="docforge-viewer-pdf-") as tmp:
                pdf = self.source_pdf if self.source_pdf and self.source_pdf.is_file() else None
                if pdf is None:
                    from docforge.renderers.pptx_renderer import render_pdf_from_pptx

                    pdf = Path(tmp) / f"{output_path.stem}.pdf"
                    built = render_pdf_from_pptx(ir, pdf, template_dir)
                    if not built.success:
                        return RenderResult(
                            format="viewer", success=False, output_path=index, error_message=built.error_message
                        )
                if out_dir.exists():
                    shutil.rmtree(out_dir)
                pictures = slide_pictures(pdf, out_dir / "slides")
            if not pictures:
                raise RuntimeError("the PDF has no pages")
            stem = _stem(output_path)
            downloads = [
                {"href": f"../{stem}.{fmt}", "format": fmt, "label": label}
                for fmt, label in (("pptx", "PowerPoint"), ("pdf", "PDF"))
                if (output_path.parent / f"{stem}.{fmt}").is_file()
            ]
            viewer.write_viewer(out_dir, viewer_manifest(ir, pictures, out_dir, downloads))
            return RenderResult(format="viewer", success=True, output_path=index, page_count=len(pictures))
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            return RenderResult(
                format="viewer", success=False, output_path=index, error_message=f"Viewer failed: {error}"
            )

    def _render_pages(
        self, ir: DocumentIR, output_path: Path, template_dir: Path, related: Optional[List[Dict[str, Any]]]
    ) -> RenderResult:
        index = output_path / "index.html"
        try:
            with tempfile.TemporaryDirectory(prefix="docforge-viewer-pdf-") as tmp:
                pdf = self.source_pdf if self.source_pdf and self.source_pdf.is_file() else None
                if pdf is None:
                    from docforge.renderers.pdf_renderer import PdfRenderer

                    pdf = Path(tmp) / f"{output_path.stem}.pdf"
                    built = PdfRenderer().render(ir, pdf, template_dir)
                    if not built.success:
                        return RenderResult(
                            format="viewer", success=False, output_path=index, error_message=built.error_message
                        )
                stem = _stem(output_path)
                downloads = [
                    {"href": f"../{stem}.{fmt}", "format": fmt, "label": label}
                    for fmt, label in (("pdf", "PDF"), ("docx", "Word"))
                    if (output_path.parent / f"{stem}.{fmt}").is_file()
                ]
                fm = ir.frontmatter
                pages = write_pdf_viewer(
                    pdf,
                    output_path,
                    title=fm.title or "Document",
                    language=fm.language or "en",
                    downloads=downloads,
                    related=related,
                )
            return RenderResult(format="viewer", success=True, output_path=index, page_count=pages)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            return RenderResult(
                format="viewer", success=False, output_path=index, error_message=f"Viewer failed: {error}"
            )

    def _render_items(self, ir: DocumentIR, output_path: Path, given: Dict[str, Any]) -> RenderResult:
        index = output_path / "index.html"
        try:
            from designforge import viewer

            fm = ir.frontmatter
            stem = _stem(output_path)
            downloads = [
                {"href": f"../{stem}.{fmt}", "format": fmt, "label": label}
                for fmt, label in (("pdf", "PDF"), ("docx", "Word"))
                if (output_path.parent / f"{stem}.{fmt}").is_file()
            ]
            manifest: Dict[str, Any] = {
                "schema": "designforge.viewer/1",
                "mode": given["mode"],
                "title": fm.title or "Document",
                "language": (fm.language or "en").replace("_", "-"),
                "generator": _generator(),
                "items": given["items"],
            }
            if downloads:
                manifest["downloads"] = downloads
            if given.get("related"):
                manifest["related"] = given["related"]
            if output_path.exists():
                shutil.rmtree(output_path)
            viewer.write_viewer(output_path, manifest)
            return RenderResult(format="viewer", success=True, output_path=index, page_count=len(given["items"]))
        except (OSError, RuntimeError, ValueError) as error:
            return RenderResult(
                format="viewer", success=False, output_path=index, error_message=f"Viewer failed: {error}"
            )


def _stem(output_path: Path) -> str:
    return output_path.name[: -len(".viewer")] if output_path.name.endswith(".viewer") else output_path.stem
