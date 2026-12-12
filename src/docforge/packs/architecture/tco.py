"""Total cost of ownership (TCO) and business case, doc type ``tco``.

The model follows the FinOps Foundation TCO categories (capex and opex, direct
and indirect), the standard NPV and ROI formulas and ISO 4217 currency codes.
The generated tables are computed from the draft's declared data files, so the
draft never carries hand-copied totals.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.data import money as format_money
from docforge.data import percent as format_percent
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

TCO_MARKER = "<!-- tco-summary -->"
TCO_SUMMARY_ID = "tbl-tco-comparison"

# Active ISO 4217 currency codes (including fund, metal and testing codes).
ISO_4217_CODES = frozenset(
    """
    AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB
    BOV BRL BSD BTN BWP BYN BZD CAD CDF CHE CHF CHW CLF CLP CNY COP COU CRC CUC
    CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF
    GTQ GYD HKD HNL HRK HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR
    KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP
    MRU MUR MVR MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP
    PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SLL SOS SRD
    SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD USN UYI
    UYU UYW UZS VED VES VND VUV WST XAF XAG XAU XBA XBB XBC XBD XCD XDR XOF XPD
    XPF XPT XSU XTS XUA XXX YER ZAR ZMW ZWL
    """.split()
)


class TcoFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the tco doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("currency", "Moneda", "Currency", None),
        ("horizon_years", "Horizonte (años)", "Horizon (years)", None),
        ("discount_rate", "Tasa de descuento (%)", "Discount rate (%)", None),
        ("scenarios", "Escenarios", "Scenarios", None),
    )

    model_config = ConfigDict(extra="forbid")

    currency: str = Field(..., description="ISO 4217 currency code for every amount")
    horizon_years: int = Field(
        ..., ge=1, le=10, description="Years the cost model covers, from 1 to 10"
    )
    discount_rate: Optional[float] = Field(
        None, ge=0, le=100, description="Annual discount rate in percent, for NPV"
    )
    scenarios: List[str] = Field(
        default_factory=lambda: ["baseline"],
        description="Scenario names compared in the cost model",
    )

    @field_validator("scenarios")
    @classmethod
    def _unique_scenarios(cls, value: List[str]) -> List[str]:
        cleaned = [str(item).strip() for item in value]
        if not cleaned or any(not item for item in cleaned):
            raise ValueError("must name at least one non-empty scenario")
        lowered = [item.casefold() for item in cleaned]
        if len(set(lowered)) != len(lowered):
            raise ValueError("cannot repeat a scenario name")
        return cleaned


@dataclass
class ScenarioModel:
    """The annual figures of one scenario, computed from the cost and benefit rows."""

    name: str
    capex: Dict[int, float] = field(default_factory=dict)
    opex: Dict[int, float] = field(default_factory=dict)
    benefits: Dict[int, float] = field(default_factory=dict)

    def total(self, year: int) -> float:
        return self.capex.get(year, 0.0) + self.opex.get(year, 0.0)

    def benefit(self, year: int) -> float:
        return self.benefits.get(year, 0.0)

    def has_costs(self) -> bool:
        return bool(self.capex or self.opex)

    def has_benefits(self) -> bool:
        return bool(self.benefits)

    def total_cost(self) -> float:
        return sum(self.total(year) for year in self.years())

    def total_benefit(self) -> float:
        return sum(self.benefit(year) for year in self.years())

    def years(self) -> List[int]:
        return sorted(set(self.capex) | set(self.opex) | set(self.benefits))

    def cumulative_cost(self, last_year: int) -> float:
        return sum(self.total(year) for year in range(1, last_year + 1))

    def npv(self, discount_rate: Optional[float]) -> float:
        if discount_rate is None:
            return self.total_cost()
        return sum(
            self.total(year) / ((1 + discount_rate / 100) ** year) for year in self.years()
        )

    def cumulative_benefit(self, last_year: int) -> float:
        return sum(self.benefit(year) for year in range(1, last_year + 1))

    def payback_year(self, horizon: int) -> Optional[int]:
        for year in range(1, horizon + 1):
            if self.cumulative_benefit(year) >= self.cumulative_cost(year):
                return year
        return None


def _language(frontmatter: Any) -> str:
    return str(getattr(frontmatter, "language", "") or "en")


def _declared(frontmatter: Any, name: str) -> Optional[Dict[str, str]]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get(name) if isinstance(data, Mapping) else None
    return {name: str(path)} if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path], name: str
) -> Optional[List[Dict[str, Any]]]:
    """The rows of one declared data file, or None when the draft declares none."""
    from docforge.data import DataError, load_data

    declared = _declared(frontmatter, name)
    if declared is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", f"'{name}' needs the draft path")
    rows = load_data(Path(draft_path), declared, root)[name]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", f"data '{name}' must be a list of rows")
    return rows


def _normalize_number(token: str) -> str:
    groups = re.split(r"[.,]", token)
    if len(groups) > 1:
        if all(len(group) == 3 for group in groups[1:]) and len(groups[0]) <= 3 and groups[0] != "0":
            token = "".join(groups)
        else:
            token = "".join(groups[:-1]) + "." + groups[-1]
    if "." in token:
        return token.rstrip("0").rstrip(".") or "0"
    return token.lstrip("0") or "0"


def _amount(value: Any, field_name: str = "amount") -> float:
    """A number from a data cell, reading both European and English separators."""
    from docforge.data import DataError

    if isinstance(value, bool) or value is None:
        raise DataError("data_type", f"'{field_name}' is not a number: {value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"[^\d.,+\-]", "", str(value))
    match = re.search(r"[+-]?\d+(?:[.,]\d+)*", text)
    if match is None:
        raise DataError("data_type", f"'{field_name}' is not a number: {value!r}")
    try:
        return float(_normalize_number(match.group(0)))
    except ValueError as error:
        raise DataError("data_type", f"'{field_name}' is not a number: {value!r}") from error


def _scenario_index(scenarios: Sequence[str]) -> Dict[str, str]:
    return {str(name).strip().casefold(): str(name) for name in scenarios if str(name).strip()}


def normalize_scenario(name: str) -> str:
    return str(name).strip().casefold()


def _kind(row: Mapping[str, Any], issues: Optional[List[str]] = None) -> str:
    value = str(row.get("kind", "") or "").strip().lower()
    if value in ("capex", "opex"):
        return value
    if issues is not None:
        issues.append(str(row.get("item", "") or ""))
    return "opex"


def build_models(
    costs: Sequence[Mapping[str, Any]],
    benefits: Sequence[Mapping[str, Any]],
    scenarios: Sequence[str],
    horizon: int,
) -> Tuple[List[ScenarioModel], List[str]]:
    """Aggregate the rows per scenario and year; return the models and bad ``kind`` rows."""
    declared = _scenario_index(scenarios)
    models: Dict[str, ScenarioModel] = {
        name: ScenarioModel(name=name) for name in declared.values()
    }
    invalid_kinds: List[str] = []
    for row in costs:
        key = normalize_scenario(row.get("scenario", ""))
        if key not in declared:
            continue
        try:
            year = int(str(row.get("year", "")).strip())
        except ValueError:
            continue
        if not 1 <= year <= horizon:
            continue
        amount = _amount(row.get("amount"))
        model = models[declared[key]]
        kind = _kind(row, invalid_kinds)
        target = model.capex if kind == "capex" else model.opex
        target[year] = target.get(year, 0.0) + amount

    for row in benefits:
        key = normalize_scenario(row.get("scenario", ""))
        if key not in declared:
            continue
        try:
            year = int(str(row.get("year", "")).strip())
        except ValueError:
            continue
        if not 1 <= year <= horizon:
            continue
        amount = _amount(row.get("amount"))
        model = models[declared[key]]
        model.benefits[year] = model.benefits.get(year, 0.0) + amount

    ordered = [models[name] for name in declared.values() if models[name].has_costs()]
    return ordered, invalid_kinds


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").strip()


def _table(
    headers: Sequence[str],
    aligns: Sequence[str],
    rows: Sequence[Sequence[str]],
    caption: str,
    caption_id: str,
) -> str:
    separator = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(_cell(header) for header in headers) + " |",
        "| " + " | ".join(separator[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows)
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def _caption_scenario(name: str, is_spanish: bool) -> str:
    return (
        f"{name} — perfil anual de costes"
        if is_spanish
        else f"{name} — annual cost profile"
    )


def build_tco_summary(
    *,
    costs: Optional[Sequence[Mapping[str, Any]]],
    benefits: Optional[Sequence[Mapping[str, Any]]],
    scenarios: Sequence[str],
    horizon: int,
    currency: str,
    discount_rate: Optional[float],
    language: str,
) -> str:
    """The Markdown tables that replace ``<!-- tco-summary -->``."""

    def money(value: Any, currency: str) -> str:
        return format_money(value, currency, language)

    def percent(value: Any, decimals: int) -> str:
        return format_percent(value, decimals, language)

    is_spanish = language.lower().startswith("es")
    code = str(currency or "EUR").upper()

    models, _invalid = build_models(costs or [], benefits or [], scenarios, horizon)
    if not models:
        return (
            "_No se han declarado datos de costes: añade `data.costs` con las columnas "
            "escenario, categoría, concepto, año, importe y tipo._"
            if is_spanish
            else "_No cost data declared: add `data.costs` with the columns scenario, "
            "category, item, year, amount and kind._"
        )

    with_benefits = any(model.has_benefits() for model in models)

    summary_headers = ["Escenario" if is_spanish else "Scenario", "Coste total" if is_spanish else "Total cost"]
    summary_aligns = ["left", "right"]
    if discount_rate is not None:
        summary_headers.append("VAN" if is_spanish else "NPV")
        summary_aligns.append("right")
    if with_benefits:
        summary_headers += (
            ["Beneficios totales", "ROI", "Recuperación (año)"]
            if is_spanish
            else ["Total benefits", "ROI", "Payback (year)"]
        )
        summary_aligns += ["right", "right", "right"]

    summary_rows: List[List[str]] = []
    for model in models:
        row = [model.name, money(model.total_cost(), code)]
        if discount_rate is not None:
            row.append(money(model.npv(discount_rate), code))
        if with_benefits:
            benefit_total = model.total_benefit()
            roi = (
                (benefit_total - model.total_cost()) / model.total_cost() * 100
                if model.total_cost()
                else 0.0
            )
            payback = model.payback_year(horizon)
            row += [
                money(benefit_total, code),
                percent(roi, 1),
                str(payback) if payback is not None else "—",
            ]
        summary_rows.append(row)

    tables = [
        _table(
            summary_headers,
            summary_aligns,
            summary_rows,
            "Comparación de escenarios" if is_spanish else "Scenario comparison",
            TCO_SUMMARY_ID,
        )
    ]

    for index, model in enumerate(models, start=1):
        headers = [
            "Año" if is_spanish else "Year",
            "CAPEX",
            "OPEX",
            "Total",
            "Acumulado" if is_spanish else "Cumulative",
        ]
        aligns = ["right"] * 5

        rows: List[List[str]] = []
        cumulative = 0.0
        for year in range(1, horizon + 1):
            capex = model.capex.get(year, 0.0)
            opex = model.opex.get(year, 0.0)
            total = capex + opex
            cumulative += total
            rows.append(
                [
                    str(year),
                    money(capex, code),
                    money(opex, code),
                    money(total, code),
                    money(cumulative, code),
                ]
            )

        rows.append(
            [
                "**Total**",
                f"**{money(sum(model.capex.values()), code)}**",
                f"**{money(sum(model.opex.values()), code)}**",
                f"**{money(model.total_cost(), code)}**",
                f"**{money(cumulative, code)}**",
            ]
        )

        tables.append(
            _table(
                headers,
                aligns,
                rows,
                _caption_scenario(model.name, is_spanish),
                f"tbl-tco-{index}",
            )
        )
    return "\n\n".join(tables)


@dataclass
class TcoFacts:
    """Everything the checks need from one draft, loaded once."""

    costs: List[Dict[str, Any]]
    benefits: List[Dict[str, Any]]
    invalid_kinds: List[str]


def load_facts(ir: Any, root: Optional[Path]) -> TcoFacts:
    draft_path = ir.source_file
    costs = load_rows(ir.frontmatter, draft_path, root, "costs") or []
    benefits = load_rows(ir.frontmatter, draft_path, root, "benefits") or []
    _models, invalid_kinds = build_models(
        costs, benefits, getattr(ir.frontmatter, "scenarios", []) or [], _horizon(ir)
    )
    return TcoFacts(costs=costs, benefits=benefits, invalid_kinds=invalid_kinds)


def _horizon(ir: Any) -> int:
    return int(getattr(ir.frontmatter, "horizon_years", 0) or 0)


def _is_empty_section(markdown: str, section_id: str, titles: Sequence[str]) -> Optional[bool]:
    """True when a section exists but has no visible text; None when it is absent."""
    lines = markdown.splitlines()
    heading = re.compile(r"^(#{1,6})\s+(.*)$")
    for index, line in enumerate(lines):
        match = heading.match(line)
        if match is None:
            continue
        text = match.group(2)
        found = f"{{#{section_id}}}" in text or any(
            title.casefold() in text.casefold() for title in titles
        )
        if not found:
            continue
        level = len(match.group(1))
        body: List[str] = []
        for following in lines[index + 1 :]:
            next_heading = heading.match(following)
            if next_heading is not None and len(next_heading.group(1)) <= level:
                break
            body.append(following)
        visible = re.sub(r"<!--.*?-->", "", "\n".join(body), flags=re.DOTALL).strip()
        return not visible
    return None


def check_tco(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the tco rules: currency, horizon, scenarios and assumptions."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    frontmatter = ir.frontmatter
    currency = str(getattr(frontmatter, "currency", "") or "").strip()
    if not re.fullmatch(r"[A-Za-z]{3}", currency) or currency.upper() not in ISO_4217_CODES:
        issue(
            "error",
            "tco_currency_invalid",
            f"Currency '{currency}' is not a three-letter ISO 4217 code",
        )

    horizon = _horizon(ir)
    scenarios = list(getattr(frontmatter, "scenarios", []) or [])
    declared = _scenario_index(scenarios)

    try:
        facts = load_facts(ir, root)
    except DataError as error:
        issue("error", "tco_data", str(error))
        return

    for name in facts.invalid_kinds:
        issue(
            "warning",
            "tco_kind_invalid",
            f"Cost item '{name}' has no kind 'capex' or 'opex'; counted as opex",
        )

    unknown_scenarios: List[str] = []
    bad_years: List[str] = []
    for row in [*facts.costs, *facts.benefits]:
        try:
            year = int(str(row.get("year", "")).strip())
        except ValueError:
            year = -1
        if not 1 <= year <= horizon:
            bad_years.append(str(row.get("year", "")).strip())
        scenario = normalize_scenario(str(row.get("scenario", "")).strip())
        if scenario not in declared:
            unknown_scenarios.append(str(row.get("scenario", "")).strip())
    if unknown_scenarios:
        names = sorted(set(unknown_scenarios))
        issue(
            "error",
            "tco_unknown_scenario",
            "Scenario(s) not declared in 'scenarios': " + ", ".join(repr(name) for name in names[:5]),
        )
    if bad_years:
        years = sorted(set(bad_years))
        issue(
            "error",
            "tco_year_out_of_horizon",
            f"Year(s) outside 1..{horizon}: " + ", ".join(repr(value) for value in years[:5]),
        )

    empty = _is_empty_section(
        ir.markdown_content,
        "sec-scope_and_assumptions",
        ("Scope and Assumptions", "Alcance y Supuestos"),
    )
    if empty:
        issue(
            "warning",
            "tco_assumptions_missing",
            "The scope and assumptions section is empty; document the TCO assumptions",
        )


def expand_tco_summary(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- tco-summary -->`` with the tables computed from ``data.costs``."""
    if getattr(frontmatter, "doc_type", "") != "tco" or TCO_MARKER not in markdown:
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    try:
        costs = load_rows(frontmatter, draft_path, root, "costs")
        benefits = load_rows(frontmatter, draft_path, root, "benefits")
        table = build_tco_summary(
            costs=costs,
            benefits=benefits,
            scenarios=list(getattr(frontmatter, "scenarios", []) or []),
            horizon=int(getattr(frontmatter, "horizon_years", 0) or 0),
            currency=str(getattr(frontmatter, "currency", "") or "EUR"),
            discount_rate=getattr(frontmatter, "discount_rate", None),
            language=_language(frontmatter),
        )
    except DataError as error:
        raise PackError(str(error)) from error
    return markdown.replace(TCO_MARKER, table)


__all__ = [
    "ISO_4217_CODES",
    "TcoFields",
    "build_models",
    "build_tco_summary",
    "check_tco",
    "expand_tco_summary",
    "load_rows",
]
