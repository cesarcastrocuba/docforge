"""The Word version of a document uses the text and table sizes of its PDF."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

PACKS = Path(__file__).resolve().parents[1] / "src" / "docforge" / "packs"
# The CV and cover letter keep their own Word sizes, tuned to fit their pages.
TYPES = [
    ("architecture", name)
    for name in ("adr", "sad", "rfc", "tech-eval", "tco", "roadmap", "arch-review",
                 "interface-spec", "principles", "capability-map",
                 "lld", "readiness", "arch-vision", "arch-contract", "migration-plan", "bcdr",
                 "app-portfolio", "data-architecture", "postmortem", "reference-arch", "risk-register",
                 "domain-model", "quality-scenarios", "gap-analysis", "value-stream",
                 "tech-debt-register", "tech-standards", "business-case",
                 "api-guidelines", "operating-model")
] + [
    ("security", name)
    for name in ("threat-model", "control-matrix", "security-requirements", "detection-spec",
                 "ir-playbook", "exercise-plan", "incident-report", "disclosure-policy")
] + [("ai", name) for name in ("ai-impact-assessment", "agent-mandate")
] + [("generic", "generic"), ("proposal", "proposal")]


def _css_size(css: str, selector: str) -> float:
    block = re.search(rf"(?:^|\n)\s*{re.escape(selector)}\s*\{{([^}}]*)\}}", css)
    assert block, selector
    size = re.search(r"font-size:\s*var\(--df-size-([0-9-]+)\)", block.group(1))
    assert size, selector
    return float(size.group(1).replace("-", "."))


@pytest.mark.parametrize("pack,doc_type", TYPES)
def test_word_text_and_tables_match_the_pdf(pack: str, doc_type: str):
    css = (PACKS / pack / "templates" / doc_type / "modern.html").read_text(encoding="utf-8")
    styles = yaml.safe_load((PACKS / pack / "profiles" / f"{doc_type}.yaml").read_text(encoding="utf-8"))["docx"]["styles"]
    assert styles["body"]["size"] == _css_size(css, "body")
    assert styles["list_item"]["size"] == _css_size(css, "body")
    assert styles["table_cell"]["size"] == styles["table_header"]["size"] == _css_size(css, "table")
