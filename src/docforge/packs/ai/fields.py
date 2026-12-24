"""Frontmatter fields of the AI pack's types."""

from __future__ import annotations

from docforge.packs.ai.agent_mandate import AgentMandateFields
from docforge.packs.ai.impact_assessment import ImpactAssessmentFields

FIELDS = {
    "ai-impact-assessment": ImpactAssessmentFields,
    "agent-mandate": AgentMandateFields,
}
