"""Data types shared by the initiative commands."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from docforge.models.document import DocumentIR


class InitiativeError(RuntimeError):
    """An operational failure the commands report without a traceback."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Issue:
    """One finding about an initiative, its register or one of its members."""

    code: str
    severity: str  # "error" | "warning" | "info"
    message: str
    file: Optional[str] = None
    line: Optional[int] = None


@dataclass
class Member:
    """A document that travels with the package."""

    path: str  # as written in the manifest, normalised to posix
    absolute: Path
    role: Optional[str] = None
    draft: Optional[Path] = None
    doc_type: Optional[str] = None
    title: Optional[str] = None
    version: Optional[str] = None
    status: Optional[str] = None
    ir: Optional[DocumentIR] = None
    parse_error: Optional[str] = None

    @property
    def buildable(self) -> bool:
        return self.ir is not None

    def record_number(self, field: str) -> Optional[int]:
        """The number a numbered record declares in ``field``, or its folder's number."""
        raw = self.ir.raw_frontmatter if self.ir is not None else {}
        value = raw.get(field) if isinstance(raw, dict) else None
        if isinstance(value, bool):
            value = None
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
        if self.draft is not None:
            import re

            match = re.match(r"^(\d+)", self.draft.parent.name)
            if match:
                return int(match.group(1))
        return None


@dataclass
class Assumption:
    """One entry of the assumptions register."""

    id: str
    statement: str
    status: str
    owner: str
    date: str
    source: Optional[str] = None
    correction: Optional[str] = None
    affects: list[str] = field(default_factory=list)


@dataclass
class Initiative:
    """A loaded manifest, its members and its assumptions register."""

    root: Path
    slug: str
    directory: Path
    manifest_path: Path
    raw: dict[str, Any]
    issues: list[Issue] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    assumptions: list[Assumption] = field(default_factory=list)
    assumptions_path: Optional[Path] = None
    changelog_path: Optional[Path] = None

    @property
    def title(self) -> str:
        return str(self.raw.get("title", self.slug))

    @property
    def version(self) -> str:
        return str(self.raw.get("version", "0.0.0"))

    @property
    def status(self) -> str:
        return str(self.raw.get("status", "draft"))

    @property
    def owner(self) -> str:
        return str(self.raw.get("owner", ""))

    @property
    def date(self) -> str:
        return str(self.raw.get("date", ""))

    @property
    def language(self) -> str:
        return str(self.raw.get("language", "en"))

    @property
    def state_path(self) -> Path:
        return self.directory / ".initiative-state.json"

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]


@dataclass
class MemberStatus:
    """The facts the status table shows for one member."""

    member: Member
    build: str  # fresh | stale | missing | not-built | unknown
    validate: str  # ok | warning | error | unknown
    errors: int = 0
    warnings: int = 0


@dataclass
class StatusReport:
    initiative: Initiative
    members: list[MemberStatus]
    assumptions: dict[str, int]
    issues: list[Issue]


@dataclass
class RunReport:
    """The result of building or validating every member in order."""

    initiative: Initiative
    issues: list[Issue]
    results: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)
