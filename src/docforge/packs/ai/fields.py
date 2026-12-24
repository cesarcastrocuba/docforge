"""Frontmatter fields of the AI pack's types."""

from __future__ import annotations

from typing import Dict, Type

from pydantic import BaseModel

from docforge.packs.ai.agent_mandate import AgentMandateFields
from docforge.packs.ai.impact_assessment import ImpactAssessmentFields

FIELDS: Dict[str, Type[BaseModel]] = {
    "ai-impact-assessment": ImpactAssessmentFields,
    "agent-mandate": AgentMandateFields,
}
