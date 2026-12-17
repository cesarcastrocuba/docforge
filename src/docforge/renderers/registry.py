"""Renderer registry and factory, including installed entry-point plugins."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from docforge.models.document import DocumentIR, RenderResult
from docforge.plugins import entry_points_for
from docforge.renderers.base import BaseRenderer
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.renderers.pptx_renderer import PptxRenderer
from docforge.renderers.text_exports import (
    HtmlRenderer,
    MarkdownRenderer,
    QuartoRenderer,
)
from docforge.renderers.txt_renderer import TxtRenderer
from docforge.renderers.viewer_renderer import ViewerRenderer

RENDERER_GROUP = "docforge.renderers"


class RendererRegistry:
    """Manages format renderers and dispatches rendering jobs."""

    def __init__(self, load_plugins: bool = True):
        self._renderers: Dict[str, BaseRenderer] = {}
        self._builtins: set[str] = set()
        self.warnings: List[str] = []
        self.plugins: List[Dict[str, Any]] = []

        for renderer in (
            DocxRenderer(),
            PdfRenderer(),
            TxtRenderer(),
            PptxRenderer(),
            MarkdownRenderer(),
            QuartoRenderer(),
            HtmlRenderer(),
            ViewerRenderer(),
        ):
            self.register(renderer, builtin=True)
        if load_plugins:
            self._load_plugins()

    def configure_exports(self, diagrams: str = "svg", notes: bool = True) -> None:
        """Options of the Markdown, Quarto and HTML exports for this build."""
        for fmt in ("md", "qmd", "html"):
            renderer = self._renderers.get(fmt)
            if fmt in self._builtins and renderer is not None:
                renderer.notes = notes  # type: ignore[attr-defined]  # the text exports
                if fmt == "md":
                    renderer.diagrams = diagrams  # type: ignore[attr-defined]

    def register(self, renderer: BaseRenderer, builtin: bool = False) -> bool:
        fmt = str(getattr(renderer, "target_format", "")).lower().strip()
        if not fmt:
            self.warnings.append("Ignored a renderer without a target_format")
            return False
        if fmt in self._renderers:
            self.warnings.append(
                f"Renderer for format '{fmt}' is already registered; keeping the existing one."
            )
            return False
        self._renderers[fmt] = renderer
        if builtin:
            self._builtins.add(fmt)
        return True

    def _load_plugins(self) -> None:
        for entry_point in entry_points_for(RENDERER_GROUP):
            name = getattr(entry_point, "name", repr(entry_point))
            try:
                loaded = entry_point.load()
                if isinstance(loaded, type):
                    renderer = loaded()
                elif callable(loaded) and not hasattr(loaded, "target_format"):
                    renderer = loaded()
                else:
                    renderer = loaded
                fmt = str(getattr(renderer, "target_format", "")).lower().strip()
                if not fmt or not callable(getattr(renderer, "render", None)):
                    raise TypeError("the plugin does not provide target_format and render()")
                if fmt in self._builtins:
                    self.warnings.append(
                        f"Renderer plugin '{name}' collides with built-in format '{fmt}'; "
                        "keeping the built-in."
                    )
                    continue
                if fmt in self._renderers:
                    self.warnings.append(
                        f"Renderer plugin '{name}' collides with format '{fmt}'; "
                        "keeping the first renderer."
                    )
                    continue
                self._renderers[fmt] = renderer
                self.plugins.append(
                    {
                        "name": name,
                        "format": fmt,
                        "entry_point": getattr(entry_point, "value", ""),
                    }
                )
            except Exception as error:  # noqa: BLE001 - a plugin must never break the CLI
                self.warnings.append(f"Renderer plugin '{name}' failed to load: {error}")

    def get(self, format_name: str) -> BaseRenderer:
        fmt = format_name.lower().strip()
        if fmt not in self._renderers:
            available = ", ".join(self._renderers.keys())
            raise ValueError(f"Unsupported format '{fmt}'. Available formats: {available}")
        return self._renderers[fmt]

    def supported_formats(self) -> List[str]:
        return list(self._renderers.keys())

    def render_all(
        self,
        ir: DocumentIR,
        formats: List[str],
        output_dir: Path,
        base_stem: str,
        template_dir: Path
    ) -> List[RenderResult]:
        results: List[RenderResult] = []
        # The viewer draws its slides from the PDF of the same run and offers the PPTX and PDF
        # as downloads, so it comes after every other format.
        ordered = [fmt for fmt in formats if fmt.lower().strip() != "viewer"]
        ordered += [fmt for fmt in formats if fmt.lower().strip() == "viewer"]
        for fmt in ordered:
            renderer = self.get(fmt)
            out_file = output_dir / f"{base_stem}.{renderer.target_format}"
            if isinstance(renderer, ViewerRenderer):
                renderer.source_pdf = next(
                    (r.output_path for r in results if r.format == "pdf" and r.success), None
                )
            res = renderer.render(ir, out_file, template_dir)
            results.append(res)
        return results
