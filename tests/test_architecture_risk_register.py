"""Tests for the risk-register document type: fields, generated tables and checks."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from docforge import api
from docforge.data import DataError
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.risk_register import (
    NOT_SCORED,
    RiskRegisterFields,
    band_for,
    band_thresholds,
    build_raid_log,
    build_risk_matrix,
    build_risk_register,
    build_risk_summary,
    check_risk_register,
    expand_risk_register_tables,
    items_from_rows,
    normalize_kind,
    normalize_treatment,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = [
    "id",
    "kind",
    "title",
    "description",
    "likelihood",
    "impact",
    "treatment",
    "owner",
    "due",
    "status",
    "related",
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_rows(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in HEADER})
    return path


def make_project(tmp_path: Path, rows=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True, exist_ok=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if rows is not None:
        write_rows(
            root / "workspace" / "risk-register" / "case" / "data" / "items.csv", rows
        )
        data["items"] = "data/items.csv"

    frontmatter = {
        "title": "Fictional Register",
        "doc_type": "risk-register",
        "language": "en",
        "initiative": "Fictional Initiative",
        "status": "active",
        "owner": "Solution Architecture Office",
        "review_date": "2026-12-15",
        "scale": 5,
        "date": "2026-11-23",
        **frontmatter,
    }
    if data:
        frontmatter["data"] = data
    draft = root / "workspace" / "risk-register" / "case" / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def add_adr(root: Path, identifier: int) -> Path:
    folder = root / "workspace" / "adr" / f"{identifier:04d}-a-decision"
    folder.mkdir(parents=True, exist_ok=True)
    draft = folder / "draft.md"
    draft.write_text(
        f"---\ntitle: 'A decision'\ndoc_type: adr\nadr_id: {identifier}\n"
        "status: accepted\ndate: 2026-01-01\nlanguage: en\n---\n\n# Context\n\nText.\n",
        encoding="utf-8",
    )
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_risk_register(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


def item(**overrides) -> dict:
    values = {
        "id": "R-01",
        "kind": "risk",
        "title": "A risk",
        "likelihood": "4",
        "impact": "4",
        "treatment": "reduce",
        "owner": "Team",
        "due": "2027-06-30",
        "status": "open",
        "related": "",
    }
    values.update(overrides)
    return values


# Registry and fields


def test_risk_register_is_discovered_as_an_architecture_type():
    assert pack_for("risk-register").name == "architecture"
    assert "risk-register" in doc_types()
    assert pack_fields("risk-register") is RiskRegisterFields
    model = frontmatter_model("risk-register")
    assert {
        "title",
        "initiative",
        "version",
        "status",
        "owner",
        "review_date",
        "scale",
        "data",
    } <= set(model.model_fields)


def test_risk_register_fields_require_an_initiative_and_a_known_status():
    with pytest.raises(ValidationError):
        RiskRegisterFields.model_validate({})
    with pytest.raises(ValidationError):
        RiskRegisterFields.model_validate({"initiative": "  "})
    for bad in ("open", "archived", ""):
        with pytest.raises(ValidationError):
            RiskRegisterFields.model_validate({"initiative": "X", "status": bad})
    for good in ("draft", "Active", "CLOSED"):
        assert RiskRegisterFields.model_validate(
            {"initiative": "X", "status": good}
        ).status in ("draft", "active", "closed")
    with pytest.raises(ValidationError):
        RiskRegisterFields.model_validate({"initiative": "X", "adr_id": 1})


def test_risk_register_scale_accepts_three_to_ten_and_a_decimal_comma():
    assert RiskRegisterFields.model_validate({"initiative": "X"}).scale == 5
    assert RiskRegisterFields.model_validate({"initiative": "X", "scale": "5,0"}).scale == 5
    for bad in (2, 11, "many", 4.5, True):
        with pytest.raises(ValidationError):
            RiskRegisterFields.model_validate({"initiative": "X", "scale": bad})


def test_risk_register_accepts_an_unquoted_yaml_date():
    fields = RiskRegisterFields.model_validate(
        {"initiative": "X", "review_date": date(2026, 12, 15)}
    )
    assert fields.review_date == "2026-12-15"
    with pytest.raises(ValidationError):
        RiskRegisterFields.model_validate({"initiative": "X", "review_date": "15/12/2026"})


def test_risk_register_cover_fields_are_localised():
    assert RiskRegisterFields.COVER_FIELDS
    model = frontmatter_model("risk-register")
    for attribute, label_es, label_en, _ in RiskRegisterFields.COVER_FIELDS:
        assert label_es and label_en
        assert attribute in model.model_fields or hasattr(model, attribute), attribute

    english = model.model_validate(
        {
            "title": "Register",
            "doc_type": "risk-register",
            "initiative": "Billing Platform",
            "version": "1.0",
            "status": "active",
            "review_date": "2026-12-15",
            "language": "en",
        }
    )
    assert english.cover_meta == {
        "Initiative": "Billing Platform",
        "Version": "1.0",
        "Status": "Active",
        "Review date": "2026-12-15",
    }

    spanish = model.model_validate(
        {
            "title": "Registro",
            "doc_type": "risk-register",
            "initiative": "Plataforma de Facturación",
            "version": "1.0",
            "status": "draft",
            "language": "es",
        }
    )
    assert spanish.cover_meta == {
        "Iniciativa": "Plataforma de Facturación",
        "Versión": "1.0",
        "Estado": "Borrador",
    }


def test_bands_scale_with_the_scale():
    assert band_thresholds(5) == (15, 6)
    assert [band_for(score) for score in (25, 15, 14, 6, 5, 1)] == [
        "high",
        "high",
        "medium",
        "medium",
        "low",
        "low",
    ]
    assert band_for(None) is None
    assert band_thresholds(3) == (5, 2)
    assert band_for(5, 3) == "high"
    assert band_for(4, 3) == "medium"
    assert band_for(1, 3) == "low"


def test_kind_and_treatment_are_normalised():
    assert normalize_kind(" Debt ") == "debt"
    assert normalize_kind("raid") is None
    assert normalize_treatment("RETAIN") == "retain"
    assert normalize_treatment("accept") is None


def test_items_from_rows_accepts_decimal_commas_dates_and_references():
    items = items_from_rows(
        [
            item(
                likelihood="3,0",
                impact=4,
                due=date(2027, 1, 15),
                status="in progress",
                related="R-02; ADR-0001",
            )
        ]
    )
    assert items[0].likelihood == 3
    assert items[0].score == 12
    assert items[0].due == "2027-01-15"
    assert items[0].status == "in-progress"
    assert items[0].related == ("R-02", "ADR-0001")


def test_items_from_rows_refuses_a_row_without_an_id():
    with pytest.raises(DataError):
        items_from_rows([item(id="")])


# Scaffold


def test_risk_register_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title, summary in (
        ("en", "Context and Scope", "Register Summary"),
        ("es", "Contexto y Alcance", "Resumen del Registro"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="risk-register", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert summary in text
        for marker in (
            "<!-- risk-matrix -->",
            "<!-- risk-register -->",
            "<!-- raid-log -->",
            "<!-- risk-summary -->",
        ):
            assert marker in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_risk_register(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors
        # Without rows each marker gets its own note, never the same sentence twice.
        assert ir.markdown_content.count(
            "No se han declarado elementos" if language == "es" else "No register items declared"
        ) == 1


def test_plain_section_headings_are_accepted_without_anchors(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item()])
    titles = (
        "Context and Scope",
        "Risk Criteria",
        "Register Summary",
        "Risks",
        "Assumptions",
        "Issues",
        "Dependencies",
        "Technical Debt",
        "Treatment Plan",
        "Monitoring and Review",
    )
    append_body(draft, "\n" + "\n".join(f"# {title}\n\nText about {title.lower()}.\n" for title in titles))

    ir = parse_draft_markdown(draft, root=root)
    report = LongDocValidator().validate(ir, root)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors


# Preprocessors

def test_risk_matrix_places_ids_in_their_cell():
    items = items_from_rows(
        [
            item(id="R-01", likelihood="4", impact="5"),
            item(id="T-01", kind="debt", likelihood="3", impact="3"),
            item(id="A-01", kind="assumption", likelihood="", impact=""),
        ]
    )
    table = build_risk_matrix(items, 5, "en")
    assert "| Likelihood \\ Impact | 1 | 2 | 3 | 4 | 5 |" in table
    assert "| 4 | — | — | — | — | R-01 |" in table
    assert "| 3 | — | — | T-01 | — | — |" in table
    assert ": Likelihood × impact matrix {#tbl-risk-matrix}" in table


def test_risk_matrix_leaves_out_the_kinds_that_are_not_scored():
    items = items_from_rows(
        [
            item(id="A-01", kind="assumption", likelihood="5", impact="5"),
            item(id="I-01", kind="issue", likelihood="1", impact="2"),
            item(id="D-01", kind="dependency", likelihood="2", impact="2"),
        ]
    )
    table = build_risk_matrix(items, 5, "en")
    for identifier in ("A-01", "I-01", "D-01"):
        assert identifier not in table
    assert "| 4 | — | — | — | — | — |" in table


def test_risk_matrix_scales_and_translates():
    items = items_from_rows([item(id="R-01", likelihood="2", impact="3")])
    table = build_risk_matrix(items, 3, "es")
    assert "| Probabilidad \\ Impacto | 1 | 2 | 3 |" in table
    assert "| 2 | — | — | R-01 |" in table
    assert "| Probabilidad \\ Impacto | 1 | 2 | 3 | 4 |" not in table
    assert ": Matriz de probabilidad × impacto {#tbl-risk-matrix}" in table


def test_risk_matrix_shortens_its_corner_past_six_steps():
    items = items_from_rows([item(id="R-01", likelihood="9", impact="10")])
    table = build_risk_matrix(items, 10, "en")
    assert "| L \\ I | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |" in table
    assert "| 9 | — | — | — | — | — | — | — | — | — | R-01 |" in table
    assert ": Likelihood × impact matrix (L = likelihood, I = impact)" in table

    spanish = build_risk_matrix(items, 10, "es")
    assert "| P \\ I | 1 |" in spanish
    assert "(P = probabilidad, I = impacto)" in spanish


def test_risk_register_is_sorted_by_score_then_id_and_split_in_two_tables():
    items = items_from_rows(
        [
            item(id="R-05", likelihood="2", impact="3"),
            item(id="A-01", kind="assumption", likelihood="", impact=""),
            item(id="T-02", kind="debt", likelihood="3", impact="4"),
            item(id="R-01", likelihood="4", impact="5"),
            item(id="T-01", kind="debt", likelihood="3", impact="4"),
        ]
    )
    table = build_risk_register(items, 5, "en")
    assert "| ID | Title | Score | Band |" in table
    assert "| R-01 | A risk | 20 | High |" in table
    assert "| ID | Treatment | Owner | Due | Status |" in table
    assert "A-01" not in table
    assert ": Risks and technical debt by score {#tbl-risk-register}" in table
    assert ": Treatment, ownership and status {#tbl-risk-treatment}" in table
    scoring = table.split(": Risks and technical debt by score")[0]
    order = [
        line.split(" | ")[0]
        for line in scoring.splitlines()
        if line.startswith("| R-") or line.startswith("| T-")
    ]
    assert order == ["| R-01", "| T-01", "| T-02", "| R-05"]


def test_risk_register_translates_values_and_headers():
    items = items_from_rows(
        [
            item(
                id="R-01",
                title="Un riesgo",
                treatment="retain",
                owner="Equipo",
                due="2027-01-15",
                status="in-progress",
            )
        ]
    )
    table = build_risk_register(items, 5, "es")
    assert "| ID | Título | Puntuación | Banda |" in table
    assert "| R-01 | Un riesgo | 16 | Alto |" in table
    assert "| ID | Tratamiento | Responsable | Vencimiento | Estado |" in table
    assert "| R-01 | Retener | Equipo | 2027-01-15 | En curso |" in table
    assert ": Riesgos y deuda técnica por puntuación {#tbl-risk-register}" in table
    assert ": Tratamiento, responsabilidad y estado {#tbl-risk-treatment}" in table


def test_spanish_treatment_labels_name_the_iso_option():
    items = items_from_rows([item(id="R-01", treatment="pursue")])
    table = build_risk_register(items, 5, "es")
    assert "| R-01 | Aprovechar (oportunidad) | Team | 2027-06-30 | Abierto |" in table
    assert "Perseguir" not in table


def test_raid_log_gives_each_kind_its_own_table():
    items = items_from_rows(
        [
            item(id="D-02", kind="dependency", likelihood="", impact="", title="Network"),
            item(id="I-01", kind="issue", likelihood="1", impact="2", title="Credentials"),
            item(id="A-01", kind="assumption", likelihood="", impact="", title="Region"),
            item(id="R-01", title="A risk"),
        ]
    )
    table = build_raid_log(items, "en")
    assert "| Kind |" not in table
    assert table.count("| ID | Title | Owner | Due | Status |") == 3
    assert ": Recorded assumptions {#tbl-raid-assumptions}" in table
    assert "| A-01 | Region | Team | 2027-06-30 | Open |" in table
    assert ": Recorded issues {#tbl-raid-issues}" in table
    assert "| I-01 | Credentials | Team | 2027-06-30 | Open |" in table
    assert ": Recorded dependencies {#tbl-raid-dependencies}" in table
    assert "| D-02 | Network | Team | 2027-06-30 | Open |" in table
    assert "R-01" not in table
    assert table.index("Recorded assumptions") < table.index("Recorded issues") < table.index(
        "Recorded dependencies"
    )


def test_raid_log_skips_a_kind_with_no_rows():
    items = items_from_rows([item(id="I-01", kind="issue", title="Credentials")])
    table = build_raid_log(items, "es")
    assert ": Incidencias registradas {#tbl-raid-issues}" in table
    assert "Recorded assumptions" not in table
    assert "tbl-raid-assumptions" not in table
    assert "| ID | Título | Responsable | Vencimiento | Estado |" in table


def test_risk_summary_counts_per_kind_and_per_band():
    items = items_from_rows(
        [
            item(id="R-01", likelihood="4", impact="5", status="open"),
            item(id="R-02", likelihood="3", impact="4", status="in-progress"),
            item(id="R-03", likelihood="3", impact="3", status="closed"),
            item(id="R-04", likelihood="1", impact="1", status="open"),
            item(id="A-01", kind="assumption", likelihood="", impact="", status="open"),
        ]
    )
    table = build_risk_summary(items, 5, "en")
    assert "| Kind | Open | In progress | Closed | Total |" in table
    assert "| Risk | 2 | 1 | 1 | 4 |" in table
    assert "| Assumption | 1 | 0 | 0 | 1 |" in table
    assert "| Technical debt | 0 | 0 | 0 | 0 |" in table
    assert "| **Total** | **3** | **1** | **1** | **5** |" in table
    assert "| Band | Open | In progress | Closed | Total |" in table
    assert "| High | 1 | 0 | 0 | 1 |" in table
    assert "| Medium | 0 | 1 | 1 | 2 |" in table
    assert "| Low | 1 | 0 | 0 | 1 |" in table
    # The per-band table counts risks and debt alone, so the assumption is absent.
    assert "| Not scored | 0 | 0 | 0 | 0 |" in table
    assert "| **Total** | **2** | **1** | **1** | **4** |" in table
    assert ": Items per kind {#tbl-risk-summary-kind}" in table
    assert ": Items per band {#tbl-risk-summary-band}" in table


def test_risk_summary_counts_the_kinds_that_are_not_scored_per_kind_only():
    items = items_from_rows(
        [item(id="A-01", kind="assumption", likelihood="5", impact="5", status="open")]
    )
    table = build_risk_summary(items, 5, "en")
    assert "| Assumption | 1 | 0 | 0 | 1 |" in table
    assert "| High | 0 | 0 | 0 | 0 |" in table
    assert "| Not scored | 0 | 0 | 0 | 0 |" in table


def test_risk_summary_formats_counts_for_spanish_and_english():
    many = items_from_rows(
        [
            item(id=f"T-{index:04d}", kind="debt", likelihood="", impact="")
            for index in range(1200)
        ]
    )
    english = build_risk_summary(many, 5, "en")
    spanish = build_risk_summary(many, 5, "es")
    assert "| Technical debt | 1,200 | 0 | 0 | 1,200 |" in english
    assert "| Deuda técnica | 1.200 | 0 | 0 | 1.200 |" in spanish
    assert "| Sin puntuación | 1.200 | 0 | 0 | 1.200 |" in spanish
    assert ": Elementos por tipo {#tbl-risk-summary-kind}" in spanish


def test_risk_summary_shows_the_not_scored_label():
    items = items_from_rows([item(id="T-01", kind="debt", likelihood="", impact="")])
    table = build_risk_summary(items, 5, "es")
    assert f"| {NOT_SCORED} |" not in table
    assert "| Sin puntuación | 1 | 0 | 0 | 1 |" in table


def test_generated_tables_are_deterministic():
    items = items_from_rows(
        [
            item(id="b", likelihood="2", impact="2"),
            item(id="A", likelihood="4", impact="4"),
            item(id="a-2", kind="assumption", likelihood="", impact=""),
        ]
    )
    shuffled = list(reversed(items))
    builders = (
        lambda rows: build_risk_matrix(rows, 5, "en"),
        lambda rows: build_risk_register(rows, 5, "en"),
        lambda rows: build_raid_log(rows, "en"),
        lambda rows: build_risk_summary(rows, 5, "en"),
    )
    for build in builders:
        first = build(items)
        assert first == build(items)
        assert first == build(shuffled)


def test_expand_risk_register_tables_replaces_every_marker(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item()])
    append_body(
        draft,
        "# Risks {#sec-risks}\n\n<!-- risk-matrix -->\n\n<!-- risk-register -->\n\n"
        "# Summary {#sec-register_summary}\n\n<!-- risk-summary -->\n\n<!-- raid-log -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content
    for marker in (
        "<!-- risk-matrix -->",
        "<!-- risk-register -->",
        "<!-- raid-log -->",
        "<!-- risk-summary -->",
    ):
        assert marker not in content
    assert ": Likelihood × impact matrix {#tbl-risk-matrix}" in content
    assert ": Items per kind {#tbl-risk-summary-kind}" in content
    assert "No assumptions, issues or dependencies recorded" in content


def test_risk_register_without_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "# Risks {#sec-risks}\n\n<!-- risk-register -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- risk-register -->" not in content
    assert "No register items declared" in content

    root, draft = make_project(tmp_path / "es", language="es")
    append_body(draft, "# Riesgos {#sec-risks}\n\n<!-- risk-register -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "No se han declarado elementos" in content


def test_expand_risk_register_tables_ignores_other_doc_types():
    assert (
        expand_risk_register_tables(
            markdown="<!-- risk-register -->",
            frontmatter=type("F", (), {"doc_type": "sad", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- risk-register -->"
    )


# Checks


def test_risk_score_range(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            item(id="R-01", likelihood="6", impact="3"),
            item(id="R-02", likelihood="", impact="3"),
            item(id="A-01", kind="assumption", likelihood="", impact=""),
        ],
    )
    report = run_check(draft, root)
    messages = [issue.message for issue in report.issues if issue.rule == "risk_score_range"]
    assert len(messages) == 2, messages
    assert "R-01" in messages[0] and "1 to 5" in messages[0]
    assert "R-02" in messages[1]
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[item(id="R-01", likelihood="1", impact="5"), item(id="A-01", kind="assumption")],
    )
    assert "risk_score_range" not in codes(run_check(draft, root))


def test_risk_score_range_follows_a_wider_scale(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[item(id="R-01", likelihood="6", impact="7")], scale=10
    )
    assert "risk_score_range" not in codes(run_check(draft, root))


def test_risk_score_range_quotes_a_value_that_is_not_an_integer(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[item(id="R-01", likelihood="3.5", impact="4")]
    )
    report = run_check(draft, root)
    messages = [issue.message for issue in report.issues if issue.rule == "risk_score_range"]
    assert messages == [
        "Item R-01 has likelihood '3.5'; use an integer from 1 to 5"
    ], messages
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[item(id="A-01", kind="assumption", likelihood="", impact="")]
    )
    assert "risk_score_range" not in codes(run_check(draft, root))


def test_data_file_accepts_unquoted_yaml_dates_and_decimal_commas(tmp_path: Path):
    root, draft = make_project(tmp_path)
    data_file = root / "workspace" / "risk-register" / "case" / "data" / "items.yaml"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text(
        "---\n"
        "- id: R-01\n"
        "  kind: risk\n"
        "  title: A risk\n"
        "  likelihood: 3,0\n"
        "  impact: 4\n"
        "  treatment: reduce\n"
        "  owner: Team\n"
        "  due: 2027-01-15\n"
        "  status: open\n",
        encoding="utf-8",
    )
    text = draft.read_text(encoding="utf-8").replace(
        "title: Fictional Register", "title: Fictional Register\ndata:\n  items: data/items.yaml"
    )
    draft.write_text(text, encoding="utf-8")

    report = run_check(draft, root)
    assert "risk_due_invalid" not in codes(report), codes(report)
    assert report.is_valid

    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    from docforge.packs.architecture.risk_register import load_items

    rows = load_items(ir.frontmatter, ir.source_file, root) or []
    parsed = items_from_rows(rows)
    assert parsed[0].due == "2027-01-15"
    assert parsed[0].likelihood == 3
    assert parsed[0].score == 12


def test_risk_unknown_kind(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="X-01", kind="question")])
    report = run_check(draft, root)
    assert "risk_unknown_kind" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[item(id="A-01", kind="assumption", likelihood="", impact="")]
    )
    assert "risk_unknown_kind" not in codes(run_check(draft, root))


def test_risk_duplicate_id_ignores_case(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01"), item(id="r-01")])
    report = run_check(draft, root)
    assert "risk_duplicate_id" in codes(report)
    assert not report.is_valid

    root, draft = make_project(tmp_path / "ok", rows=[item(id="R-01"), item(id="R-02")])
    assert "risk_duplicate_id" not in codes(run_check(draft, root))


def test_risk_unknown_reference(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[item(id="R-01", related="R-02"), item(id="R-02", related="X-09")]
    )
    report = run_check(draft, root)
    messages = [issue.message for issue in report.issues if issue.rule == "risk_unknown_reference"]
    assert messages == ["Item R-02 relates to unknown item 'X-09'"], messages
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[item(id="R-01", related="R-02, ADR-0001"), item(id="R-02")]
    )
    add_adr(root, 1)
    assert "risk_unknown_reference" not in codes(run_check(draft, root))


def test_risk_unknown_reference_checks_adrs(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01", related="ADR-0007")])
    add_adr(root, 1)
    report = run_check(draft, root)
    assert "risk_unknown_reference" in codes(report)
    assert "ADR-0007" in report.issues[0].message


def test_risk_unknown_reference_reads_adr_numbers_of_any_length(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01", related="ADR-00012")])
    report = run_check(draft, root)
    assert "risk_unknown_reference" in codes(report)
    assert "ADR-00012" in report.issues[0].message

    root, draft = make_project(tmp_path / "ok", rows=[item(id="R-01", related="ADR-00012")])
    add_adr(root, 12)
    assert "risk_unknown_reference" not in codes(run_check(draft, root))


def test_risk_title_missing_is_an_error(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01", title="")])
    report = run_check(draft, root)
    assert "risk_title_missing" in codes(report)
    assert not report.is_valid

    root, draft = make_project(tmp_path / "ok", rows=[item(id="R-01", title="A title")])
    assert "risk_title_missing" not in codes(run_check(draft, root))


def test_risk_high_without_treatment(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            item(id="R-01", likelihood="4", impact="5", treatment="", owner="Team"),
            item(id="R-02", likelihood="4", impact="5", treatment="reduce", owner=""),
            item(id="R-03", likelihood="4", impact="5", treatment="", owner="", status="closed"),
        ],
    )
    report = run_check(draft, root)
    messages = [
        issue.message for issue in report.issues if issue.rule == "risk_high_without_treatment"
    ]
    assert len(messages) == 2, messages
    assert "R-01" in messages[0] and "treatment" in messages[0]
    assert "R-02" in messages[1] and "owner" in messages[1]
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[item(id="R-01", likelihood="4", impact="5", treatment="reduce", owner="Team")],
    )
    assert "risk_high_without_treatment" not in codes(run_check(draft, root))


def test_a_high_assumption_raises_no_risk_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            item(
                id="A-01",
                kind="assumption",
                likelihood="5",
                impact="5",
                treatment="",
                owner="",
            ),
            item(id="I-01", kind="issue", likelihood="5", impact="5", treatment="retain"),
        ],
    )
    report = run_check(draft, root)
    assert "risk_high_without_treatment" not in codes(report)
    assert "risk_retained_high" not in codes(report)
    assert report.is_valid


def test_risk_overdue(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            item(id="R-01", due="2026-12-01", status="open"),
            item(id="R-02", due="2026-12-01", status="closed"),
            item(id="R-03", due="2027-01-01", status="in-progress"),
        ],
    )
    report = run_check(draft, root)
    overdue = [issue.message for issue in report.issues if issue.rule == "risk_overdue"]
    assert len(overdue) == 1, overdue
    assert "R-01" in overdue[0] and "2026-12-15" in overdue[0]
    assert report.is_valid


def test_risk_overdue_counts_an_item_in_progress(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[item(id="I-01", kind="issue", due="2026-11-30", status="in-progress")]
    )
    report = run_check(draft, root)
    overdue = [issue.message for issue in report.issues if issue.rule == "risk_overdue"]
    assert len(overdue) == 1, overdue
    assert "I-01" in overdue[0]


def test_risk_overdue_needs_a_review_date(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[item(id="R-01", due="2026-11-30", status="open")], review_date=None
    )
    report = run_check(draft, root)
    assert "risk_overdue" not in codes(report)
    assert report.is_valid


def test_risk_retained_high(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            item(id="R-01", likelihood="4", impact="5", treatment="retain"),
            item(id="R-02", likelihood="2", impact="2", treatment="retain"),
        ],
    )
    report = run_check(draft, root)
    retained = [issue.message for issue in report.issues if issue.rule == "risk_retained_high"]
    assert len(retained) == 1, retained
    assert "R-01" in retained[0]
    assert "explicit" in retained[0]
    assert report.is_valid


def test_risk_retained_high_skips_a_closed_item(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[item(id="R-01", likelihood="4", impact="5", treatment="retain", status="closed")],
    )
    report = run_check(draft, root)
    assert "risk_retained_high" not in codes(report)
    assert report.is_valid


def test_risk_unknown_treatment(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01", treatment="accept")])
    report = run_check(draft, root)
    assert "risk_unknown_treatment" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[item(id="R-01", treatment=""), item(id="R-02", treatment="share")]
    )
    assert "risk_unknown_treatment" not in codes(run_check(draft, root))


def test_risk_unknown_status(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01", status="blocked")])
    report = run_check(draft, root)
    assert "risk_unknown_status" in codes(report)
    assert not report.is_valid

    root, draft = make_project(tmp_path / "ok", rows=[item(id="R-01", status="in progress")])
    assert "risk_unknown_status" not in codes(run_check(draft, root))


def test_risk_due_invalid(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[item(id="R-01", due="next quarter")])
    report = run_check(draft, root)
    assert "risk_due_invalid" in codes(report)
    assert report.is_valid

    root, draft = make_project(tmp_path / "ok", rows=[item(id="R-01", due="2027-01-15")])
    assert "risk_due_invalid" not in codes(run_check(draft, root))


def test_risk_data_reports_an_unreadable_file(tmp_path: Path):
    root, draft = make_project(tmp_path)
    data_file = root / "workspace" / "risk-register" / "case" / "data" / "items.yaml"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text("not: a list\n", encoding="utf-8")
    text = draft.read_text(encoding="utf-8").replace(
        "title: Fictional Register",
        "title: Fictional Register\ndata:\n  items: data/items.yaml",
    )
    draft.write_text(text, encoding="utf-8")

    report = run_check(draft, root)
    assert "risk_data" in codes(report)
    assert not report.is_valid


# Example


def test_risk_register_word_cover_lists_its_fields_once(tmp_path: Path):
    from docx import Document

    root, draft = make_project(tmp_path, rows=[item()])
    result = api.build(draft.parent, formats=["docx"])
    assert result.ok, result.problems

    text = "\n".join(paragraph.text for paragraph in Document(str(draft.with_suffix(".docx"))).paragraphs)
    assert "Initiative: Fictional Initiative" in text
    assert "Status: Active" in text
    assert "Review date: 2026-12-15" in text
    assert text.count("Date:") == 1


def test_risk_register_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "risk-register"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "items.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        assert report.problems == [], report.problems

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.problems == [], diagrams.problems
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
