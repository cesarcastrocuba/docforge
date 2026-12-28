"""Document-type profiles: required frontmatter, DOCX styles, checks and output labels.

Built-in profiles live inside the packs under ``docforge/packs/<name>/profiles``.
A project can add or override them with ``profiles/<type>.yaml``; project data is
deep-merged over the pack profile of the same name (or over ``generic`` for a new
type). A project pack in ``packs/<name>/`` takes precedence over an installed pack
and over the built-in one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.configuration import parse_configuration
from docforge.models.document import DocumentIR
from docforge.packs import (
    SOURCE_BUILTIN,
    SOURCE_ENTRY_POINT,
    SOURCE_PROJECT,
    PackError,
    load_packs,
)

PROFILE_DIR_NAME = "profiles"
REQUIRED_STYLE_KEYS = {
    "title", "subtitle", "contact", "h1", "h2", "h3", "h4", "h5", "h6",
    "body", "list_item", "table_header", "table_cell", "recipient",
    "recipient_role", "closing", "signature",
}
_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class ProfileError(ValueError):
    """A document profile cannot be loaded or used; the message is meant for the end user."""


def _color(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    if not _HEX_COLOR.fullmatch(value):
        raise ValueError("must be a #RRGGBB colour or null")
    return value


class StyleSpec(BaseModel):
    """A complete DOCX block style, mirroring BlockStyle in the renderer."""

    model_config = ConfigDict(extra="forbid")

    size: float
    bold: bool = False
    color: Optional[str] = "#2D3748"
    before: Optional[float] = None
    after: Optional[float] = None
    line_spacing: Optional[float] = None
    keep_with_next: bool = False
    word_style: Optional[str] = None
    upper: bool = False
    font: str = "Calibri"

    @field_validator("color")
    @classmethod
    def _validate_color(cls, value: Optional[str]) -> Optional[str]:
        return _color(value)


class StyleOverride(BaseModel):
    """A partial style used by a theme; omitted fields keep the base value."""

    model_config = ConfigDict(extra="forbid")

    size: Optional[float] = None
    bold: Optional[bool] = None
    color: Optional[str] = None
    before: Optional[float] = None
    after: Optional[float] = None
    line_spacing: Optional[float] = None
    keep_with_next: Optional[bool] = None
    word_style: Optional[str] = None
    upper: Optional[bool] = None
    font: Optional[str] = None

    @field_validator("color")
    @classmethod
    def _validate_color(cls, value: Optional[str]) -> Optional[str]:
        return _color(value)


class ThemeSpec(BaseModel):
    """A DOCX theme: an optional font/accent plus explicit per-style overrides."""

    model_config = ConfigDict(extra="forbid")

    font: Optional[str] = None
    accent_color: Optional[str] = None
    accent_styles: List[str] = Field(default_factory=list)
    overrides: Dict[str, StyleOverride] = Field(default_factory=dict)

    @field_validator("accent_color")
    @classmethod
    def _validate_color(cls, value: Optional[str]) -> Optional[str]:
        return _color(value)


class DocxSpec(BaseModel):
    """Everything the DOCX renderer needs for one document type."""

    model_config = ConfigDict(extra="forbid")

    margin_inches: float = 0.55
    base_docx: Optional[str] = None
    styles: Dict[str, StyleSpec] = Field(default_factory=dict)
    themes: Dict[str, ThemeSpec] = Field(default_factory=lambda: {"modern": ThemeSpec()})


class ChecksSpec(BaseModel):
    """Which optional quality gates this document type activates."""

    model_config = ConfigDict(extra="forbid")

    ats: bool = False
    evidence: bool = False
    lint: bool = False
    language: bool = False
    proposal: bool = False
    deck: bool = False


class SectionDef(BaseModel):
    """Definition of a section in a document profile skeleton."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: Dict[str, str] = Field(default_factory=dict)
    required: bool = False
    hint: Dict[str, str] = Field(default_factory=dict)


class StandardRef(BaseModel):
    """A standard, framework or method a document type follows."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1)
    url: Optional[str] = None


class ProfileSpec(BaseModel):
    """The validated YAML shape of one document profile."""

    model_config = ConfigDict(extra="forbid")

    required_frontmatter: List[str] = Field(default_factory=lambda: ["title"])
    docx: DocxSpec = Field(default_factory=DocxSpec)
    closing: Dict[str, str] = Field(default_factory=dict)
    default_template: str = "modern"
    default_formats: List[str] = Field(default_factory=lambda: ["docx", "pdf"])
    checks: ChecksSpec = Field(default_factory=ChecksSpec)
    evidence_mode: Literal["off", "warn", "strict"] = "off"

    @field_validator("evidence_mode", mode="before")
    @classmethod
    def _yaml_off(cls, value):
        # YAML 1.1 reads a bare ``off`` as false.
        return "off" if value is False else value

    letter: bool = False
    signature: bool = False
    recipient: bool = False
    keep_role_date_with_next: bool = False
    author_from_title: bool = False
    tagged_pdf: bool = False
    # Keep the key palette's standard fonts (Calibri, Liberation Sans/Arial), not
    # embedded, while taking the platform colours: what applicant tracking reads best.
    standard_fonts: bool = False
    ats_sections_and_jobs: bool = False

    # ``fitted`` gives each column of a wrapped table the width its text needs and turns a table
    # that is too wide; ``template`` leaves every table as the template and Word set it, for a
    # document whose pages were approved as they are.
    table_layout: Literal["fitted", "template"] = "fitted"

    base_docx: Optional[str] = None
    base_pptx: Optional[str] = None
    cover_page: bool = False
    table_of_contents: bool = False
    section_numbering: bool = False

    toc_depth: int = 3
    caption_numbering: Optional[str] = None
    list_of_figures: bool = False
    list_of_tables: bool = False
    require_references: bool = False
    require_caption_ids: bool = False
    annexes_from: Optional[str] = None
    glossary: Optional[str] = None
    sections: List[SectionDef] = Field(default_factory=list)
    section_order: str = "loose"
    sections_check: bool = False

    display_title: Dict[str, str] = Field(default_factory=dict)
    file_label: Dict[str, str] = Field(default_factory=dict)
    # What the type follows; `<!-- standards -->` prints it in the document.
    standards: List[StandardRef] = Field(default_factory=list)
    contact_keys: List[str] = Field(
        default_factory=lambda: ["location", "phone", "email", "linkedin", "github"]
    )
    ats_contact_keys: List[str] = Field(
        default_factory=lambda: ["location", "phone", "email", "linkedin", "github"]
    )
    required_contacts: List[str] = Field(default_factory=list)


@dataclass(frozen=True)
class DocumentProfile:
    """A loaded profile plus the file it came from."""

    name: str
    source: Path
    spec: ProfileSpec

    @property
    def required_frontmatter(self) -> Tuple[str, ...]:
        return tuple(self.spec.required_frontmatter)

    @property
    def docx(self) -> DocxSpec:
        return self.spec.docx

    @property
    def checks(self) -> ChecksSpec:
        return self.spec.checks

    @property
    def evidence_mode(self) -> str:
        return self.spec.evidence_mode

    @property
    def closing(self) -> Dict[str, str]:
        return self.spec.closing

    @property
    def standards(self) -> List[StandardRef]:
        return list(self.spec.standards)

    @property
    def default_template(self) -> str:
        return self.spec.default_template

    @property
    def letter(self) -> bool:
        return self.spec.letter

    @property
    def signature(self) -> bool:
        return self.spec.signature

    @property
    def recipient(self) -> bool:
        return self.spec.recipient

    @property
    def keep_role_date_with_next(self) -> bool:
        return self.spec.keep_role_date_with_next

    @property
    def author_from_title(self) -> bool:
        return self.spec.author_from_title

    @property
    def tagged_pdf(self) -> bool:
        return self.spec.tagged_pdf

    @property
    def fits_tables(self) -> bool:
        return self.spec.table_layout == "fitted"

    @property
    def ats_sections_and_jobs(self) -> bool:
        return self.spec.ats_sections_and_jobs

    @property
    def default_formats(self) -> List[str]:
        return list(self.spec.default_formats)

    @property
    def base_docx(self) -> Optional[str]:
        return self.spec.docx.base_docx or self.spec.base_docx

    @property
    def base_pptx(self) -> Optional[str]:
        return self.spec.base_pptx

    @property
    def cover_page(self) -> bool:
        return self.spec.cover_page

    @property
    def table_of_contents(self) -> bool:
        return self.spec.table_of_contents

    @property
    def section_numbering(self) -> bool:
        return self.spec.section_numbering

    @property
    def toc_depth(self) -> int:
        return self.spec.toc_depth

    @property
    def caption_numbering(self) -> Optional[str]:
        return self.spec.caption_numbering

    @property
    def list_of_figures(self) -> bool:
        return self.spec.list_of_figures

    @property
    def list_of_tables(self) -> bool:
        return self.spec.list_of_tables

    @property
    def require_references(self) -> bool:
        return self.spec.require_references

    @property
    def require_caption_ids(self) -> bool:
        return self.spec.require_caption_ids

    @property
    def annexes_from(self) -> Optional[str]:
        return self.spec.annexes_from

    @property
    def glossary(self) -> Optional[str]:
        return self.spec.glossary

    @property
    def sections(self) -> Tuple[SectionDef, ...]:
        return tuple(self.spec.sections)

    @property
    def section_order(self) -> str:
        return self.spec.section_order

    @property
    def sections_check(self) -> bool:
        return self.spec.sections_check

    @property
    def display_title(self) -> Dict[str, str]:
        return self.spec.display_title

    @property
    def file_label(self) -> Dict[str, str]:
        return self.spec.file_label

    @property
    def contact_keys(self) -> List[str]:
        return self.spec.contact_keys

    @property
    def ats_contact_keys(self) -> List[str]:
        return self.spec.ats_contact_keys

    @property
    def required_contacts(self) -> List[str]:
        return self.spec.required_contacts


def _read_yaml(path: Path) -> Dict[str, Any]:
    try:
        data = parse_configuration(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ProfileError(f"Cannot read profile {path}: {error}") from error
    except yaml.YAMLError as error:
        raise ProfileError(f"Invalid YAML in profile {path}: {error}") from error
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ProfileError(f"Invalid profile {path}: the file must contain a YAML mapping")
    return data


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _validate(path: Path, data: Dict[str, Any]) -> ProfileSpec:
    try:
        spec = ProfileSpec.model_validate(data)
    except ValidationError as error:
        problems = []
        for item in error.errors():
            field = ".".join(str(part) for part in item["loc"]) or "<root>"
            if item["type"] == "extra_forbidden":
                problems.append(f"unknown field '{field}'")
            else:
                problems.append(f"{field}: {item['msg']}")
        raise ProfileError(f"Invalid profile {path}: " + "; ".join(problems)) from error

    missing = sorted(REQUIRED_STYLE_KEYS - set(spec.docx.styles))
    if missing:
        raise ProfileError(
            f"Invalid profile {path}: docx.styles is missing required key(s): {', '.join(missing)}"
        )
    unknown = sorted(set(spec.docx.styles) - REQUIRED_STYLE_KEYS)
    if unknown:
        raise ProfileError(
            f"Invalid profile {path}: unknown docx style key(s): {', '.join(unknown)}"
        )
    if spec.default_template not in spec.docx.themes:
        raise ProfileError(
            f"Invalid profile {path}: default_template '{spec.default_template}' "
            f"has no entry in docx.themes"
        )
    for theme_name, theme in spec.docx.themes.items():
        for key in theme.accent_styles:
            if key not in spec.docx.styles:
                raise ProfileError(
                    f"Invalid profile {path}: docx.themes.{theme_name}.accent_styles "
                    f"names unknown style '{key}'"
                )
        for key in theme.overrides:
            if key not in spec.docx.styles:
                raise ProfileError(
                    f"Invalid profile {path}: docx.themes.{theme_name}.overrides "
                    f"names unknown style '{key}'"
                )
    return spec


def _pack_profiles(root: Optional[Path]) -> Dict[str, Tuple[Path, Dict[str, Any]]]:
    """The profile file and YAML data of every doc type, by doc type."""
    packs = load_packs(root)
    resolved: Dict[str, Any] = {}
    for source in (SOURCE_PROJECT, SOURCE_ENTRY_POINT, SOURCE_BUILTIN):
        for pack in packs:
            if pack.source != source:
                continue
            for doc_type in pack.doc_types:
                resolved.setdefault(doc_type, pack)
    raw: Dict[str, Tuple[Path, Dict[str, Any]]] = {}
    for doc_type, pack in resolved.items():
        path = pack.profile_path(doc_type)
        if not path.is_file():
            raise ProfileError(
                f"Invalid pack '{pack.name}': doc_type '{doc_type}' has no profile at {path}"
            )
        raw[doc_type] = (path, _read_yaml(path))
    if "generic" not in raw:
        raise ProfileError("Missing built-in profile for doc type 'generic'")
    return raw


def load_profiles(root: Optional[Path] = None) -> Dict[str, DocumentProfile]:
    """Load the pack profiles plus ``<root>/profiles/*.yaml``; project files override by name."""
    pack_profiles = _pack_profiles(root)
    profiles: Dict[str, DocumentProfile] = {}
    for name, (path, data) in pack_profiles.items():
        profiles[name] = DocumentProfile(name=name, source=path, spec=_validate(path, data))

    if root is None:
        return profiles

    project_dir = Path(root) / PROFILE_DIR_NAME
    if not project_dir.is_dir():
        return profiles

    paths = sorted(set(project_dir.glob("*.yaml")) | set(project_dir.glob("*.yml")))
    for path in paths:
        name = path.stem
        data = _read_yaml(path)
        base = pack_profiles.get(name, pack_profiles["generic"])
        merged = _deep_merge(base[1], data)
        profiles[name] = DocumentProfile(name=name, source=path, spec=_validate(path, merged))
    return profiles


def get_profile(name: str, root: Optional[Path] = None) -> DocumentProfile:
    """Return one profile or fail with the available names."""
    try:
        profiles = load_profiles(root)
    except PackError as error:
        raise ProfileError(str(error)) from error
    key = str(name or "").strip()
    if key not in profiles:
        available = ", ".join(sorted(profiles))
        raise ProfileError(
            f"Unknown doc_type '{key}'. Available profiles: {available}. "
            f"Add {PROFILE_DIR_NAME}/{key}.yaml or use one of the available types."
        )
    return profiles[key]


def deck_types(root: Optional[Path] = None) -> List[str]:
    """Doc types whose profile turns on ``checks.deck``: drafts written as slides."""
    return sorted(name for name, profile in load_profiles(root).items() if profile.checks.deck)


def profile_for(ir: DocumentIR) -> DocumentProfile:
    """Return the profile attached by the parser, or resolve it from the draft's project."""
    attached = getattr(ir, "profile", None)
    if attached is not None:
        return attached
    from docforge.project import find_project_root

    root = find_project_root(ir.source_file.parent) if ir.source_file else None
    return get_profile(ir.frontmatter.doc_type, root)


def resolve_base_docx(base_path: Optional[str], root: Optional[Path] = None) -> Optional[Path]:
    """Resolve base docx template path from project root, package, a pack, or the filesystem."""
    if not base_path:
        return None
    p = Path(base_path)
    if p.is_absolute() and p.is_file():
        return p.resolve()
    if root is not None and (Path(root) / p).is_file():
        return (Path(root) / p).resolve()
    # Inside the package (src/docforge/)
    package_dir = Path(__file__).resolve().parent.parent
    if (package_dir / p).is_file():
        return (package_dir / p).resolve()
    # A base template that ships with a pack, such as proposal's base.docx.
    for pack in load_packs(root):
        candidate = pack.root / p
        if candidate.is_file():
            return candidate.resolve()
    if p.is_file():
        return p.resolve()
    return None


def resolve_base_pptx(base_path: Optional[str], root: Optional[Path] = None) -> Optional[Path]:
    """Resolve a base .pptx or .potx the same way as a base .docx."""
    return resolve_base_docx(base_path, root)

