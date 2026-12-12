"""Gap analysis, doc type ``gap-analysis``.

The type follows the gap analysis technique of the TOGAF Standard (The Open
Group, 10th edition, *ADM Techniques*, "Gap Analysis"; chapter 27 of TOGAF 9):

- the gap matrix lists the Baseline Architecture building blocks down the side,
  with a final row "New", and the Target Architecture building blocks across the
  top, with a final column "Eliminated";
- a block in both architectures is marked "Included";
- a baseline block missing from the target is placed in the "Eliminated" column
  and marked either as correctly eliminated or as an accidental omission to be
  reinstated;
- a target block missing from the baseline is placed in the "New" row as a gap to
  be filled by developing or procuring it;
- anything under "Eliminated" or "New" is a gap.

The consolidated table follows the Phase E "Consolidated Gaps, Solutions, and
Dependencies Matrix" (columns: number, architecture, gap, potential solutions,
dependencies). The business-domain gap categories (people, process, tools,
information, measurement, financial, facilities) are TOGAF's own list.

Rows live in ``data.blocks``: ``id``, ``name``, ``domain`` (business, data,
application or technology), ``baseline`` and ``target`` (yes or no),
``resolution`` (eliminate or reinstate for a baseline-only block, develop or
procure for a target-only block), ``category``, ``solution``, ``depends_on``,
``work_package`` and ``notes``. One matrix is built per domain, so each stays
narrow enough for a page.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

DOMAINS = ("business", "data", "application", "technology")
DOMAIN_LABELS = {
    "business": ("Business", "Negocio"),
    "data": ("Data", "Datos"),
    "application": ("Application", "Aplicaciones"),
    "technology": ("Technology", "Tecnología"),
}
DOMAIN_ALIASES = {
    "negocio": "business",
    "datos": "data",
    "information": "data",
    "aplicacion": "application",
    "aplicaciones": "application",
    "applications": "application",
    "tecnologia": "technology",
    "infrastructure": "technology",
}
ELIMINATED_RESOLUTIONS = ("eliminate", "reinstate")
NEW_RESOLUTIONS = ("develop", "procure")
RESOLUTION_ALIASES = {
    "eliminated": "eliminate",
    "retire": "eliminate",
    "eliminar": "eliminate",
    "omission": "reinstate",
    "omitted": "reinstate",
    "reinstated": "reinstate",
    "restablecer": "reinstate",
    "build": "develop",
    "desarrollar": "develop",
    "buy": "procure",
    "adquirir": "procure",
}
# TOGAF's potential sources of business-domain gaps.
CATEGORIES = ("people", "process", "tools", "information", "measurement", "financial", "facilities")
CATEGORY_LABELS = {
    "people": ("People", "Personas"),
    "process": ("Process", "Procesos"),
    "tools": ("Tools", "Herramientas"),
    "information": ("Information", "Información"),
    "measurement": ("Measurement", "Medición"),
    "financial": ("Financial", "Financiero"),
    "facilities": ("Facilities", "Instalaciones"),
}
WIDE_MATRIX = 6

SUMMARY_MARKER = "<!-- gap-summary -->"
MATRIX_MARKER = "<!-- gap-matrix -->"
CONSOLIDATED_MARKER = "<!-- gap-consolidated -->"
MARKERS = (SUMMARY_MARKER, MATRIX_MARKER, CONSOLIDATED_MARKER)
SOURCES = ("blocks",)


class GapAnalysisFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the gap-analysis doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("scope", "Alcance", "Scope", None),
        ("baseline_date", "Fecha de la línea base", "Baseline date", None),
        ("target_date", "Fecha objetivo", "Target date", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    scope: Optional[str] = Field(None, description="Enterprise, segment or capability the analysis covers")
    baseline_date: Optional[str] = Field(None, description="Date the Baseline Architecture describes")
    target_date: Optional[str] = Field(None, description="Date the Target Architecture should be reached")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Architect accountable for the analysis")


def normalize_domain(value: Any) -> Optional[str]:
    word = t.key(value)
    word = DOMAIN_ALIASES.get(word, word)
    return word if word in DOMAINS else None


def normalize_resolution(value: Any) -> Optional[str]:
    word = t.key(value)
    word = RESOLUTION_ALIASES.get(word, word)
    return word if word in ELIMINATED_RESOLUTIONS + NEW_RESOLUTIONS else None


def normalize_category(value: Any) -> Optional[str]:
    word = t.key(value)
    return word if word in CATEGORIES else None


def change(row: Dict[str, Any]) -> Optional[str]:
    """included, eliminated or new, from the baseline and target flags."""
    baseline = bool(t.boolean(row.get("baseline")))
    target = bool(t.boolean(row.get("target")))
    if baseline and target:
        return "included"
    if baseline:
        return "eliminated"
    if target:
        return "new"
    return None


def _labels(language: str) -> Dict[str, str]:
    if t.spanish(language):
        return {
            "included": "Incluido",
            "eliminated": "Eliminado",
            "new": "Nuevo",
            "eliminate": "Eliminado correctamente",
            "reinstate": "Omisión: restablecer",
            "develop": "Desarrollar",
            "procure": "Adquirir",
            "open": "Sin resolver",
            "baseline": "Línea base",
            "target": "Objetivo",
        }
    return {
        "included": "Included",
        "eliminated": "Eliminated",
        "new": "New",
        "eliminate": "Correctly eliminated",
        "reinstate": "Omission: reinstate",
        "develop": "Develop",
        "procure": "Procure",
        "open": "Unresolved",
        "baseline": "Baseline",
        "target": "Target",
    }


def _domain_label(domain: str, language: str) -> str:
    labels = DOMAIN_LABELS[domain]
    return labels[1] if t.spanish(language) else labels[0]


def _by_domain(rows: Sequence[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for domain in DOMAINS:
        members = [row for row in rows if normalize_domain(row.get("domain")) == domain and change(row)]
        if members:
            grouped[domain] = members
    return grouped


def _resolution_text(row: Dict[str, Any], labels: Dict[str, str]) -> str:
    resolution = normalize_resolution(row.get("resolution"))
    return labels.get(resolution or "", labels["open"])


def build_summary(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Counts per domain: included, eliminated and new building blocks."""
    labels = _labels(language)
    body = []
    totals = [0, 0, 0]
    for domain, members in _by_domain(rows).items():
        counts = [sum(1 for row in members if change(row) == kind) for kind in ("included", "eliminated", "new")]
        totals = [a + b for a, b in zip(totals, counts, strict=False)]
        body.append([_domain_label(domain, language)] + [str(count) for count in counts] + [str(counts[1] + counts[2])])
    body.append(
        [f"**{t.pick(language, 'Total', 'Total')}**"]
        + [f"**{count}**" for count in totals]
        + [f"**{totals[1] + totals[2]}**"]
    )
    headers = [
        t.pick(language, "Architecture domain", "Dominio de arquitectura"),
        labels["included"],
        labels["eliminated"],
        labels["new"],
        t.pick(language, "Gaps", "Brechas"),
    ]
    return t.table(
        headers,
        body,
        t.pick(language, "Gap summary by architecture domain", "Resumen de brechas por dominio de arquitectura"),
        "tbl-gap-summary",
        aligns=["left", "right", "right", "right", "right"],
    )


def build_matrices(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """One TOGAF gap matrix per domain: baseline rows plus New, target columns plus Eliminated."""
    labels = _labels(language)
    parts: List[str] = []
    for domain, members in _by_domain(rows).items():
        baseline = [row for row in members if change(row) in ("included", "eliminated")]
        target = [row for row in members if change(row) in ("included", "new")]
        headers = [f"{labels['baseline']} ↓ / {labels['target']} →"]
        headers += [t.text(row.get("name")) or t.text(row.get("id")) for row in target]
        headers.append(labels["eliminated"])
        body: List[List[str]] = []
        for row in baseline:
            cells = [f"**{t.text(row.get('name')) or t.text(row.get('id'))}**"]
            for column in target:
                cells.append(labels["included"] if t.text(column.get("id")) == t.text(row.get("id")) else "")
            cells.append(_resolution_text(row, labels) if change(row) == "eliminated" else "")
            body.append(cells)
        new_row = [f"**{labels['new']}**"]
        for column in target:
            new_row.append(_resolution_text(column, labels) if change(column) == "new" else "")
        new_row.append("")
        body.append(new_row)
        domain_name = _domain_label(domain, language)
        parts.append(
            t.table(
                headers,
                body,
                t.pick(language, f"Gap matrix: {domain_name} Architecture", f"Matriz de brechas: arquitectura de {domain_name.lower()}"),
                f"tbl-gap-matrix-{domain}",
                blank=" ",
            )
        )
    return "\n\n".join(parts)


def _gaps(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ordered: List[Dict[str, Any]] = []
    for members in _by_domain(rows).values():
        ordered.extend(row for row in members if change(row) in ("eliminated", "new"))
    return ordered


def build_consolidated(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """The Phase E consolidated gaps, solutions and dependencies matrix."""
    labels = _labels(language)
    gaps = _gaps(rows)
    if not gaps:
        return t.note(
            language,
            "No gaps: every baseline building block is carried into the target.",
            "Sin brechas: todos los bloques de la línea base pasan a la arquitectura objetivo.",
        )
    names = {t.text(row.get("id")): t.text(row.get("name")) or t.text(row.get("id")) for row in rows}
    body = []
    for number, row in enumerate(gaps, start=1):
        kind = change(row) or ""
        category = normalize_category(row.get("category"))
        gap = f"{labels[kind]}: {t.text(row.get('name')) or t.text(row.get('id'))}"
        if category:
            gap += f" ({CATEGORY_LABELS[category][1 if t.spanish(language) else 0].lower()})"
        solution = t.text(row.get("solution"))
        resolution = normalize_resolution(row.get("resolution"))
        if resolution:
            solution = f"{labels[resolution]}. {solution}" if solution else labels[resolution]
        package = t.text(row.get("work_package"))
        if package:
            solution = f"{solution} ({t.pick(language, 'work package', 'paquete de trabajo')} {package})".strip()
        dependencies = ", ".join(names.get(item, item) for item in t.items(row.get("depends_on")))
        body.append(
            [
                str(number),
                _domain_label(normalize_domain(row.get("domain")) or "business", language),
                gap,
                solution,
                dependencies,
            ]
        )
    return t.table(
        [
            t.pick(language, "No.", "N.º"),
            t.pick(language, "Architecture", "Arquitectura"),
            t.pick(language, "Gap", "Brecha"),
            t.pick(language, "Potential solutions", "Soluciones posibles"),
            t.pick(language, "Dependencies", "Dependencias"),
        ],
        body,
        t.pick(
            language,
            "Consolidated gaps, solutions and dependencies",
            "Brechas, soluciones y dependencias consolidadas",
        ),
        "tbl-gap-consolidated",
    )


def _build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
    rows = loaded.get("blocks") or []
    if not rows:
        empty = t.note(
            language,
            "No building blocks declared: add `data.blocks` with id, name, domain, baseline and target.",
            "No se han declarado bloques: añade `data.blocks` con id, name, domain, baseline y target.",
        )
        return {marker: empty for marker in MARKERS}
    return {
        SUMMARY_MARKER: build_summary(rows, language),
        MATRIX_MARKER: build_matrices(rows, language),
        CONSOLIDATED_MARKER: build_consolidated(rows, language),
    }


def expand_gap_analysis(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the gap-analysis markers with the tables built from the data."""
    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="gap-analysis",
        markers=MARKERS,
        build=_build,
        sources=SOURCES,
    )


def check_gap_analysis(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the building blocks and the resolution of every gap."""
    from docforge.data import DataError

    say = t.Reporter(report)
    try:
        rows = t.load_rows(ir.frontmatter, ir.source_file, root, "blocks") or []
    except DataError as error:
        say.error("gap_data", str(error))
        return

    for row in rows:
        if not t.text(row.get("id")):
            say.error("gap_block_id_missing", f"A building block row has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in rows):
        say.error("gap_block_duplicate", f"Building block id '{identifier}' is declared more than once")
    known = {t.text(row.get("id")) for row in rows if t.text(row.get("id"))}

    per_domain: Dict[str, int] = {}
    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        raw_domain = t.text(row.get("domain"))
        domain = normalize_domain(raw_domain)
        if domain is None:
            say.error(
                "gap_domain_invalid",
                f"Building block {identifier} has domain '{raw_domain}'; use {', '.join(DOMAINS)}",
            )
        for flag in ("baseline", "target"):
            raw = t.text(row.get(flag))
            if raw and t.boolean(raw) is None:
                say.error("gap_flag_invalid", f"Building block {identifier} has {flag} '{raw}'; use yes or no")
        kind = change(row)
        if kind is None:
            say.error(
                "gap_block_absent",
                f"Building block {identifier} is in neither the baseline nor the target; mark one of them",
            )
            continue
        if domain and kind in ("included", "new"):
            per_domain[domain] = per_domain.get(domain, 0) + 1
        raw_resolution = t.text(row.get("resolution"))
        resolution = normalize_resolution(raw_resolution)
        if raw_resolution and resolution is None:
            say.error(
                "gap_resolution_invalid",
                f"Building block {identifier} has resolution '{raw_resolution}'; use eliminate or reinstate "
                "for an eliminated block and develop or procure for a new one",
            )
            continue
        if kind == "eliminated":
            if resolution is None:
                say.error(
                    "gap_elimination_unresolved",
                    f"Building block {identifier} is eliminated without a resolution; TOGAF asks whether it "
                    "was correctly eliminated (eliminate) or accidentally left out (reinstate)",
                )
            elif resolution in NEW_RESOLUTIONS:
                say.error(
                    "gap_resolution_invalid",
                    f"Building block {identifier} is eliminated, so its resolution is eliminate or reinstate, "
                    f"not {resolution}",
                )
            elif resolution == "reinstate":
                say.warning(
                    "gap_accidental_omission",
                    f"Building block {identifier} was left out of the target by accident; reinstate it in "
                    "the Target Architecture",
                )
        elif kind == "new":
            if resolution is None:
                say.error(
                    "gap_new_unresolved",
                    f"Building block {identifier} is new without a resolution; say whether it is developed "
                    "or procured",
                )
            elif resolution in ELIMINATED_RESOLUTIONS:
                say.error(
                    "gap_resolution_invalid",
                    f"Building block {identifier} is new, so its resolution is develop or procure, not {resolution}",
                )
        elif raw_resolution:
            say.warning(
                "gap_resolution_unused",
                f"Building block {identifier} is included in both architectures, so it is not a gap and "
                "needs no resolution",
            )
        if kind in ("eliminated", "new") and not t.text(row.get("solution")):
            say.warning(
                "gap_solution_missing",
                f"Gap {identifier} has no potential solution for the consolidated gaps matrix",
            )
        raw_category = t.text(row.get("category"))
        if raw_category and normalize_category(raw_category) is None:
            say.warning(
                "gap_category_unknown",
                f"Building block {identifier} has category '{raw_category}', which is not one of TOGAF's "
                f"sources of gaps ({', '.join(CATEGORIES)})",
            )
        for dependency in t.items(row.get("depends_on")):
            if dependency not in known:
                say.error(
                    "gap_dependency_unknown",
                    f"Building block {identifier} depends on '{dependency}', which is not a declared block",
                )
            elif dependency == identifier:
                say.error("gap_dependency_self", f"Building block {identifier} depends on itself")
    for domain, count in per_domain.items():
        if count > WIDE_MATRIX:
            say.warning(
                "gap_matrix_wide",
                f"The {domain} gap matrix has {count} target columns; more than {WIDE_MATRIX} do not fit a "
                "page, so split the domain into two analyses or group blocks",
            )
