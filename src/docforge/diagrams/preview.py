"""PNG previews of the diagrams in a draft, for the visual check.

``validate`` writes one PNG per diagram to ``previews/diagrams/`` so a reviewer
can look at the figure, the way a deck already gets one preview per slide. The
SVG is rendered to a one-page PDF with WeasyPrint and then to PNG with
``pdftoppm``; when either tool is missing the check is skipped with a note and
never fails.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from docforge.diagrams.layout import Scene
from docforge.diagrams.svg import scene_to_svg

# 2x the scene's own point size: sharp enough to read the smallest label.
PREVIEW_SCALE = 2.0
PREVIEW_DPI = 144
_SIZE = re.compile(r'width="([\d.]+)(?:pt)?"[^>]*?height="([\d.]+)(?:pt)?"')


def preview_tools() -> Optional[str]:
    """The tool that is missing, or ``None`` when both are available."""
    try:
        import weasyprint  # noqa: F401
    except Exception:  # pragma: no cover - depends on the machine
        return "WeasyPrint"
    if shutil.which("pdftoppm") is None:
        return "pdftoppm"
    return None


def preview_html(svg: str, width: float, height: float) -> str:
    """The one-page HTML WeasyPrint renders before ``pdftoppm`` sees it.

    The page is written to a file and read back by path, so it declares its
    charset: without that WeasyPrint falls back to a legacy encoding and a header
    such as "Library site · Main branch" prints as "Â·" (phase 15 review 1).
    """
    return (
        '<!doctype html><html><head><meta charset="utf-8"><style>'
        f"@page {{ size: {width * PREVIEW_SCALE}pt {height * PREVIEW_SCALE}pt; "
        "margin: 0; } html, body { margin: 0; padding: 0; } "
        f"svg {{ width: {width * PREVIEW_SCALE}pt; "
        f"height: {height * PREVIEW_SCALE}pt; display: block; }}"
        f"</style></head><body>{svg}</body></html>"
    )


def preview_pdf(scene: Scene, path: Path) -> Optional[str]:
    """Write the preview page as one PDF; return a note when it cannot.

    Shared by :func:`render_scene_png` and the tests, so the page a reviewer sees
    is the page the test measures.
    """
    try:
        from weasyprint import HTML
    except Exception:  # pragma: no cover - depends on the machine
        return "WeasyPrint is missing, so diagram previews were skipped"
    svg = scene_to_svg(scene)
    match = _SIZE.search(svg)
    width = float(match.group(1)) if match else scene.width
    height = float(match.group(2)) if match else scene.height
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        html = Path(folder) / "diagram.html"
        html.write_text(preview_html(svg, width, height), encoding="utf-8")
        HTML(str(html)).write_pdf(str(path))
    return None


def render_scene_png(scene: Scene, path: Path) -> Optional[str]:
    """Write one PNG for a scene; return a note when a tool is missing."""
    missing = preview_tools()
    if missing is not None:
        return f"{missing} is missing, so diagram previews were skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / "diagram.pdf"
        note = preview_pdf(scene, pdf)
        if note is not None:
            return note
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-r",
                str(PREVIEW_DPI),
                "-singlefile",
                str(pdf),
                str(path.with_suffix("")),
            ],
            check=True,
            capture_output=True,
        )
    return None
