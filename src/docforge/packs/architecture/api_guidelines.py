"""API design guidelines, doc type ``api-guidelines``.

The type keeps an organization's rules for designing HTTP APIs, written the way
public API guidelines are written:

- each rule is one requirement with a requirement level from BCP 14 (RFC 2119
  and RFC 8174): MUST, MUST NOT, SHOULD, SHOULD NOT or MAY (REQUIRED, SHALL,
  RECOMMENDED, NOT RECOMMENDED and OPTIONAL are read as their equivalents), and
  the keyword is written in capitals in the rule, because RFC 8174 gives the
  words their meaning only when they appear in all capitals;
- rules are grouped by category (naming, errors, versioning and so on), state
  their rationale and, when a linter checks them, the name of the lint rule;
- errors use the problem details format of RFC 9457 (``type``, ``title``,
  ``status``, ``detail`` and ``instance``), and the problem types the
  organization defines are listed in a registry;
- APIs are described with the OpenAPI Specification (version named in
  ``openapi_version``).

Rules live in ``data.rules``: ``id``, ``category``, ``level``, ``statement``,
``rationale``, ``references``, ``lint`` and ``example``. Problem types live in
the optional ``data.problems``: ``type``, ``title``, ``status`` and ``use``.
The markers ``<!-- api-conformance -->``, ``<!-- api-rules-summary -->``,
``<!-- api-rules -->`` and ``<!-- api-problem-types -->`` are generated.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

LEVELS = ("MUST", "MUST NOT", "SHOULD", "SHOULD NOT", "MAY")
LEVEL_ALIASES = {
    "REQUIRED": "MUST",
    "SHALL": "MUST",
    "SHALL NOT": "MUST NOT",
    "RECOMMENDED": "SHOULD",
    "NOT RECOMMENDED": "SHOULD NOT",
    "OPTIONAL": "MAY",
}
# Every BCP 14 keyword, longest first so that "MUST NOT" is not read as "MUST".
KEYWORDS = sorted(set(LEVELS) | set(LEVEL_ALIASES), key=len, reverse=True)
KEYWORD_PATTERN = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(word) for word in KEYWORDS) + r")(?![A-Za-z])")

CONFORMANCE_EN = (
    'The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", '
    '"RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted '
    "as described in BCP 14 [RFC 2119] [RFC 8174] when, and only when, they appear in all capitals, "
    "as shown here."
)
CONFORMANCE_ES = (
    'Las palabras clave "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", '
    '"RECOMMENDED", "NOT RECOMMENDED", "MAY" y "OPTIONAL" de este documento se interpretan como '
    "describe BCP 14 [RFC 2119] [RFC 8174] cuando, y solo cuando, aparecen en mayúsculas, como aquí. "
    "Se mantienen en inglés para que su significado sea el de esas normas."
)

CONFORMANCE_MARKER = "<!-- api-conformance -->"
SUMMARY_MARKER = "<!-- api-rules-summary -->"
RULES_MARKER = "<!-- api-rules -->"
PROBLEMS_MARKER = "<!-- api-problem-types -->"
MARKERS = (CONFORMANCE_MARKER, SUMMARY_MARKER, RULES_MARKER, PROBLEMS_MARKER)
SOURCES = ("rules", "problems")


class ApiGuidelinesFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the api-guidelines doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("scope", "Alcance", "Scope", None),
        ("openapi_version", "Versión de OpenAPI", "OpenAPI version", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    scope: Optional[str] = Field(None, description="APIs the guidelines apply to (public, partner, internal)")
    openapi_version: Optional[str] = Field(None, description="OpenAPI Specification version APIs are described in, such as 3.1")
    version: Optional[str] = Field(None, description="Version of the guidelines")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Team or board accountable for the guidelines")

    @field_validator("openapi_version", mode="before")
    @classmethod
    def _version(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        if not re.fullmatch(r"3\.\d+(\.\d+)?", text):
            raise ValueError("use an OpenAPI 3.x version such as 3.1 or 3.2")
        return text


def normalize_level(value: Any) -> Optional[str]:
    word = re.sub(r"[\s_-]+", " ", t.text(value)).upper()
    word = LEVEL_ALIASES.get(word, word)
    return word if word in LEVELS else None


def keywords_in(statement: Any) -> List[str]:
    """The BCP 14 keywords a statement uses, as levels, in order."""
    return [LEVEL_ALIASES.get(word, word) for word in KEYWORD_PATTERN.findall(t.text(statement))]


def categories(rows: Sequence[Dict[str, Any]], language: str) -> List[str]:
    """Categories in the order they first appear."""
    seen: List[str] = []
    for row in rows:
        name = t.text(row.get("category")) or t.pick(language, "General", "General")
        if name not in seen:
            seen.append(name)
    return seen


def _category(row: Dict[str, Any], language: str) -> str:
    return t.text(row.get("category")) or t.pick(language, "General", "General")


def build_conformance(language: str) -> str:
    return CONFORMANCE_ES if t.spanish(language) else CONFORMANCE_EN


def build_summary(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """How many rules each category has at each level, and how many a linter checks."""
    used = [level for level in LEVELS if any(normalize_level(row.get("level")) == level for row in rows)]
    body = []
    for name in categories(rows, language):
        members = [row for row in rows if _category(row, language) == name]
        body.append(
            [name]
            + [str(sum(1 for row in members if normalize_level(row.get("level")) == level)) for level in used]
            + [str(sum(1 for row in members if t.text(row.get("lint"))))]
        )
    return t.table(
        [t.pick(language, "Category", "Categoría")] + used + [t.pick(language, "Automated", "Automatizadas")],
        body,
        t.pick(language, "Rules by category and requirement level", "Reglas por categoría y nivel de requisito"),
        "tbl-api-rules-summary",
        aligns=["left"] + ["right"] * (len(used) + 1),
    )


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", t.key(name)).strip("-")
    return slug or "general"


def build_rules(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """One table per category: id, level, rule (with its rationale) and the lint rule."""
    parts: List[str] = []
    for name in categories(rows, language):
        members = [row for row in rows if _category(row, language) == name]
        body = []
        for row in members:
            rule = t.text(row.get("statement"))
            rationale = t.text(row.get("rationale"))
            if rationale:
                rule += f" *{t.pick(language, 'Why', 'Por qué')}: {rationale}*"
            references = ", ".join(t.items(row.get("references")))
            if references:
                rule += f" ({references})"
            body.append(
                [
                    f"**{t.text(row.get('id'))}**",
                    normalize_level(row.get("level")) or t.text(row.get("level")),
                    rule,
                    f"`{t.text(row.get('lint'))}`" if t.text(row.get("lint")) else "",
                ]
            )
        parts.append(
            t.table(
                [
                    "ID",
                    t.pick(language, "Level", "Nivel"),
                    t.pick(language, "Rule", "Regla"),
                    t.pick(language, "Checked by", "Comprobada por"),
                ],
                body,
                t.pick(language, f"{name} rules", f"Reglas de {name.lower()}"),
                f"tbl-api-rules-{_slug(name)}",
            )
        )
    return "\n\n".join(parts)


def build_problems(rows: Optional[Sequence[Dict[str, Any]]], language: str) -> str:
    """The RFC 9457 members and the registry of problem types the organization defines."""
    members = t.table(
        [t.pick(language, "Member", "Miembro"), t.pick(language, "Meaning", "Significado")],
        [
            ["`type`", t.pick(language, "URI that identifies the problem type; `about:blank` when the status code says it all", "URI que identifica el tipo de problema; `about:blank` cuando el código de estado lo dice todo")],
            ["`title`", t.pick(language, "Short summary of the problem type, the same for every occurrence", "Resumen breve del tipo de problema, igual en todas sus apariciones")],
            ["`status`", t.pick(language, "HTTP status code of this occurrence", "Código de estado HTTP de esta aparición")],
            ["`detail`", t.pick(language, "Explanation of this occurrence, for the client to correct it", "Explicación de esta aparición, para que el cliente la corrija")],
            ["`instance`", t.pick(language, "URI that identifies this occurrence", "URI que identifica esta aparición")],
        ],
        t.pick(language, "Problem details members (RFC 9457)", "Miembros de los detalles del problema (RFC 9457)"),
        "tbl-api-problem-members",
    )
    if not rows:
        return members
    registry = t.table(
        [
            t.pick(language, "Type", "Tipo"),
            t.pick(language, "Title", "Título"),
            t.pick(language, "Status", "Estado"),
            t.pick(language, "When it is used", "Cuándo se usa"),
        ],
        [
            [f"`{t.text(row.get('type'))}`", t.text(row.get("title")), t.text(row.get("status")), t.text(row.get("use"))]
            for row in rows
        ],
        t.pick(language, "Problem types", "Tipos de problema"),
        "tbl-api-problem-types",
    )
    return members + "\n\n" + registry


def expand_api_guidelines(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the api-guidelines markers with the boilerplate and tables."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rules = loaded.get("rules") or []
        generated = {
            CONFORMANCE_MARKER: build_conformance(language),
            PROBLEMS_MARKER: build_problems(loaded.get("problems"), language),
        }
        if not rules:
            empty = t.note(
                language,
                "No rules declared: add `data.rules` with id, category, level, statement and rationale.",
                "No se han declarado reglas: añade `data.rules` con id, category, level, statement y rationale.",
            )
            generated.update({SUMMARY_MARKER: empty, RULES_MARKER: empty})
            return generated
        generated[SUMMARY_MARKER] = build_summary(rules, language)
        generated[RULES_MARKER] = build_rules(rules, language)
        return generated

    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="api-guidelines",
        markers=MARKERS,
        build=build,
        sources=SOURCES,
    )


def check_api_guidelines(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the rules against BCP 14 and the problem types against RFC 9457."""
    from docforge.data import DataError

    say = t.Reporter(report)
    try:
        rules = t.load_rows(ir.frontmatter, ir.source_file, root, "rules")
        problems = t.load_rows(ir.frontmatter, ir.source_file, root, "problems") or []
    except DataError as error:
        say.error("api_data", str(error))
        return
    if not rules:
        say.error("api_rules_missing", "No rules: declare data.rules with id, category, level and statement")
        rules = []

    for row in rules:
        if not t.text(row.get("id")):
            say.error("api_id_missing", f"A rule has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in rules):
        say.error("api_duplicate", f"Rule id '{identifier}' is declared more than once")

    for row in rules:
        identifier = t.text(row.get("id")) or "?"
        statement = t.text(row.get("statement"))
        raw_level = t.text(row.get("level"))
        level = normalize_level(raw_level)
        if level is None:
            say.error(
                "api_level_invalid",
                f"Rule {identifier} has level '{raw_level}'; use {', '.join(LEVELS)} (BCP 14)",
            )
        if not statement:
            say.error("api_statement_missing", f"Rule {identifier} has no statement")
        elif level:
            used = keywords_in(statement)
            if not used:
                say.warning(
                    "api_keyword_missing",
                    f"Rule {identifier} is {level} but its statement has no BCP 14 keyword in capitals; "
                    f"RFC 8174 gives the words their meaning only in capitals",
                )
            elif level not in used:
                say.warning(
                    "api_keyword_mismatch",
                    f"Rule {identifier} is {level} but its statement says {', '.join(dict.fromkeys(used))}",
                )
        if not t.text(row.get("category")):
            say.warning("api_category_missing", f"Rule {identifier} has no category")
        if level in ("MUST", "MUST NOT") and not t.text(row.get("rationale")):
            say.warning(
                "api_rationale_missing",
                f"Rule {identifier} is an absolute requirement ({level}); state why (rationale)",
            )

    for identifier in t.duplicates(t.text(row.get("type")) for row in problems):
        say.error("api_problem_duplicate", f"Problem type '{identifier}' is declared more than once")
    for row in problems:
        problem_type = t.text(row.get("type"))
        label = problem_type or t.text(row.get("title")) or "?"
        if not problem_type:
            say.error("api_problem_type_missing", f"Problem type '{label}' has no type URI")
        elif problem_type == "about:blank":
            say.warning(
                "api_problem_blank",
                "about:blank needs no registry entry: its title is the HTTP status phrase (RFC 9457, section 4.2.1)",
            )
        elif not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", problem_type):
            say.warning(
                "api_problem_type_relative",
                f"Problem type '{problem_type}' is a relative URI; RFC 9457 recommends absolute URIs",
            )
        if not t.text(row.get("title")):
            say.error("api_problem_title_missing", f"Problem type '{label}' has no title")
        raw_status = t.text(row.get("status"))
        try:
            status = int(raw_status)
        except ValueError:
            status = 0
        if not 400 <= status <= 599:
            say.error(
                "api_problem_status_invalid",
                f"Problem type '{label}' has status '{raw_status}'; a problem is a 4xx or 5xx status code",
            )
