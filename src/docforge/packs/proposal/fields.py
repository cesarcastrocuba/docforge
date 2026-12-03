"""Frontmatter fields that only proposals use."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProposalFields(BaseModel):
    """Extra frontmatter accepted by the proposal doc type."""

    model_config = ConfigDict(extra="forbid")

    client: Optional[str] = Field(None, description="Client or prospective customer")
    reference: Optional[str] = Field(None, description="Proposal reference or quote identifier")
    valid_until: Optional[str] = Field(
        None, description="Proposal validity end date (YYYY-MM-DD)"
    )

    @field_validator("valid_until", mode="before")
    @classmethod
    def _coerce_valid_until(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)


FIELDS = ProposalFields
