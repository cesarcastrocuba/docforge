"""Tests for importing Mermaid and D2 diagrams into diagram YAML."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from docforge.cli import app

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams" / "import"
runner = CliRunner()


def golden(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# CLI


def test_import_command_writes_yaml(tmp_path: Path):
    output = tmp_path / "out.yaml"
    result = runner.invoke(
        app, ["diagram", "import", str(FIXTURES / "mermaid-c4.mmd"), "-o", str(output)]
    )
    assert result.exit_code == 0, result.output
    assert output.read_text(encoding="utf-8") == golden("mermaid-c4.yaml")


def test_import_command_prints_yaml_on_stdout():
    result = runner.invoke(app, ["diagram", "import", str(FIXTURES / "d2.d2")])
    assert result.exit_code == 0, result.output
    assert result.stdout == golden("d2.yaml")


def test_import_command_can_print_a_fenced_block():
    result = runner.invoke(
        app, ["diagram", "import", str(FIXTURES / "mermaid-flowchart.mmd"), "--fenced"]
    )
    assert result.exit_code == 0, result.output
    assert result.stdout.startswith("```diagram\n")
    assert result.stdout.rstrip().endswith("```")


def test_import_command_reports_an_unsupported_mermaid_line(tmp_path: Path):
    source = tmp_path / "bad.mmd"
    source.write_text("flowchart TD\n  a --> b\n  classDef warn fill:#f00\n", encoding="utf-8")
    result = runner.invoke(app, ["diagram", "import", str(source)])
    assert result.exit_code == 1
    assert "line 3:" in result.output
    assert "classDef" in result.output


def test_import_command_reports_an_unsupported_d2_line(tmp_path: Path):
    source = tmp_path / "bad.d2"
    source.write_text("a: A\na.shape: hexagon\n", encoding="utf-8")
    result = runner.invoke(app, ["diagram", "import", str(source)])
    assert result.exit_code == 1
    assert "line 2:" in result.output
    assert "hexagon" in result.output


def test_import_command_rejects_an_unknown_suffix(tmp_path: Path):
    source = tmp_path / "bad.txt"
    source.write_text("flowchart TD\n  a --> b\n", encoding="utf-8")
    result = runner.invoke(app, ["diagram", "import", str(source)])
    assert result.exit_code == 1
    assert ".mmd" in result.output
