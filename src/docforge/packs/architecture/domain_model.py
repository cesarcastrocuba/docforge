"""Domain model, doc type ``domain-model``.

The type records the strategic and tactical design of a domain as Domain-Driven
Design describes it: Eric Evans, *Domain-Driven Design: Tackling Complexity in the
Heart of Software* (2003), part IV for bounded contexts, the context map and its
relationship patterns, and part II for aggregates; Vaughn Vernon, *Implementing
Domain-Driven Design* (2013), chapters 2 and 3 for the core, supporting and generic
subdomain types. The relationship patterns are Evans's: partnership, shared kernel,
customer-supplier, conformist, anticorruption layer, open host service, published
language and separate ways. Big ball of mud is accepted to mark a legacy area.

Each bounded context can also be described with the Bounded Context Canvas of
the DDD Crew (version 5, https://github.com/ddd-crew/bounded-context-canvas): purpose, strategic classification (domain, business model and evolution),
domain roles, inbound and outbound communication, ubiquitous language, business
decisions, assumptions, verification metrics and open questions.

Four data files, all optional:

- ``data.contexts``: ``id``, ``name``, ``type`` (``core | supporting | generic``),
  ``team`` and ``responsibility``, plus the optional canvas columns ``purpose``,
  ``business_model``, ``evolution``, ``roles``, ``inbound``, ``outbound``,
  ``decisions``, ``assumptions``, ``metrics`` and ``questions``;
- ``data.relationships``: ``upstream``, ``downstream``, ``pattern`` (one or more,
  comma separated) and ``notes``;
- ``data.terms``: ``term``, ``context`` and ``definition`` (the ubiquitous language);
- ``data.aggregates``: ``id``, ``context``, ``name``, ``root``, ``invariants`` and
  ``events``.

The markers ``<!-- context-catalog -->``, ``<!-- context-relationships -->``,
``<!-- ubiquitous-language -->``, ``<!-- aggregate-catalog -->`` and
``<!-- context-canvas -->`` (one canvas per context) become tables,
and ``<!-- context-map -->`` becomes a ``context-map`` diagram block drawn from the
contexts and relationships.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.packs.architecture.cover import CoverField, CoverMetaMixin
from docforge.packs.architecture import tabular as t

CONTEXT_TYPES = ("core", "supporting", "generic")
CONTEXT_TYPE_LABELS = {
    "core": ("Core", "Núcleo"),
    "supporting": ("Supporting", "De soporte"),
    "generic": ("Generic", "Genérico"),
}

PATTERNS = (
    "partnership",
    "shared-kernel",
    "customer-supplier",
    "conformist",
    "anticorruption-layer",
    "open-host-service",
    "published-language",
    "separate-ways",
    "big-ball-of-mud",
)
PATTERN_ALIASES = {
    "p": "partnership",
    "sk": "shared-kernel",
    "cs": "customer-supplier",
    "c/s": "customer-supplier",
    "cf": "conformist",
    "acl": "anticorruption-layer",
    "anti-corruption-layer": "anticorruption-layer",
    "ohs": "open-host-service",
    "pl": "published-language",
    "sw": "separate-ways",
    "bbom": "big-ball-of-mud",
}
PATTERN_LABELS = {
    "partnership": ("Partnership", "Asociación"),
    "shared-kernel": ("Shared kernel", "Núcleo compartido"),
    "customer-supplier": ("Customer-supplier", "Cliente-proveedor"),
    "conformist": ("Conformist", "Conformista"),
    "anticorruption-layer": ("Anticorruption layer", "Capa anticorrupción"),
    "open-host-service": ("Open host service", "Servicio de host abierto"),
    "published-language": ("Published language", "Lenguaje publicado"),
    "separate-ways": ("Separate ways", "Caminos separados"),
    "big-ball-of-mud": ("Big ball of mud", "Gran bola de barro"),
}
# Patterns that describe the two sides together rather than an upstream and a downstream.
SYMMETRIC = ("partnership", "shared-kernel", "separate-ways")
# Patterns that only make sense on one side of the relationship.
UPSTREAM_ONLY = ("open-host-service", "published-language")
DOWNSTREAM_ONLY = ("conformist", "anticorruption-layer")

# Bounded Context Canvas v5: strategic classification values.
BUSINESS_MODELS = ("revenue", "engagement", "compliance")
BUSINESS_MODEL_ALIASES = {
    "revenue-generator": "revenue",
    "engagement-creator": "engagement",
    "compliance-enforcer": "compliance",
}
EVOLUTION_STAGES = ("genesis", "custom-built", "product", "commodity")
BUSINESS_MODEL_LABELS = {
    "revenue": ("Revenue generator", "Genera ingresos"),
    "engagement": ("Engagement creator", "Genera compromiso"),
    "compliance": ("Compliance enforcer", "Asegura el cumplimiento"),
}
EVOLUTION_LABELS = {
    "genesis": ("Genesis", "Génesis"),
    "custom-built": ("Custom built", "A medida"),
    "product": ("Product", "Producto"),
    "commodity": ("Commodity", "Commodity"),
}
CANVAS_ROWS = (
    ("purpose", "Purpose", "Propósito"),
    ("classification", "Strategic classification", "Clasificación estratégica"),
    ("roles", "Domain roles", "Roles de dominio"),
    ("inbound", "Inbound communication", "Comunicación entrante"),
    ("outbound", "Outbound communication", "Comunicación saliente"),
    ("language", "Ubiquitous language", "Lenguaje ubicuo"),
    ("decisions", "Business decisions", "Decisiones de negocio"),
    ("assumptions", "Assumptions", "Supuestos"),
    ("metrics", "Verification metrics", "Métricas de verificación"),
    ("questions", "Open questions", "Preguntas abiertas"),
)

CANVAS_MARKER = "<!-- context-canvas -->"
CATALOG_MARKER = "<!-- context-catalog -->"
RELATIONSHIPS_MARKER = "<!-- context-relationships -->"
LANGUAGE_MARKER = "<!-- ubiquitous-language -->"
AGGREGATES_MARKER = "<!-- aggregate-catalog -->"
MAP_MARKER = "<!-- context-map -->"
MARKERS = (
    CATALOG_MARKER,
    RELATIONSHIPS_MARKER,
    LANGUAGE_MARKER,
    AGGREGATES_MARKER,
    MAP_MARKER,
    CANVAS_MARKER,
)
SOURCES = ("contexts", "relationships", "terms", "aggregates")


class DomainModelFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the domain-model doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("domain", "Dominio", "Domain", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    domain: Optional[str] = Field(None, description="Business domain the model covers")
    version: Optional[str] = Field(None, description="Version of the model")
    status: Optional[str] = Field(None, description="Draft, proposed, accepted or superseded")
    owner: Optional[str] = Field(None, description="Architect or team accountable for the model")


def normalize_context_type(value: Any) -> Optional[str]:
    word = t.key(value)
    return word if word in CONTEXT_TYPES else None


def normalize_pattern(value: Any) -> Optional[str]:
    word = t.key(value)
    word = PATTERN_ALIASES.get(word, word)
    return word if word in PATTERNS else None


def normalize_business_model(value: Any) -> Optional[str]:
    word = t.key(value)
    word = BUSINESS_MODEL_ALIASES.get(word, word)
    return word if word in BUSINESS_MODELS else None


def normalize_evolution(value: Any) -> Optional[str]:
    word = t.key(value).replace("custom-build", "custom-built")
    return word if word in EVOLUTION_STAGES else None


def _label(labels: Dict[str, Tuple[str, str]], value: str, language: str, raw: str = "") -> str:
    entry = labels.get(value)
    if entry is None:
        return raw or value
    return entry[1] if t.spanish(language) else entry[0]


def _contexts_by_id(contexts: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {t.key(row.get("id")): row for row in contexts if t.text(row.get("id"))}


def _context_name(index: Dict[str, Dict[str, Any]], identifier: Any) -> str:
    row = index.get(t.key(identifier))
    if row is None:
        return t.text(identifier)
    return t.text(row.get("name")) or t.text(row.get("id"))


def build_context_catalog(contexts: Sequence[Dict[str, Any]], language: str) -> str:
    """Bounded contexts by type (core first), then by id."""
    rank = {kind: index for index, kind in enumerate(CONTEXT_TYPES)}
    ordered = sorted(
        contexts,
        key=lambda row: (
            rank.get(normalize_context_type(row.get("type")) or "", len(rank)),
            t.key(row.get("id")),
        ),
    )
    headers = (
        ["ID", "Contexto", "Tipo", "Equipo", "Responsabilidad"]
        if t.spanish(language)
        else ["ID", "Context", "Type", "Team", "Responsibility"]
    )
    rows = [
        [
            t.text(row.get("id")),
            t.text(row.get("name")),
            _label(
                CONTEXT_TYPE_LABELS,
                normalize_context_type(row.get("type")) or "",
                language,
                t.text(row.get("type")),
            ),
            t.text(row.get("team")),
            t.text(row.get("responsibility")),
        ]
        for row in ordered
    ]
    return t.table(
        headers,
        rows,
        t.pick(language, "Bounded contexts", "Contextos delimitados"),
        "tbl-context-catalog",
    )


def _patterns(row: Dict[str, Any]) -> List[str]:
    return [normalize_pattern(item) or item for item in t.items(row.get("pattern"))]


def build_context_relationships(
    contexts: Sequence[Dict[str, Any]],
    relationships: Sequence[Dict[str, Any]],
    language: str,
) -> str:
    """One row per relationship, in upstream and then downstream order."""
    index = _contexts_by_id(contexts)
    ordered = sorted(
        relationships,
        key=lambda row: (t.key(row.get("upstream")), t.key(row.get("downstream"))),
    )
    headers = (
        ["Aguas arriba (U)", "Aguas abajo (D)", "Patrones", "Notas"]
        if t.spanish(language)
        else ["Upstream (U)", "Downstream (D)", "Patterns", "Notes"]
    )
    rows = []
    for row in ordered:
        labels = [
            _label(PATTERN_LABELS, normalize_pattern(item) or "", language, item)
            for item in t.items(row.get("pattern"))
        ]
        rows.append(
            [
                _context_name(index, row.get("upstream")),
                _context_name(index, row.get("downstream")),
                ", ".join(labels),
                t.text(row.get("notes")),
            ]
        )
    return t.table(
        headers,
        rows,
        t.pick(language, "Context map relationships", "Relaciones del mapa de contextos"),
        "tbl-context-relationships",
    )


def build_ubiquitous_language(
    contexts: Sequence[Dict[str, Any]], terms: Sequence[Dict[str, Any]], language: str
) -> str:
    """The glossary, grouped by context, each term once per context."""
    index = _contexts_by_id(contexts)
    ordered = sorted(terms, key=lambda row: (t.key(row.get("context")), t.key(row.get("term"))))
    headers = (
        ["Término", "Contexto", "Definición"]
        if t.spanish(language)
        else ["Term", "Context", "Definition"]
    )
    rows = [
        [
            t.text(row.get("term")),
            _context_name(index, row.get("context")),
            t.text(row.get("definition")),
        ]
        for row in ordered
    ]
    return t.table(
        headers,
        rows,
        t.pick(language, "Ubiquitous language", "Lenguaje ubicuo"),
        "tbl-ubiquitous-language",
    )


def build_aggregate_catalog(
    contexts: Sequence[Dict[str, Any]], aggregates: Sequence[Dict[str, Any]], language: str
) -> str:
    """Two tables: the aggregates with their root, then their invariants and events.

    Splitting keeps each table at four columns, so Word, which gives every column
    the same width, does not wrap the invariants to a word per line.
    """
    index = _contexts_by_id(contexts)
    ordered = sorted(aggregates, key=lambda row: (t.key(row.get("context")), t.key(row.get("id"))))
    spanish = t.spanish(language)
    first = t.table(
        ["ID", "Agregado", "Contexto", "Raíz"] if spanish else ["ID", "Aggregate", "Context", "Root"],
        [
            [
                t.text(row.get("id")),
                t.text(row.get("name")),
                _context_name(index, row.get("context")),
                t.text(row.get("root")),
            ]
            for row in ordered
        ],
        t.pick(language, "Aggregates", "Agregados"),
        "tbl-aggregate-catalog",
    )
    second = t.table(
        ["ID", "Invariantes", "Eventos de dominio"] if spanish else ["ID", "Invariants", "Domain events"],
        [
            [
                t.text(row.get("id")),
                "; ".join(t.items(row.get("invariants"))),
                ", ".join(t.items(row.get("events"))),
            ]
            for row in ordered
        ],
        t.pick(language, "Aggregate invariants and events", "Invariantes y eventos de los agregados"),
        "tbl-aggregate-rules",
    )
    return first + "\n\n" + second


def _classification(row: Dict[str, Any], language: str) -> str:
    parts = []
    kind = normalize_context_type(row.get("type"))
    if kind or t.text(row.get("type")):
        parts.append(
            t.pick(language, "Domain: ", "Dominio: ")
            + _label(CONTEXT_TYPE_LABELS, kind or "", language, t.text(row.get("type")))
        )
    model = normalize_business_model(row.get("business_model"))
    if model or t.text(row.get("business_model")):
        parts.append(
            t.pick(language, "Business model: ", "Modelo de negocio: ")
            + _label(BUSINESS_MODEL_LABELS, model or "", language, t.text(row.get("business_model")))
        )
    evolution = normalize_evolution(row.get("evolution"))
    if evolution or t.text(row.get("evolution")):
        parts.append(
            t.pick(language, "Evolution: ", "Evolución: ")
            + _label(EVOLUTION_LABELS, evolution or "", language, t.text(row.get("evolution")))
        )
    return "; ".join(parts)


def build_context_canvases(
    contexts: Sequence[Dict[str, Any]], terms: Sequence[Dict[str, Any]], language: str
) -> str:
    """One Bounded Context Canvas per context, as a level-2 heading and a table.

    Only the canvas sections with content are shown, in the canvas order. The
    ubiquitous language row lists the terms declared for the context.
    """
    rank = {kind: index for index, kind in enumerate(CONTEXT_TYPES)}
    ordered = sorted(
        contexts,
        key=lambda row: (
            rank.get(normalize_context_type(row.get("type")) or "", len(rank)),
            t.key(row.get("id")),
        ),
    )
    spanish = t.spanish(language)
    blocks = []
    for row in ordered:
        identifier = t.text(row.get("id"))
        name = t.text(row.get("name")) or identifier
        terms_here = sorted(
            {t.text(term.get("term")) for term in terms if t.key(term.get("context")) == t.key(identifier)}
            - {""},
            key=str.casefold,
        )
        values = {
            "purpose": t.text(row.get("purpose")) or t.text(row.get("responsibility")),
            "classification": _classification(row, language),
            "roles": ", ".join(t.items(row.get("roles"))),
            "inbound": "; ".join(t.items(row.get("inbound"))),
            "outbound": "; ".join(t.items(row.get("outbound"))),
            "language": ", ".join(terms_here),
            "decisions": "; ".join(t.items(row.get("decisions"))),
            "assumptions": "; ".join(t.items(row.get("assumptions"))),
            "metrics": "; ".join(t.items(row.get("metrics"))),
            "questions": "; ".join(t.items(row.get("questions"))),
        }
        rows = [
            [es if spanish else en, values[field]]
            for field, en, es in CANVAS_ROWS
            if values[field]
        ]
        table = t.table(
            ["Sección del canvas", "Contenido"] if spanish else ["Canvas section", "Content"],
            rows,
            t.pick(language, f"Bounded Context Canvas: {name}", f"Bounded Context Canvas: {name}"),
            f"tbl-canvas-{t.key(identifier) or 'context'}",
        )
        blocks.append(f"## {name}\n\n{table}")
    return "\n\n".join(blocks)


def build_context_map_block(
    contexts: Sequence[Dict[str, Any]], relationships: Sequence[Dict[str, Any]], language: str
) -> str:
    """A ``context-map`` diagram block in YAML, drawn by the diagram engine."""
    import yaml

    spec: Dict[str, Any] = {
        "type": "context-map",
        "id": "fig-context-map",
        "title": t.pick(language, "Context map", "Mapa de contextos"),
        "contexts": [
            {
                "id": t.text(row.get("id")),
                "name": t.text(row.get("name")) or t.text(row.get("id")),
                **(
                    {"kind": normalize_context_type(row.get("type"))}
                    if normalize_context_type(row.get("type"))
                    else {}
                ),
                **({"team": t.text(row.get("team"))} if t.text(row.get("team")) else {}),
            }
            for row in sorted(contexts, key=lambda row: t.key(row.get("id")))
        ],
        "relationships": [
            {
                "upstream": t.text(row.get("upstream")),
                "downstream": t.text(row.get("downstream")),
                "patterns": [
                    normalize_pattern(item) for item in t.items(row.get("pattern")) if normalize_pattern(item)
                ],
            }
            for row in sorted(
                relationships,
                key=lambda row: (t.key(row.get("upstream")), t.key(row.get("downstream"))),
            )
        ],
    }
    body = yaml.safe_dump(spec, sort_keys=False, allow_unicode=True).rstrip()
    return f"```diagram\n{body}\n```"


def _build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
    contexts = loaded.get("contexts") or []
    relationships = loaded.get("relationships") or []
    terms = loaded.get("terms") or []
    aggregates = loaded.get("aggregates") or []
    out: Dict[str, str] = {}
    out[CATALOG_MARKER] = (
        build_context_catalog(contexts, language)
        if contexts
        else t.note(
            language,
            "No bounded contexts declared: add `data.contexts` with id, name, type, team and responsibility.",
            "No se han declarado contextos: añade `data.contexts` con id, name, type, team y responsibility.",
        )
    )
    out[RELATIONSHIPS_MARKER] = (
        build_context_relationships(contexts, relationships, language)
        if relationships
        else t.note(
            language,
            "No relationships declared: add `data.relationships` with upstream, downstream and pattern.",
            "No se han declarado relaciones: añade `data.relationships` con upstream, downstream y pattern.",
        )
    )
    out[LANGUAGE_MARKER] = (
        build_ubiquitous_language(contexts, terms, language)
        if terms
        else t.note(
            language,
            "No terms declared: add `data.terms` with term, context and definition.",
            "No se han declarado términos: añade `data.terms` con term, context y definition.",
        )
    )
    out[AGGREGATES_MARKER] = (
        build_aggregate_catalog(contexts, aggregates, language)
        if aggregates
        else t.note(
            language,
            "No aggregates declared: add `data.aggregates` with id, context, name, root, invariants and events.",
            "No se han declarado agregados: añade `data.aggregates` con id, context, name, root, invariants y events.",
        )
    )
    out[CANVAS_MARKER] = (
        build_context_canvases(contexts, terms, language)
        if contexts
        else t.note(
            language,
            "The canvases are generated from `data.contexts`.",
            "Los canvas se generan a partir de `data.contexts`.",
        )
    )
    out[MAP_MARKER] = (
        build_context_map_block(contexts, relationships, language)
        if contexts
        else t.note(
            language,
            "The context map is drawn from `data.contexts` and `data.relationships`.",
            "El mapa de contextos se dibuja a partir de `data.contexts` y `data.relationships`.",
        )
    )
    return out


def expand_domain_model(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the domain-model markers with tables and the context map."""
    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="domain-model",
        markers=MARKERS,
        build=_build,
        sources=SOURCES,
    )


def check_domain_model(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate contexts, relationships, the glossary and the aggregates."""
    from docforge.data import DataError

    say = t.Reporter(report)
    frontmatter = ir.frontmatter
    try:
        loaded = {name: t.load_rows(frontmatter, ir.source_file, root, name) for name in SOURCES}
    except DataError as error:
        say.error("domain_data", str(error))
        return
    contexts = loaded["contexts"] or []
    relationships = loaded["relationships"] or []
    terms = loaded["terms"] or []
    aggregates = loaded["aggregates"] or []

    for row in contexts:
        if not t.text(row.get("id")):
            say.error("domain_context_id_missing", f"A context row has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in contexts):
        say.error("domain_context_duplicate", f"Context id '{identifier}' is declared more than once")
    known = {t.key(row.get("id")) for row in contexts if t.text(row.get("id"))}

    for row in contexts:
        raw = t.text(row.get("type"))
        if raw and normalize_context_type(raw) is None:
            say.error(
                "domain_context_type_invalid",
                f"Context '{t.text(row.get('id'))}' has type '{raw}'; use one of {', '.join(CONTEXT_TYPES)}",
            )
        if not t.text(row.get("responsibility")):
            say.warning(
                "domain_context_responsibility_missing",
                f"Context '{t.text(row.get('id'))}' does not state its responsibility",
            )
        raw_model = t.text(row.get("business_model"))
        if raw_model and normalize_business_model(raw_model) is None:
            say.warning(
                "domain_business_model_invalid",
                f"Context '{t.text(row.get('id'))}' has business model '{raw_model}'; the canvas uses "
                f"{', '.join(BUSINESS_MODELS)}",
            )
        raw_evolution = t.text(row.get("evolution"))
        evolution = normalize_evolution(raw_evolution)
        if raw_evolution and evolution is None:
            say.warning(
                "domain_evolution_invalid",
                f"Context '{t.text(row.get('id'))}' has evolution '{raw_evolution}'; the canvas uses "
                f"{', '.join(EVOLUTION_STAGES)}",
            )
        if normalize_context_type(row.get("type")) == "core" and evolution == "commodity":
            say.warning(
                "domain_core_commodity",
                f"Context '{t.text(row.get('id'))}' is core but its evolution is commodity; "
                "a commodity rarely differentiates the business",
            )
    if contexts and not any(normalize_context_type(row.get("type")) == "core" for row in contexts):
        say.warning(
            "domain_core_missing",
            "No context is typed 'core': name the core domain that justifies the investment",
        )

    linked: set = set()
    pairs: Dict[Tuple[str, str], int] = {}
    for row in relationships:
        upstream, downstream = t.text(row.get("upstream")), t.text(row.get("downstream"))
        for side, value in (("upstream", upstream), ("downstream", downstream)):
            if not value:
                say.error("domain_relationship_incomplete", f"A relationship has no {side}: {row}")
            elif known and t.key(value) not in known:
                say.error(
                    "domain_context_unknown",
                    f"Relationship {upstream} -> {downstream} names unknown context '{value}'",
                )
        if upstream and downstream and t.key(upstream) == t.key(downstream):
            say.error("domain_relationship_self", f"Context '{upstream}' is related to itself")
        linked.update({t.key(upstream), t.key(downstream)})
        pair = (t.key(upstream), t.key(downstream))
        pairs[pair] = pairs.get(pair, 0) + 1

        raw_patterns = t.items(row.get("pattern"))
        if not raw_patterns:
            say.error(
                "domain_pattern_missing",
                f"Relationship {upstream} -> {downstream} names no context-mapping pattern",
            )
        for raw in raw_patterns:
            pattern = normalize_pattern(raw)
            if pattern is None:
                say.error(
                    "domain_pattern_invalid",
                    f"Relationship {upstream} -> {downstream} uses unknown pattern '{raw}'; "
                    f"use one of {', '.join(PATTERNS)}",
                )
        normalized = {normalize_pattern(raw) for raw in raw_patterns} - {None}
        if "conformist" in normalized and "anticorruption-layer" in normalized:
            say.warning(
                "domain_pattern_conflict",
                f"Relationship {upstream} -> {downstream} is both conformist and an anticorruption "
                "layer; a downstream team either conforms to the upstream model or translates it",
            )
        if normalized & set(SYMMETRIC) and normalized - set(SYMMETRIC) - set(UPSTREAM_ONLY):
            say.warning(
                "domain_pattern_conflict",
                f"Relationship {upstream} -> {downstream} mixes a symmetric pattern with an "
                "upstream/downstream one",
            )
    for (upstream, downstream), count in pairs.items():
        if count > 1:
            say.error(
                "domain_relationship_duplicate",
                f"Relationship {upstream} -> {downstream} is declared {count} times; "
                "list its patterns in one row",
            )
    if len(contexts) > 1:
        for row in contexts:
            identifier = t.key(row.get("id"))
            if identifier and identifier not in linked:
                say.warning(
                    "domain_context_isolated",
                    f"Context '{t.text(row.get('id'))}' has no relationship on the context map",
                )

    seen_terms: Dict[Tuple[str, str], int] = {}
    for row in terms:
        term, context = t.text(row.get("term")), t.text(row.get("context"))
        if not term or not t.text(row.get("definition")):
            say.error("domain_term_incomplete", f"A glossary row needs a term and a definition: {row}")
        if context and known and t.key(context) not in known:
            say.error("domain_context_unknown", f"Term '{term}' names unknown context '{context}'")
        pair = (t.key(term), t.key(context))
        seen_terms[pair] = seen_terms.get(pair, 0) + 1
    for (term, context), count in seen_terms.items():
        if count > 1 and term:
            say.error(
                "domain_term_duplicate",
                f"Term '{term}' is defined {count} times in context '{context or '-'}'",
            )

    for identifier in t.duplicates(t.text(row.get("id")) for row in aggregates):
        say.error("domain_aggregate_duplicate", f"Aggregate id '{identifier}' is declared more than once")
    for row in aggregates:
        identifier = t.text(row.get("id")) or t.text(row.get("name"))
        context = t.text(row.get("context"))
        if not context:
            say.error("domain_aggregate_context_missing", f"Aggregate '{identifier}' names no context")
        elif known and t.key(context) not in known:
            say.error(
                "domain_context_unknown", f"Aggregate '{identifier}' names unknown context '{context}'"
            )
        if not t.text(row.get("root")):
            say.error("domain_aggregate_root_missing", f"Aggregate '{identifier}' names no root entity")
        if not t.items(row.get("invariants")):
            say.warning(
                "domain_aggregate_invariants_missing",
                f"Aggregate '{identifier}' states no invariant; an aggregate exists to protect one",
            )
