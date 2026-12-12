"""Compare first-page pixels and page counts for every bundled HTML template.

Run --baseline before migrating templates; run without flags afterward.
Only fictitious test fixtures are used. Evidence remains under brand-preview/.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import pypdf
from PIL import Image, ImageChops, ImageStat

from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.pdf_renderer import PdfRenderer

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    evidence = ROOT / "brand-preview" / "parity"
    destination = evidence / ("baseline" if args.baseline else "tokens")
    destination.mkdir(parents=True, exist_ok=True)
    rows = []
    for template in sorted((ROOT / "templates").glob("*/*.html")):
        domain, theme = template.parent.name, template.stem
        fixture = (
            ROOT / "tests/fixtures/applications" / domain / "draft.md"
            if domain in ("curriculum", "cover_letter")
            else ROOT / "tests/fixtures/diagrams" / f"{domain}.md"
        )
        ir = parse_draft_markdown(fixture, root=ROOT)
        ir.frontmatter.template = theme
        target = destination / f"{domain}-{theme}.pdf"
        rendered = PdfRenderer().render(ir, target, ROOT / "templates")
        if not rendered.success:
            raise RuntimeError(rendered.error_message)
        pages = len(pypdf.PdfReader(target).pages)
        subprocess.run(
            [
                "pdftoppm",
                "-f",
                "1",
                "-singlefile",
                "-r",
                "96",
                "-png",
                str(target),
                str(target.with_suffix("")),
            ],
            check=True,
            capture_output=True,
        )
        row = {"template": f"{domain}/{theme}", "pages": pages}
        if not args.baseline:
            previous = evidence / "baseline" / target.name
            row["baseline_pages"] = len(pypdf.PdfReader(previous).pages)
            with (
                Image.open(previous.with_suffix(".png")) as before,
                Image.open(target.with_suffix(".png")) as after,
            ):
                before, after = before.convert("RGB"), after.convert("RGB")
                if before.size != after.size:
                    raise RuntimeError(f"{template}: image dimensions changed")
                diff = ImageChops.difference(before, after)
                row["max_channel_diff"] = max(
                    upper for lower, upper in diff.getextrema()
                )
                row["mean_channel_diff"] = sum(ImageStat.Stat(diff).mean) / 3
                row["changed_pixels"] = sum(
                    1 for pixel in diff.getdata() if pixel != (0, 0, 0)
                )
                diff.save(target.with_name(target.stem + "-diff.png"))
            row["passed"] = (
                pages == row["baseline_pages"]
                and row["max_channel_diff"] <= 2
                and row["mean_channel_diff"] <= 0.05
            )
        rows.append(row)
        print(json.dumps(row), flush=True)
    (evidence / ("baseline.json" if args.baseline else "results.json")).write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf-8"
    )
    if not args.baseline and not all(row["passed"] for row in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
