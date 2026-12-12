"""Frontmatter fields that only presentations use."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

VariantName = Literal["full", "share", "condensed", "condensed-share"]


class PresentationFields(BaseModel):
    """Extra frontmatter accepted by the presentation doc type."""

    model_config = ConfigDict(extra="forbid")

    slides: Optional[int] = Field(None, description="Target number of slides")
    topic: Optional[str] = Field(None, description="Topic of the presentation")
    variants: List[VariantName] = Field(
        default_factory=lambda: list[VariantName](["full"]),
        description="Deck output variants to build ('full', 'share', 'condensed', 'condensed-share')",
    )
    steps: List[str] = Field(
        default_factory=list,
        description="The method steps the deck follows; a section slide with 'Steps: 1-3' draws a ribbon",
    )

    @field_validator("variants")
    @classmethod
    def _validate_variants(cls, value: List[VariantName]) -> List[VariantName]:
        if not value:
            raise ValueError(
                "variants must include at least one of 'full', 'share', 'condensed' or 'condensed-share'"
            )
        duplicates = sorted({item for item in value if value.count(item) > 1})
        if duplicates:
            raise ValueError(f"variants repeats {', '.join(duplicates)}")
        return value

    @field_validator("steps")
    @classmethod
    def _validate_steps(cls, value: List[str]) -> List[str]:
        if not value:
            return value
        labels = [str(item).strip() for item in value]
        if any(not label for label in labels):
            raise ValueError("steps cannot contain an empty label")
        if not 2 <= len(labels) <= 9:
            raise ValueError(f"steps needs 2 to 9 labels, got {len(labels)}")
        return labels


FIELDS = PresentationFields
