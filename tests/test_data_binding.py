"""Tests for data-bound drafts: variables, tables, charts, validation and freshness."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from docx import Document
from pypdf import PdfReader
from pptx import Presentation
from typer.testing import CliRunner

from docforge.build_state import artifact_problems
from docforge.cli import app
from docforge.data import DataError, data_files, expand_data
from docforge.models.document import ValidationReport
from docforge.renderers.base import markdown_to_html, parse_draft_markdown
from docforge.renderers.pptx_renderer import PptxRenderer
from docforge.renderers.txt_renderer import TxtRenderer
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = builtin_templates()
runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    (root / "workspace").mkdir()
    monkeypatch.chdir(root)
    return root


def write_file(root: Path, relative: str, content: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_draft(
    root: Path,
    body: str,
    data: dict | None = None,
    language: str = "es",
    doc_type: str = "generic",
    slug: str = "report",
    **extra,
) -> Path:
    folder = root / "workspace" / doc_type / slug
    folder.mkdir(parents=True, exist_ok=True)
    frontmatter = {
        "title": "Data report",
        "doc_type": doc_type,
        "language": language,
    }
    if data:
        frontmatter["data"] = data
    frontmatter.update(extra)
    draft = folder / "draft.md"
    draft.write_text(
        "---\n" + yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False) + "---\n\n" + body,
        encoding="utf-8",
    )
    return draft


def line_of(draft: Path, needle: str) -> int:
    for index, line in enumerate(draft.read_text(encoding="utf-8").splitlines(), start=1):
        if needle in line:
            return index
    raise AssertionError(f"{needle!r} not found in {draft}")


def data_issues(project: Path, draft: Path) -> list:
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=project)
    return [issue for issue in report.issues if issue.rule.startswith("data_")]


# Loading and substitution


def test_every_data_format_loads_and_csv_numbers_stay_strings(project):
    write_file(project, "workspace/generic/report/data/costs.csv", "item;amount\nAlpha;10\nBeta;32,50\n")
    write_file(project, "workspace/generic/report/data/project.yaml", "client: Acme\nreference: PROP-1\n")
    write_file(project, "workspace/generic/report/data/settings.json", '{"mode": "dark", "version": 3}')
    draft = write_draft(
        project,
        "{{ costs[0].item }}|{{ costs[0].amount }}|{{ costs | sum('amount') | number(2) }}|"
        "{{ project.client }}|{{ settings.mode }}|{{ settings.version }}\n",
        data={
            "costs": "data/costs.csv",
            "project": "data/project.yaml",
            "settings": "data/settings.json",
        },
    )

    ir = parse_draft_markdown(draft, root=project)

    assert ir.markdown_content.strip() == "Alpha|10|42,50|Acme|dark|3"


def test_variables_skip_code_and_diagram_blocks(project):
    write_file(project, "workspace/generic/report/data/project.yaml", "client: Acme\n")
    body = """Inline `{{ project.client }}` stays.

```
{{ project.client }}
```

```diagram
{{ project.client }}
```

Value: {{ project.client }}
"""
    draft = write_draft(project, body, data={"project": "data/project.yaml"})

    text = parse_draft_markdown(draft, root=project).markdown_content

    assert "`{{ project.client }}`" in text
    assert "```\n{{ project.client }}\n```" in text
    assert "{{ project.client }}" in text.split("```diagram", 1)[1].split("```", 1)[0]
    assert "Value: Acme" in text


def test_filters_format_numbers_dates_and_rows(project):
    write_file(
        project,
        "workspace/generic/report/data/costs.csv",
        "item,amount,when,share\nAlpha,1234.56,2026-11-08,12.5\nBeta,1000,2026-01-02,7.5\n",
    )
    body = """{{ costs | sum("amount") | number(2) }}
{{ costs | sum("amount") | money("EUR") }}
{{ costs | sum("share") | percent(1) }}
{{ costs[0].when | date("%d/%m/%Y") }}
{{ costs | count }}
{{ costs | min("amount") | number(2) }}
{{ costs | max("amount") | number(2) }}
{{ (costs | where("item", "Beta") | first).amount }}
"""
    draft = write_draft(project, body, data={"costs": "data/costs.csv"}, language="es")

    text = parse_draft_markdown(draft, root=project).markdown_content.splitlines()

    assert text == [
        "2.234,56",
        "2.234,56 €",
        "20,0%",
        "08/11/2026",
        "2",
        "1.000,00",
        "1.234,56",
        "1000",
    ]

    english = write_draft(
        project,
        "{{ costs | sum(\"amount\") | number(2) }} {{ costs | sum(\"amount\") | money(\"EUR\") }}",
        data={"costs": "../report/data/costs.csv"},
        language="en",
        slug="english",
    )
    assert parse_draft_markdown(english, root=project).markdown_content == "2,234.56 €2,234.56"


# Tables


def test_table_expands_in_docx_pdf_html_and_txt(project):
    write_file(
        project,
        "workspace/generic/report/data/costs.csv",
        "item,amount\nDiscovery,12000\nMigration,30000\n",
    )
    draft = write_draft(
        project,
        """# Budget

<!-- table: costs columns="item,amount" headers="Item,Amount" align="left,right" format="amount:money(EUR)" total="amount" -->

The total is {{ costs | sum("amount") | money("EUR") }}.
""",
        data={"costs": "data/costs.csv"},
    )

    result = runner.invoke(app, ["build", str(draft.parent)])
    assert result.exit_code == 0, result.output

    document = Document(str(draft.parent / "draft.docx"))
    table = document.tables[0]
    assert [cell.text for cell in table.rows[0].cells] == ["Item", "Amount"]
    assert [cell.text for cell in table.rows[1].cells] == ["Discovery", "12.000,00 €"]
    assert [cell.text for cell in table.rows[3].cells] == ["Total", "42.000,00 €"]
    assert any(run.bold for run in table.rows[3].cells[0].paragraphs[0].runs)

    pdf_text = "".join(page.extract_text() or "" for page in PdfReader(str(draft.parent / "draft.pdf")).pages)
    assert "Discovery" in pdf_text and "12.000,00 €" in pdf_text
    assert "Total" in pdf_text and "42.000,00 €" in pdf_text

    html = markdown_to_html(parse_draft_markdown(draft, root=project).markdown_content)
    assert "<table>" in html
    assert "Discovery" in html and "12.000,00 €" in html
    assert "text-align: right" in html

    txt = TxtRenderer().render(parse_draft_markdown(draft, root=project), draft.parent / "draft.txt", project / "templates")
    assert txt.success
    assert "Discovery | 12.000,00 €" in (draft.parent / "draft.txt").read_text(encoding="utf-8")


def test_table_defaults_to_all_columns_and_headers(project):
    write_file(
        project,
        "workspace/generic/report/data/costs.csv",
        "item,amount,owner\nDiscovery,12000,Ana\n",
    )
    draft = write_draft(
        project,
        '<!-- table: costs -->\n',
        data={"costs": "data/costs.csv"},
    )
    text = parse_draft_markdown(draft, root=project).markdown_content
    assert "| item | amount | owner |" in text
    assert "| Discovery | 12000 | Ana |" in text


# Charts


def test_chart_from_data_and_inline_chart_still_work(project):
    write_file(
        project,
        "workspace/presentation/deck/data/costs.csv",
        "item,amount\nDiscovery,12000\nMigration,30000\n",
    )
    draft = write_draft(
        project,
        """<!-- layout: content -->
# Data chart

<!-- chart: bar data=costs x=item y=amount -->

---
<!-- layout: content -->
# Inline chart

<!-- chart: bar -->
| item | amount |
| --- | --- |
| Discovery | 12000 |
| Migration | 30000 |
""",
        data={"costs": "data/costs.csv"},
        doc_type="presentation",
        slug="deck",
        language="en",
    )

    ir = parse_draft_markdown(draft, root=project)
    result = PptxRenderer().render(ir, draft.parent / "draft.pptx", project / "templates")
    assert result.success, result.error_message

    presentation = Presentation(str(draft.parent / "draft.pptx"))
    charts = [shape.chart for shape in presentation.slides[0].shapes if shape.has_chart]
    assert len(charts) == 1
    assert list(charts[0].plots[0].categories) == ["Discovery", "Migration"]
    assert [list(series.values) for series in charts[0].series] == [[12000.0, 30000.0]]
    assert any(shape.has_chart for shape in presentation.slides[1].shapes)


# Validation


def test_data_missing_reports_line_and_file(project):
    draft = write_draft(project, "Value\n", data={"costs": "data/missing.csv"})
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_missing"]
    assert f"line {line_of(draft, 'costs: data/missing.csv')}" in issues[0].message
    assert "missing.csv" in issues[0].message


def test_data_parse_reports_line_and_file(project):
    write_file(project, "workspace/generic/report/data/bad.yaml", "a: [\n")
    draft = write_draft(project, "Value\n", data={"costs": "data/bad.yaml"})
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_parse"]
    assert f"line {line_of(draft, 'costs: data/bad.yaml')}" in issues[0].message
    assert "bad.yaml" in issues[0].message


def test_data_undefined_reports_line_and_file(project):
    write_file(project, "workspace/generic/report/data/project.yaml", "client: Acme\n")
    draft = write_draft(project, "Value: {{ project.missing }}\n", data={"project": "data/project.yaml"})
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_undefined"]
    assert f"line {line_of(draft, '{{ project.missing }}')}" in issues[0].message
    assert "project.yaml" in issues[0].message
    assert "missing" in issues[0].message


def test_data_statement_reports_line(project):
    write_file(project, "workspace/generic/report/data/project.yaml", "client: Acme\n")
    draft = write_draft(project, "{% if project.client %}x{% endif %}\n", data={"project": "data/project.yaml"})
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_statement"]
    assert f"line {line_of(draft, '{% if')}" in issues[0].message


def test_data_column_reports_line_and_file(project):
    write_file(project, "workspace/generic/report/data/costs.csv", "item,amount\nA,1\n")
    draft = write_draft(
        project,
        '<!-- table: costs columns="missing" -->\n',
        data={"costs": "data/costs.csv"},
    )
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_column"]
    needle = 'columns="missing"'
    assert f"line {line_of(draft, needle)}" in issues[0].message
    assert "costs.csv" in issues[0].message


def test_data_type_reports_line_and_file(project):
    write_file(project, "workspace/generic/report/data/costs.csv", "item,amount\nA,not-a-number\n")
    draft = write_draft(project, '{{ costs | sum("amount") }}\n', data={"costs": "data/costs.csv"})
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_type"]
    assert f"line {line_of(draft, 'sum(\"amount\")')}" in issues[0].message
    assert "costs.csv" in issues[0].message


def test_path_outside_project_is_an_error(project):
    outside = project.parent / "outside.csv"
    outside.write_text("item,amount\nA,1\n", encoding="utf-8")
    draft = write_draft(project, "Value\n", data={"costs": "../../../../outside.csv"})
    issues = data_issues(project, draft)
    assert [issue.rule for issue in issues] == ["data_missing"]
    assert "leaves the project root" in issues[0].message


def test_draft_outside_the_current_project_reads_its_own_data(project, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    write_file(elsewhere, "data/project.yaml", "client: Acme\n")
    draft = elsewhere / "draft.md"
    draft.write_text(
        "---\ntitle: Report\ndoc_type: generic\nlanguage: en\n"
        "data:\n  project: data/project.yaml\n---\n\nFor {{ project.client }}.\n",
        encoding="utf-8",
    )
    # The current directory is another project, as when building from it.
    ir = parse_draft_markdown(draft, root=project)
    assert ir.markdown_content.strip() == "For Acme."


# No data and freshness


def test_draft_without_data_is_unchanged_and_does_not_run_jinja(project):
    body = "Literal {{ value }} and {% not_a_statement %} stay as written.\n"
    draft = write_draft(project, body)
    assert expand_data(body, {}, "es", draft, project) == body
    assert parse_draft_markdown(draft, root=project).markdown_content == body.strip()


def test_changing_a_data_file_makes_the_build_stale(project):
    costs = write_file(project, "workspace/generic/report/data/costs.csv", "item,amount\nA,12000\n")
    draft = write_draft(
        project,
        "# Budget\n\n<!-- table: costs -->\n\n" + "This report explains the budget in enough detail for a text layer. " * 4,
        data={"costs": "data/costs.csv"},
    )
    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0

    costs.write_text("item,amount\nA,13000\n", encoding="utf-8")
    problems = artifact_problems(draft, draft.parent, root=project, formats=("docx", "pdf"))

    assert problems
    assert any("data/costs.csv" in problem["message"] and "changed" in problem["message"] for problem in problems)


def test_data_files_exposes_declared_files(project):
    write_file(project, "workspace/generic/report/data/costs.csv", "item,amount\nA,1\n")
    draft = write_draft(project, "Value\n", data={"costs": "data/costs.csv"})
    ir = parse_draft_markdown(draft, root=project)
    assert data_files(draft, ir.frontmatter) == [(draft.parent / "data/costs.csv").resolve()]
