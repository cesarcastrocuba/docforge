"""AI system impact assessment, doc type ``ai-impact-assessment``.

An impact assessment asks what an AI system does to individuals, groups and society, benefits
and harms alike, whether or not the organisation is damaged. The sections follow clause 6 of
ISO/IEC 42005:2025, and ``<!-- fria-map -->`` shows where the document answers each point of
Article 27(1) of the AI Act (Regulation (EU) 2024/1689), the fundamental rights impact
assessment that some deployers of high-risk systems owe before first use.

Three data files feed the tables:

- ``data.parties``: ``id``, ``group``, ``relation`` (``user``, ``subject``, ``indirect``,
  ``excluded`` or ``society``), ``size``, ``vulnerable`` and ``contest`` (how the group can object);
- ``data.impacts``: ``id``, ``party``, ``category``, ``effect`` (``benefit`` or ``harm``),
  ``impact``, ``severity``, ``likelihood``, ``reversible``, ``evidence``, ``measures`` and
  ``residual`` (the severity that remains after the measures);
- ``data.measures``: ``id``, ``measure``, ``kind``, ``owner``, ``status``, ``due`` and
  ``evidence`` (the test that shows the measure works).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.ai.common import check_validity, ids_of, unknown
from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import (
    CoverField,
    CoverMetaMixin,
    choices,
    ids_report,
    label,
    load,
    normalize,
)

RELATIONS = {
    "user": ("Uses the system", "Usa el sistema"),
    "subject": ("Is assessed or addressed by it", "Es evaluado o interpelado por él"),
    "indirect": ("Is affected indirectly", "Resulta afectado indirectamente"),
    "excluded": ("Cannot use it or is missing from its data", "No puede usarlo o falta en sus datos"),
    "society": ("Society or the environment", "Sociedad o medio ambiente"),
}
CATEGORIES = {
    "opportunity": ("Opportunity", "Oportunidades"),
    "fairness": ("Fairness", "Equidad"),
    "autonomy": ("Autonomy", "Autonomía"),
    "privacy": ("Privacy", "Privacidad"),
    "health-safety": ("Health and safety", "Salud y seguridad"),
    "dignity": ("Dignity", "Dignidad"),
    "society": ("Society and environment", "Sociedad y medio ambiente"),
}
CATEGORY_ALIASES = {"health": "health-safety", "safety": "health-safety", "environment": "society"}
EFFECTS = {"benefit": ("Benefit", "Beneficio"), "harm": ("Harm", "Daño")}
SEVERITY = {
    "slight": ("Slight", "Leve"),
    "noticeable": ("Noticeable", "Apreciable"),
    "serious": ("Serious", "Grave"),
    "severe": ("Severe", "Muy grave"),
}
LIKELIHOOD = {
    "rare": ("Rare", "Rara"),
    "possible": ("Possible", "Posible"),
    "likely": ("Likely", "Probable"),
    "frequent": ("Frequent", "Frecuente"),
}
KINDS = {
    "avoid": ("Avoid", "Evitar"),
    "technical": ("Technical", "Técnica"),
    "organisational": ("Organisational", "Organizativa"),
    "oversight": ("Human oversight", "Supervisión humana"),
    "information": ("Information and training", "Información y formación"),
}
KIND_ALIASES = {"organizational": "organisational", "training": "information", "supervision": "oversight"}
# Measures that only work while somebody pays attention.
ATTENTION = ("oversight", "information")
STATUS = {
    "planned": ("Planned", "Prevista"),
    "in-place": ("In place", "Implantada"),
    "tested": ("Tested", "Probada"),
}
STATUS_ALIASES = {"implemented": "in-place", "done": "in-place", "verified": "tested"}
DECISIONS = {
    "pending": ("Pending", "Pendiente"),
    "approved": ("Approved", "Aprobado"),
    "conditional": ("Approved with conditions", "Aprobado con condiciones"),
    "rejected": ("Rejected", "Rechazado"),
}
ROLES = {
    "provider": ("Provider", "Proveedor"),
    "deployer": ("Deployer", "Responsable del despliegue"),
    "both": ("Provider and deployer", "Proveedor y responsable del despliegue"),
}
FRIA = {
    "required": ("Required by Article 27", "Obligatoria por el artículo 27"),
    "voluntary": ("Voluntary", "Voluntaria"),
    "not-applicable": ("Not applicable", "No aplicable"),
}

PARTIES_MARKER = "<!-- affected-parties -->"
SUMMARY_MARKER = "<!-- impact-summary -->"
IMPACTS_MARKER = "<!-- impact-table -->"
MATRIX_MARKER = "<!-- impact-matrix -->"
MEASURES_MARKER = "<!-- impact-measures -->"
FRIA_MARKER = "<!-- fria-map -->"
MARKERS = (PARTIES_MARKER, SUMMARY_MARKER, IMPACTS_MARKER, MATRIX_MARKER, MEASURES_MARKER, FRIA_MARKER)
SOURCES = ("parties", "impacts", "measures")



class ImpactAssessmentFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the ai-impact-assessment doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("assessment_id", "Identificador", "Assessment", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("decided_by", "Decidido por", "Decided by", None),
        ("valid_until", "Válido hasta", "Valid until", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="The AI system or use that is assessed")
    assessment_id: Optional[str] = Field(None, description="Identifier, such as AIIA-004")
    version: Optional[str] = Field(None, description="Version of the assessment")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Who owns the use and the assessment")
    role: Optional[str] = Field(None, description="Role under the AI Act: provider, deployer or both")
    risk_class: Optional[str] = Field(None, description="Risk class of the use, in the organisation's or the law's words")
    period: Optional[str] = Field(None, description="Period in which the system is used (Article 27(1)(b))")
    frequency: Optional[str] = Field(None, description="How often it is used (Article 27(1)(b))")
    fria: Optional[str] = Field(None, description="Fundamental rights assessment: required, voluntary or not-applicable")
    decision: Optional[str] = Field(None, description="pending, approved, conditional or rejected")
    decided_by: Optional[str] = Field(None, description="Who took the decision")
    valid_until: Optional[str] = Field(None, description="Date the decision ends and the assessment is renewed")

    @field_validator("system", "assessment_id", "version", "period", "frequency", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("role", mode="before")
    @classmethod
    def _role(cls, value: Any) -> Optional[str]:
        return _choice(value, ROLES, "role")

    @field_validator("fria", mode="before")
    @classmethod
    def _fria(cls, value: Any) -> Optional[str]:
        return _choice(value, FRIA, "fria")

    @field_validator("decision", mode="before")
    @classmethod
    def _decision(cls, value: Any) -> Optional[str]:
        return _choice(value, DECISIONS, "decision")

    @field_validator("valid_until", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)


def _choice(value: Any, labels: Any, name: str) -> Optional[str]:
    if value is None or value == "":
        return None
    chosen = normalize(value, labels)
    if chosen is None:
        raise ValueError(f"{name} '{value}' is unknown; use {choices(labels)}")
    return chosen


def _category(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("category"), CATEGORIES, CATEGORY_ALIASES)


def _effect(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("effect"), EFFECTS)


def _severity(row: Dict[str, Any], column: str = "severity") -> Optional[str]:
    return normalize(row.get(column), SEVERITY)


def _likelihood(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("likelihood"), LIKELIHOOD)


def _kind(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("kind"), KINDS, KIND_ALIASES)


def _status(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("status"), STATUS, STATUS_ALIASES)


def _rank(level: Optional[str]) -> int:
    return list(SEVERITY).index(level) if level in SEVERITY else -1


def _yes_no(value: Any, language: str) -> str:
    answer = t.boolean(value)
    if answer is None:
        return t.text(value)
    return t.pick(language, "Yes", "Sí") if answer else "No"


def build_parties(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [
        [
            t.text(row.get("id")),
            t.text(row.get("group")),
            label(RELATIONS, normalize(row.get("relation"), RELATIONS), row.get("relation"), language),
            t.text(row.get("size")),
            _yes_no(row.get("vulnerable"), language),
            t.text(row.get("contest")),
        ]
        for row in rows
    ]
    headers = (
        ["ID", "Grupo", "Relación con el sistema", "Tamaño", "Vulnerable", "Cómo puede objetar"]
        if t.spanish(language)
        else ["ID", "Group", "Relation to the system", "Size", "Vulnerable", "How it can object"]
    )
    return t.table(headers, body, t.pick(language, "Affected parties", "Partes afectadas"), "tbl-affected-parties")


def build_summary(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body: List[List[str]] = []
    for name in CATEGORIES:
        mine = [row for row in rows if _category(row) == name]
        if not mine:
            continue
        harms = [row for row in mine if _effect(row) == "harm"]
        before = max(harms, key=lambda row: _rank(_severity(row)), default=None)
        after = max(harms, key=lambda row: _rank(_severity(row, "residual")), default=None)
        body.append(
            [
                label(CATEGORIES, name, name, language),
                str(sum(1 for row in mine if _effect(row) == "benefit")),
                str(len(harms)),
                label(SEVERITY, _severity(before), before.get("severity"), language) if before else "",
                label(SEVERITY, _severity(after, "residual"), after.get("residual"), language) if after else "",
            ]
        )
    headers = (
        ["Categoría", "Beneficios", "Daños", "Daño más grave", "Tras las medidas"]
        if t.spanish(language)
        else ["Category", "Benefits", "Harms", "Worst harm", "After the measures"]
    )
    return t.table(
        headers, body, t.pick(language, "Benefits and harms by category", "Beneficios y daños por categoría"),
        "tbl-impact-summary", aligns=["left", "right", "right", "left", "left"],
    )


def build_impacts(rows: Sequence[Dict[str, Any]], language: str) -> str:
    ordered = sorted(
        enumerate(rows),
        key=lambda pair: (_effect(pair[1]) != "harm", -_rank(_severity(pair[1])), pair[0]),
    )
    body = [
        [
            t.text(row.get("id")),
            label(EFFECTS, _effect(row), row.get("effect"), language),
            label(CATEGORIES, _category(row), row.get("category"), language),
            ", ".join(ids_of(row.get("party"))),
            t.text(row.get("impact")),
            label(SEVERITY, _severity(row), row.get("severity"), language),
            label(LIKELIHOOD, _likelihood(row), row.get("likelihood"), language),
            t.text(row.get("evidence")),
        ]
        for _, row in ordered
    ]
    headers = (
        ["ID", "Efecto", "Categoría", "Partes", "Impacto", "Gravedad", "Probabilidad", "Evidencia"]
        if t.spanish(language)
        else ["ID", "Effect", "Category", "Parties", "Impact", "Severity", "Likelihood", "Evidence"]
    )
    return t.table(headers, body, t.pick(language, "Impacts on people and society", "Impactos en personas y sociedad"), "tbl-impacts")


def build_matrix(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Harms before the measures, by severity (rows, worst first) and likelihood (columns)."""
    body = []
    for level in reversed(SEVERITY):
        cells = [label(SEVERITY, level, level, language)]
        for chance in LIKELIHOOD:
            cells.append(
                ", ".join(
                    t.text(row.get("id"))
                    for row in rows
                    if _effect(row) == "harm" and _severity(row) == level and _likelihood(row) == chance
                )
            )
        body.append(cells)
    headers = [t.pick(language, "Severity", "Gravedad")] + [label(LIKELIHOOD, name, name, language) for name in LIKELIHOOD]
    return t.table(
        headers, body,
        t.pick(language, "Harms before the measures, by severity and likelihood",
               "Daños antes de las medidas, por gravedad y probabilidad"),
        "tbl-impact-matrix", aligns=["left"] + ["center"] * len(LIKELIHOOD),
    )


def build_measures(rows: Sequence[Dict[str, Any]], impacts: Sequence[Dict[str, Any]], language: str) -> str:
    body = []
    for row in rows:
        mine = t.key(row.get("id"))
        treats = [t.text(i.get("id")) for i in impacts if mine in {t.key(m) for m in ids_of(i.get("measures"))}]
        body.append(
            [
                t.text(row.get("id")),
                t.text(row.get("measure")),
                label(KINDS, _kind(row), row.get("kind"), language),
                ", ".join(treats),
                t.text(row.get("owner")),
                label(STATUS, _status(row), row.get("status"), language),
                t.text(row.get("due")),
                t.text(row.get("evidence")),
            ]
        )
    headers = (
        ["ID", "Medida", "Tipo", "Impactos", "Responsable", "Estado", "Fecha", "Evidencia"]
        if t.spanish(language)
        else ["ID", "Measure", "Kind", "Impacts", "Owner", "Status", "Due", "Evidence"]
    )
    return t.table(headers, body, t.pick(language, "Measures and their evidence", "Medidas y su evidencia"), "tbl-impact-measures")


def build_fria(frontmatter: Any, language: str) -> str:
    """Where the document answers each point of Article 27(1) of the AI Act."""
    spanish = t.spanish(language)
    used = "; ".join(filter(None, (getattr(frontmatter, "period", None), getattr(frontmatter, "frequency", None))))
    points = (
        ("(a)", "The deployer's processes in which the system is used", "Los procesos en los que se usa el sistema",
         "@sec-system_and_use"),
        ("(b)", "The period and frequency of use", "El periodo y la frecuencia de uso", used),
        ("(c)", "The categories of persons and groups likely to be affected",
         "Las categorías de personas y grupos que pueden verse afectados", "@sec-affected_parties"),
        ("(d)", "The specific risks of harm to them", "Los riesgos de perjuicio específicos para ellos",
         "@sec-benefits_and_harms"),
        ("(e)", "How human oversight is carried out", "Cómo se aplica la supervisión humana",
         "@sec-human_oversight"),
        ("(f)", "What is done if the risks materialise, with governance and complaints",
         "Qué se hace si los riesgos se materializan, con gobernanza y reclamaciones",
         "@sec-measures"),
    )
    body = [[point, es if spanish else en, answer] for point, en, es, answer in points]
    headers = ["Artículo 27(1)", "Contenido", "Dónde se responde"] if spanish else ["Article 27(1)", "Content", "Answered in"]
    return t.table(
        headers, body,
        t.pick(language, "The points of Article 27(1) of the AI Act in this document",
               "Los puntos del artículo 27(1) del Reglamento de IA en este documento"),
        "tbl-fria-map",
    )


def expand_impact_assessment(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the assessment's markers with tables built from its three data files."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        parties, impacts, measures = (loaded.get(name) or [] for name in SOURCES)

        def missing(name: str, columns: str) -> str:
            return t.note(
                language,
                f"No {name} declared: add `data.{name}` with {columns}.",
                f"Falta `data.{name}`: añádelo con {columns}.",
            )

        no_impacts = missing("impacts", "id, party, category, effect, impact, severity and likelihood")
        return {
            PARTIES_MARKER: build_parties(parties, language) if parties else missing("parties", "id, group, relation and size"),
            SUMMARY_MARKER: build_summary(impacts, language) if impacts else no_impacts,
            IMPACTS_MARKER: build_impacts(impacts, language) if impacts else no_impacts,
            MATRIX_MARKER: build_matrix(impacts, language) if impacts else no_impacts,
            MEASURES_MARKER: build_measures(measures, impacts, language)
            if measures else missing("measures", "id, measure, kind, owner and status"),
            FRIA_MARKER: build_fria(frontmatter, language),
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="ai-impact-assessment", markers=MARKERS, build=build, sources=SOURCES,
    )


def _check_impacts(say: t.Reporter, parties: t.Rows, impacts: t.Rows, measures: t.Rows) -> None:
    kinds = {t.key(row.get("id")): _kind(row) for row in measures}
    for row in impacts:
        identifier = t.text(row.get("id")) or "?"
        for name, value, labels in (
            ("category", _category(row), CATEGORIES),
            ("effect", _effect(row), EFFECTS),
            ("severity", _severity(row), SEVERITY),
            ("likelihood", _likelihood(row), LIKELIHOOD),
        ):
            if value is None:
                say.error(f"impact_{name}_invalid",
                          f"Impact {identifier} has {name} '{t.text(row.get(name))}'; use {choices(labels)}")
        named = ids_of(row.get("party"))
        if not named:
            say.error("impact_party_missing", f"Impact {identifier} names no affected party")
        for party in unknown(named, parties):
            say.error("impact_party_unknown", f"Impact {identifier} names party '{party}', which data.parties does not declare")
        treated = ids_of(row.get("measures"))
        for measure in unknown(treated, measures):
            say.error("impact_measure_unknown", f"Impact {identifier} names measure '{measure}', which data.measures does not declare")
        if not t.text(row.get("evidence")):
            say.warning("impact_evidence_missing", f"Impact {identifier} has no evidence: name the test, study or conversation behind it")
        if _effect(row) != "harm":
            continue
        severity, residual = _severity(row), _severity(row, "residual")
        serious = _rank(severity) >= _rank("serious")
        if serious and not treated:
            say.error("impact_harm_untreated", f"Harm {identifier} is {severity} and has no measure")
        elif serious and all(kinds.get(t.key(m)) in ATTENTION for m in treated):
            say.warning("impact_attention_only",
                        f"Harm {identifier} is {severity} and every measure depends on human attention; add one that does not")
        if residual is None:
            say.error("impact_residual_invalid",
                      f"Harm {identifier} has residual '{t.text(row.get('residual'))}'; say what remains: {choices(SEVERITY)}")
        elif severity and _rank(residual) > _rank(severity):
            say.error("impact_residual_higher", f"Harm {identifier} is worse after its measures ({residual}) than before ({severity})")


def _check_measures(say: t.Reporter, measures: t.Rows) -> None:
    for row in measures:
        identifier = t.text(row.get("id")) or "?"
        if _kind(row) is None:
            say.error("impact_measure_kind_invalid",
                      f"Measure {identifier} has kind '{t.text(row.get('kind'))}'; use {choices(KINDS)}")
        status = _status(row)
        if status is None:
            say.error("impact_measure_status_invalid",
                      f"Measure {identifier} has status '{t.text(row.get('status'))}'; use {choices(STATUS)}")
        if not t.text(row.get("owner")):
            say.error("impact_measure_owner_missing", f"Measure {identifier} has no owner")
        if status == "tested" and not t.text(row.get("evidence")):
            say.error("impact_test_unproven", f"Measure {identifier} is called tested and names no result")
        if status == "planned" and not t.iso_date(row.get("due")):
            say.warning("impact_measure_due_missing", f"Measure {identifier} is planned and has no due date (YYYY-MM-DD)")


def check_impact_assessment(ir: Any, root: Optional[Path], report: Any) -> None:
    """Parties, impacts and measures agree; serious harm is treated; the decision has a name and an end."""
    say = t.Reporter(report)
    frontmatter = ir.frontmatter
    loaded = [load(ir, root, say, name, "impact") for name in SOURCES]
    if any(rows is None for rows in loaded):
        return
    parties, impacts, measures = loaded
    if not parties or not impacts:
        say.warning("impact_rows_missing", "The assessment declares no parties or no impacts; add data.parties and data.impacts")
    ids_report(say, parties, "impact_party", "party")
    ids_report(say, impacts, "impact", "impact")
    ids_report(say, measures, "impact_measure", "measure")
    for row in parties:
        if normalize(row.get("relation"), RELATIONS) is None:
            say.error("impact_relation_invalid",
                      f"Party {t.text(row.get('id'))} has relation '{t.text(row.get('relation'))}'; use {choices(RELATIONS)}")
    _check_impacts(say, parties, impacts, measures)
    _check_measures(say, measures)
    if impacts:
        concerned = {t.key(p) for row in impacts for p in ids_of(row.get("party"))}
        for row in parties:
            if t.key(row.get("id")) not in concerned:
                say.warning("impact_party_unassessed", f"Party {t.text(row.get('id'))} is affected but no impact names it")
        for effect in EFFECTS:
            if not any(_effect(row) == effect for row in impacts):
                say.warning("impact_one_sided", f"No {effect} is recorded; an assessment weighs benefits and harms")
    decision = getattr(frontmatter, "decision", None)
    if decision in ("approved", "conditional"):
        if not getattr(frontmatter, "decided_by", None):
            say.error("impact_decider_missing", "The use is approved and decided_by is empty; name who decided")
        check_validity(say, frontmatter, "impact", "an approval", t.iso_date(getattr(frontmatter, "date", None)))
        for row in impacts:
            if _effect(row) == "harm" and _severity(row, "residual") == "severe":
                say.error("impact_severe_accepted",
                          f"Harm {t.text(row.get('id'))} stays severe and the use is approved; change the use or reject it")
    if getattr(frontmatter, "fria", None) == "required":
        for name in ("period", "frequency"):
            if not getattr(frontmatter, name, None):
                say.error("impact_fria_incomplete", f"fria is required and {name} is empty (AI Act, Article 27(1)(b))")
        if FRIA_MARKER not in (getattr(ir, "markdown_content", "") or "") and "tbl-fria-map" not in (
            getattr(ir, "markdown_content", "") or ""
        ):
            say.warning("impact_fria_unmapped", "fria is required and the draft has no <!-- fria-map -->")
