"""Diagram exports to other formats (platform N R4, R5, R13).

``docforge diagram <file> --to svg|png|pdf|drawio|mermaid`` writes each diagram
in the chosen format. PNG, PDF and draw.io come from the same scene as the SVG,
so the geometry matches; Mermaid comes from the model (see :mod:`mermaid_export`).
"""

from __future__ import annotations

import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from docforge.diagrams.model import DiagramError

FORMATS = ("svg", "png", "pdf", "drawio", "mermaid")
SUFFIXES = {
    "svg": ".svg",
    "png": ".png",
    "pdf": ".pdf",
    "drawio": ".drawio",
    "mermaid": ".mmd",
}
DEFAULT_WIDTH = 1600
MAX_WIDTH = 4000


def export_suffix(target: str) -> str:
    if target not in SUFFIXES:
        raise DiagramError(f"--to must be one of {', '.join(FORMATS)}")
    return SUFFIXES[target]


# A PDF or PNG of a diagram carries this date unless the caller gives one, so
# the same diagram always gives the same file.
FIXED_DATE = datetime(2000, 1, 1, tzinfo=timezone.utc)


def _clean_pdf(path: Path, diagram, date: Optional[datetime]) -> None:
    """No tool name and a fixed date, as for the document PDFs."""
    from docforge.renderers.package_meta import finalize_pdf

    finalize_pdf(path, title=getattr(diagram, "title", None) or "", author="", date=date or FIXED_DATE)


def _fixed_epoch(action, date: Optional[datetime]):
    """Run ``action`` with SOURCE_DATE_EPOCH set, so embedded fonts carry no clock time."""
    import os

    previous = os.environ.get("SOURCE_DATE_EPOCH")
    os.environ["SOURCE_DATE_EPOCH"] = str(int((date or FIXED_DATE).timestamp()))
    try:
        return action()
    finally:
        if previous is None:
            os.environ.pop("SOURCE_DATE_EPOCH", None)
        else:
            os.environ["SOURCE_DATE_EPOCH"] = previous


def write_export(
    scene, diagram, path: Path, target: str, width: int = DEFAULT_WIDTH, date: Optional[datetime] = None
) -> None:
    """Write one diagram to ``path`` in ``target`` format."""
    from docforge.diagrams.preview import preview_pdf, preview_tools
    from docforge.diagrams.svg import scene_to_svg

    path.parent.mkdir(parents=True, exist_ok=True)
    if target == "svg":
        path.write_text(scene_to_svg(scene), encoding="utf-8")
        return
    if target == "drawio":
        from docforge.diagrams.drawio import scene_to_drawio

        path.write_text(scene_to_drawio(scene, diagram), encoding="utf-8")
        return
    if target == "mermaid":
        from docforge.diagrams.mermaid_export import diagram_to_mermaid

        path.write_text(diagram_to_mermaid(diagram), encoding="utf-8")
        return
    if not 1 <= width <= MAX_WIDTH:
        raise DiagramError(f"--width must be between 1 and {MAX_WIDTH} pixels")
    if target == "pdf":
        note = _fixed_epoch(lambda: preview_pdf(scene, path), date)
        if note:
            raise DiagramError(note)
        _clean_pdf(path, diagram, date)
        return
    missing = preview_tools()
    if missing is not None:
        raise DiagramError(f"{missing} is missing, so a PNG cannot be written")
    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / "diagram.pdf"
        note = preview_pdf(scene, pdf)
        if note:
            raise DiagramError(note)
        subprocess.run(
            ["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(width), "-scale-to-y", "-1",
             str(pdf), str(path.with_suffix(""))],
            check=True,
            capture_output=True,
        )
