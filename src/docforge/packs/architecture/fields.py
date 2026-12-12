"""Frontmatter fields for ADRs and SADs."""

from __future__ import annotations

from typing import Any, ClassVar, List, Optional, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docforge.packs.architecture.api_guidelines import ApiGuidelinesFields
from docforge.packs.architecture.app_portfolio import AppPortfolioFields
from docforge.packs.architecture.arch_contract import ArchContractFields
from docforge.packs.architecture.arch_review import ArchReviewFields
from docforge.packs.architecture.arch_vision import ArchVisionFields
from docforge.packs.architecture.bcdr import BcdrFields
from docforge.packs.architecture.business_case import BusinessCaseFields
from docforge.packs.architecture.capability_map import CapabilityMapFields
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin, numbered
from docforge.packs.architecture.data_architecture import DataArchitectureFields
from docforge.packs.architecture.domain_model import DomainModelFields
from docforge.packs.architecture.gap_analysis import GapAnalysisFields
from docforge.packs.architecture.interface_spec import InterfaceSpecFields
from docforge.packs.architecture.lld import LldFields
from docforge.packs.architecture.migration_plan import MigrationPlanFields
from docforge.packs.architecture.operating_model import OperatingModelFields
from docforge.packs.architecture.postmortem import PostmortemFields
from docforge.packs.architecture.principles import PrinciplesFields
from docforge.packs.architecture.quality_scenarios import QualityScenariosFields
from docforge.packs.architecture.readiness import ReadinessFields
from docforge.packs.architecture.reference_arch import ReferenceArchFields
from docforge.packs.architecture.rfc import RfcFields
from docforge.packs.architecture.risk_register import RiskRegisterFields
from docforge.packs.architecture.roadmap import RoadmapFields
from docforge.packs.architecture.tco import TcoFields
from docforge.packs.architecture.tech_debt_register import TechDebtRegisterFields
from docforge.packs.architecture.tech_eval import TechEvalFields
from docforge.packs.architecture.tech_standards import TechStandardsFields
from docforge.packs.architecture.threat_model import ThreatModelFields
from docforge.packs.architecture.value_stream import ValueStreamFields

ADR_STATUSES = ("proposed", "accepted", "rejected", "deprecated", "superseded")


def _adr_refs(value: Any) -> str:
    items = value if isinstance(value, (list, tuple)) else [value]
    return ", ".join(numbered("ADR")(item) for item in items)


class AdrFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the adr doc type, following MADR 4.0.0.

    MADR names the people around a decision ``decision-makers``, ``consulted`` and
    ``informed``. ``deciders`` is the MADR 3 name and is still accepted as an alias
    of ``decision_makers``.
    """

    # An ADR has no cover page; the Word renderer lists these under the title.
    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("adr_id", "Número", "Number", numbered("ADR")),
        ("status", "Estado", "Status", None),
        ("date", "Fecha", "Date", None),
        ("decision_makers", "Responsables de la decisión", "Decision makers", None),
        ("consulted", "Consultados", "Consulted", None),
        ("informed", "Informados", "Informed", None),
        ("supersedes", "Sustituye a", "Supersedes", _adr_refs),
        ("superseded_by", "Sustituido por", "Superseded by", _adr_refs),
    )

    model_config = ConfigDict(extra="forbid")

    adr_id: int = Field(..., description="ADR identifier integer")
    status: str = Field(..., description="ADR status (proposed, accepted, rejected, deprecated, superseded)")
    decision_makers: List[str] = Field(
        default_factory=list, description="Everyone involved in the decision (MADR decision-makers)"
    )
    consulted: List[str] = Field(
        default_factory=list,
        description="People whose opinions are sought, with two-way communication",
    )
    informed: List[str] = Field(
        default_factory=list,
        description="People kept up to date on progress, with one-way communication",
    )
    supersedes: Optional[Union[int, str, List[Union[int, str]]]] = Field(
        None, description="ID(s) of ADRs superseded by this record"
    )
    superseded_by: Optional[Union[int, str, List[Union[int, str]]]] = Field(
        None, description="ID(s) of ADRs that supersede this record"
    )
    tags: List[str] = Field(default_factory=list, description="Categorization tags")

    @model_validator(mode="before")
    @classmethod
    def _accept_madr3_deciders(cls, data: Any) -> Any:
        if not isinstance(data, dict) or "deciders" not in data:
            return data
        data = dict(data)
        deciders = data.pop("deciders")
        if data.get("decision_makers"):
            raise ValueError("Use decision_makers only; deciders is its MADR 3 name")
        data["decision_makers"] = deciders
        return data

    @field_validator("decision_makers", "consulted", "informed", mode="before")
    @classmethod
    def _one_name_is_a_list(cls, value: Any) -> Any:
        return [value] if isinstance(value, str) else value

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: str) -> str:
        cleaned = str(value or "").strip().lower()
        if cleaned not in ADR_STATUSES:
            valid = ", ".join(ADR_STATUSES)
            raise ValueError(f"Invalid status '{value}'. Must be one of: {valid}")
        return cleaned


class SadFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the sad doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="System name or title")
    version: Optional[str] = Field(None, description="Document or system version")
    status: Optional[str] = Field(None, description="Architecture status")
    owner: Optional[str] = Field(None, description="Architecture owner or principal architect")


FIELDS = {
    "adr": AdrFields,
    "sad": SadFields,
    "rfc": RfcFields,
    "tech-eval": TechEvalFields,
    "interface-spec": InterfaceSpecFields,
    "principles": PrinciplesFields,
    "arch-review": ArchReviewFields,
    "threat-model": ThreatModelFields,
    "capability-map": CapabilityMapFields,
    "tco": TcoFields,
    "roadmap": RoadmapFields,
    "lld": LldFields,
    "readiness": ReadinessFields,
    "arch-vision": ArchVisionFields,
    "arch-contract": ArchContractFields,
    "migration-plan": MigrationPlanFields,
    "bcdr": BcdrFields,
    "app-portfolio": AppPortfolioFields,
    "data-architecture": DataArchitectureFields,
    "postmortem": PostmortemFields,
    "reference-arch": ReferenceArchFields,
    "risk-register": RiskRegisterFields,
    "domain-model": DomainModelFields,
    "quality-scenarios": QualityScenariosFields,
    "gap-analysis": GapAnalysisFields,
    "value-stream": ValueStreamFields,
    "tech-debt-register": TechDebtRegisterFields,
    "tech-standards": TechStandardsFields,
    "business-case": BusinessCaseFields,
    "api-guidelines": ApiGuidelinesFields,
    "operating-model": OperatingModelFields,
}
