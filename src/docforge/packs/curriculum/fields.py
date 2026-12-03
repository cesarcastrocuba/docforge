"""Frontmatter fields that only curricula and cover letters use."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CurriculumFields(BaseModel):
    """Extra frontmatter accepted by the curriculum and cover_letter doc types."""

    model_config = ConfigDict(extra="forbid")

    target_company: Optional[str] = Field(None, description="Target company or organization")
    target_role: Optional[str] = Field(None, description="Specific role or job title")
    evidence_allow: List[str] = Field(
        default_factory=list,
        description="Terms accepted without being in profile.md, such as translated job titles",
    )


FIELDS = CurriculumFields
