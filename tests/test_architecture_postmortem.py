"""Tests for the postmortem document type: fields, generated tables and checks."""

from __future__ import annotations

import csv
import shutil
from datetime import date, datetime, timezone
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
from docforge.packs.architecture.postmortem import (
    PostmortemFields,
    actions_from_rows,
    build_action_tables,
    build_timeline_table,
    check_postmortem,
    expand_postmortem_tables,
    format_elapsed,
    format_offset,
    lessons_are_empty,
    lessons_text,
    normalize_severity,
    normalize_status,
    parse_timestamp,
    timeline_from_rows,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
TIMELINE_HEADER = ["time", "event", "source"]
ACTIONS_HEADER = ["id", "action", "type", "priority", "owner", "due", "status", "ticket"]

INSTANTS = {
    "started": "2026-11-18T09:12:00+00:00",
    "detected": "2026-11-18T09:24:00+00:00",
    "mitigated": "2026-11-18T10:05:00+00:00",
    "resolved": "2026-11-18T11:40:00+00:00",
}


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_rows(path: Path, header: list[str], rows: list) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in rows:
            writer.writerow([row[column] for column in header] if isinstance(row, dict) else row)
    return path


def make_project(tmp_path: Path, timeline=None, actions=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    slug_dir = root / "workspace" / "postmortem" / "case"
    data: dict = {}
    if timeline is not None:
        write_rows(slug_dir / "data" / "timeline.csv", TIMELINE_HEADER, timeline)
        data["timeline"] = "data/timeline.csv"
    if actions is not None:
        write_rows(slug_dir / "data" / "actions.csv", ACTIONS_HEADER, actions)
        data["actions"] = "data/actions.csv"
    merged = {
        "title": "Fictional incident postmortem",
        "doc_type": "postmortem",
        "language": "en",
        "incident_id": "INC-2026-041",
        "service": "Checkout API",
        "severity": "sev2",
        "status": "in-review",
        "authors": ["Priya Raman"],
        "date": "2026-11-19",
        **INSTANTS,
        **frontmatter,
    }
    if data:
        merged["data"] = data
    draft = slug_dir / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(merged, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_postmortem(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


def entry(minute: str, event: str = "Something happened", source: str = "alert") -> dict[str, str]:
    return {"time": f"2026-11-18T{minute}:00+00:00", "event": event, "source": source}


def action(identifier: str = "AI-01", **overrides) -> dict[str, str]:
    row = {
        "id": identifier,
        "action": "Restore the warm-up step",
        "type": "prevent",
        "priority": "p1",
        "owner": "Priya Raman",
        "due": "2026-12-12",
        "status": "open",
        "ticket": "TICKET-4821",
    }
    row.update(overrides)
    return row


# Registry and fields


def test_postmortem_is_discovered_as_an_architecture_type():
    assert pack_for("postmortem").name == "architecture"
    assert "postmortem" in doc_types()
    assert pack_fields("postmortem") is PostmortemFields
    model = frontmatter_model("postmortem")
    assert {
        "title",
        "incident_id",
        "service",
        "severity",
        "status",
        "authors",
        "date",
        "started",
        "detected",
        "mitigated",
        "resolved",
        "data",
    } <= set(model.model_fields)


def test_postmortem_requires_the_incident_identity():
    valid = {
        "incident_id": "INC-1",
        "service": "Checkout",
        "severity": "sev1",
        "started": INSTANTS["started"],
        "detected": INSTANTS["detected"],
        "mitigated": INSTANTS["mitigated"],
        "resolved": INSTANTS["resolved"],
    }
    assert PostmortemFields.model_validate(valid)
    for missing in ("incident_id", "service", "severity", "started", "resolved"):
        without = {key: value for key, value in valid.items() if key != missing}
        with pytest.raises(ValidationError):
            PostmortemFields.model_validate(without)
    with pytest.raises(ValidationError):
        PostmortemFields.model_validate({**valid, "adr_id": 1})


def test_severity_and_status_are_normalised():
    assert normalize_severity("SEV-2") == "sev2"
    assert normalize_severity("sev 3") == "sev3"
    assert normalize_severity("S4") == "sev4"
    assert normalize_severity("sev5") is None
    assert normalize_status("In review") == "in-review"
    assert normalize_status("in_review") == "in-review"
    assert normalize_status("Complete") == "final"
    assert normalize_status("published") is None
    with pytest.raises(ValidationError):
        PostmortemFields.model_validate(
            {
                "incident_id": "INC-1",
                "service": "S",
                "severity": "critical",
                **INSTANTS,
            }
        )


def test_instants_accept_zulu_and_reject_missing_offsets():
    fields = PostmortemFields.model_validate(
        {
            "incident_id": "INC-1",
            "service": "S",
            "severity": "sev1",
            "started": "2026-11-18T09:12:00Z",
            "detected": "2026-11-18T09:24:00Z",
            "mitigated": "2026-11-18T10:05:00Z",
            "resolved": "2026-11-18T11:40:00Z",
        }
    )
    assert fields.started == "2026-11-18T09:12:00+00:00"
    with pytest.raises(ValidationError):
        PostmortemFields.model_validate(
            {
                "incident_id": "INC-1",
                "service": "S",
                "severity": "sev1",
                "started": "2026-11-18T09:12:00",
                **{key: value for key, value in INSTANTS.items() if key != "started"},
            }
        )
    with pytest.raises(ValidationError):
        PostmortemFields.model_validate(
            {
                "incident_id": "INC-1",
                "service": "S",
                "severity": "sev1",
                "started": "18/11/2026 09:12",
                **{key: value for key, value in INSTANTS.items() if key != "started"},
            }
        )


def test_yaml_datetimes_and_dates_are_accepted(tmp_path: Path):
    # An unquoted YAML date-time reaches the model as a datetime, not as text.
    fields = PostmortemFields.model_validate(
        {
            "incident_id": "INC-1",
            "service": "S",
            "severity": "sev1",
            "started": datetime(2026, 11, 18, 9, 12, tzinfo=timezone.utc),
            **{key: value for key, value in INSTANTS.items() if key != "started"},
        }
    )
    assert fields.started == "2026-11-18T09:12:00+00:00"
    assert (
        frontmatter_model("postmortem")
        .model_validate(
            {
                "title": "T",
                "doc_type": "postmortem",
                "incident_id": "INC-1",
                "service": "S",
                "severity": "sev1",
                "date": date(2026, 11, 19),
                **INSTANTS,
            }
        )
        .date
        == "2026-11-19"
    )

    root, draft = make_project(tmp_path)
    draft.write_text(
        draft.read_text(encoding="utf-8").replace(
            'started: 2026-11-18T09:12:00+00:00', "started: 2026-11-18 09:12:00+00:00"
        ),
        encoding="utf-8",
    )
    assert parse_draft_markdown(draft, root=root).frontmatter.started.startswith("2026-11-18")


def test_document_date_is_an_iso_date():
    with pytest.raises(ValidationError):
        frontmatter_model("postmortem").model_validate(
            {
                "title": "T",
                "doc_type": "postmortem",
                "incident_id": "INC-1",
                "service": "S",
                "severity": "sev1",
                "date": "19/11/2026",
                **INSTANTS,
            }
        )


def test_cover_fields_are_localised():
    english = frontmatter_model("postmortem").model_validate(
        {
            "title": "T",
            "doc_type": "postmortem",
            "incident_id": "INC-2026-041",
            "service": "Checkout API",
            "severity": "sev2",
            "status": "in-review",
            "authors": ["Priya Raman", "Tom Alvarez"],
            "language": "en",
            **INSTANTS,
        }
    )
    assert english.cover_meta == {
        "Incident": "INC-2026-041",
        "Service": "Checkout API",
        "Severity": "SEV-2",
        "Status": "In review",
        "Authors": "Priya Raman, Tom Alvarez",
        "Started": "2026-11-18 09:12Z",
        "Resolved": "2026-11-18 11:40Z",
    }
    spanish = frontmatter_model("postmortem").model_validate(
        {
            "title": "T",
            "doc_type": "postmortem",
            "incident_id": "INC-2026-041",
            "service": "API de pago",
            "severity": "sev2",
            "status": "final",
            "language": "es",
            **INSTANTS,
        }
    )
    assert spanish.cover_meta == {
        "Incidente": "INC-2026-041",
        "Servicio": "API de pago",
        "Severidad": "SEV-2",
        "Estado": "Final",
        "Inicio": "2026-11-18 09:12Z",
        "Resolución": "2026-11-18 11:40Z",
    }


def test_timestamps_parse_offsets_and_durations_format_by_language():
    assert parse_timestamp("2026-11-18T09:12:00Z").utcoffset().total_seconds() == 0
    assert parse_timestamp("2026-11-18T10:12:00+01:00").utcoffset().total_seconds() == 3600
    assert format_elapsed(
        parse_timestamp("2026-11-18T11:40:00+00:00")
        - parse_timestamp("2026-11-18T09:12:00+00:00"),
        "en",
    ) == "2h 28m"
    assert format_elapsed(
        parse_timestamp("2026-11-18T11:40:00+00:00")
        - parse_timestamp("2026-11-18T09:12:00+00:00"),
        "es",
    ) == "2 h 28 min"
    assert format_offset(
        parse_timestamp("2026-11-18T09:24:00+00:00")
        - parse_timestamp("2026-11-18T09:12:00+00:00")
    ) == "+0:12"


# Scaffold


def test_postmortem_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title in (
        ("en", "Supporting Information"),
        ("es", "Información de Soporte"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="postmortem", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        for marker in (
            "<!-- postmortem-metrics -->",
            "<!-- postmortem-timeline -->",
            "<!-- postmortem-actions -->",
        ):
            assert marker in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_postmortem(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors


# Preprocessor


def test_metrics_table_is_generated_and_localised(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "# Summary {#sec-summary}\n\n<!-- postmortem-metrics -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- postmortem-metrics -->" not in content
    assert "| Metric | Interval | Duration |" in content
    assert "| Time to detect | Started → Detected | 12m |" in content
    assert "| Time to mitigate | Detected → Mitigated | 41m |" in content
    assert "| Time to resolve | Mitigated → Resolved | 1h 35m |" in content
    assert "| Total duration | Started → Resolved | 2h 28m |" in content
    assert "| Impact duration | Started → Mitigated | 53m |" in content
    assert ": Incident metrics {#tbl-postmortem-metrics}" in content

    spanish_root, spanish_draft = make_project(tmp_path / "es", language="es")
    append_body(spanish_draft, "# Resumen {#sec-summary}\n\n<!-- postmortem-metrics -->\n")
    spanish = parse_draft_markdown(spanish_draft, root=spanish_root).markdown_content
    assert "| Métrica | Intervalo | Duración |" in spanish
    assert "| Tiempo de detección | Inicio → Detección | 12 min |" in spanish
    assert "| Tiempo de mitigación | Detección → Mitigación | 41 min |" in spanish
    assert "| Tiempo de resolución | Mitigación → Resolución | 1 h 35 min |" in spanish
    assert "| Duración total | Inicio → Resolución | 2 h 28 min |" in spanish
    assert "| Duración del impacto | Inicio → Mitigación | 53 min |" in spanish
    assert ": Métricas del incidente {#tbl-postmortem-metrics}" in spanish


def test_timeline_table_sorts_and_shows_offsets(tmp_path: Path):
    rows = [
        entry("09:47", "Rollback starts", "log"),
        entry("09:12", "Deployment completes", "deploy log"),
        entry("09:24", "Burn-rate alert fires"),
    ]
    root, draft = make_project(tmp_path, timeline=rows)
    append_body(draft, "# Timeline {#sec-timeline}\n\n<!-- postmortem-timeline -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- postmortem-timeline -->" not in content
    assert "| Offset and time | Event | Source |" in content
    assert content.index("09:12Z") < content.index("09:24Z") < content.index("09:47Z")
    assert "| +0:00\u00a009:12Z | Deployment completes | deploy log |" in content
    assert "| +0:12\u00a009:24Z | Burn-rate alert fires | alert |" in content
    assert "| +0:35\u00a009:47Z | Rollback starts | log |" in content
    assert ": Incident timeline {#tbl-postmortem-timeline}" in content

    spanish_root, spanish_draft = make_project(tmp_path / "es", timeline=rows, language="es")
    append_body(spanish_draft, "# Cronología {#sec-timeline}\n\n<!-- postmortem-timeline -->\n")
    spanish = parse_draft_markdown(spanish_draft, root=spanish_root).markdown_content
    assert "| Desde el inicio / hora | Evento | Fuente |" in spanish
    assert "| +0:00\u00a009:12Z | Deployment completes | deploy log |" in spanish
    assert ": Cronología del incidente {#tbl-postmortem-timeline}" in spanish


def test_timeline_shows_the_date_when_the_day_changes():
    entries = timeline_from_rows(
        [
            entry("09:12", "Start"),
            {"time": "2026-11-19T00:40:00+00:00", "event": "Next day", "source": ""},
        ]
    )
    table = build_timeline_table(entries, INSTANTS["started"], "en")
    assert "| +0:00\u00a009:12Z | Start | alert |" in table
    assert "2026-11-19 00:40Z" in table


def test_timeline_converts_rows_written_in_another_offset():
    entries = timeline_from_rows(
        [
            {"time": "2026-11-18T10:12:00+01:00", "event": "Same instant", "source": ""},
            {"time": "2026-11-18T11:30:00+02:00", "event": "Later", "source": ""},
        ]
    )
    table = build_timeline_table(entries, INSTANTS["started"], "en")
    assert "| +0:00\u00a009:12Z | Same instant | — |" in table
    assert "| +0:18\u00a009:30Z | Later | — |" in table


def test_action_tables_sort_by_priority_then_id_and_are_localised():
    actions = actions_from_rows(
        [
            action("AI-03", priority="p2", type="process"),
            action("AI-02", priority="p0", type="detect"),
            action("AI-01", priority="p1", type="mitigate", status="done"),
        ]
    )
    english = build_action_tables(actions, "en")
    assert english.index("AI-02") < english.index("AI-01") < english.index("AI-03")
    assert "| ID and action | Priority and type |" in english
    assert "| AI-02 · Restore the warm-up step | P0 · Detect |" in english
    assert "| ID | Owner | Due | Status | Ticket |" in english
    assert "| AI-01 | Priya Raman | 2026-12-12 | Done | TICKET-4821 |" in english
    assert ": Action items {#tbl-postmortem-actions}" in english
    assert ": Action ownership {#tbl-postmortem-action-owners}" in english

    spanish = build_action_tables(actions, "es")
    assert "| ID y acción | Prioridad y tipo |" in spanish
    assert "| AI-02 · Restore the warm-up step | P0 · Detectar |" in spanish
    assert "| ID | Responsable | Vencimiento | Estado | Ticket |" in spanish
    assert "| AI-01 | Priya Raman | 2026-12-12 | Hecha | TICKET-4821 |" in spanish
    assert ": Acciones {#tbl-postmortem-actions}" in spanish


def test_tables_without_data_explain_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(
        draft,
        "# Action Items {#sec-action_items}\n\n<!-- postmortem-actions -->\n\n"
        "# Timeline {#sec-timeline}\n\n<!-- postmortem-timeline -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- postmortem-actions -->" not in content
    assert "No actions declared" in content
    assert "No timeline declared" in content

    spanish_root, spanish_draft = make_project(tmp_path / "es", language="es")
    append_body(
        spanish_draft,
        "# Acciones {#sec-action_items}\n\n<!-- postmortem-actions -->\n\n"
        "# Cronología {#sec-timeline}\n\n<!-- postmortem-timeline -->\n",
    )
    spanish = parse_draft_markdown(spanish_draft, root=spanish_root).markdown_content
    assert "No se han declarado acciones" in spanish
    assert "No se ha declarado una cronología" in spanish


def test_expand_ignores_other_doc_types():
    assert (
        expand_postmortem_tables(
            markdown="<!-- postmortem-actions -->",
            frontmatter=type("F", (), {"doc_type": "bcdr", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- postmortem-actions -->"
    )


# Checks


def with_sections(problems: list[str]) -> str:
    return "\n".join(
        f"# {title} {{#sec-{identifier}}}\n\nText.\n\n"
        for identifier, title in problems
    )


def test_postmortem_time_order(tmp_path: Path):
    cases = (
        ("detected", {"detected": "2026-11-18T09:05:00+00:00"}),
        ("mitigated", {"mitigated": "2026-11-18T09:20:00+00:00"}),
        ("resolved", {"resolved": "2026-11-18T10:00:00+00:00"}),
    )
    for name, overrides in cases:
        root, draft = make_project(tmp_path / name, **overrides)
        report = run_check(draft, root)
        assert "postmortem_time_order" in codes(report), name
        assert not report.is_valid

    # Equal instants are accepted: the incident can be detected as it starts.
    root, draft = make_project(tmp_path / "ok", detected=INSTANTS["started"])
    assert "postmortem_time_order" not in codes(run_check(draft, root))


def test_postmortem_final_with_open_p0(tmp_path: Path):
    actions = [action("AI-01", priority="p0", status="open")]
    root, draft = make_project(tmp_path, actions=actions, status="final")
    report = run_check(draft, root)
    assert "postmortem_final_with_open_p0" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "done", actions=[action("AI-01", priority="p0", status="done")], status="final"
    )
    assert "postmortem_final_with_open_p0" not in codes(run_check(draft, root))

    # An open P0 is allowed while the document is still in review.
    root, draft = make_project(
        tmp_path / "review", actions=[action("AI-01", priority="p0", status="open")], status="in-review"
    )
    assert "postmortem_final_with_open_p0" not in codes(run_check(draft, root))


def test_postmortem_duplicate_action(tmp_path: Path):
    root, draft = make_project(
        tmp_path, actions=[action("AI-01"), action("ai-01", action="Other fix")]
    )
    report = run_check(draft, root)
    assert "postmortem_duplicate_action" in codes(report)
    assert not report.is_valid


def test_postmortem_unknown_vocabularies(tmp_path: Path):
    root, draft = make_project(tmp_path, actions=[action(type="investigate")])
    report = run_check(draft, root)
    assert "postmortem_unknown_action_type" in codes(report)
    assert not report.is_valid

    root, draft = make_project(tmp_path / "priority", actions=[action(priority="p3")])
    report = run_check(draft, root)
    assert "postmortem_unknown_priority" in codes(report)
    assert not report.is_valid

    root, draft = make_project(tmp_path / "status", actions=[action(status="todo")])
    report = run_check(draft, root)
    assert "postmortem_unknown_action_status" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", actions=[action(type="process", priority="p2", status="done")]
    )
    assert "postmortem_unknown_action_type" not in codes(run_check(draft, root))


def test_postmortem_data_reports_malformed_rows(tmp_path: Path):
    root, draft = make_project(tmp_path, timeline=[entry("not-a-time")])
    report = run_check(draft, root)
    assert "postmortem_data" in codes(report)
    assert not report.is_valid

    root, draft = make_project(tmp_path / "id", actions=[action("")])
    assert "postmortem_data" in codes(run_check(draft, root))

    root, draft = make_project(tmp_path / "due", actions=[action(due="12/12/2026")])
    assert "postmortem_data" in codes(run_check(draft, root))


def test_postmortem_timeline_unsorted_is_a_warning(tmp_path: Path):
    rows = [entry("09:24"), entry("09:12")]
    root, draft = make_project(tmp_path, timeline=rows)
    report = run_check(draft, root)
    assert "postmortem_timeline_unsorted" in codes(report)
    assert report.is_valid

    root, draft = make_project(tmp_path / "ok", timeline=[entry("09:12"), entry("09:24")])
    assert "postmortem_timeline_unsorted" not in codes(run_check(draft, root))


def test_postmortem_action_without_owner(tmp_path: Path):
    root, draft = make_project(tmp_path, actions=[action(owner="")])
    report = run_check(draft, root)
    assert "postmortem_action_without_owner" in codes(report)
    assert report.is_valid

    root, draft = make_project(tmp_path / "due", actions=[action(due="")])
    assert "postmortem_action_without_owner" in codes(run_check(draft, root))

    root, draft = make_project(tmp_path / "ok", actions=[action()])
    assert "postmortem_action_without_owner" not in codes(run_check(draft, root))


def test_postmortem_no_prevent_action(tmp_path: Path):
    root, draft = make_project(tmp_path, actions=[action(type="mitigate")])
    report = run_check(draft, root)
    assert "postmortem_no_prevent_action" in codes(report)
    assert report.is_valid

    root, draft = make_project(tmp_path / "ok", actions=[action(type="prevent")])
    assert "postmortem_no_prevent_action" not in codes(run_check(draft, root))


def test_postmortem_lessons_empty(tmp_path: Path):
    # Subheadings only: the core section_empty warning already reports the section,
    # so the type does not add postmortem_lessons_empty on top of it.
    root, draft = make_project(tmp_path)
    append_body(draft, "# Lessons Learned {#sec-lessons_learned}\n\n## What went well {#sec-ww}\n")
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = LongDocValidator().validate(ir, tmp_path)
    check_postmortem(ir, root=tmp_path, report=report)
    assert "section_empty" in codes(report)
    assert "postmortem_lessons_empty" not in codes(report)

    # An image is content, so section_empty stays quiet, but it is not a lesson.
    root, draft = make_project(tmp_path / "image")
    append_body(
        draft,
        "# Lessons Learned {#sec-lessons_learned}\n\n"
        "![Latency chart](chart.png){#fig-latency}\n",
    )
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    assert lessons_are_empty(ir.markdown_content)
    report = run_check(draft, root)
    assert "postmortem_lessons_empty" in codes(report)
    assert report.is_valid

    root, draft = make_project(tmp_path / "ok")
    append_body(
        draft,
        "# Lessons Learned {#sec-lessons_learned}\n\n"
        "## What went well {#sec-ww}\n\nThe alert fired in twelve minutes.\n",
    )
    assert not lessons_are_empty(
        parse_draft_markdown(draft, root=root, expand_data=False).markdown_content
    )
    assert "postmortem_lessons_empty" not in codes(run_check(draft, root))


def test_lessons_section_matches_ids_titles_and_fences():
    # An id with extra heading attributes still names the section.
    assert "The alert fired." in lessons_text(
        "# Lessons Learned {#sec-lessons_learned .unnumbered}\n\nThe alert fired.\n"
    )
    # A plain Spanish title matches whatever its case.
    assert lessons_text("# Lecciones aprendidas\n\nTexto.\n").strip() == "Texto."
    # A heading inside a fence is content: it neither starts nor ends the section.
    decoy = "# Lessons Learned\n\n```text\n# Impact\n```\n\nStill lessons text.\n"
    assert "Still lessons text." in lessons_text(decoy)
    # A closing fence with an info string does not close the block either.
    info = "# Lessons Learned\n\n```text\n```yaml\n# Impact\n\nDeeper text.\n"
    assert "Deeper text." in lessons_text(info)


def test_postmortem_accepts_plain_section_titles(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "# Lessons Learned\n\n## Where we got lucky\n\nLow traffic.\n")
    assert not lessons_are_empty(
        parse_draft_markdown(draft, root=root, expand_data=False).markdown_content
    )
    assert "postmortem_lessons_empty" not in codes(run_check(draft, root))


def test_postmortem_without_data_has_no_issues(tmp_path: Path):
    root, draft = make_project(tmp_path)
    report = run_check(draft, root)
    # No actions means no prevent action; everything else is clean.
    assert codes(report) == ["postmortem_no_prevent_action"]
    assert report.is_valid


# Example


def test_postmortem_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "postmortem"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "timeline.csv").is_file()
    assert (example / "data" / "actions.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        errors = [problem for problem in report.problems if problem.severity == "error"]
        assert errors == [], errors
        warnings = [problem for problem in report.problems if problem.severity == "warning"]
        assert warnings == [], warnings

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.ok
        assert [p for p in diagrams.problems if p.severity in ("error", "warning")] == []
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
        shutil.rmtree(example / "previews", ignore_errors=True)
