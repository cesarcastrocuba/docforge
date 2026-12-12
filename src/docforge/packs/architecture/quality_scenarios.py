"""Quality attribute scenarios, doc type ``quality-scenarios``.

The type records the quality requirements of a system as testable scenarios and
ranks them in a utility tree:

- the six parts of a quality attribute scenario (source, stimulus, artifact,
  environment, response and response measure) come from Len Bass, Paul Clements
  and Rick Kazman, *Software Architecture in Practice*, 4th edition (2021),
  chapter 3;
- the utility tree, with its (importance, difficulty) rating of high, medium or
  low, comes from the SEI Architecture Tradeoff Analysis Method (Kazman, Klein and
  Clements, *ATAM: Method for Architecture Evaluation*, CMU/SEI-2000-TR-004) and
  is elicited in a Quality Attribute Workshop (Barbacci et al., CMU/SEI-2003-TR-016);
- the quality characteristics at the root of the tree are those of ISO/IEC
  25010:2023;
- a fitness function is the automated check that keeps a scenario true as the
  system evolves (Ford, Parsons, Kua and Sadalage, *Building Evolutionary
  Architectures*, 2nd edition, 2022, chapter 2).

Rows live in ``data.scenarios``: ``id``, ``attribute``, ``refinement``,
``source``, ``stimulus``, ``artifact``, ``environment``, ``response``,
``measure``, ``importance``, ``difficulty``, ``fitness`` and ``automated``.
The markers ``<!-- utility-tree -->``, ``<!-- scenario-catalog -->`` and
``<!-- fitness-functions -->`` become tables.

Ordering the tree by the rating (H,H first) is DocForge's choice; ATAM only asks
that the high-priority scenarios are analysed first.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

# ISO/IEC 25010:2023 product quality characteristics.
ATTRIBUTES = (
    "functional-suitability",
    "performance-efficiency",
    "compatibility",
    "interaction-capability",
    "reliability",
    "security",
    "maintainability",
    "flexibility",
    "safety",
)
ATTRIBUTE_LABELS = {
    "functional-suitability": ("Functional suitability", "Adecuación funcional"),
    "performance-efficiency": ("Performance efficiency", "Eficiencia de desempeño"),
    "compatibility": ("Compatibility", "Compatibilidad"),
    "interaction-capability": ("Interaction capability", "Capacidad de interacción"),
    "reliability": ("Reliability", "Fiabilidad"),
    "security": ("Security", "Seguridad"),
    "maintainability": ("Maintainability", "Mantenibilidad"),
    "flexibility": ("Flexibility", "Flexibilidad"),
    "safety": ("Safety", "Protección"),
}
# Names from ISO/IEC 25010:2011 and common synonyms, mapped to the 2023 model.
ATTRIBUTE_ALIASES = {
    "performance": "performance-efficiency",
    "efficiency": "performance-efficiency",
    "usability": "interaction-capability",
    "portability": "flexibility",
    "availability": "reliability",
    "modifiability": "maintainability",
    "testability": "maintainability",
    "interoperability": "compatibility",
    "scalability": "flexibility",
    "rendimiento": "performance-efficiency",
    "disponibilidad": "reliability",
    "seguridad": "security",
    "mantenibilidad": "maintainability",
    "usabilidad": "interaction-capability",
    "fiabilidad": "reliability",
}
RATINGS = ("h", "m", "l")
RATING_ALIASES = {"high": "h", "medium": "m", "low": "l", "alta": "h", "alto": "h", "media": "m", "medio": "m", "baja": "l", "bajo": "l"}
PARTS = ("source", "stimulus", "artifact", "environment", "response", "measure")
PART_LABELS = {
    "source": ("Source", "Fuente"),
    "stimulus": ("Stimulus", "Estímulo"),
    "artifact": ("Artifact", "Artefacto"),
    "environment": ("Environment", "Entorno"),
    "response": ("Response", "Respuesta"),
    "measure": ("Response measure", "Medida de respuesta"),
}

TREE_MARKER = "<!-- utility-tree -->"
CATALOG_MARKER = "<!-- scenario-catalog -->"
FITNESS_MARKER = "<!-- fitness-functions -->"
MARKERS = (TREE_MARKER, CATALOG_MARKER, FITNESS_MARKER)
SOURCES = ("scenarios",)


class QualityScenariosFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the quality-scenarios doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: str = Field(..., description="System whose quality requirements the scenarios state")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or baselined")
    owner: Optional[str] = Field(None, description="Architect accountable for the scenarios")


def normalize_attribute(value: Any) -> Optional[str]:
    word = t.key(value)
    word = ATTRIBUTE_ALIASES.get(word, word)
    return word if word in ATTRIBUTES else None


def normalize_rating(value: Any) -> Optional[str]:
    word = t.key(value)
    word = RATING_ALIASES.get(word, word)
    return word if word in RATINGS else None


def _attribute_label(row: Dict[str, Any], language: str) -> str:
    attribute = normalize_attribute(row.get("attribute"))
    if attribute is None:
        return t.text(row.get("attribute"))
    labels = ATTRIBUTE_LABELS[attribute]
    return labels[1] if t.spanish(language) else labels[0]


def _rating(row: Dict[str, Any], language: str) -> str:
    importance = normalize_rating(row.get("importance"))
    difficulty = normalize_rating(row.get("difficulty"))
    if importance is None or difficulty is None:
        return "—"
    if t.spanish(language):
        mapping = {"h": "A", "m": "M", "l": "B"}
        return f"({mapping[importance]},{mapping[difficulty]})"
    return f"({importance.upper()},{difficulty.upper()})"


def _priority(row: Dict[str, Any]) -> Tuple[int, int]:
    rank = {"h": 0, "m": 1, "l": 2}
    return (
        rank.get(normalize_rating(row.get("importance")) or "", 3),
        rank.get(normalize_rating(row.get("difficulty")) or "", 3),
    )


def _tree_order(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """By ISO 25010 characteristic, then refinement, then rating, then id."""
    def attribute_rank(row: Dict[str, Any]) -> int:
        attribute = normalize_attribute(row.get("attribute"))
        return ATTRIBUTES.index(attribute) if attribute else len(ATTRIBUTES)

    return sorted(
        rows,
        key=lambda row: (
            attribute_rank(row),
            t.key(row.get("attribute")),
            t.key(row.get("refinement")),
            _priority(row),
            t.key(row.get("id")),
        ),
    )


def _summary(row: Dict[str, Any]) -> str:
    """The tree entry: stimulus, response and measure, joined by arrows."""
    parts = [t.text(row.get("stimulus")), t.text(row.get("response")), t.text(row.get("measure"))]
    return " → ".join(part for part in parts if part)


def build_utility_tree(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """The utility tree as a table: attribute, refinement, scenario and rating."""
    headers = (
        ["Atributo", "Refinamiento", "ID", "Escenario", "Valoración"]
        if t.spanish(language)
        else ["Attribute", "Refinement", "ID", "Scenario", "Rating"]
    )
    body = []
    previous: tuple[str | None, str | None] = (None, None)
    for row in _tree_order(rows):
        attribute = _attribute_label(row, language)
        refinement = t.text(row.get("refinement"))
        # The tree shows each branch once, as the ATAM utility tree is drawn.
        shown_attribute = attribute if attribute != previous[0] else ""
        shown_refinement = refinement if (attribute, refinement) != previous else ""
        previous = (attribute, refinement)
        body.append(
            [
                f"**{shown_attribute}**" if shown_attribute else "",
                shown_refinement,
                t.text(row.get("id")),
                _summary(row),
                _rating(row, language),
            ]
        )
    caption = t.pick(
        language,
        "Utility tree (importance, difficulty)",
        "Árbol de utilidad (importancia, dificultad)",
    )
    # A branch shown once leaves its later cells empty on purpose, not missing.
    return t.table(headers, body, caption, "tbl-utility-tree", blank=" ")


def build_scenario_catalog(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Two tables per scenario set: the stimulus side and the response side.

    The six parts in one table would give Word nine narrow columns; splitting at
    the artifact keeps each table at four or five columns.
    """
    ordered = sorted(rows, key=lambda row: (_priority(row), t.key(row.get("id"))))
    spanish = t.spanish(language)
    labels = {part: (PART_LABELS[part][1] if spanish else PART_LABELS[part][0]) for part in PARTS}
    stimulus = t.table(
        ["ID", labels["source"], labels["stimulus"], labels["artifact"], labels["environment"]],
        [
            [t.text(row.get("id"))] + [t.text(row.get(part)) for part in ("source", "stimulus", "artifact", "environment")]
            for row in ordered
        ],
        t.pick(language, "Scenarios: source, stimulus, artifact and environment", "Escenarios: fuente, estímulo, artefacto y entorno"),
        "tbl-scenario-stimulus",
    )
    response = t.table(
        ["ID", labels["response"], labels["measure"], t.pick(language, "Rating", "Valoración")],
        [
            [t.text(row.get("id")), t.text(row.get("response")), t.text(row.get("measure")), _rating(row, language)]
            for row in ordered
        ],
        t.pick(language, "Scenarios: response and response measure", "Escenarios: respuesta y medida de respuesta"),
        "tbl-scenario-response",
    )
    return stimulus + "\n\n" + response


def build_fitness_functions(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Every scenario with a fitness function, and whether it runs automatically."""
    with_fitness = [row for row in rows if t.text(row.get("fitness"))]
    if not with_fitness:
        return t.note(
            language,
            "No fitness functions declared yet: add a `fitness` column to the scenarios.",
            "Aún no se han declarado funciones de aptitud: añade la columna `fitness` a los escenarios.",
        )
    spanish = t.spanish(language)
    yes, no = ("Sí", "No") if spanish else ("Yes", "No")
    ordered = sorted(with_fitness, key=lambda row: (_priority(row), t.key(row.get("id"))))
    return t.table(
        ["ID", "Función de aptitud", "Automatizada", "Medida que protege"]
        if spanish
        else ["ID", "Fitness function", "Automated", "Measure it protects"],
        [
            [
                t.text(row.get("id")),
                t.text(row.get("fitness")),
                yes if t.boolean(row.get("automated")) else no,
                t.text(row.get("measure")),
            ]
            for row in ordered
        ],
        t.pick(language, "Fitness functions", "Funciones de aptitud"),
        "tbl-fitness-functions",
    )


def _build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
    rows = loaded.get("scenarios") or []
    if not rows:
        empty = t.note(
            language,
            "No scenarios declared: add `data.scenarios` with id, attribute, refinement, the six "
            "scenario parts, importance and difficulty.",
            "No se han declarado escenarios: añade `data.scenarios` con id, attribute, refinement, "
            "las seis partes del escenario, importance y difficulty.",
        )
        return {marker: empty for marker in MARKERS}
    return {
        TREE_MARKER: build_utility_tree(rows, language),
        CATALOG_MARKER: build_scenario_catalog(rows, language),
        FITNESS_MARKER: build_fitness_functions(rows, language),
    }


def expand_quality_scenarios(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the quality-scenarios markers with the tables built from the data."""
    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="quality-scenarios",
        markers=MARKERS,
        build=_build,
        sources=SOURCES,
    )


_NUMBER = re.compile(r"\d")


def check_quality_scenarios(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the scenarios: parts, measures, attributes, ratings and fitness."""
    from docforge.data import DataError

    say = t.Reporter(report)
    try:
        rows = t.load_rows(ir.frontmatter, ir.source_file, root, "scenarios") or []
    except DataError as error:
        say.error("qas_data", str(error))
        return

    for row in rows:
        if not t.text(row.get("id")):
            say.error("qas_id_missing", f"A scenario row has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in rows):
        say.error("qas_duplicate", f"Scenario id '{identifier}' is declared more than once")

    attributes_seen = set()
    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        missing = [part for part in PARTS if not t.text(row.get(part))]
        if missing:
            say.error(
                "qas_part_missing",
                f"Scenario {identifier} is missing {', '.join(missing)}; a quality attribute "
                "scenario has all six parts",
            )
        measure = t.text(row.get("measure"))
        if measure and not _NUMBER.search(measure):
            say.warning(
                "qas_measure_unquantified",
                f"Scenario {identifier} has a response measure with no number ('{measure}'); "
                "state a value that a test can check",
            )
        raw_attribute = t.text(row.get("attribute"))
        attribute = normalize_attribute(raw_attribute)
        if not raw_attribute:
            say.error("qas_attribute_missing", f"Scenario {identifier} names no quality attribute")
        elif attribute is None:
            say.warning(
                "qas_attribute_unknown",
                f"Scenario {identifier} uses attribute '{raw_attribute}', which is not an ISO/IEC "
                f"25010:2023 characteristic ({', '.join(ATTRIBUTES)})",
            )
        else:
            attributes_seen.add(attribute)
        if not t.text(row.get("refinement")):
            say.warning(
                "qas_refinement_missing",
                f"Scenario {identifier} has no refinement; the utility tree groups scenarios under one",
            )
        for field in ("importance", "difficulty"):
            raw = t.text(row.get(field))
            if not raw:
                say.error("qas_rating_missing", f"Scenario {identifier} has no {field} rating (H, M or L)")
            elif normalize_rating(raw) is None:
                say.error(
                    "qas_rating_invalid", f"Scenario {identifier} has {field} '{raw}'; use H, M or L"
                )
        if (
            normalize_rating(row.get("importance")) == "h"
            and normalize_rating(row.get("difficulty")) == "h"
            and not t.text(row.get("fitness"))
        ):
            say.warning(
                "qas_high_untested",
                f"Scenario {identifier} is rated (H,H) but has no fitness function to keep it true",
            )
        automated = t.text(row.get("automated"))
        if automated and t.boolean(automated) is None:
            say.error(
                "qas_automated_invalid", f"Scenario {identifier} has automated '{automated}'; use yes or no"
            )
        if t.boolean(automated) and not t.text(row.get("fitness")):
            say.error(
                "qas_automated_without_fitness",
                f"Scenario {identifier} is marked automated but names no fitness function",
            )
    if rows and not any(
        normalize_rating(row.get("importance")) == "h" for row in rows
    ):
        say.warning(
            "qas_no_high_priority",
            "No scenario is rated high importance; the utility tree exists to say which ones drive the architecture",
        )
