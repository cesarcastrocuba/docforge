"""Data models for long documents: structure, captions, numbering, and document control."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CaptionItem:
    """A numbered figure or table caption."""

    id: str
    kind: str  # "fig", "tbl", "eq", "lst"
    num: str  # "1", "1.1", "A.1"
    label: str  # "Figura 1", "Figure 1", "Tabla 1", "Table 1"
    caption: str  # Caption text without attributes
    anchor: str  # Target anchor / bookmark name

    @property
    def title(self) -> str:
        return f"{self.label}: {self.caption}" if self.caption else self.label


@dataclass
class HeadingItem:
    """A structured heading in the document hierarchy."""

    level: int
    title: str
    number: str  # "1.", "1.1.", "A.", "A.1."
    anchor: str
    id: Optional[str] = None
    is_annex: bool = False
    annex_letter: Optional[str] = None


@dataclass
class DocumentControlEntry:
    """Single revision history entry in document control."""

    version: str
    date: str
    author: str
    changes: str


@dataclass
class DocumentControlData:
    """Document control and approval metadata."""

    version: Optional[str] = None
    status: Optional[str] = None
    owner: Optional[str] = None
    reviewers: List[str] = field(default_factory=list)
    approvers: List[str] = field(default_factory=list)
    history: List[DocumentControlEntry] = field(default_factory=list)


@dataclass
class GlossaryTerm:
    """A term and definition entry in the glossary."""

    term: str
    definition: str


@dataclass
class LongDocContext:
    """Processed long-document structures and indexes."""

    has_features: bool
    document_control: Optional[DocumentControlData] = None
    toc_items: List[Any] = field(default_factory=list)
    lof_items: List[CaptionItem] = field(default_factory=list)
    lot_items: List[CaptionItem] = field(default_factory=list)
    captions_by_id: Dict[str, CaptionItem] = field(default_factory=dict)
    headings_by_id: Dict[str, HeadingItem] = field(default_factory=dict)
    annexes_by_id: Dict[str, HeadingItem] = field(default_factory=dict)
    glossary_terms: List[GlossaryTerm] = field(default_factory=list)
