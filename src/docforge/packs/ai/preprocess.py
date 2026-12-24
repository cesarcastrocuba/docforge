"""Markdown transforms of the AI pack, run after data binding."""

from __future__ import annotations

from docforge.packs.ai.agent_mandate import expand_agent_mandate
from docforge.packs.ai.impact_assessment import expand_impact_assessment
from docforge.packs.architecture.standards import expand_standards

PREPROCESSORS = [expand_standards, expand_impact_assessment, expand_agent_mandate]
