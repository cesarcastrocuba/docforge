"""``docforge diagram compare <yaml> <image>``: the redraw beside the original (R13).

The assisted redraw of a diagram that exists only as an image is a workflow, not
an import: a person or an assistant writes the YAML, and this command renders it
and puts it next to the original image, scaled to the same height, in one PNG.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Optional

from docforge.diagrams.model import DiagramError

HEIGHT = 900
GAP = 40
CAPTION = 36


def _raster(image: Path, folder: Path) -> Path:
    """A PNG of the image: as it is, or drawn from SVG or PDF."""
    suffix = image.suffix.lower()
    if suffix in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff"):
        return image
    pdf = image
    if suffix == ".svg":
        from weasyprint import HTML

        import re

        pdf = folder / "original.pdf"
        page = folder / "original.html"
        opening = re.search(r"<svg\b[^>]*>", image.read_text(encoding="utf-8"))
        tag = opening.group(0) if opening else ""
        size = {}
        for name in ("width", "height"):
            found = re.search(rf'\b{name}="([\d.]+)(pt|px)?"', tag)
            if found:
                size[name] = float(found.group(1)) * (0.75 if found.group(2) == "px" else 1.0)
        if len(size) < 2:
            box = re.search(r'viewBox="[\d.\-]+[ ,]+[\d.\-]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', tag)
            size = {"width": float(box.group(1)), "height": float(box.group(2))} if box else {"width": 600.0, "height": 400.0}
        width, height = size["width"], size["height"]
        page.write_text(
            f"<html><head><style>@page{{size:{width}pt {height}pt;margin:0}}"
            f"body{{margin:0}}img{{display:block;width:{width}pt;height:{height}pt}}</style></head>"
            f'<body><img src="{image.resolve().as_uri()}"></body></html>',
            encoding="utf-8",
        )
        HTML(str(page)).write_pdf(str(pdf))
    elif suffix != ".pdf":
        raise DiagramError(f"cannot compare with '{image.name}': use a PNG, JPG, SVG or PDF image")
    out = folder / "original"
    subprocess.run(
        ["pdftoppm", "-png", "-singlefile", "-f", "1", "-l", "1", "-scale-to-y", str(HEIGHT), "-scale-to-x", "-1", str(pdf), str(out)],
        check=True, capture_output=True,
    )
    return out.with_suffix(".png")


def compare_images(redrawn: Path, original: Path, target: Path) -> Path:
    """Write the two images side by side, the redraw on the left."""
    from PIL import Image, ImageDraw, ImageFont

    with tempfile.TemporaryDirectory() as folder:
        left = Image.open(_raster(redrawn, Path(folder))).convert("RGB")
        right = Image.open(_raster(original, Path(folder))).convert("RGB")
        scaled = []
        for picture in (left, right):
            ratio = HEIGHT / picture.height
            scaled.append(picture.resize((max(1, round(picture.width * ratio)), HEIGHT)))
    width = scaled[0].width + GAP + scaled[1].width
    sheet = Image.new("RGB", (width, HEIGHT + CAPTION), "white")
    sheet.paste(scaled[0], (0, CAPTION))
    sheet.paste(scaled[1], (scaled[0].width + GAP, CAPTION))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:  # Pillow before 10.1
        font = ImageFont.load_default()
    draw.text((8, 6), f"DocForge: {redrawn.name}", fill="black", font=font)
    draw.text((scaled[0].width + GAP + 8, 6), f"Original: {original.name}", fill="black", font=font)
    draw.line([(scaled[0].width + GAP // 2, 0), (scaled[0].width + GAP // 2, HEIGHT + CAPTION)], fill="#bbbbbb", width=2)
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)
    return target


def compare(yaml_path: Path, image: Path, output: Optional[Path] = None, *, render: Callable):
    """Render ``yaml_path`` to PNG and write it beside ``image``; returns the target and problems.

    ``render`` is the caller's diagram command (``docforge.api.diagram``): it takes the
    YAML path and ``check``, ``output``, ``to`` and ``no_source`` keywords and returns a
    result with ``ok`` and ``problems``. Passing it in keeps this package from importing
    the DocForge API (``tests/test_diagrams_boundary.py``).
    """
    if not image.is_file():
        raise DiagramError(f"File not found at {image}")
    target = output or yaml_path.with_name(f"{yaml_path.stem}.compare.png")
    with tempfile.TemporaryDirectory() as folder:
        rendered = render(yaml_path, check=False, output=Path(folder), to="png", no_source=True)
        if not rendered.ok:
            return None, rendered.problems
        pngs = sorted(Path(folder).glob("*.png"))
        if not pngs:
            raise DiagramError(f"'{yaml_path.name}' rendered no diagram")
        compare_images(pngs[0], image, Path(target))
    return Path(target), rendered.problems
