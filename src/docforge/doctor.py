"""Environment diagnostic checker for DocForge dependencies."""

from __future__ import annotations

import importlib
import importlib.util
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Tuple

from docforge.ingest.extractors import ExtractorRegistry
from docforge.renderers.registry import RendererRegistry

REQUIRED_PACKAGES = ["pydantic", "yaml", "docx", "lxml", "pypdf", "markdown", "jinja2", "weasyprint", "typer", "rich"]
REQUIRED_FONTS = ["Liberation Sans"]
OPTIONAL_BINARIES = {
    "pdftotext": "Better PDF text extraction (pypdf is the fallback)",
    "pdftoppm": "PNG page previews",
    "soffice": "DOCX page-limit check (LibreOffice)",
    "uv": "Fast Python package manager",
    "tesseract": "OCR for scanned PDFs (--ocr) and diagram import --recognise",
    "pdftohtml": "Structured PDF extraction (--structured)",
}


# Platform N: each format DocForge reads or writes, with what it needs. A
# requirement is a binary on PATH, or "py:<module>" for a Python package (an
# optional extra names the extra to install).
FORMATS = [
    ("docx", "write", ["py:docx"], "Word document; soffice fills the table of contents"),
    ("pdf", "write", ["py:weasyprint"], "PDF document"),
    ("pptx", "write", ["py:pptx"], "PowerPoint deck"),
    ("pptx to pdf", "write", ["soffice"], "PDF of a deck (LibreOffice)"),
    ("txt", "write", [], "Plain text"),
    ("md", "write", [], "Markdown with diagrams as Mermaid or images"),
    ("qmd", "write", [], "Quarto document; quarto renders it"),
    ("html", "write", [], "Accessible standalone HTML"),
    ("diagram svg", "write", [], "Diagram as SVG, source embedded"),
    ("diagram png", "write", ["pdftoppm"], "Diagram as PNG, source embedded"),
    ("diagram pdf", "write", ["py:weasyprint"], "Diagram as PDF"),
    ("diagram drawio", "write", [], "draw.io file"),
    ("diagram mermaid", "write", [], "Mermaid text (lossy)"),
    ("md, qmd", "read", [], "docforge import"),
    ("docx", "read", ["py:docx"], "docforge import (tracked changes accepted)"),
    ("html", "read", [], "docforge import"),
    ("pptx", "read", ["py:pptx"], "docforge import --type presentation"),
    ("csv", "read", [], "data files"),
    ("xlsx", "read", ["py:openpyxl"], "data files (extra: xlsx)"),
    ("xlsx", "write", ["py:xlsxwriter"], "docforge.workbook, for programs (extra: xlsx)"),
    ("drawio, puml, mmd, d2", "read", [], "docforge diagram import"),
    ("diagram svg", "read", [], "diagram import (source back, or approximate)"),
    ("diagram pdf", "read", ["pdftocairo", "pdftotext"], "diagram import (approximate)"),
    ("png, jpg", "read", ["py:cv2", "tesseract"], "diagram import --recognise (extra: vision)"),
]


def _format_ready(needs: List[str]) -> Tuple[bool, List[str]]:
    missing = []
    for need in needs:
        if need.startswith("py:"):
            if importlib.util.find_spec(need[3:]) is None:
                missing.append(need[3:])
        elif shutil.which(need) is None:
            missing.append(need)
    return not missing, missing


def _font_installed(family: str) -> bool:
    fc_list = shutil.which("fc-list")
    if fc_list is None:
        return False
    result = subprocess.run([fc_list, family], capture_output=True, text=True, check=False)
    return bool(result.stdout.strip())


def check_environment() -> Dict[str, Any]:
    """Check Python packages and fonts (required) and system tools (optional)."""
    results: Dict[str, Any] = {
        "python_version": sys.version.split()[0],
        "python_packages": {},
        "fonts": {},
        "system_binaries": {},
        "status": "ok",
    }

    required_ok = True
    for pkg in REQUIRED_PACKAGES:
        error = None
        try:
            importlib.import_module(pkg)
        except (ImportError, OSError) as e:  # WeasyPrint raises OSError if Pango is absent
            error = str(e).splitlines()[0] if str(e) else type(e).__name__
            required_ok = False
        results["python_packages"][pkg] = {"installed": error is None, "error": error}

    for family in REQUIRED_FONTS:
        installed = _font_installed(family)
        results["fonts"][family] = installed
        required_ok = required_ok and installed

    optional_ok = True
    for bin_name, desc in OPTIONAL_BINARIES.items():
        path = shutil.which(bin_name)
        results["system_binaries"][bin_name] = {
            "installed": path is not None,
            "path": path,
            "description": desc,
        }
        optional_ok = optional_ok and path is not None

    if not required_ok:
        results["status"] = "error"
    elif not optional_ok:
        results["status"] = "warning"

    results["formats"] = []
    for name, direction, needs, description in FORMATS:
        ready, missing = _format_ready(needs)
        results["formats"].append({
            "format": name, "direction": direction, "needs": needs,
            "ready": ready, "missing": missing, "description": description,
        })

    renderer_registry = RendererRegistry()
    extractor_registry = ExtractorRegistry()
    results["plugins"] = {
        "renderers": renderer_registry.plugins,
        "extractors": extractor_registry.plugins,
    }
    results["plugin_warnings"] = renderer_registry.warnings + extractor_registry.warnings
    return results
