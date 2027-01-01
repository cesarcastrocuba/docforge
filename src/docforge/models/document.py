"""DocForge core models and schemas."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentFrontmatter(BaseModel):
    """Frontmatter metadata parsed from draft Markdown files."""
    model_config = ConfigDict(extra="forbid")

    doc_type: str = Field(default="generic", description="Document profile name")
    title: str = Field(..., description="Document title or applicant name")
    subtitle: Optional[str] = Field(None, description="Subtitle, role target or headline")
    author: Optional[str] = Field(None, description="Author stored in the DOCX and PDF metadata")
    application: Optional[str] = Field(
        None,
        description="Application name written to DOCX, PPTX and PDF metadata when set",
    )
    language: str = Field(default="en", description="Language code (en, es, etc.); English when omitted")
    brand: Optional[str] = Field(None, description="Brand token JSON path relative to the project root")
    template: str = Field(default="modern", description="Template theme name")
    diagram_style: Optional[Literal["classic", "outline", "cloud"]] = Field(
        None,
        description="Default visual theme for every diagram in the draft; a diagram's own style wins",
    )
    print_look: Optional[Literal["book"]] = Field(
        None,
        description="Look of the diagrams in the PDF and Word files: 'book' prints them in the books' sober look; the web and the deck keep their colours",
    )
    icon_theme: Optional[Union[str, List[str]]] = Field(
        None,
        description="Default icon pack (or priority list) for diagram technology names",
    )
    output_name: Optional[str] = Field(None, description="Published file name, without extension")
    version_notes: Optional[str] = Field(None, description="Description of changes in this version")
    contact: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Contact information")
    max_pages: Optional[int] = Field(None, description="Target maximum pages for validation")
    data: Dict[str, str] = Field(
        default_factory=dict,
        description="Named data files, relative to the draft, used for variables, tables and charts",
    )
    sources: Optional[str] = Field(
        None, description="Path to a YAML source registry, relative to the draft"
    )
    date: Optional[str] = Field(None, description="Document date (YYYY-MM-DD)")
    cover_page: Optional[bool] = Field(None, description="Whether to generate a standalone cover page")
    table_of_contents: Optional[bool] = Field(None, description="Whether to generate a table of contents")
    toc: Optional[bool] = Field(None, description="Alias for table_of_contents")
    toc_depth: Optional[int] = Field(None, description="Maximum heading level included in the TOC (1..4)")
    section_numbering: Optional[bool] = Field(None, description="Whether to number section headings")
    document_control: Optional[Dict[str, Any]] = Field(
        None, description="Document control metadata (version, status, owner, reviewers, history)"
    )
    caption_numbering: Optional[str] = Field(
        None, description="Caption numbering scheme: 'document' or 'chapter'"
    )
    list_of_figures: Optional[bool] = Field(None, description="Whether to generate a List of Figures")
    list_of_tables: Optional[bool] = Field(None, description="Whether to generate a List of Tables")
    require_references: Optional[bool] = Field(
        None, description="Whether all labeled figures and tables must be referenced"
    )
    require_caption_ids: Optional[bool] = Field(
        None, description="Whether all captioned figures and tables must have an explicit ID"
    )
    annexes_from: Optional[str] = Field(None, description="Heading text marking the start of annexes")
    glossary: Optional[str] = Field(None, description="Path to a glossary YAML file")
    sections_check: Optional[bool] = Field(
        None, description="Whether required sections from the profile are enforced"
    )
    section_order: Optional[str] = Field(
        None, description="Section order enforcement: 'strict' or 'loose'"
    )
    custom: Dict[str, Any] = Field(default_factory=dict, description="Additional custom metadata")

    @field_validator("date", mode="before")
    @classmethod
    def _coerce_date_str(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)


class DocumentIR(BaseModel):
    """Canonical Intermediate Representation (IR) combining frontmatter and markdown body."""
    frontmatter: DocumentFrontmatter
    raw_frontmatter: Dict[str, Any] = Field(default_factory=dict)
    markdown_content: str = Field(..., description="Normalized Markdown body content")
    source_file: Optional[Path] = Field(None, description="Source draft markdown path")
    body_line_offset: int = Field(
        default=0, exclude=True, description="Draft lines before the first markdown_content line"
    )
    # Always set by parse_draft_markdown; typed Any so callers need no None checks.
    profile: Any = Field(default=None, exclude=True, description="Resolved document profile")


class IngestedSource(BaseModel):
    """Metadata for an ingested source document."""
    relative_path: str
    sha256: str
    size_bytes: int
    source_format: str
    normalized_md_path: str
    extracted_chars: int


class IngestManifest(BaseModel):
    """Manifest tracking source files and normalization state."""
    domain: str
    last_updated_utc: str
    sources: List[IngestedSource] = Field(default_factory=list)


class RenderResult(BaseModel):
    """Output summary of a rendering pass."""
    format: str
    output_path: Path
    page_count: Optional[int] = None
    success: bool
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)


class ValidationIssue(BaseModel):
    """Single validation failure or warning."""
    level: str = Field(..., description="'error' or 'warning'")
    rule: str
    message: str
    details: Optional[Dict[str, Any]] = None


class ValidationReport(BaseModel):
    """Overall validation verdict for a document package."""
    target_path: Path
    is_valid: bool
    issues: List[ValidationIssue] = Field(default_factory=list)
    page_counts: Dict[str, int] = Field(default_factory=dict)
    preview_images: List[Path] = Field(default_factory=list)
