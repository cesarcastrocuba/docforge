"""Platform N 20c: a raster diagram read as a draft (R14-R16).

The picture is a DocForge export with its source left out, so the expected
answer is known. The accuracy over the whole corpus is measured by
``tests/recognition_corpus.py``; these tests pin the behaviour on one image.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from docforge.api import diagram
from docforge.diagrams.importers import DiagramImportError, import_file
from docforge.diagrams.recognise import with_confidence

SOURCE = """type: c4-container
title: "Invented bakery orders"
layout: grid
elements:
  - {id: baker, kind: person, label: "Baker", description: "Bakes the bread", at: [0, 0]}
  - {id: shop, kind: container, label: "Order desk", technology: "Python", description: "Takes orders", at: [0, 1]}
  - {id: oven, kind: container, label: "Oven planner", technology: "Go", description: "Plans the batches", at: [0, 2]}
  - {id: book, kind: database, label: "Order book", technology: "SQLite", description: "Every order", at: [1, 1]}
relations:
  - {from: baker, to: shop, label: "Enters orders"}
  - {from: shop, to: oven, label: "Sends batches"}
  - {from: shop, to: book, label: "Stores orders"}
"""


def _ready() -> bool:
    try:
        import cv2  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


needs_vision = pytest.mark.skipif(not _ready(), reason="needs the 'vision' extra and tesseract")


@pytest.fixture(scope="module")
def picture(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("recognise")
    source = folder / "bakery.yaml"
    source.write_text(SOURCE, encoding="utf-8")
    result = diagram(source, check=False, output=folder, to="png", width=1600, no_source=True)
    assert result.ok
    return next(folder.glob("*.png"))


def test_a_picture_without_source_stops_without_recognise(picture):
    with pytest.raises(DiagramImportError, match="--recognise"):
        import_file(picture)


@needs_vision
def test_recognise_reads_the_boxes_labels_and_relations(picture):
    imported = import_file(picture, recognise=True)
    labels = {e.label: e for e in imported.diagram.elements}

    assert {"Baker", "Order desk", "Oven planner", "Order book"} <= set(labels)
    assert labels["Order book"].kind == "database"
    edges = {(r.from_, r.to) for r in imported.diagram.relations}
    ids = {label: element.id for label, element in labels.items()}
    assert (ids["Order desk"], ids["Oven planner"]) in edges
    assert (ids["Order desk"], ids["Order book"]) in edges


@needs_vision
def test_recognise_names_its_tools_and_asks_for_review(picture):
    notes = import_file(picture, recognise=True).notes

    assert notes[0].startswith("recognised with Tesseract")
    assert "OpenCV" in notes[0]
    assert notes[-1].startswith("draft for review")


@needs_vision
def test_the_same_picture_gives_the_same_yaml(picture, tmp_path):
    first, second = tmp_path / "a.yaml", tmp_path / "b.yaml"
    for target in (first, second):
        assert diagram("import", import_target=picture, output=target, recognise=True).ok

    assert first.read_text(encoding="utf-8") == second.read_text(encoding="utf-8")
    assert "# confidence:" in first.read_text(encoding="utf-8")


def test_confidence_comments_follow_each_element_and_relation():
    text = "type: c4-container\nelements:\n  - id: a\n    label: A\n  - id: b\n    label: B\nrelations:\n  - from: a\n    to: b\n"
    out = with_confidence(text, {"element:a": 92.4, "element:b": 61.0, "relation:0": None})

    assert "  - id: a\n    # confidence: 92%\n" in out
    assert "  - id: b\n    # confidence: 61%\n" in out
    assert "  - from: a\n    # confidence: shape only\n" in out
