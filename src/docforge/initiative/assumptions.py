"""Read and render the assumptions register."""

from __future__ import annotations

from collections import Counter
import html

from docforge.initiative.models import Initiative

STATUS_ORDER = ("assumed", "confirmed", "corrected", "retired")

# Percentages of the text width. Statement and Correction are the wide columns;
# ID, Status, Owner and Date stay short enough for one line at 9 pt.
COLUMN_WIDTHS = (6.0, 29.0, 9.0, 12.0, 10.5, 23.0, 10.5)

_LABELS = {
    "en": {
        "title": "Assumptions register",
        "empty": "No assumptions are recorded for this package.",
        "headers": [
            "ID",
            "Statement",
            "Status",
            "Owner",
            "Date",
            "Correction",
            "Affects",
        ],
        "source": "Source",
        "assumption": "assumption",
        "assumptions": "assumptions",
        "statuses": {
            "assumed": "Assumed",
            "confirmed": "Confirmed",
            "corrected": "Corrected",
            "retired": "Retired",
        },
    },
    "es": {
        "title": "Registro de supuestos",
        "empty": "No hay supuestos registrados para este paquete.",
        "headers": [
            "ID",
            "Enunciado",
            "Estado",
            "Responsable",
            "Fecha",
            "Corrección",
            "Afecta a",
        ],
        "source": "Fuente",
        "assumption": "supuesto",
        "assumptions": "supuestos",
        "statuses": {
            "assumed": "Supuesto",
            "confirmed": "Confirmado",
            "corrected": "Corregido",
            "retired": "Retirado",
        },
    },
}


def labels(language: str) -> dict:
    return _LABELS.get(language, _LABELS["en"])


def _html(value: object) -> str:
    return html.escape(str(value or "")).replace("\n", "<br>").strip()


def _summary(assumptions: list, text: dict) -> str:
    if not assumptions:
        return text["empty"]
    counts = Counter(item.status for item in assumptions)
    unit = text["assumption"] if len(assumptions) == 1 else text["assumptions"]
    parts = [
        f"{counts[status]} {text['statuses'][status].lower()}"
        for status in STATUS_ORDER
        if counts[status]
    ]
    return f"{len(assumptions)} {unit}: " + ", ".join(parts)


def render_assumptions_markdown(initiative: Initiative) -> str:
    """A short generic-pack document for the register, in the package language."""
    language = initiative.language
    text = labels(language)
    lines = [
        "---",
        f'title: "{text["title"]}"',
        f'subtitle: "{_html(initiative.title)} v{initiative.version}"',
        "doc_type: generic",
        f"language: {language}",
        f"date: {initiative.date}",
        f'author: "{_html(initiative.owner)}"',
        "---",
        "",
        _summary(initiative.assumptions, text),
        "",
    ]
    if not initiative.assumptions:
        return "\n".join(lines)

    lines.append('<table style="table-layout: fixed; width: 100%">')
    lines.append("<colgroup>")
    for width in COLUMN_WIDTHS:
        lines.append(f'<col style="width: {width}%">')
    lines.append("</colgroup>")
    lines.append("<thead><tr>")
    for header in text["headers"]:
        lines.append(f"<th>{_html(header)}</th>")
    lines.append("</tr></thead>")
    lines.append("<tbody>")
    for item in initiative.assumptions:
        owner = _html(item.owner)
        if item.source:
            owner += f"<br>{_html(text['source'])}: {_html(item.source)}"
        cells = (
            _html(item.id),
            _html(item.statement),
            _html(text["statuses"].get(item.status, item.status)),
            owner,
            _html(item.date),
            _html(item.correction),
            _html(", ".join(item.affects)),
        )
        lines.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    lines.append("</tbody>")
    lines.append("</table>")
    lines.append("")
    return "\n".join(lines)
