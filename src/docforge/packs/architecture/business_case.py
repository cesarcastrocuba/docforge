"""Business case, doc type ``business-case``.

The type follows the Five Case Model of HM Treasury, *Guidance on developing
business cases* (2026) and *The Green Book* (2026):

- the document has five cases in a fixed order: strategic, economic,
  commercial, financial and management, after an executive summary;
- the strategic case states SMART spending objectives;
- the economic case appraises a long list of options against critical success
  factors, keeps a short list of about five that includes business as usual and
  a do-minimum option, and compares the short list by its net present social
  value (present value of benefits minus present value of costs, discounted at
  the Green Book social time preference rate of 3.5% unless another rate is
  set) and its benefit-cost ratio, with costs raised by any optimism bias;
- the stage (strategic outline case, outline business case or full business
  case) says how complete each case must be.

Rows live in three data files: ``data.objectives`` (``id``, ``objective``,
``measure``, ``target``, ``by``), ``data.csfs`` (``id``, ``name``,
``description``) and ``data.options`` (``id``, ``name``, ``kind``,
``description``, ``meets``, ``shortlisted``, ``reason``, ``optimism_bias``),
plus ``data.cashflows`` (``option``, ``year``, ``costs``, ``benefits``) for the
short list. The markers ``<!-- spending-objectives -->``,
``<!-- critical-success-factors -->``, ``<!-- options-longlist -->`` and
``<!-- economic-appraisal -->`` become tables.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

STAGES = ("soc", "obc", "fbc")
STAGE_LABELS = {
    "soc": ("Strategic Outline Case", "Caso de Negocio Estratégico Preliminar"),
    "obc": ("Outline Business Case", "Caso de Negocio Preliminar"),
    "fbc": ("Full Business Case", "Caso de Negocio Completo"),
}
KINDS = ("bau", "do-minimum", "preferred", "more-ambitious", "less-ambitious", "other")
KIND_LABELS = {
    "bau": ("Business as usual", "Situación actual"),
    "do-minimum": ("Do minimum", "Mínimo imprescindible"),
    "preferred": ("Preferred way forward", "Opción preferida"),
    "more-ambitious": ("More ambitious", "Más ambiciosa"),
    "less-ambitious": ("Less ambitious", "Menos ambiciosa"),
    "other": ("Other", "Otra"),
}
KIND_ALIASES = {
    "business-as-usual": "bau",
    "status-quo": "bau",
    "do-nothing": "bau",
    "minimum": "do-minimum",
    "preferred-way-forward": "preferred",
    "preferred-option": "preferred",
}
DEFAULT_DISCOUNT_RATE = 3.5

OBJECTIVES_MARKER = "<!-- spending-objectives -->"
CSF_MARKER = "<!-- critical-success-factors -->"
LONGLIST_MARKER = "<!-- options-longlist -->"
APPRAISAL_MARKER = "<!-- economic-appraisal -->"
MARKERS = (OBJECTIVES_MARKER, CSF_MARKER, LONGLIST_MARKER, APPRAISAL_MARKER)
SOURCES = ("objectives", "csfs", "options", "cashflows")


class BusinessCaseFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the business-case doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("proposal", "Propuesta", "Proposal", None),
        ("stage_display", "Etapa", "Stage", None),
        ("sponsor", "Responsable principal", "Senior responsible owner", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Autor", "Author", None),
    )

    model_config = ConfigDict(extra="forbid")

    proposal: str = Field(..., description="What the business case asks to fund")
    stage: str = Field("obc", description="soc, obc or fbc")
    sponsor: Optional[str] = Field(None, description="Senior responsible owner")
    currency: str = Field("EUR", min_length=1, description="Currency of the cash flows")
    discount_rate: float = Field(DEFAULT_DISCOUNT_RATE, ge=0, le=100, description="Discount rate in percent")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Author accountable for the business case")

    @field_validator("stage", mode="before")
    @classmethod
    def _stage(cls, value: Any) -> str:
        word = t.key(value) or "obc"
        aliases = {
            "strategic-outline-case": "soc",
            "outline-business-case": "obc",
            "full-business-case": "fbc",
        }
        word = aliases.get(word, word)
        if word not in STAGES:
            raise ValueError("stage must be soc, obc or fbc")
        return word

    @property
    def stage_display(self) -> str:
        spanish = str(getattr(self, "language", "") or "").lower().startswith("es")
        return STAGE_LABELS[self.stage][1 if spanish else 0]


def normalize_kind(value: Any) -> Optional[str]:
    word = t.key(value) or "other"
    word = KIND_ALIASES.get(word, word)
    return word if word in KINDS else None


def _kind_label(row: Dict[str, Any], language: str) -> str:
    kind = normalize_kind(row.get("kind"))
    if kind is None:
        return t.text(row.get("kind"))
    return KIND_LABELS[kind][1 if t.spanish(language) else 0]


def _rate(frontmatter: Any) -> float:
    value = getattr(frontmatter, "discount_rate", None)
    number = t.decimal(value)
    return DEFAULT_DISCOUNT_RATE if number is None else number


def appraise(
    options: Sequence[Dict[str, Any]], cashflows: Sequence[Dict[str, Any]], rate: float
) -> Dict[str, Dict[str, float]]:
    """Present value of costs (with optimism bias) and benefits per shortlisted option."""
    results: Dict[str, Dict[str, float]] = {}
    by_id = {t.key(row.get("id")): row for row in options}
    for flow in cashflows:
        option = t.key(flow.get("option"))
        year = t.decimal(flow.get("year"))
        if option not in by_id or year is None:
            continue
        factor = 1 / ((1 + rate / 100) ** year)
        bias = 1 + (t.decimal(by_id[option].get("optimism_bias")) or 0.0) / 100
        entry = results.setdefault(option, {"costs": 0.0, "benefits": 0.0})
        entry["costs"] += (t.decimal(flow.get("costs")) or 0.0) * bias * factor
        entry["benefits"] += (t.decimal(flow.get("benefits")) or 0.0) * factor
    for entry in results.values():
        entry["npsv"] = entry["benefits"] - entry["costs"]
        entry["bcr"] = entry["benefits"] / entry["costs"] if entry["costs"] else float("nan")
    return results


def _money(value: float) -> str:
    return f"{value:,.0f}"


def build_objectives(rows: Sequence[Dict[str, Any]], language: str) -> str:
    return t.table(
        [
            "ID",
            t.pick(language, "Spending objective", "Objetivo de gasto"),
            t.pick(language, "Measure", "Medida"),
            t.pick(language, "Target", "Meta"),
            t.pick(language, "By", "Fecha"),
        ],
        [
            [
                t.text(row.get("id")),
                t.text(row.get("objective")),
                t.text(row.get("measure")),
                t.text(row.get("target")),
                t.iso_date(row.get("by")) or t.text(row.get("by")),
            ]
            for row in rows
        ],
        t.pick(language, "SMART spending objectives", "Objetivos de gasto SMART"),
        "tbl-spending-objectives",
    )


def build_csfs(rows: Sequence[Dict[str, Any]], language: str) -> str:
    return t.table(
        ["ID", t.pick(language, "Critical success factor", "Factor crítico de éxito"), t.pick(language, "Description", "Descripción")],
        [[t.text(row.get("id")), f"**{t.text(row.get('name'))}**", t.text(row.get("description"))] for row in rows],
        t.pick(language, "Critical success factors", "Factores críticos de éxito"),
        "tbl-critical-success-factors",
    )


def build_longlist(options: Sequence[Dict[str, Any]], csfs: Sequence[Dict[str, Any]], language: str) -> str:
    """Each option, the critical success factors it meets and whether it is shortlisted."""
    all_csfs = [t.text(row.get("id")) for row in csfs]
    spanish = t.spanish(language)
    body = []
    for row in options:
        met = {t.key(item) for item in t.items(row.get("meets"))}
        missing = [item for item in all_csfs if t.key(item) not in met]
        meets = t.pick(language, "All", "Todos") if all_csfs and not missing else ", ".join(
            item for item in all_csfs if t.key(item) in met
        )
        if t.boolean(row.get("shortlisted")):
            outcome = "Sí, a la lista corta" if spanish else "Shortlisted"
        else:
            outcome = (("Descartada: " if spanish else "Discarded: ") + t.text(row.get("reason"))).rstrip(": ")
        body.append(
            [
                f"**{t.text(row.get('id'))}** {t.text(row.get('name'))}",
                _kind_label(row, language),
                meets,
                outcome,
            ]
        )
    return t.table(
        [
            t.pick(language, "Option", "Opción"),
            t.pick(language, "Kind", "Tipo"),
            t.pick(language, "CSFs met", "FCE que cumple"),
            t.pick(language, "Outcome", "Resultado"),
        ],
        body,
        t.pick(language, "Long list of options", "Lista larga de opciones"),
        "tbl-options-longlist",
    )


def build_appraisal(
    options: Sequence[Dict[str, Any]], cashflows: Sequence[Dict[str, Any]], frontmatter: Any, language: str
) -> str:
    """The short list by net present social value, with the benefit-cost ratio."""
    rate = _rate(frontmatter)
    currency = t.text(getattr(frontmatter, "currency", None)) or "EUR"
    results = appraise(options, cashflows, rate)
    shortlisted = [row for row in options if t.boolean(row.get("shortlisted"))]
    if not results:
        return t.note(
            language,
            "No cash flows yet: add `data.cashflows` with option, year, costs and benefits for the short list.",
            "Aún no hay flujos de caja: añade `data.cashflows` con option, year, costs y benefits de la lista corta.",
        )
    ordered = sorted(
        (row for row in shortlisted if t.key(row.get("id")) in results),
        key=lambda row: -results[t.key(row.get("id"))]["npsv"],
    )
    body = []
    for row in ordered:
        entry = results[t.key(row.get("id"))]
        name = f"{t.text(row.get('id'))} {t.text(row.get('name'))}".strip()
        if normalize_kind(row.get("kind")) == "preferred":
            name = f"**{name}**"
        bcr = entry["bcr"]
        body.append(
            [
                name,
                _money(entry["costs"]),
                _money(entry["benefits"]),
                _money(entry["npsv"]),
                "—" if bcr != bcr else f"{bcr:.2f}",
            ]
        )
    shown_rate = f"{rate:g}%"
    return t.table(
        [
            t.pick(language, "Shortlisted option", "Opción de la lista corta"),
            t.pick(language, f"PV costs ({currency})", f"VA costes ({currency})"),
            t.pick(language, f"PV benefits ({currency})", f"VA beneficios ({currency})"),
            t.pick(language, f"NPSV ({currency})", f"VANS ({currency})"),
            t.pick(language, "BCR", "RBC"),
        ],
        body,
        t.pick(
            language,
            f"Economic appraisal of the short list (discounted at {shown_rate}, costs include optimism bias)",
            f"Evaluación económica de la lista corta (descuento del {shown_rate}, costes con sesgo de optimismo)",
        ),
        "tbl-economic-appraisal",
        aligns=["left", "right", "right", "right", "right"],
    )


def expand_business_case(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the business-case markers with tables built from the data."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        objectives = loaded.get("objectives") or []
        csfs = loaded.get("csfs") or []
        options = loaded.get("options") or []
        cashflows = loaded.get("cashflows") or []
        def missing(name: str) -> str:
            return t.note(language, f"Declare `data.{name}` to generate this table.", f"Declara `data.{name}` para generar esta tabla.")
        return {
            OBJECTIVES_MARKER: build_objectives(objectives, language) if objectives else missing("objectives"),
            CSF_MARKER: build_csfs(csfs, language) if csfs else missing("csfs"),
            LONGLIST_MARKER: build_longlist(options, csfs, language) if options else missing("options"),
            APPRAISAL_MARKER: build_appraisal(options, cashflows, frontmatter, language) if options else missing("options"),
        }

    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="business-case",
        markers=MARKERS,
        build=build,
        sources=SOURCES,
    )


def check_business_case(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate objectives, options and the appraisal against the Five Case Model."""
    from docforge.data import DataError

    say = t.Reporter(report)
    loaded: Dict[str, List[Dict[str, Any]]] = {}
    for name in SOURCES:
        try:
            loaded[name] = t.load_rows(ir.frontmatter, ir.source_file, root, name) or []
        except DataError as error:
            say.error("bc_data", str(error))
            return
    objectives, csfs, options, cashflows = (loaded[name] for name in SOURCES)
    stage = t.key(getattr(ir.frontmatter, "stage", "obc")) or "obc"

    for identifier in t.duplicates(t.text(row.get("id")) for row in objectives):
        say.error("bc_objective_duplicate", f"Spending objective '{identifier}' is declared more than once")
    for row in objectives:
        identifier = t.text(row.get("id")) or "?"
        if not t.text(row.get("objective")):
            say.error("bc_objective_missing", f"Spending objective {identifier} states no objective")
        if not t.text(row.get("measure")) or not t.text(row.get("target")):
            say.warning(
                "bc_objective_unmeasured",
                f"Spending objective {identifier} has no measure or target; SMART objectives are measurable",
            )
        if not t.text(row.get("by")):
            say.warning("bc_objective_untimed", f"Spending objective {identifier} has no date; SMART objectives are time-bound")
        elif t.iso_date(row.get("by")) is None:
            say.error("bc_date_invalid", f"Spending objective {identifier} has date '{t.text(row.get('by'))}'; use YYYY-MM-DD")
    if t.declared(ir.frontmatter, "objectives") is False and stage:
        say.warning("bc_objectives_missing", "No spending objectives declared (data.objectives)")

    csf_ids = {t.key(row.get("id")) for row in csfs if t.text(row.get("id"))}
    for identifier in t.duplicates(t.text(row.get("id")) for row in csfs):
        say.error("bc_csf_duplicate", f"Critical success factor '{identifier}' is declared more than once")

    option_ids = {t.key(row.get("id")) for row in options if t.text(row.get("id"))}
    for identifier in t.duplicates(t.text(row.get("id")) for row in options):
        say.error("bc_option_duplicate", f"Option '{identifier}' is declared more than once")
    for row in options:
        identifier = t.text(row.get("id")) or "?"
        if not t.text(row.get("id")):
            say.error("bc_option_id_missing", f"An option has no id: {row}")
        if normalize_kind(row.get("kind")) is None:
            say.error(
                "bc_option_kind_invalid",
                f"Option {identifier} has kind '{t.text(row.get('kind'))}'; use {', '.join(KINDS)}",
            )
        met = [t.key(item) for item in t.items(row.get("meets"))]
        for item in met:
            if item not in csf_ids:
                say.error("bc_csf_unknown", f"Option {identifier} meets '{item}', which is not a declared critical success factor")
        shortlisted = t.boolean(row.get("shortlisted"))
        if t.text(row.get("shortlisted")) and shortlisted is None:
            say.error("bc_flag_invalid", f"Option {identifier} has shortlisted '{t.text(row.get('shortlisted'))}'; use yes or no")
        if shortlisted and csf_ids and set(csf_ids) - set(met) and normalize_kind(row.get("kind")) not in ("bau", "do-minimum"):
            say.warning(
                "bc_shortlist_fails_csf",
                f"Option {identifier} is shortlisted but does not meet every critical success factor",
            )
        if not shortlisted and not t.text(row.get("reason")):
            say.warning("bc_discard_unexplained", f"Option {identifier} is discarded without a reason")
        bias = t.text(row.get("optimism_bias"))
        bias_value = t.decimal(bias) if bias else None
        if bias and (bias_value is None or bias_value < 0):
            say.error("bc_optimism_invalid", f"Option {identifier} has optimism_bias '{bias}'; use a percentage of zero or more")

    shortlist = [row for row in options if t.boolean(row.get("shortlisted"))]
    kinds = {normalize_kind(row.get("kind")) for row in shortlist}
    if options:
        if "bau" not in kinds:
            say.warning(
                "bc_bau_missing",
                "The short list has no business-as-usual option; it is the benchmark every option is compared with",
            )
        if "do-minimum" not in kinds:
            say.warning("bc_do_minimum_missing", "The short list has no do-minimum option")
        preferred = [row for row in shortlist if normalize_kind(row.get("kind")) == "preferred"]
        if len(preferred) != 1:
            say.error(
                "bc_preferred_count",
                f"The short list has {len(preferred)} preferred options; name exactly one preferred way forward",
            )

    for flow in cashflows:
        option = t.key(flow.get("option"))
        if option not in option_ids:
            say.error("bc_cashflow_unknown", f"A cash flow names option '{t.text(flow.get('option'))}', which is not declared")
        year = t.decimal(flow.get("year"))
        if year is None or year < 0 or year != int(year):
            say.error("bc_cashflow_year_invalid", f"A cash flow of option '{t.text(flow.get('option'))}' has year '{t.text(flow.get('year'))}'")
        for field in ("costs", "benefits"):
            raw = t.text(flow.get(field))
            if raw and t.decimal(raw) is None:
                say.error("bc_cashflow_invalid", f"A cash flow of option '{t.text(flow.get('option'))}' has {field} '{raw}'")

    if stage in ("obc", "fbc") and shortlist:
        results = appraise(options, cashflows, _rate(ir.frontmatter))
        for row in shortlist:
            if t.key(row.get("id")) not in results:
                say.warning(
                    "bc_appraisal_missing",
                    f"Shortlisted option {t.text(row.get('id'))} has no cash flows; an outline business case appraises the short list",
                )
        preferred = [row for row in shortlist if normalize_kind(row.get("kind")) == "preferred"]
        if len(preferred) == 1 and t.key(preferred[0].get("id")) in results:
            best = max(results.values(), key=lambda entry: entry["npsv"])["npsv"]
            if results[t.key(preferred[0].get("id"))]["npsv"] < best:
                say.warning(
                    "bc_preferred_not_best",
                    "The preferred option does not have the highest net present social value; explain the "
                    "unmonetised costs and benefits that justify it",
                )
