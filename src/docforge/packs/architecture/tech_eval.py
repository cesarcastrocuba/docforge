"""Technology evaluation (tech-eval) document type for the architecture pack.

Follows weighted-sum multi-criteria decision analysis (MCDA / weighted decision matrix),
with criteria grouped by ISO/IEC 25010:2023 product quality characteristics plus cost and vendor/community.
"""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Tuple, Union

import yaml
from pydantic import BaseModel, ConfigDict, Field

from docforge.data import number as format_number
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.adr_registry import get_known_adr_ids
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin, numbered

TECH_EVAL_MATRIX_MARKER = "<!-- tech-eval-matrix -->"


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


class TechEvalFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the tech-eval doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("question", "Pregunta", "Question", None),
        ("options", "Opciones", "Options", None),
        ("recommendation", "Recomendación", "Recommendation", None),
        ("related_adr", "ADR relacionado", "Related ADR", numbered("ADR")),
    )

    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., description="The decision question being evaluated")
    options: List[str] = Field(..., description="List of options being evaluated")
    scale: str = Field("1-5", description="Scoring scale (e.g. '1-5' or '1-10')")
    recommendation: str = Field(..., description="Recommended option name")
    related_adr: Optional[Union[int, str]] = Field(None, description="Related ADR id")


def parse_scale(scale_str: str) -> Tuple[float, float]:
    """Parse minimum and maximum bounds from scale string like '1-5' or '1-10'."""
    m = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)\s*[-–]\s*([+-]?\d+(?:\.\d+)?)\s*$", str(scale_str))
    if m:
        return float(m.group(1)), float(m.group(2))
    return 1.0, 5.0


def load_scores(
    draft_path: Path, scores_ref: str, root: Optional[Path] = None
) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
    """Load scores matrix from CSV or YAML file. Returns (rows, error_message)."""
    from docforge.data import DataError, load_xlsx, split_sheet

    scores_ref, sheet = split_sheet(scores_ref)
    candidates = [
        Path(draft_path).resolve().parent / scores_ref,
    ]
    if root is not None:
        candidates.append(Path(root).resolve() / scores_ref)
        candidates.append(Path(root).resolve() / "workspace" / scores_ref)

    file_path = next((p for p in candidates if p.is_file()), None)
    if file_path is None:
        return None, f"Scores data file not found: {scores_ref}"

    suffix = file_path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        try:
            rows = load_xlsx(file_path, sheet, None)
        except DataError as error:
            return None, error.message
        return [{k: (v if isinstance(v, str) else ("" if v is None else v)) for k, v in row.items()} for row in rows], None
    if sheet is not None:
        return None, f"only a workbook has sheets; drop '#{sheet}'"
    try:
        content = file_path.read_text(encoding="utf-8")
        if suffix == ".csv":
            reader = csv.DictReader(content.splitlines())
            rows = []
            for r in reader:
                cleaned = {k.strip(): (v.strip() if v is not None else "") for k, v in r.items() if k}
                rows.append(cleaned)
            return rows, None
        elif suffix in (".yaml", ".yml"):
            data = yaml.safe_load(content)
            if isinstance(data, list):
                return data, None
            elif isinstance(data, dict):
                for k in ("scores", "criteria", "matrix"):
                    if isinstance(data.get(k), list):
                        return data[k], None
            return None, "YAML scores file must contain a list of criteria rows"
        else:
            return None, f"Unsupported file format for scores: {suffix}"
    except Exception as exc:
        return None, f"Failed to read scores data: {exc}"


def compute_scores_matrix(
    rows: List[Dict[str, Any]],
    options: List[str],
    scale_str: str = "1-5",
    language: str = "en",
) -> Tuple[str, Dict[str, float], List[str]]:
    """Compute weighted totals, ranks, and generated Markdown table for the evaluation matrix."""
    is_es = (language or "").lower().startswith("es")
    weights_sum = 0.0
    parsed_rows: List[Dict[str, Any]] = []

    for r in rows:
        w_raw = str(r.get("weight", "0")).strip().replace("%", "")
        try:
            w_val = float(w_raw)
        except ValueError:
            w_val = 0.0
        weights_sum += w_val
        parsed_rows.append({"row": r, "weight": w_val})

    # Determine normalization mode
    if math.isclose(weights_sum, 1.0, abs_tol=0.005):
        norm_factor = 1.0
        sum_mode = "1"
    else:
        norm_factor = 100.0 if math.isclose(weights_sum, 100.0, abs_tol=0.05) else 100.0
        sum_mode = "100"

    totals: Dict[str, float] = {opt: 0.0 for opt in options}
    for item in parsed_rows:
        r = item["row"]
        norm_w = item["weight"] / norm_factor
        for opt in options:
            raw_s = str(r.get(opt, "0")).strip()
            try:
                s_val = float(raw_s)
            except ValueError:
                s_val = 0.0
            totals[opt] += norm_w * s_val

    # Find highest score and ranks
    max_total = max(totals.values()) if totals else 0.0
    sorted_opts = sorted(options, key=lambda opt: totals[opt], reverse=True)
    ranks: Dict[str, int] = {}
    current_rank = 1
    for i, opt in enumerate(sorted_opts):
        if i > 0 and math.isclose(totals[opt], totals[sorted_opts[i - 1]], abs_tol=1e-5):
            ranks[opt] = ranks[sorted_opts[i - 1]]
        else:
            ranks[opt] = current_rank
        current_rank += 1

    # Build Markdown table
    th_crit = "Criterio" if is_es else "Criterion"
    th_group = "Grupo" if is_es else "Group"
    th_weight = "Ponderación" if is_es else "Weight"

    header_cols = [th_crit, th_group, th_weight] + options
    sep_cols = [":---", ":---", ":---:"] + [":---:"] * len(options)

    table_lines = [
        "| " + " | ".join(header_cols) + " |",
        "| " + " | ".join(sep_cols) + " |",
    ]

    for item in parsed_rows:
        r = item["row"]
        crit = str(r.get("criterion", "")).strip()
        group = str(r.get("group", "")).strip()
        w_val = item["weight"]

        if sum_mode == "100":
            w_disp = f"{format_number(w_val, 0 if w_val.is_integer() else 1, language)}%"
        else:
            w_pct = w_val * 100
            w_disp = f"{format_number(w_pct, 0 if w_pct.is_integer() else 1, language)}%"

        opt_scores = []
        for opt in options:
            raw_s = str(r.get(opt, "")).strip()
            try:
                s_num = float(raw_s)
                opt_scores.append(format_number(s_num, 0 if s_num.is_integer() else 1, language))
            except ValueError:
                opt_scores.append(raw_s)

        row_cols = [crit, group, w_disp] + opt_scores
        table_lines.append("| " + " | ".join(row_cols) + " |")

    # Weighted Total row (winning total in bold)
    row_total_label = "**Total ponderado**" if is_es else "**Weighted Total**"
    total_cols = [row_total_label, "", ""]
    for opt in options:
        formatted = format_number(totals[opt], 2, language)
        if math.isclose(totals[opt], max_total, abs_tol=1e-5):
            total_cols.append(f"**{formatted}**")
        else:
            total_cols.append(formatted)
    table_lines.append("| " + " | ".join(total_cols) + " |")

    # Rank row
    row_rank_label = "**Posición**" if is_es else "**Rank**"
    rank_cols = [row_rank_label, "", ""]
    for opt in options:
        rk = ranks[opt]
        if rk == 1:
            rank_cols.append(f"**{rk}**")
        else:
            rank_cols.append(str(rk))
    table_lines.append("| " + " | ".join(rank_cols) + " |")

    top_options = [opt for opt, val in totals.items() if math.isclose(val, max_total, abs_tol=1e-5)]
    return "\n".join(table_lines), totals, top_options


def check_tech_eval(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate tech-eval specific rules:

    - tech_eval_unknown_option (error)
    - tech_eval_adr_unknown (error)
    - tech_eval_weights_total (error)
    - tech_eval_score_missing (error)
    - tech_eval_score_range (error)
    - tech_eval_not_top (warning)
    """
    fm = ir.frontmatter
    content = ir.markdown_content
    source_file = ir.source_file or Path("draft.md")

    options: List[str] = getattr(fm, "options", []) or []
    recommendation: str = getattr(fm, "recommendation", "") or ""
    scale_str: str = getattr(fm, "scale", "1-5") or "1-5"
    related_adr = getattr(fm, "related_adr", None)

    # 1. tech_eval_unknown_option (error): recommendation is not in options
    if recommendation and options and recommendation not in options:
        issue = ValidationIssue(
            level="error",
            rule="tech_eval_unknown_option",
            message=f"Recommendation '{recommendation}' is not one of the declared options: {', '.join(options)}",
        )
        report.issues.append(issue)
        report.is_valid = False

    # 2. related_adr (error): related_adr is not an existing ADR
    if related_adr is not None and str(related_adr).strip() != "":
        draft_dir = source_file.parent if source_file else None
        known_ids = get_known_adr_ids(root, draft_dir)
        m = re.search(r"\d+", str(related_adr))
        adr_id = int(m.group(0)) if m else -1
        if adr_id not in known_ids:
            issue = ValidationIssue(
                level="error",
                rule="tech_eval_adr_unknown",
                message=(
                    f"Related ADR references unknown ADR: ADR-{adr_id:04d}"
                    if adr_id >= 0
                    else f"Related ADR is not a valid ADR id: '{related_adr}'"
                ),
            )
            report.issues.append(issue)
            report.is_valid = False

    # 3. Check data.scores
    data_map = getattr(fm, "data", {}) or {}
    scores_ref = data_map.get("scores")
    if not scores_ref:
        return

    rows, load_err = load_scores(source_file, scores_ref, root)
    if load_err or not rows:
        return

    min_s, max_s = parse_scale(scale_str)
    weights_sum = 0.0
    weight_valid = True

    for r in rows:
        w_raw = str(r.get("weight", "")).strip().replace("%", "")
        try:
            weights_sum += float(w_raw)
        except ValueError:
            weight_valid = False

    # tech_eval_weights_total (error): weights do not sum to 100 (or to 1.0)
    if not weight_valid or not (
        math.isclose(weights_sum, 100.0, abs_tol=0.05) or math.isclose(weights_sum, 1.0, abs_tol=0.005)
    ):
        issue = ValidationIssue(
            level="error",
            rule="tech_eval_weights_total",
            message=f"Criteria weights must sum to 100 or 1.0 (got {weights_sum:.2f})",
        )
        report.issues.append(issue)
        report.is_valid = False

    # tech_eval_score_missing and tech_eval_score_range
    has_score_errors = False
    for r in rows:
        crit = str(r.get("criterion", "Unknown")).strip()
        for opt in options:
            if opt not in r or r[opt] is None or str(r[opt]).strip() == "":
                issue = ValidationIssue(
                    level="error",
                    rule="tech_eval_score_missing",
                    message=f"Option '{opt}' is missing a score for criterion '{crit}'",
                )
                report.issues.append(issue)
                report.is_valid = False
                has_score_errors = True
            else:
                raw_val = str(r[opt]).strip()
                try:
                    val = float(raw_val)
                    if val < min_s or val > max_s:
                        issue = ValidationIssue(
                            level="error",
                            rule="tech_eval_score_range",
                            message=f"Score {val} for option '{opt}' on criterion '{crit}' is outside declared scale {scale_str} ({min_s}–{max_s})",
                        )
                        report.issues.append(issue)
                        report.is_valid = False
                        has_score_errors = True
                except ValueError:
                    issue = ValidationIssue(
                        level="error",
                        rule="tech_eval_score_range",
                        message=f"Score '{raw_val}' for option '{opt}' on criterion '{crit}' is not a numeric value",
                    )
                    report.issues.append(issue)
                    report.is_valid = False
                    has_score_errors = True

    # tech_eval_not_top (warning)
    if not has_score_errors and recommendation and options:
        language = str(getattr(fm, "language", "en") or "en")
        try:
            _, totals, top_options = compute_scores_matrix(rows, options, scale_str, language)
            if recommendation not in top_options and top_options:
                top_opt = top_options[0]
                rec_section = _extract_section_content(
                    content, r"(recommendation|recomendaci[oó]n)"
                ) or ""
                if top_opt.casefold() not in rec_section.casefold():
                    issue = ValidationIssue(
                        level="warning",
                        rule="tech_eval_not_top",
                        message=(
                            f"Recommendation '{recommendation}' is not the highest-scoring option ('{top_opt}') "
                            f"and the recommendation section does not mention '{top_opt}'"
                        ),
                    )
                    report.issues.append(issue)
        except Exception:
            pass


def expand_tech_eval_matrix(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Preprocessor: replace <!-- tech-eval-matrix --> with generated evaluation table."""
    if getattr(frontmatter, "doc_type", "") != "tech-eval" or TECH_EVAL_MATRIX_MARKER not in markdown:
        return markdown

    data_map = getattr(frontmatter, "data", {}) or {}
    scores_ref = data_map.get("scores")
    if not scores_ref:
        return markdown

    rows, load_err = load_scores(draft_path, scores_ref, root)
    if load_err or not rows:
        return markdown

    options: List[str] = getattr(frontmatter, "options", []) or []
    scale_str: str = getattr(frontmatter, "scale", "1-5") or "1-5"
    language = str(getattr(frontmatter, "language", "en") or "en")

    try:
        table_md, _, _ = compute_scores_matrix(rows, options, scale_str, language)
        return markdown.replace(TECH_EVAL_MATRIX_MARKER, table_md)
    except Exception:
        return markdown
