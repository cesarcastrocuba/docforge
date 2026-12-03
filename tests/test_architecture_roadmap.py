"""Tests for the roadmap document type: fields, generated tables and checks."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.roadmap import (
    RoadmapFields,
    build_roadmap_plan,
    check_roadmap,
    expand_roadmap_plan,
    quarter,
    quarters_between,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = ["id", "name", "plateau", "start", "end", "depends_on", "owner"]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_packages(root: Path, rows: list[list[str]]) -> Path:
    path = root / "workspace" / "roadmap" / "case" / "data" / "work_packages.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path


def make_project(tmp_path: Path, rows=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if rows is not None:
        write_packages(root, rows)
        data["work_packages"] = "data/work_packages.csv"

    frontmatter = {
        "title": "Fictional roadmap",
        "doc_type": "roadmap",
        "language": "en",
        "baseline": "Monolith",
        "target": "Modular platform",
        "horizon": "2026-Q1 to 2026-Q4",
        **frontmatter,
    }
    if data:
        frontmatter["data"] = data
    draft = root / "workspace" / "roadmap" / "case" / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_roadmap(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Registry and fields


def test_roadmap_is_discovered_as_an_architecture_type():
    assert pack_for("roadmap").name == "architecture"
    assert "roadmap" in doc_types()
    assert pack_fields("roadmap") is RoadmapFields
    model = frontmatter_model("roadmap")
    assert {"title", "baseline", "target", "horizon", "data"} <= set(model.model_fields)


def test_roadmap_fields_require_names_and_a_valid_horizon():
    with pytest.raises(ValidationError):
        RoadmapFields.model_validate({"baseline": "A", "target": "B"})
    fields = RoadmapFields.model_validate(
        {"baseline": "A", "target": "B", "horizon": "2026-q1  to  2027-q4"}
    )
    assert fields.horizon == "2026-Q1 to 2027-Q4"
    for bad in ("2026-Q1", "2027-Q4 to 2026-Q1", "Q1 2026 to Q4 2027"):
        with pytest.raises(ValidationError):
            RoadmapFields.model_validate({"baseline": "A", "target": "B", "horizon": bad})
    with pytest.raises(ValidationError):
        RoadmapFields.model_validate(
            {"baseline": "A", "target": "B", "horizon": "2026-Q1 to 2026-Q4", "adr_id": 1}
        )


def test_quarter_helpers():
    assert quarter("2026-Q3") == (2026, 3)
    with pytest.raises(ValueError):
        quarter("2026-Q5")
    assert quarters_between((2026, 4), (2027, 2)) == [(2026, 4), (2027, 1), (2027, 2)]


# Scaffold


def test_roadmap_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title in (
        ("en", "Work Packages"),
        ("es", "Paquetes de Trabajo"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="roadmap", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert "<!-- roadmap-plan -->" in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_roadmap(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors


# Preprocessor


def test_roadmap_plan_is_generated_sorted_with_a_quarter_timeline(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WP-02", "Second", "P1", "2026-Q2", "2026-Q2", "WP-01", "Team B"],
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q1", "", "Team A"],
        ],
        horizon="2026-Q1 to 2026-Q3",
    )
    append_body(draft, "# Work Packages {#sec-work_packages}\n\n<!-- roadmap-plan -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- roadmap-plan -->" not in content
    assert "| Work package | Plateau | Start | End | Depends on | Owner |" in content
    assert content.index("WP-01 — First") < content.index("WP-02 — Second")
    assert "| WP-01 — First | P0 | 2026\u00a0Q1 | 2026\u00a0Q1 | — | Team A |" in content
    assert "| WP-02 — Second | P1 | 2026\u00a0Q2 | 2026\u00a0Q2 | WP-01 | Team B |" in content
    assert "| ID | 2026\u00a0Q1 | 2026\u00a0Q2 | 2026\u00a0Q3 |" in content
    assert "| WP-01 | ■ |  |  |" in content
    assert "| WP-02 |  | ■ |  |" in content
    assert ": Work packages, in start order {#tbl-roadmap-packages}" in content
    assert ": Transition timeline {#tbl-roadmap-timeline}" in content


def test_roadmap_plan_is_localised(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[["WP-01", "Primero", "P0", "2026-Q1", "2026-Q1", "", "Equipo A"]],
        language="es",
        horizon="2026-Q1 to 2026-Q2",
    )
    append_body(draft, "# Paquetes {#sec-work_packages}\n\n<!-- roadmap-plan -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Paquete de trabajo | Meseta | Inicio | Fin | Depende de | Responsable |" in content
    assert ": Paquetes de trabajo, por fecha de inicio {#tbl-roadmap-packages}" in content
    assert ": Cronograma de transición {#tbl-roadmap-timeline}" in content


def test_roadmap_plan_without_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "# Work Packages {#sec-work_packages}\n\n<!-- roadmap-plan -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- roadmap-plan -->" not in content
    assert "No work packages declared" in content
    assert "Transition timeline" not in content


def test_roadmap_plan_is_deterministic():
    kwargs = dict(
        packages=[{"id": "A", "name": "One", "plateau": "P", "start": "2026-Q1", "end": "2026-Q1"}],
        horizon="2026-Q1 to 2026-Q2",
        language="en",
    )
    assert build_roadmap_plan(**kwargs) == build_roadmap_plan(**kwargs)


def test_expand_roadmap_plan_ignores_other_doc_types():
    assert (
        expand_roadmap_plan(
            markdown="<!-- roadmap-plan -->",
            frontmatter=type("F", (), {"doc_type": "tco", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- roadmap-plan -->"
    )


# Checks


def test_roadmap_dependency_unknown(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[["WP-01", "First", "P0", "2026-Q1", "2026-Q1", "WP-99", "Team A"]],
    )
    report = run_check(draft, root)
    assert "roadmap_dependency_unknown" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[["WP-01", "First", "P0", "2026-Q1", "2026-Q1", "", "Team A"]],
    )
    assert "roadmap_dependency_unknown" not in codes(run_check(draft, root))


def test_roadmap_dependency_cycle(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q2", "WP-02", "Team A"],
            ["WP-02", "Second", "P1", "2026-Q1", "2026-Q2", "WP-01", "Team B"],
        ],
    )
    report = run_check(draft, root)
    assert "roadmap_dependency_cycle" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q1", "", "Team A"],
            ["WP-02", "Second", "P1", "2026-Q2", "2026-Q2", "WP-01", "Team B"],
        ],
    )
    assert "roadmap_dependency_cycle" not in codes(run_check(draft, root))


def test_roadmap_dependency_order(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q3", "", "Team A"],
            ["WP-02", "Second", "P1", "2026-Q2", "2026-Q2", "WP-01", "Team B"],
        ],
    )
    assert "roadmap_dependency_order" in codes(run_check(draft, root))

    # Starting in the quarter in which the dependency ends is allowed.
    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q2", "", "Team A"],
            ["WP-02", "Second", "P1", "2026-Q2", "2026-Q3", "WP-01", "Team B"],
        ],
    )
    assert "roadmap_dependency_order" not in codes(run_check(draft, root))


def test_roadmap_outside_horizon_is_a_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[["WP-01", "First", "P0", "2027-Q1", "2027-Q1", "", "Team A"]],
        horizon="2026-Q1 to 2026-Q4",
    )
    report = run_check(draft, root)
    assert "roadmap_outside_horizon" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[["WP-01", "First", "P0", "2026-Q4", "2026-Q4", "", "Team A"]],
        horizon="2026-Q1 to 2026-Q4",
    )
    assert "roadmap_outside_horizon" not in codes(run_check(draft, root))


def test_roadmap_duplicate_id(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q1", "", "Team A"],
            ["WP-01", "Again", "P1", "2026-Q2", "2026-Q2", "", "Team B"],
        ],
    )
    assert "roadmap_duplicate_id" in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            ["WP-01", "First", "P0", "2026-Q1", "2026-Q1", "", "Team A"],
            ["WP-02", "Second", "P1", "2026-Q2", "2026-Q2", "", "Team B"],
        ],
    )
    assert "roadmap_duplicate_id" not in codes(run_check(draft, root))


def test_roadmap_data_reports_malformed_rows(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[["WP-01", "First", "P0", "2026-Q5", "2026-Q5", "", "Team A"]],
    )
    assert "roadmap_data" in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "reversed",
        rows=[["WP-01", "First", "P0", "2026-Q3", "2026-Q1", "", "Team A"]],
        horizon="2026-Q1 to 2026-Q4",
    )
    report = run_check(draft, root)
    assert "roadmap_data" in codes(report)
    assert not report.is_valid


def test_roadmap_without_data_has_no_data_issues(tmp_path: Path):
    root, draft = make_project(tmp_path)
    report = run_check(draft, root)
    assert codes(report) == []
    assert report.is_valid


# Example


def test_roadmap_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "roadmap"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "work_packages.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        errors = [problem for problem in report.problems if problem.severity == "error"]
        assert errors == [], errors
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
