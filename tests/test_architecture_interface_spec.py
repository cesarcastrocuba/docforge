"""Tests for the interface-spec document type of the architecture pack."""

from __future__ import annotations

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
    pack_checks,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.interface_spec import (
    InterfaceSpecFields,
    SlaFields,
    check_interface_spec,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _case(root: Path) -> Path:
    return root / "workspace" / "interface-spec" / "case"


def _draft(root: Path, body: str = "# Overview\n\nText.\n", **frontmatter) -> Path:
    folder = _case(root)
    folder.mkdir(parents=True, exist_ok=True)
    data = {"title": "Order API", "doc_type": "interface-spec", "language": "en", **frontmatter}
    path = folder / "draft.md"
    path.write_text(
        "---\n" + yaml.safe_dump(data, sort_keys=False) + "---\n\n" + body,
        encoding="utf-8",
    )
    return path


def _openapi(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "openapi: 3.1.0\n"
        "info:\n  title: Orders\n  version: 1.0.0\n"
        "paths:\n"
        "  /orders:\n"
        "    post:\n"
        "      summary: Create an order\n"
        "      responses:\n"
        "        '201': {description: Created}\n"
        "        '400': {description: Invalid}\n"
        "        '500': {description: Broken}\n",
        encoding="utf-8",
    )
    return path


def _asyncapi(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "asyncapi: 3.0.0\n"
        "info:\n  title: Orders\n  version: 1.0.0\n"
        "channels:\n"
        "  order-events:\n"
        "    address: orders/confirmed\n"
        "    messages:\n"
        "      orderConfirmed:\n"
        "        name: orderConfirmed\n"
        "operations:\n"
        "  publishOrderConfirmed:\n"
        "    action: send\n"
        "    channel:\n"
        "      $ref: '#/channels/order-events'\n"
        "    messages:\n"
        "      - $ref: '#/channels/order-events/messages/orderConfirmed'\n",
        encoding="utf-8",
    )
    return path


def _run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_interface_spec(ir, root=root, report=report)
    return report


def _codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Discovery and fields


def test_interface_spec_is_discovered_with_its_fields():
    assert pack_for("interface-spec").name == "architecture"
    assert "interface-spec" in doc_types()

    fields = pack_fields("interface-spec")
    assert fields is not None
    assert fields.__name__ == "InterfaceSpecFields"

    model = frontmatter_model("interface-spec")
    assert {"title", "version", "interface_id", "contract", "sla", "style"} <= set(model.model_fields)
    assert "system" not in model.model_fields


def test_interface_spec_fields_validate_the_declared_shape():
    model = InterfaceSpecFields.model_validate(
        {
            "interface_id": "IF-ORD-014",
            "version": "1.2.0",
            "provider": "Meridian",
            "consumers": ["Northwind"],
            "style": "rest",
            "contract": "contracts/orders.yaml",
            "sla": {"availability": "99.95%", "latency_p95_ms": 250, "throughput": "1,200 rps"},
        }
    )
    assert model.style == "rest"
    assert isinstance(model.sla, SlaFields)
    assert model.sla.latency_p95_ms == 250
    assert InterfaceSpecFields.model_validate({"version": "1.0.0", "style": " REST "}).style == "rest"

    with pytest.raises(ValidationError):
        InterfaceSpecFields.model_validate({"version": "1.0.0", "style": "soap"})
    with pytest.raises(ValidationError):
        InterfaceSpecFields.model_validate({"version": "1.0.0", "sla": {"unknown": "x"}})
    with pytest.raises(ValidationError):
        InterfaceSpecFields.model_validate({"provider": "no version"})


# Scaffolds


@pytest.mark.parametrize(
    ("language", "overview", "operations", "principle"),
    [
        ("en", "Overview and Parties", "Operations or Messages", "The operations the interface exposes"),
        ("es", "Resumen y Partes", "Operaciones o Mensajes", "Las operaciones que expone el interfaz"),
    ],
)
def test_scaffold_validates_in_es_and_en(tmp_path, language, overview, operations, principle):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "order-intake", doc_type="interface-spec", language=language)[0]
    text = path.read_text(encoding="utf-8")
    assert overview in text
    assert operations in text
    assert principle in text

    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("interface-spec", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)

    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors
    assert report.is_valid
    assert "interface_sla_missing" not in _codes(report)


# Checks


@pytest.mark.parametrize("version", ["1.0.0", "2.14.3", "1.0.0-rc.1", "1.0.0+build.7", "0.0.1"])
def test_a_semver_version_passes(tmp_path, version):
    report = _run_check(_draft(tmp_path, version=version), tmp_path)
    assert "interface_version_invalid" not in _codes(report)


@pytest.mark.parametrize("version", ["1.0", "v1.0.0", "01.0.0", "1.0.0-", "1.0", "2026.11"])
def test_a_non_semver_version_fires(tmp_path, version):
    report = _run_check(_draft(tmp_path, version=version), tmp_path)
    assert "interface_version_invalid" in _codes(report)
    assert not report.is_valid


def test_a_missing_contract_fires(tmp_path):
    report = _run_check(_draft(tmp_path, version="1.0.0", contract="contracts/missing.yaml"), tmp_path)
    assert "interface_contract_missing" in _codes(report)
    assert not report.is_valid


def test_a_contract_outside_the_project_fires(tmp_path):
    project = tmp_path / "project"
    (project / "resources").mkdir(parents=True)
    outside = _openapi(tmp_path / "outside.yaml")
    draft = _draft(project, version="1.0.0", contract="../../../../outside.yaml")
    assert Path(outside).is_file()

    report = _run_check(draft, project)

    assert "interface_contract_missing" in _codes(report)
    assert any("outside the project root" in issue.message for issue in report.issues)


@pytest.mark.parametrize(
    "content",
    [
        "openapi: 2.0.0\ninfo:\n  title: Old\n  version: 1.0.0\npaths: {}\n",
        "swagger: '2.0'\ninfo:\n  title: Swagger\n  version: 1.0.0\n",
        "not a mapping\n",
        "openapi: [unclosed\n",
    ],
)
def test_an_invalid_contract_fires(tmp_path, content):
    contract = _case(tmp_path) / "contract.yaml"
    contract.parent.mkdir(parents=True, exist_ok=True)
    contract.write_text(content, encoding="utf-8")
    report = _run_check(_draft(tmp_path, version="1.0.0", contract="contract.yaml"), tmp_path)
    assert "interface_contract_invalid" in _codes(report)
    assert not report.is_valid


def test_openapi_and_asyncapi_contracts_pass(tmp_path):
    _openapi(_case(tmp_path) / "openapi.yaml")
    _asyncapi(_case(tmp_path) / "asyncapi.yaml")

    openapi_report = _run_check(
        _draft(tmp_path, version="1.0.0", contract="openapi.yaml"), tmp_path
    )
    asyncapi_report = _run_check(
        _draft(tmp_path, version="1.0.0", contract="asyncapi.yaml"), tmp_path
    )

    assert "interface_contract_invalid" not in _codes(openapi_report)
    assert "interface_contract_missing" not in _codes(openapi_report)
    assert "interface_contract_invalid" not in _codes(asyncapi_report)


def test_a_missing_sla_is_a_warning(tmp_path):
    report = _run_check(_draft(tmp_path, version="1.0.0"), tmp_path)
    issues = [issue for issue in report.issues if issue.rule == "interface_sla_missing"]
    assert len(issues) == 1
    assert issues[0].level == "warning"
    assert report.is_valid

    with_sla = _run_check(
        _draft(
            tmp_path,
            version="1.0.0",
            sla={"availability": "99.9%", "latency_p95_ms": 200, "throughput": "100 rps"},
        ),
        tmp_path,
    )
    assert "interface_sla_missing" not in _codes(with_sla)


# Generated operations table


def test_openapi_operations_are_generated_in_english(tmp_path):
    _openapi(_case(tmp_path) / "contracts" / "orders.yaml")
    draft = _draft(
        tmp_path,
        version="1.0.0",
        language="en",
        contract="contracts/orders.yaml",
        body="# Operations\n\n<!-- interface-operations -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "<!-- interface-operations -->" not in content
    assert "| Method | Path | Summary | Success | Errors |" in content
    assert "| POST | /orders | Create an order | 201 | 400, 500 |" in content
    assert ": Interface operations {#tbl-operations}" in content


def test_openapi_operations_are_generated_in_spanish(tmp_path):
    _openapi(_case(tmp_path) / "contracts" / "orders.yaml")
    draft = _draft(
        tmp_path,
        version="1.0.0",
        language="es",
        contract="contracts/orders.yaml",
        body="# Operaciones\n\n<!-- interface-operations -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "| Método | Ruta | Resumen | Éxito | Errores |" in content
    assert "| POST | /orders | Create an order | 201 | 400, 500 |" in content
    assert ": Operaciones de la interfaz {#tbl-operations}" in content


def test_asyncapi_messages_are_generated(tmp_path):
    _asyncapi(_case(tmp_path) / "contracts" / "events.yaml")
    draft = _draft(
        tmp_path,
        version="1.0.0",
        language="en",
        style="event",
        contract="contracts/events.yaml",
        body="# Operations or Messages\n\n<!-- interface-operations -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "| Channel | Operation | Message |" in content
    assert "| orders/confirmed | send publishOrderConfirmed | orderConfirmed |" in content
    assert ": Interface messages {#tbl-messages}" in content


def test_no_contract_produces_a_note_not_an_empty_table(tmp_path):
    draft = _draft(
        tmp_path,
        version="1.0.0",
        language="en",
        body="# Operations or Messages\n\n<!-- interface-operations -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "<!-- interface-operations -->" not in content
    assert "No machine-readable contract was supplied" in content
    assert "| Method |" not in content


def test_a_contract_without_operations_produces_a_note(tmp_path):
    contract = _case(tmp_path) / "empty.yaml"
    contract.parent.mkdir(parents=True, exist_ok=True)
    contract.write_text(
        "openapi: 3.1.0\ninfo:\n  title: Empty\n  version: 1.0.0\npaths: {}\n",
        encoding="utf-8",
    )
    draft = _draft(
        tmp_path,
        version="1.0.0",
        language="es",
        contract="empty.yaml",
        body="# Operaciones\n\n<!-- interface-operations -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "El contrato no declara operaciones." in content
    assert "| Método |" not in content


# Example


def test_example_builds_and_validates():
    example_dir = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "interface-spec"
    assert (example_dir / "draft.md").is_file()
    assert (example_dir / "contracts" / "orders-api.yaml").is_file()

    try:
        built = api.build(example_dir, formats=["docx", "pdf"])
        assert built.ok
        report = api.validate(example_dir, generate_previews=False)
        assert report.ok
        assert [problem for problem in report.problems if problem.severity == "error"] == []
    finally:
        for path in example_dir.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                try:
                    path.unlink()
                except OSError:
                    pass
        previews = example_dir / "previews"
        if previews.is_dir():
            for path in previews.iterdir():
                path.unlink()
            previews.rmdir()
