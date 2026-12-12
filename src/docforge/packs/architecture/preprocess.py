"""Markdown transforms for the architecture pack, run after data binding."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from docforge.packs.architecture.api_guidelines import expand_api_guidelines
from docforge.packs.architecture.app_portfolio import expand_portfolio_tables
from docforge.packs.architecture.arch_contract import expand_contract_signatures
from docforge.packs.architecture.arch_review import expand_arch_review_tables
from docforge.packs.architecture.arch_vision import expand_vision_stakeholder_map
from docforge.packs.architecture.bcdr import expand_bcdr_tables
from docforge.packs.architecture.business_case import expand_business_case
from docforge.packs.architecture.capability_map import expand_capability_map
from docforge.packs.architecture.data_architecture import (
    expand_data_architecture_tables,
)
from docforge.packs.architecture.domain_model import expand_domain_model
from docforge.packs.architecture.gap_analysis import expand_gap_analysis
from docforge.packs.architecture.interface_spec import expand_interface_operations
from docforge.packs.architecture.lld import expand_lld_traceability
from docforge.packs.architecture.migration_plan import expand_migration_plan
from docforge.packs.architecture.operating_model import expand_operating_model
from docforge.packs.architecture.postmortem import expand_postmortem_tables
from docforge.packs.architecture.principles import expand_principles
from docforge.packs.architecture.quality_scenarios import expand_quality_scenarios
from docforge.packs.architecture.readiness import expand_readiness_tables
from docforge.packs.architecture.reference_arch import expand_reference_arch_tables
from docforge.packs.architecture.risk_register import expand_risk_register_tables
from docforge.packs.architecture.roadmap import expand_roadmap_plan
from docforge.packs.architecture.standards import expand_standards
from docforge.packs.architecture.tco import expand_tco_summary
from docforge.packs.architecture.tech_debt_register import expand_tech_debt_register
from docforge.packs.architecture.tech_eval import expand_tech_eval_matrix
from docforge.packs.architecture.tech_standards import expand_tech_standards
from docforge.packs.architecture.threat_model import expand_threat_model_tables
from docforge.packs.architecture.value_stream import expand_value_stream

ADR_INDEX_MARKER = "<!-- adr-index -->"


def adr_directory(draft_path: Path, root: Optional[Path]) -> Optional[Path]:
    """The ADR folder a SAD indexes: ``adr/`` beside the draft, else ``workspace/adr/``."""
    candidates = [Path(draft_path).resolve().parent / "adr"]
    if root is not None:
        candidates.append(Path(root).resolve() / "workspace" / "adr")
    return next((path for path in candidates if path.is_dir()), None)


def expand_adr_index(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- adr-index -->`` in a SAD with the table of its ADRs."""
    if getattr(frontmatter, "doc_type", "") != "sad" or ADR_INDEX_MARKER not in markdown:
        return markdown
    from docforge.packs.architecture.checks import build_adr_index_table

    language = str(getattr(frontmatter, "language", "") or "").lower()
    adr_dir = adr_directory(draft_path, root)
    draft_dir = Path(draft_path).resolve().parent
    table = (
        build_adr_index_table(adr_dir, is_spanish=language.startswith("es"), link_from=draft_dir)
        if adr_dir is not None
        else ""
    )
    if not table or table.count("\n") < 2:
        table = "_No hay ADR registrados._" if language.startswith("es") else "_No ADRs recorded._"
    return markdown.replace(ADR_INDEX_MARKER, table)


PREPROCESSORS = [
    expand_standards,
    expand_adr_index,
    expand_tech_eval_matrix,
    expand_interface_operations,
    expand_principles,
    expand_arch_review_tables,
    expand_threat_model_tables,
    expand_capability_map,
    expand_tco_summary,
    expand_roadmap_plan,
    expand_lld_traceability,
    expand_readiness_tables,
    expand_vision_stakeholder_map,
    expand_contract_signatures,
    expand_migration_plan,
    expand_bcdr_tables,
    expand_portfolio_tables,
    expand_data_architecture_tables,
    expand_postmortem_tables,
    expand_reference_arch_tables,
    expand_risk_register_tables,
    expand_domain_model,
    expand_quality_scenarios,
    expand_gap_analysis,
    expand_value_stream,
    expand_tech_debt_register,
    expand_tech_standards,
    expand_business_case,
    expand_api_guidelines,
    expand_operating_model,
]
