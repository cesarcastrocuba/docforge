"""Compare first-page pixels and page counts for the bundled HTML templates that have a test fixture.

Run --baseline before changing templates or tokens; run without flags afterward. Only fictitious
test fixtures are used (the curriculum and cover-letter applications, the generic and proposal
drafts); a template without one is listed as skipped. Evidence remains under brand-preview/parity/.

The pages are drawn and compared with CoreForge's visual evidence (``coreforge.evidence``,
CF-DEC-010), the same steps HandbookForge uses: ``pdf_to_png`` draws page 1 and ``compare`` writes a
side-by-side PNG of each template with ``compare.json`` (changed-pixel ratio) in
``brand-preview/parity/compare/``. The pass rule stays this script's own: same page count, no
channel off by more than 2 and a mean channel difference of at most 0.05. Needs
``pip install "coreforge[evidence]"``, Playwright's Chromium and ``pdftoppm``.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pypdf
from coreforge.evidence import compare, pdf_to_png
from PIL import Image, ImageChops, ImageStat

from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.pdf_renderer import PdfRenderer

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "src" / "docforge" / "packs"


def fixture_for(domain: str) -> Path:
    if domain in ("curriculum", "cover_letter"):
        return ROOT / "tests/fixtures/applications" / domain / "draft.md"
    return ROOT / "tests/fixtures/diagrams" / f"{domain}.md"


def render_first_page(template: Path, destination: Path) -> tuple[Path, int]:
    """Render the template's fixture to PDF; return page 1 as ``<domain>-<theme>.png`` and the page count."""
    domain, theme = template.parent.name, template.stem
    ir = parse_draft_markdown(fixture_for(domain), root=ROOT)
    ir.frontmatter.template = theme
    target = destination / f"{domain}-{theme}.pdf"
    rendered = PdfRenderer().render(ir, target, template.parents[1])
    if not rendered.success:
        raise RuntimeError(rendered.error_message)
    (page,) = pdf_to_png(target, destination / "pages", dpi=96, first=1, last=1)
    png = destination / f"{target.stem}.png"
    shutil.move(page, png)
    return png, len(pypdf.PdfReader(target).pages)


def channel_diff(before: Path, after: Path) -> tuple[int, float]:
    """The largest and the mean channel difference between two same-sized images."""
    with Image.open(before) as old, Image.open(after) as new:
        old, new = old.convert("RGB"), new.convert("RGB")
        if old.size != new.size:
            raise RuntimeError(f"{after.stem}: image dimensions changed")
        diff = ImageChops.difference(old, new)
        return max(upper for _, upper in diff.getextrema()), sum(
            ImageStat.Stat(diff).mean
        ) / 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    evidence = ROOT / "brand-preview" / "parity"
    baseline = evidence / "baseline"
    destination = baseline if args.baseline else evidence / "tokens"
    destination.mkdir(parents=True, exist_ok=True)
    rows, skipped = [], []
    for template in sorted(PACKS.glob("*/templates/*/*.html")):
        if not fixture_for(template.parent.name).is_file():
            skipped.append(f"{template.parent.name}/{template.stem}")
            continue
        png, pages = render_first_page(template, destination)
        row = {"template": f"{template.parent.name}/{template.stem}", "pages": pages}
        if not args.baseline:
            row["baseline_pages"] = len(
                pypdf.PdfReader(baseline / f"{png.stem}.pdf").pages
            )
            row["max_channel_diff"], row["mean_channel_diff"] = channel_diff(
                baseline / png.name, png
            )
            row["passed"] = (
                pages == row["baseline_pages"]
                and row["max_channel_diff"] <= 2
                and row["mean_channel_diff"] <= 0.05
            )
        rows.append(row)
        print(json.dumps(row), flush=True)
    if not rows:
        raise SystemExit("no template has a test fixture")
    if skipped:
        print(f"skipped (no fixture): {', '.join(skipped)}", flush=True)
    if not args.baseline:
        # One side-by-side PNG per template and compare.json, as in HandbookForge's evidence.
        report = compare(baseline, destination, evidence / "compare")
        for row in rows:
            result = report[row["template"].replace("/", "-") + ".png"]
            row["changed_pixels"], row["changed_ratio"] = (
                result["changed"],
                result["ratio"],
            )
    (evidence / ("baseline.json" if args.baseline else "results.json")).write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf-8"
    )
    if not args.baseline and not all(row["passed"] for row in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
