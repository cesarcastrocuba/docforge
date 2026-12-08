"""Validation checks and ADR index helpers for the architecture pack."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from docforge.models.document import ValidationIssue
from docforge.packs.architecture.adr_registry import get_known_adr_ids
from docforge.packs.architecture.arch_review import check_arch_review
from docforge.packs.architecture.capability_map import check_capability_map
from docforge.packs.architecture.interface_spec import check_interface_spec
from docforge.packs.architecture.principles import check_principles
from docforge.packs.architecture.rfc import check_rfc
from docforge.packs.architecture.tech_eval import check_tech_eval
from docforge.packs.architecture.threat_model import check_threat_model
from docforge.packs.architecture.roadmap import check_roadmap
from docforge.packs.architecture.tco import check_tco
from docforge.packs.architecture.lld import check_lld
from docforge.packs.architecture.readiness import check_readiness
from docforge.packs.architecture.arch_vision import check_arch_vision
from docforge.packs.architecture.arch_contract import check_arch_contract
from docforge.packs.architecture.migration_plan import check_migration_plan
from docforge.packs.architecture.bcdr import check_bcdr
from docforge.packs.architecture.app_portfolio import check_app_portfolio
from docforge.packs.architecture.data_architecture import check_data_architecture
from docforge.packs.architecture.postmortem import check_postmortem
from docforge.packs.architecture.reference_arch import check_reference_arch
from docforge.packs.architecture.risk_register import check_risk_register
from docforge.packs.architecture.domain_model import check_domain_model
from docforge.packs.architecture.quality_scenarios import check_quality_scenarios
from docforge.packs.architecture.gap_analysis import check_gap_analysis
from docforge.packs.architecture.value_stream import check_value_stream
from docforge.packs.architecture.tech_debt_register import check_tech_debt_register
from docforge.packs.architecture.tech_standards import check_tech_standards
from docforge.packs.architecture.business_case import check_business_case
from docforge.packs.architecture.api_guidelines import check_api_guidelines
from docforge.packs.architecture.operating_model import check_operating_model


def _extract_section_content(markdown: str, section_pattern: str) -> Optional[str]:
    """Extract content under a section heading matching pattern until next heading of same or higher level."""
    lines = markdown.splitlines()
    target_level: Optional[int] = None
    start_idx: Optional[int] = None

    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            heading_text = m.group(2)
            if start_idx is None:
                if re.search(section_pattern, heading_text, re.IGNORECASE):
                    target_level = level
                    start_idx = i + 1
            else:
                if level <= (target_level or 1):
                    return "\n".join(lines[start_idx:i])

    if start_idx is not None:
        return "\n".join(lines[start_idx:])
    return None


def _extract_subheadings(section_text: str) -> List[str]:
    """Find all subheadings (### ...) inside a section."""
    headings = []
    for line in section_text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)", line)
        if m:
            clean = re.sub(r"\{#[^}]+\}", "", m.group(1)).strip()
            if clean:
                headings.append(clean)
    return headings


def _extract_list_items(section_text: str) -> List[str]:
    """Top-level bullet items inside a section, without inline Markdown emphasis."""
    items = []
    for line in section_text.splitlines():
        m = re.match(r"^[-*+]\s+(.*)", line)
        if m:
            clean = re.sub(r"[*_`]", "", m.group(1)).strip()
            if clean:
                items.append(clean)
    return items


def build_adr_index_table(
    adr_dir: Path, is_spanish: bool = False, link_from: Optional[Path] = None
) -> str:
    """Generate Markdown table listing ADRs in adr_dir: id, title linked by name, status, date.

    Links are relative to ``link_from`` (the SAD's folder); without it they assume
    the SAD lives in ``workspace/sad/<slug>/``.
    """
    records: List[Dict[str, Any]] = []
    if adr_dir.is_dir():
        for item in sorted(adr_dir.iterdir()):
            if item.is_dir():
                draft = item / "draft.md"
                if draft.is_file():
                    try:
                        match = re.match(r"^---\s*\n(.*?)\n---\s*\n", draft.read_text(encoding="utf-8"), re.DOTALL)
                        if match:
                            data = yaml.safe_load(match.group(1)) or {}
                            if isinstance(data, dict):
                                adr_id = int(data.get("adr_id", 0))
                                title = data.get("title", item.name)
                                status = data.get("status", "proposed")
                                date_val = data.get("date", "")
                                rel_link = (
                                    Path(os.path.relpath(draft, link_from)).as_posix()
                                    if link_from is not None
                                    else f"../../adr/{item.name}/draft.md"
                                )
                                records.append({
                                    "id": adr_id,
                                    "num": f"ADR-{adr_id:04d}",
                                    "title": title,
                                    "link": rel_link,
                                    "status": status,
                                    "date": str(date_val),
                                })
                    except Exception:
                        pass

    records.sort(key=lambda r: r["id"])

    th_id = "ID"
    th_title = "Título" if is_spanish else "Title"
    th_status = "Estado" if is_spanish else "Status"
    th_date = "Fecha" if is_spanish else "Date"

    lines = [
        f"| {th_id} | {th_title} | {th_status} | {th_date} |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for r in records:
        lines.append(f"| {r['num']} | [{r['title']}]({r['link']}) | {r['status']} | {r['date']} |")

    return "\n".join(lines)


def expand_adr_index(markdown: str, root: Path, is_spanish: bool = False) -> str:
    """Expand <!-- adr-index --> placeholder with the table of ADRs found in workspace/adr/."""
    if "<!-- adr-index -->" not in markdown:
        return markdown

    adr_dir = root / "workspace" / "adr"
    if not adr_dir.is_dir():
        adr_dir = root / "examples" / "architecture" / "adr"

    table = build_adr_index_table(adr_dir, is_spanish=is_spanish)
    return markdown.replace("<!-- adr-index -->", table)


def check_adr(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate ADR specific rules: adr_superseded_link, adr_option_chosen."""
    fm = ir.frontmatter
    content = ir.markdown_content
    source_file = ir.source_file or Path("draft.md")

    # 1. adr_superseded_link: an error when status: superseded lacks superseded_by
    status = getattr(fm, "status", None)
    if status == "superseded":
        superseded_by = getattr(fm, "superseded_by", None)
        if not superseded_by:
            issue = ValidationIssue(
                level="error",
                rule="adr_superseded_link",
                message="ADR with status 'superseded' must declare 'superseded_by'",
            )
            report.issues.append(issue)
            report.is_valid = False

    # 2. adr_option_chosen: an error when the decision outcome names no option listed under considered options
    options_text = _extract_section_content(content, r"(considered\s+options|opciones\s+consideradas)")
    outcome_text = _extract_section_content(content, r"(decision\s+outcome|decisi[oó]n\s+tomada)")

    if outcome_text:
        # The choice is stated before the Consequences and Confirmation subsections.
        outcome_text = re.split(r"^#{1,6}\s", outcome_text, maxsplit=1, flags=re.MULTILINE)[0]

    if options_text and outcome_text:
        # MADR 4 lists the options as bullets; older records used one subheading each.
        headings = _extract_subheadings(options_text) or _extract_list_items(options_text)
        if headings:
            # Match option headings, not fuzzily
            matched = False
            for h in headings:
                # Direct match with full heading or without prefix Option N: / Opción N:
                core_name = re.sub(r"^(option|opci[oó]n)\s*\d*\s*[:\-–]\s*", "", h, flags=re.IGNORECASE).strip()
                if h in outcome_text or (core_name and core_name in outcome_text):
                    matched = True
                    break
            if not matched:
                issue = ValidationIssue(
                    level="error",
                    rule="adr_option_chosen",
                    message="Decision outcome names no option listed under considered options",
                )
                report.issues.append(issue)
                report.is_valid = False


def _section_by_id(markdown: str, section_id: str, titles: str) -> Optional[str]:
    """Content under the section's heading, found by ``{#sec-<id>}`` or by its title."""
    pattern = rf"\{{#sec-{re.escape(section_id)}\}}|^(?:\d+(?:\.\d+)*\.?\s+)?(?:{titles})\s*(?:\{{|$)"
    return _extract_section_content(markdown, pattern)


def _has_diagram(text: Optional[str], diagram_type: str) -> bool:
    return bool(text) and re.search(rf"^type:\s*{re.escape(diagram_type)}\s*$", text, re.MULTILINE) is not None


# arc42 places the system context in section 3 and the level 1 white box in section 5.
_REQUIRED_VIEWS = (
    (
        "context_and_scope",
        r"context\s+and\s+scope|alcance\s+y\s+contexto(?:\s+del\s+sistema)?",
        "c4-context",
        "c4-context diagram in Context and Scope (arc42 section 3)",
    ),
    (
        "building_block_view",
        r"building\s+block\s+view|vista\s+de\s+bloques(?:\s+de\s+construcci[oó]n)?",
        "c4-container",
        "c4-container diagram in Building Block View (arc42 section 5)",
    ),
)


def check_sad(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate SAD specific rules: sad_view_missing, sad_view_uncaptioned, adr_reference_unknown."""
    content = ir.markdown_content
    source_file = ir.source_file or Path("draft.md")

    # 1. sad_view_missing: each arc42 view section holds its C4 diagram.
    missing = [
        message
        for section_id, titles, diagram_type, message in _REQUIRED_VIEWS
        if not _has_diagram(_section_by_id(content, section_id, titles), diagram_type)
    ]
    if missing:
        report.issues.append(
            ValidationIssue(
                level="error",
                rule="sad_view_missing",
                message=f"Missing required architecture view diagram(s): {', '.join(missing)}",
            )
        )
        report.is_valid = False

    # 2. sad_view_uncaptioned: a diagram without an id cannot be captioned or cited.
    for block in re.findall(r"```(?:diagram|c4-[a-z]+)\n(.*?)\n```", content, re.DOTALL):
        if not re.search(r"^\s*id:\s*([A-Za-z0-9_-]+)", block, re.MULTILINE):
            report.issues.append(
                ValidationIssue(
                    level="warning",
                    rule="sad_view_uncaptioned",
                    message="Architecture view diagram lacks a caption id (id: fig-...)",
                )
            )

    # 3. adr_reference_unknown: reference ADR-NNNN to an id that does not exist
    adr_refs = re.findall(r"\bADR-(\d{1,4})\b", content)
    if adr_refs:
        draft_dir = source_file.parent if source_file else None
        known_ids = get_known_adr_ids(root, draft_dir)
        for ref_str in set(adr_refs):
            ref_id = int(ref_str)
            if ref_id not in known_ids:
                issue = ValidationIssue(
                    level="error",
                    rule="adr_reference_unknown",
                    message=f"Reference to unknown ADR: ADR-{ref_id:04d}",
                )
                report.issues.append(issue)
                report.is_valid = False


def check_standards_stated(ir: Any, root: Optional[Path], report: Any) -> None:
    """standards_not_stated: the type follows standards the draft never names."""
    from docforge.packs.architecture.standards import STANDARDS_MARKER
    from docforge.profiles import ProfileError, get_profile

    try:
        standards = get_profile(getattr(ir.frontmatter, "doc_type", ""), root).standards
    except ProfileError:
        return
    source = ir.source_file
    text = source.read_text(encoding="utf-8") if source and Path(source).is_file() else ir.markdown_content
    if standards and STANDARDS_MARKER not in text:
        names = ", ".join(item.name for item in standards)
        report.issues.append(
            ValidationIssue(
                level="warning",
                rule="standards_not_stated",
                message=(
                    f"This type follows {names}, but the draft does not say so. "
                    f"Add {STANDARDS_MARKER} where the document states its scope or method."
                ),
            )
        )


def check(
    *,
    ir: Any,
    output_dir: Path,
    root: Optional[Path],
    report: Any,
    generate_previews: bool = True,
) -> None:
    """Run architecture pack validation checks."""
    doc_type = getattr(ir.frontmatter, "doc_type", "")
    check_standards_stated(ir, root, report)
    if doc_type == "adr":
        check_adr(ir, root, report)
    elif doc_type == "sad":
        check_sad(ir, root, report)
    elif doc_type == "rfc":
        check_rfc(ir, root, report)
    elif doc_type == "tech-eval":
        check_tech_eval(ir, root, report)
    elif doc_type == "interface-spec":
        check_interface_spec(ir, root, report)
    elif doc_type == "principles":
        check_principles(ir, root, report)
    elif doc_type == "arch-review":
        check_arch_review(ir, root, report)
    elif doc_type == "threat-model":
        check_threat_model(ir, root, report)
    elif doc_type == "capability-map":
        check_capability_map(ir, root, report)
    elif doc_type == "tco":
        check_tco(ir, root, report)
    elif doc_type == "roadmap":
        check_roadmap(ir, root, report)
    elif doc_type == "lld":
        check_lld(ir, root, report)
    elif doc_type == "readiness":
        check_readiness(ir, root, report)
    elif doc_type == "arch-vision":
        check_arch_vision(ir, root, report)
    elif doc_type == "arch-contract":
        check_arch_contract(ir, root, report)
    elif doc_type == "migration-plan":
        check_migration_plan(ir, root, report)
    elif doc_type == "bcdr":
        check_bcdr(ir, root, report)
    elif doc_type == "app-portfolio":
        check_app_portfolio(ir, root, report)
    elif doc_type == "data-architecture":
        check_data_architecture(ir, root, report)
    elif doc_type == "postmortem":
        check_postmortem(ir, root, report)
    elif doc_type == "reference-arch":
        check_reference_arch(ir, root, report)
    elif doc_type == "risk-register":
        check_risk_register(ir, root, report)
    elif doc_type == "domain-model":
        check_domain_model(ir, root, report)
    elif doc_type == "quality-scenarios":
        check_quality_scenarios(ir, root, report)
    elif doc_type == "gap-analysis":
        check_gap_analysis(ir, root, report)
    elif doc_type == "value-stream":
        check_value_stream(ir, root, report)
    elif doc_type == "tech-debt-register":
        check_tech_debt_register(ir, root, report)
    elif doc_type == "tech-standards":
        check_tech_standards(ir, root, report)
    elif doc_type == "business-case":
        check_business_case(ir, root, report)
    elif doc_type == "api-guidelines":
        check_api_guidelines(ir, root, report)
    elif doc_type == "operating-model":
        check_operating_model(ir, root, report)


CHECKS = [check]
