"""Tests for automatic layout, the layout/at mixing rules and ``--print-layout``."""

from __future__ import annotations

from pathlib import Path

from diagramforge import (
    build_scene,
    layout_mode,
    parse_diagram,
    scene_to_svg,
)
from typer.testing import CliRunner

from docforge.cli import app

runner = CliRunner()


def auto_source(relations: str, extra: str = "", elements: str = "") -> str:
    if not elements:
        elements = (
            "  - id: a\n    kind: container\n    label: Alpha\n"
            "    technology: Go\n    description: Serves Alpha\n"
            "  - id: b\n    kind: container\n    label: Beta\n"
            "    technology: Go\n    description: Serves Beta\n"
            "  - id: c\n    kind: container\n    label: Gamma\n"
            "    technology: Go\n    description: Serves Gamma\n"
        )
    return f"type: c4-container\n{extra}elements:\n{elements}relations:\n{relations}"


def relation(source: str, target: str, label: str = "Sends requests to") -> str:
    return (
        f"  - from: {source}\n    to: {target}\n    label: {label}\n"
        "    technology: HTTPS\n"
    )


# Ranks and directions


# Crossing removal


# Mixing rules


# --print-layout


def test_print_layout_parses_back_and_renders_the_same_svg(tmp_path: Path):
    source = auto_source(
        relation("a", "b") + relation("b", "c") + relation("a", "c")
    )
    path = tmp_path / "auto.yaml"
    path.write_text(source, encoding="utf-8")

    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 0, result.output
    printed = result.stdout

    assert "layout:" not in printed
    assert "at:" in printed
    frozen = parse_diagram(printed)
    assert layout_mode(frozen) == "grid"

    automatic_svg = scene_to_svg(build_scene(parse_diagram(source)))
    frozen_svg = scene_to_svg(build_scene(frozen))
    assert frozen_svg == automatic_svg


def test_print_layout_keeps_the_documented_key_order(tmp_path: Path):
    source = auto_source(
        relation("a", "b"),
        extra="title: Sample\nboundaries:\n  - id: zone\n    label: Zone\n    contains: [a]\n",
    )
    path = tmp_path / "auto.yaml"
    path.write_text(source, encoding="utf-8")
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 0, result.output
    keys = [
        line.split(":", 1)[0]
        for line in result.stdout.splitlines()
        if line and not line.startswith(" ") and not line.startswith("-")
    ]
    assert keys == ["type", "title", "elements", "boundaries", "relations"]


def test_print_layout_exits_one_on_a_mixed_diagram(tmp_path: Path):
    source = (
        "type: c4-context\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n    at: [0, 0]\n"
        "  - id: b\n    kind: system\n    label: Beta\n"
    )
    path = tmp_path / "mixed.yaml"
    path.write_text(source, encoding="utf-8")
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 1
    assert "diagram_layout_mixed" in result.output


def test_print_layout_still_prints_a_diagram_with_other_problems(tmp_path: Path):
    long_label = "A label that is far too long to fit inside one element box at all"
    path = tmp_path / "overflow.yaml"
    path.write_text(
        "type: c4-context\nelements:\n"
        f"  - id: a\n    kind: system\n    label: {long_label}\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 1
    assert "diagram_text_overflow" in result.stderr
    assert "at:" in result.stdout


# Integration


def test_automatic_diagram_renders_in_markdown_html(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: Automatic\ndoc_type: generic\n---\n\n"
        "```diagram\n"
        + auto_source(relation("a", "b"), extra="title: Rollout\n")
        + "```\n",
        encoding="utf-8",
    )
    from docforge.renderers.base import markdown_to_html

    html = markdown_to_html(draft.read_text(encoding="utf-8"))
    assert "<svg" in html
    assert "Alpha" in html and "Beta" in html
