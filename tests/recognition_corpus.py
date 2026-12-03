"""Accuracy of ``diagram import --recognise`` over a corpus DocForge draws (R16).

Usage::

    uv run --no-sync python tests/recognition_corpus.py [--out report.md] [--limit N]

Every C4 and deployment fixture of phases 13 to 18 is exported to PNG at
1600 px without its source (the **clean** set) and, from that PNG, at 800 px
as a JPEG on a light grey background (the **noisy** set). Fixtures that draw
icons are measured apart (the **icons** set). Each image is recognised and
compared with the fixture it came from:

- elements found (recall) and invented (precision), matched by label;
- labels read exactly;
- relations found between the right elements, with the right direction.

The floor to ship 20c (clean set): 90 % of elements, at most 5 % invented,
85 % of labels exact, 80 % of relations with the right direction.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "diagrams"
PHASES = ("phase13", "phase14", "phase15", "phase16", "phase17", "phase18")
TYPES = ("c4-context", "c4-container", "c4-component", "deployment")
FLOOR = {"elements": 0.90, "invented": 0.05, "labels": 0.85, "relations": 0.80}


def _normal(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def corpus():
    import yaml

    for phase in PHASES:
        for path in sorted((FIXTURES / phase).glob("*.yaml")):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
            except yaml.YAMLError:
                continue
            if not isinstance(data, dict) or data.get("type") not in TYPES:
                continue
            text = path.read_text(encoding="utf-8")
            has_icons = "icon:" in text or "theme:" in text or data.get("style") == "cloud"
            yield path, ("icons" if has_icons else "clean")


def match(original, recognised):
    """Original element id -> recognised element, by best label likeness."""
    pairs = []
    for o in original.elements:
        for r in recognised.elements:
            ratio = difflib.SequenceMatcher(None, _normal(o.label).lower(), _normal(r.label).lower()).ratio()
            if ratio >= 0.6:
                pairs.append((ratio, o.id, r.id))
    pairs.sort(reverse=True)
    found, used = {}, set()
    for _, o, r in pairs:
        if o not in found and r not in used:
            found[o] = r
            used.add(r)
    return found


def measure(original, recognised):
    from docforge.diagrams.model import Diagram  # noqa: F401  (types only)

    found = match(original, recognised)
    labels = {e.id: e.label for e in recognised.elements}
    exact = sum(1 for o in original.elements if o.id in found and _normal(labels[found[o.id]]) == _normal(o.label))
    edges = {(r.from_, r.to) for r in recognised.relations}
    both = {(r.from_, r.to) for r in recognised.relations if getattr(r, "bidirectional", False)}
    right = 0
    for relation in original.relations:
        a, b = found.get(relation.from_), found.get(relation.to)
        if a and b and ((a, b) in edges or (b, a) in both):
            right += 1
    return {
        "elements": len(original.elements),
        "found": len(found),
        "recognised": len(recognised.elements),
        "invented": len(recognised.elements) - len(found),
        "exact": exact,
        "relations": len(original.relations),
        "right": right,
    }


def noisy(png: Path, target: Path) -> Path:
    import cv2
    import numpy as np

    image = cv2.imread(str(png), cv2.IMREAD_COLOR)
    scale = 800.0 / image.shape[1]
    image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    paper = (image > 245).all(axis=2)
    image[paper] = (235, 235, 235)
    cv2.imwrite(str(target), image, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    return target


def run(limit=None):
    from docforge.api import diagram
    from docforge.diagrams.importers import import_file
    from docforge.diagrams.model import parse_diagram
    from docforge.diagrams.placement import complete_grid

    rows = []
    for count, (path, group) in enumerate(corpus()):
        if limit is not None and count >= limit:
            break
        try:
            original = complete_grid(parse_diagram(path.read_text(encoding="utf-8")))
        except Exception:  # a view of a model file elsewhere: not a standalone figure
            continue
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            rendered = diagram(path, check=False, output=folder, to="png", width=1600, no_source=True)
            pngs = sorted(folder.glob("*.png"))
            if not rendered.ok or not pngs:
                rows.append({"fixture": str(path.relative_to(FIXTURES)), "set": group, "error": "render failed"})
                continue
            images = [(group, pngs[0])]
            if group == "clean":
                images.append(("noisy", noisy(pngs[0], folder / "noisy.jpg")))
            for name, image in images:
                row = {"fixture": str(path.relative_to(FIXTURES)), "set": name}
                try:
                    recognised = import_file(image, recognise=True).diagram
                    row.update(measure(original, recognised))
                except Exception as error:  # a failure counts as nothing found
                    row.update({"error": str(error)[:120], **measure(original, type(original).model_construct(elements=[], relations=[]))})
                rows.append(row)
                print(json.dumps(row), file=sys.stderr, flush=True)
    return rows


def summary(rows):
    totals = {}
    for row in rows:
        if "elements" not in row:
            continue
        group = totals.setdefault(row["set"], {k: 0 for k in ("elements", "found", "recognised", "invented", "exact", "relations", "right", "images")})
        for key in group:
            group[key] += row.get(key, 0) if key != "images" else 1
    result = {}
    for name, t in totals.items():
        result[name] = {
            "images": t["images"],
            "elements": t["found"] / t["elements"] if t["elements"] else 0.0,
            "invented": t["invented"] / t["recognised"] if t["recognised"] else 0.0,
            "labels": t["exact"] / t["elements"] if t["elements"] else 0.0,
            "relations": t["right"] / t["relations"] if t["relations"] else 0.0,
        }
    return result


def report(rows, totals) -> str:
    lines = ["| Set | Images | Elements found | Invented | Labels exact | Relations right |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name in ("clean", "noisy", "icons"):
        if name in totals:
            t = totals[name]
            lines.append(f"| {name} | {t['images']} | {t['elements']:.0%} | {t['invented']:.0%} | {t['labels']:.0%} | {t['relations']:.0%} |")
    clean = totals.get("clean")
    if clean:
        passed = (clean["elements"] >= FLOOR["elements"] and clean["invented"] <= FLOOR["invented"]
                  and clean["labels"] >= FLOOR["labels"] and clean["relations"] >= FLOOR["relations"])
        lines += ["", f"Floor on the clean set: {'met' if passed else 'not met'} "
                  f"(elements ≥ 90 %, invented ≤ 5 %, labels ≥ 85 %, relations ≥ 80 %)."]
    lines += ["", "| Fixture | Set | Elements | Found | Invented | Exact | Relations | Right |", "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        if "elements" in row:
            lines.append(f"| {row['fixture']} | {row['set']} | {row['elements']} | {row['found']} | {row['invented']} | {row['exact']} | {row['relations']} | {row['right']} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--limit", type=int)
    arguments = parser.parse_args()
    rows = run(arguments.limit)
    totals = summary(rows)
    text = report(rows, totals)
    if arguments.out:
        arguments.out.write_text(text, encoding="utf-8")
    print(text)
