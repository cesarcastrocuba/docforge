"""Interface specification: fields, contract parsing, checks and generated tables.

The document type follows an Interface Control Document as described by
ISO/IEC/IEEE 29148 for interface requirements. Contracts are OpenAPI 3.x
(synchronous) or AsyncAPI 3.x (event driven), errors follow RFC 9457 problem
details, and the interface version follows Semantic Versioning 2.0.0.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, List, Literal, Mapping, Optional, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

OPERATIONS_MARKER = "<!-- interface-operations -->"

_HTTP_METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")

# The official Semantic Versioning 2.0.0 regular expression, captured groups
# removed so ``fullmatch`` is enough.
_SEMVER = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)


class SlaFields(BaseModel):
    """The service levels promised to the consumers."""

    model_config = ConfigDict(extra="forbid")

    availability: Optional[str] = Field(None, description="Availability target, e.g. 99.95%")
    latency_p95_ms: Optional[float] = Field(None, description="95th percentile latency in milliseconds")
    throughput: Optional[str] = Field(None, description="Throughput target, e.g. 1,200 requests per second")


class InterfaceSpecFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the interface-spec doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("interface_id", "Interfaz", "Interface", None),
        ("version", "Versión", "Version", None),
        ("style", "Estilo", "Style", None),
        ("provider", "Proveedor", "Provider", None),
        ("consumers", "Consumidores", "Consumers", None),
    )

    model_config = ConfigDict(extra="forbid")

    interface_id: Optional[str] = Field(None, description="Interface identifier, e.g. IF-ORD-014")
    version: str = Field(..., description="Interface version, Semantic Versioning 2.0.0")
    provider: Optional[str] = Field(None, description="System or team that exposes the interface")
    consumers: List[str] = Field(default_factory=list, description="Systems or teams that consume it")
    style: Optional[Literal["rest", "event", "grpc", "file", "other"]] = Field(
        None, description="Interaction style: rest, event, grpc, file or other"
    )
    contract: Optional[str] = Field(
        None, description="OpenAPI 3.x or AsyncAPI 3.x file, relative to the draft and inside the project"
    )
    sla: Optional[SlaFields] = Field(None, description="Availability, latency and throughput targets")

    @field_validator("style", mode="before")
    @classmethod
    def _normalise_style(cls, value: Any) -> Any:
        return value.strip().lower() if isinstance(value, str) else value


def is_spanish(language: Any) -> bool:
    return str(language or "").lower().startswith("es")


def _project_root(draft_path: Path, root: Optional[Path]) -> Path:
    if root is not None:
        return Path(root).resolve()
    from docforge.project import find_project_root

    draft_dir = Path(draft_path).resolve().parent
    return Path(find_project_root(draft_dir) or draft_dir).resolve()


def resolve_contract(
    contract: Optional[str], draft_path: Path, root: Optional[Path]
) -> Tuple[Optional[Path], Path]:
    """Resolve a declared contract; return ``(path, project_root)``.

    The path is resolved even when it leaves the project so the check can say
    which of the two rules failed.
    """
    project = _project_root(draft_path, root)
    if not contract:
        return None, project
    candidate = Path(str(contract))
    path = candidate if candidate.is_absolute() else Path(draft_path).resolve().parent / candidate
    return path.resolve(), project


def _contract_kind(contract: Any) -> Optional[str]:
    """``openapi`` or ``asyncapi`` when the mapping is version 3.x, else None."""
    if not isinstance(contract, Mapping):
        return None
    for key, kind in (("openapi", "openapi"), ("asyncapi", "asyncapi")):
        value = contract.get(key)
        if value is not None and str(value).strip().startswith("3."):
            return kind
    return None


def load_contract(path: Path) -> Tuple[Optional[str], Any]:
    """Read a contract file; return its kind and parsed content (None on failure)."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
        data = yaml.safe_load(text)
    except (OSError, UnicodeError, yaml.YAMLError):
        return None, None
    return _contract_kind(data), data


def _cell(value: Any) -> str:
    text = " ".join(str(value if value is not None else "").split())
    text = text.replace("|", "\\|")
    return text or "—"


def _ref_name(reference: Any) -> Optional[str]:
    if isinstance(reference, Mapping):
        reference = reference.get("$ref")
    if not isinstance(reference, str):
        return None
    return reference.rstrip("/").split("/")[-1] or None


def _openapi_rows(data: Mapping[str, Any]) -> List[Tuple[str, str, str, str, str]]:
    rows: List[Tuple[str, str, str, str, str]] = []
    paths = data.get("paths")
    if not isinstance(paths, Mapping):
        return rows
    for path, item in paths.items():
        if not isinstance(item, Mapping):
            continue
        for method, operation in item.items():
            name = str(method).lower()
            if name not in _HTTP_METHODS:
                continue
            operation = operation if isinstance(operation, Mapping) else {}
            summary = operation.get("summary") or operation.get("operationId") or ""
            responses = operation.get("responses")
            codes = [str(code) for code in responses] if isinstance(responses, Mapping) else []
            success = ", ".join(sorted(code for code in codes if code.startswith("2")))
            errors = ", ".join(sorted(code for code in codes if code.startswith(("4", "5"))))
            rows.append((name.upper(), str(path), str(summary), success, errors))
    return rows


def _channel_label(data: Mapping[str, Any], channel: Any) -> str:
    name = _ref_name(channel)
    channels = data.get("channels")
    definition = channels.get(name) if isinstance(channels, Mapping) and name else None
    if isinstance(definition, Mapping):
        address = definition.get("address") or definition.get("name")
        if address:
            return str(address)
    if isinstance(channel, Mapping):
        address = channel.get("address") or channel.get("name")
        if address:
            return str(address)
    return name or "—"


def _message_names(operation: Mapping[str, Any]) -> List[str]:
    messages = operation.get("messages")
    names: List[str] = []
    if isinstance(messages, list):
        for message in messages:
            if isinstance(message, Mapping) and not message.get("$ref"):
                label = message.get("name") or message.get("title")
                names.append(str(label) if label else "—")
            else:
                names.append(_ref_name(message) or "—")
    elif isinstance(messages, Mapping):
        for key, message in messages.items():
            label = message.get("name") if isinstance(message, Mapping) else None
            names.append(str(label or key))
    return names


def _asyncapi_rows(data: Mapping[str, Any]) -> List[Tuple[str, str, str]]:
    rows: List[Tuple[str, str, str]] = []
    operations = data.get("operations")
    if not isinstance(operations, Mapping):
        return rows
    for operation_id, operation in operations.items():
        operation = operation if isinstance(operation, Mapping) else {}
        action = str(operation.get("action") or "").strip()
        label = f"{action} {operation_id}".strip()
        channel = _channel_label(data, operation.get("channel"))
        messages = _message_names(operation)
        if not messages:
            rows.append((channel, label, "—"))
        for message in messages:
            rows.append((channel, label, message))
    return rows


def _note(language: Any, spanish: str, english: str) -> str:
    return f"_{spanish if is_spanish(language) else english}_"


def build_interface_operations_table(
    frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """The Markdown table a contract declares, or a localized note when there is none."""
    language = getattr(frontmatter, "language", None)
    contract = getattr(frontmatter, "contract", None)
    if not contract:
        return _note(
            language,
            "No se ha aportado un contrato legible por máquina; enumere aquí las operaciones.",
            "No machine-readable contract was supplied; list the operations here.",
        )
    path, project = resolve_contract(contract, Path(draft_path), root)
    if path is None or not path.is_file() or not path.is_relative_to(project):
        return _note(
            language,
            "No se ha podido leer el contrato declarado; revise la ruta en el frontmatter.",
            "The declared contract could not be read; check its path in the frontmatter.",
        )
    kind, data = load_contract(path)
    if kind is None or not isinstance(data, Mapping):
        return _note(
            language,
            "El contrato declarado no es OpenAPI 3.x ni AsyncAPI 3.x.",
            "The declared contract is neither OpenAPI 3.x nor AsyncAPI 3.x.",
        )

    spanish = is_spanish(language)
    if kind == "openapi":
        rows = _openapi_rows(data)
        headers = (
            ["Método", "Ruta", "Resumen", "Éxito", "Errores"]
            if spanish
            else ["Method", "Path", "Summary", "Success", "Errors"]
        )
        caption = (
            "Operaciones de la interfaz {#tbl-operations}"
            if spanish
            else "Interface operations {#tbl-operations}"
        )
        empty = (
            "El contrato no declara operaciones.",
            "The contract declares no operations.",
        )
    else:
        rows = _asyncapi_rows(data)  # type: ignore[assignment]  # three columns, as its headers
        headers = (
            ["Canal", "Operación", "Mensaje"]
            if spanish
            else ["Channel", "Operation", "Message"]
        )
        caption = (
            "Mensajes de la interfaz {#tbl-messages}"
            if spanish
            else "Interface messages {#tbl-messages}"
        )
        empty = (
            "El contrato no declara operaciones.",
            "The contract declares no operations.",
        )

    if not rows:
        return _note(language, *empty)

    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(":---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_cell(value) for value in row) + " |")
    lines.append("")
    lines.append(f": {caption}")
    return "\n".join(lines)


def expand_interface_operations(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- interface-operations -->`` with the contract's operations."""
    if getattr(frontmatter, "doc_type", "") != "interface-spec":
        return markdown
    if OPERATIONS_MARKER not in markdown:
        return markdown
    try:
        table = build_interface_operations_table(frontmatter, Path(draft_path), root)
    except Exception:  # A generated table must never break the build.
        table = _note(
            getattr(frontmatter, "language", None),
            "No se ha podido generar la tabla de operaciones.",
            "The operations table could not be generated.",
        )
    return markdown.replace(OPERATIONS_MARKER, table)


def check_interface_spec(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate interface-spec rules: version, contract and SLA."""
    fm = ir.frontmatter
    source = Path(ir.source_file) if getattr(ir, "source_file", None) else Path("draft.md")

    version = str(getattr(fm, "version", "") or "")
    if not _SEMVER.fullmatch(version):
        report.issues.append(
            ValidationIssue(
                level="error",
                rule="interface_version_invalid",
                message=f"Interface version '{version}' is not Semantic Versioning 2.0.0 (MAJOR.MINOR.PATCH)",
            )
        )
        report.is_valid = False

    contract = getattr(fm, "contract", None)
    if contract:
        path, project = resolve_contract(contract, source, root)
        if path is None or not path.is_file():
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="interface_contract_missing",
                    message=f"Contract file '{contract}' does not exist",
                )
            )
            report.is_valid = False
        elif not path.is_relative_to(project):
            report.issues.append(
                ValidationIssue(
                    level="error",
                    rule="interface_contract_missing",
                    message=f"Contract file '{contract}' is outside the project root {project}",
                )
            )
            report.is_valid = False
        else:
            kind, _ = load_contract(path)
            if kind is None:
                report.issues.append(
                    ValidationIssue(
                        level="error",
                        rule="interface_contract_invalid",
                        message=f"Contract '{contract}' is neither OpenAPI 3.x nor AsyncAPI 3.x",
                    )
                )
                report.is_valid = False

    if getattr(fm, "sla", None) is None:
        report.issues.append(
            ValidationIssue(
                level="warning",
                rule="interface_sla_missing",
                message="No service levels are declared; add availability, latency and throughput under 'sla'",
            )
        )
