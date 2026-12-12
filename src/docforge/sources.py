"""Sources registry, citations, generated references and generic evidence checks."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

import yaml
from diagramforge import find_diagram_blocks
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.profiles import profile_for
from docforge.project import find_project_root
from docforge.validate.evidence import NUMBER_PATTERN, PERCENT_PATTERN, normalize_number
from docforge.validate.prose import clean_inline, sentences

CITATION = re.compile(r"\[@([a-z0-9-]+)(?:\s*,\s*([^\]]+))?\]")
SOURCE_ID = re.compile(r"^[a-z0-9-]+$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_SOURCE_LINE = re.compile(r"^\s*(?:Source|Fuente):\s*(.*)$", re.IGNORECASE)
_NOTE_LINE = re.compile(r"^\s*Notes?:\s*", re.IGNORECASE)
# Deck directives and numbering are structure, not claims: 'Steps: 4, 5' names
# steps and 'Kicker: 2 · Where we start' or 'Part 3: Costs' numbers a section.
_DECK_STEPS_LINE = re.compile(r"^\s*(?:Steps|Pasos)\s*:", re.IGNORECASE)
DECK_SECTION_NUMBER = re.compile(
    r"^(?P<lead>\s*(?:Kicker:\s*)?)"
    r"(?:(?:Part|Parte|Chapter|Cap[ií]tulo)\s+\d+\s*[:·.]\s*|\d+\s*·\s*)",
    re.IGNORECASE,
)
_ANNEX = re.compile(r"^#{1,6}\s+(?:Anexos|Annexes)\s*$", re.IGNORECASE)


class SourceSpec(BaseModel):
    """One source in a YAML registry; unknown keys are rejected."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    publisher: str
    date: str
    url: Optional[str] = None
    file: Optional[str] = None
    facts: List[str] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not SOURCE_ID.fullmatch(value):
            raise ValueError("must use lowercase letters, digits and hyphens")
        return value

    @field_validator("date", mode="before")
    @classmethod
    def _coerce_date(cls, value: Any) -> str:
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        return str(value)


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    publisher: str
    date: str
    url: Optional[str]
    file: Optional[str]
    facts: Tuple[str, ...]
    origin: str
    registry: Path
    line: Optional[int] = None
    file_line: Optional[int] = None


@dataclass
class SourceRegistry:
    sources: Dict[str, Source] = field(default_factory=dict)
    retired: Set[str] = field(default_factory=set)
    issues: List[ValidationIssue] = field(default_factory=list)
    draft_ids: Set[str] = field(default_factory=set)
    project_ids: Set[str] = field(default_factory=set)


@dataclass(frozen=True)
class Citation:
    id: str
    locator: Optional[str]
    line: int
    start: int
    end: int


def _issue(level: str, rule: str, message: str, file: Optional[Path], line: Optional[int]) -> ValidationIssue:
    return ValidationIssue(
        level=level,
        rule=rule,
        message=message,
        details={"file": str(file) if file is not None else None, "line": line},
    )


def _line_of(text: str, needle: str) -> Optional[int]:
    for index, line in enumerate(text.splitlines(), start=1):
        if needle in line:
            return index
    return None


def _is_spanish(language: Optional[str]) -> bool:
    return (language or "").lower().startswith("es")


def _frontmatter_sources(frontmatter: Any) -> Optional[str]:
    if isinstance(frontmatter, Mapping):
        value = frontmatter.get("sources")
    else:
        value = getattr(frontmatter, "sources", None)
    return str(value) if value else None


def _retired_file(registry: Path) -> Set[str]:
    path = registry.parent / "retired-ids.txt"
    if not path.is_file():
        return set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {
        line.strip()
        for line in lines
        if line.strip() and not line.lstrip().startswith("#")
    }


def _read_registry(path: Path, origin: str) -> Tuple[List[Source], Set[str], List[ValidationIssue]]:
    issues: List[ValidationIssue] = []
    try:
        text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
    except (OSError, yaml.YAMLError) as error:
        return [], set(), [
            _issue("error", "sources_parse", f"Could not read source registry: {error}", path, None)
        ]

    retired = set(_retired_file(path))
    if isinstance(data, list):
        raw_sources = data
    elif isinstance(data, dict):
        raw_sources = data.get("sources")  # type: ignore[assignment]  # checked below
        raw_retired = data.get("retired", [])
        if not isinstance(raw_retired, list) or any(not isinstance(item, str) for item in raw_retired):
            issues.append(
                _issue("error", "sources_parse", "'retired' must be a list of source ids", path, _line_of(text, "retired:"))
            )
        else:
            retired |= set(raw_retired)
    else:
        return [], retired, [
            _issue("error", "sources_parse", "Source registry must be a list or a mapping", path, None)
        ]

    if not isinstance(raw_sources, list):
        issues.append(
            _issue("error", "sources_parse", "Source registry needs a 'sources' list", path, _line_of(text, "sources:"))
        )
        return [], retired, issues

    sources: List[Source] = []
    seen: Set[str] = set()
    for item in raw_sources:
        try:
            spec = SourceSpec.model_validate(item)
        except ValidationError as error:
            field = ".".join(str(part) for part in error.errors()[0]["loc"])
            issues.append(
                _issue(
                    "error",
                    "sources_parse",
                    f"Invalid source entry ({field}): {error.errors()[0]['msg']}",
                    path,
                    _line_of(text, "id:"),
                )
            )
            continue
        if spec.id in seen:
            issues.append(
                _issue("error", "source_duplicate", f"Duplicate source id '{spec.id}'", path, _line_of(text, f"id: {spec.id}"))
            )
            continue
        seen.add(spec.id)
        sources.append(
            Source(
                id=spec.id,
                title=spec.title,
                publisher=spec.publisher,
                date=spec.date,
                url=spec.url,
                file=spec.file,
                facts=tuple(spec.facts),
                origin=origin,
                registry=path,
                line=_line_of(text, f"id: {spec.id}") or _line_of(text, spec.id),
                file_line=_line_of(text, f"file: {spec.file}") if spec.file else None,
            )
        )
    return sources, retired, issues


def load_registry(
    draft_path: Optional[Path],
    frontmatter: Any,
    root: Optional[Path] = None,
) -> SourceRegistry:
    """Load draft and project registries, merging ids and retired lists."""
    draft_path = Path(draft_path) if draft_path is not None else None
    if root is None and draft_path is not None:
        root = find_project_root(draft_path.parent)
    root = Path(root) if root is not None else None
    registry = SourceRegistry()

    paths: List[Tuple[Path, str]] = []
    declared = _frontmatter_sources(frontmatter)
    if declared:
        if draft_path is None:
            registry.issues.append(_issue("error", "sources_missing", "A draft path is required for a draft source registry", None, None))
        else:
            path = (draft_path.parent / declared).resolve()
            if not path.is_file():
                registry.issues.append(
                    _issue("error", "sources_missing", f"Source registry not found: {declared}", path, 1)
                )
            else:
                paths.append((path, "draft"))

    if root is not None:
        for name in ("sources.yaml", "sources.yml"):
            project = root / "resources" / name
            if project.is_file():
                paths.append((project.resolve(), "project"))
                break

    seen_paths: Set[Path] = set()
    for path, origin in paths:
        if path in seen_paths:
            continue
        seen_paths.add(path)
        sources, retired, issues = _read_registry(path, origin)
        registry.issues.extend(issues)
        registry.retired |= retired
        for source in sources:
            if source.id in registry.sources:
                registry.issues.append(
                    _issue(
                        "error",
                        "source_duplicate",
                        f"Source id '{source.id}' is declared more than once",
                        path,
                        source.line,
                    )
                )
                continue
            registry.sources[source.id] = source
            if origin == "draft":
                registry.draft_ids.add(source.id)
            else:
                registry.project_ids.add(source.id)
    return registry


def load_registry_for_ir(ir: DocumentIR, root: Optional[Path] = None) -> SourceRegistry:
    return load_registry(ir.source_file, ir.frontmatter, root)


def source_inputs(draft_path: Optional[Path], frontmatter: Any, root: Optional[Path] = None) -> List[Path]:
    """Registry, retired list and local source copies used by a draft."""
    draft_path = Path(draft_path) if draft_path is not None else None
    if root is None and draft_path is not None:
        root = find_project_root(draft_path.parent)
    root = Path(root) if root is not None else None
    paths: List[Path] = []
    declared = _frontmatter_sources(frontmatter)
    if declared and draft_path is not None:
        path = (draft_path.parent / declared).resolve()
        paths.append(path)
        paths.append(path.parent / "retired-ids.txt")
    if root is not None:
        for name in ("sources.yaml", "sources.yml"):
            path = root / "resources" / name
            if path.is_file():
                paths.append(path.resolve())
                paths.append(path.parent / "retired-ids.txt")
                break
    registry = load_registry(draft_path, frontmatter, root)
    draft_dir = draft_path.parent if draft_path is not None else (root or Path.cwd())
    for source in registry.sources.values():
        if source.file:
            paths.append((draft_dir / source.file).resolve())
    return sorted(set(paths))


def _merge_ranges(ranges: Iterable[Tuple[int, int]]) -> List[Tuple[int, int]]:
    merged: List[Tuple[int, int]] = []
    for start, end in sorted(ranges):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _fenced_ranges(markdown: str) -> List[Tuple[int, int]]:
    ranges: List[Tuple[int, int]] = []
    offset = 0
    fence: Optional[str] = None
    start = 0
    for line in markdown.splitlines(keepends=True):
        if fence is None:
            match = _FENCE.match(line)
            if match:
                fence = match.group(1)[0]
                start = offset
        elif re.match(rf"^\s*{re.escape(fence)}{{3,}}\s*$", line):
            ranges.append((start, offset + len(line)))
            fence = None
        offset += len(line)
    if fence is not None:
        ranges.append((start, len(markdown)))
    return ranges


def _protected_ranges(markdown: str) -> List[Tuple[int, int]]:
    ranges = _fenced_ranges(markdown)
    ranges.extend(match.span() for match in _INLINE_CODE.finditer(markdown))
    ranges.extend(match.span() for match in _HTML_COMMENT.finditer(markdown))
    try:
        ranges.extend((block.start, block.end) for block in find_diagram_blocks(markdown))
    except Exception:  # pragma: no cover - diagrams are optional
        pass
    return _merge_ranges(ranges)


def _inside(position: int, ranges: Sequence[Tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in ranges)


def citation_occurrences(markdown: str) -> List[Citation]:
    ranges = _protected_ranges(markdown)
    found: List[Citation] = []
    for match in CITATION.finditer(markdown):
        if _inside(match.start(), ranges):
            continue
        found.append(
            Citation(
                id=match.group(1),
                locator=(match.group(2) or "").strip() or None,
                line=markdown.count("\n", 0, match.start()) + 1,
                start=match.start(),
                end=match.end(),
            )
        )
    return found


def citation_usage(markdown: str) -> Counter:
    return Counter(citation.id for citation in citation_occurrences(markdown))


def check_source_files(
    registry: SourceRegistry,
    draft_path: Optional[Path],
    root: Optional[Path],
    report: ValidationReport,
) -> None:
    """Report local source copies that are absent, without a draft body."""
    base = draft_path.parent if draft_path is not None else (root or Path.cwd())
    for source in registry.sources.values():
        if not source.file:
            continue
        path = (base / source.file).resolve()
        if not path.is_file():
            report.issues.append(
                _issue(
                    "error",
                    "source_file_missing",
                    f"Source '{source.id}' file does not exist: {source.file}",
                    source.registry,
                    source.file_line,
                )
            )


def format_source(source: Source, locator: Optional[str] = None) -> str:
    year = source.date[:4] if source.date else ""
    text = f"{source.publisher} ({year}). *{source.title}*."
    if source.url:
        text += f" {source.url}"
    if locator:
        text += f" {locator}"
    return text


def _replace_citations(markdown: str, citations: Sequence[Citation], numbers: Mapping[str, int]) -> str:
    pieces: List[str] = []
    cursor = 0
    for citation in citations:
        if citation.id not in numbers:
            continue
        replacement = f"[{numbers[citation.id]}]"
        if citation.locator:
            replacement = f"[{numbers[citation.id]}, {citation.locator}]"
        pieces.append(markdown[cursor : citation.start])
        pieces.append(replacement)
        cursor = citation.end
    pieces.append(markdown[cursor:])
    return "".join(pieces)


def _insert_references(markdown: str, section: str) -> str:
    lines = markdown.splitlines(keepends=True)
    protected = _protected_ranges(markdown)
    position = 0
    for index, line in enumerate(lines):
        if not _inside(position, protected) and _ANNEX.match(line.strip()):
            return "".join(lines[:index]) + section + "\n\n" + "".join(lines[index:])
        position += len(line)
    return markdown.rstrip() + "\n\n" + section + "\n"


def apply_document_citations(markdown: str, registry: SourceRegistry, language: str = "en") -> str:
    """Replace citations with numbers and append a generated references section."""
    citations = citation_occurrences(markdown)
    if not citations:
        return markdown
    order: List[str] = []
    for citation in citations:
        if (
            citation.id in registry.sources
            and citation.id not in registry.retired
            and citation.id not in order
        ):
            order.append(citation.id)
    if not order:
        return markdown
    numbers = {source_id: index for index, source_id in enumerate(order, start=1)}
    replaced = _replace_citations(markdown, citations, numbers)
    # The references are a top-level section of the document: they take the
    # level of its highest heading outside code.
    protected = _protected_ranges(markdown)
    levels = [
        len(match.group(1))
        for match in re.finditer(r"(?m)^(#{1,6})\s+\S", markdown)
        if not _inside(match.start(), protected)
    ]
    marks = "#" * (min(levels) if levels else 2)
    heading = f"{marks} Referencias" if _is_spanish(language) else f"{marks} References"
    entries = [
        f"{numbers[source_id]}. {format_source(registry.sources[source_id])}"
        for source_id in order
    ]
    section = heading + "\n\n" + "\n".join(entries)
    return _insert_references(replaced, section)


def _split_slides(markdown: str) -> List[str]:
    return re.split(r"(?m)^(---[ \t]*\n?)", markdown)


def _remove_citations(text: str, citations: Sequence[Citation], valid: Mapping[str, int]) -> str:
    pieces: List[str] = []
    cursor = 0
    for citation in citations:
        if citation.id not in valid:
            continue
        pieces.append(text[cursor : citation.start])
        cursor = citation.end
    pieces.append(text[cursor:])
    cleaned = "".join(pieces)
    tidied = []
    for line in cleaned.splitlines():
        line = re.sub(r"[ \t]{2,}", " ", line.rstrip())
        line = re.sub(r"[ \t]+([.,;:!?])", r"\1", line)
        tidied.append(line)
    return "\n".join(tidied) + ("\n" if cleaned.endswith("\n") else "")


def _deck_slide(slide: str, registry: SourceRegistry, language: str) -> str:
    citations = citation_occurrences(slide)
    if not citations:
        return slide
    valid = {
        citation.id: index
        for index, citation in enumerate(
            [c for c in citations if c.id in registry.sources and c.id not in registry.retired],
            start=1,
        )
    }
    if not valid:
        return slide
    cleaned = _remove_citations(slide, citations, valid)
    ordered: List[Tuple[str, Optional[str]]] = []
    for citation in citations:
        if citation.id in valid and citation.id not in [item[0] for item in ordered]:
            ordered.append((citation.id, citation.locator))
    source_text = "; ".join(
        format_source(registry.sources[source_id], locator) for source_id, locator in ordered
    )
    label = "Fuente" if _is_spanish(language) else "Source"
    lines = cleaned.splitlines(keepends=True)
    # A diagram's YAML may hold its own `note:` or `source:` key; only lines
    # outside fenced blocks are the slide's Note and Source lines.
    outside: List[int] = []
    fence: Optional[str] = None
    for index, line in enumerate(lines):
        opening = _FENCE.match(line)
        if fence is None and opening:
            fence = opening.group(1)[0]
            continue
        if fence is not None:
            if line.strip().startswith(fence * 3):
                fence = None
            continue
        outside.append(index)
    manual = next((index for index in outside if _SOURCE_LINE.match(lines[index])), None)
    if manual is not None:
        match = _SOURCE_LINE.match(lines[manual])
        assert match is not None  # selected by the same pattern above
        current = match.group(1).strip()
        lines[manual] = f"{label}: {current}; {source_text}\n" if current else f"{label}: {source_text}\n"
    else:
        note = next((index for index in outside if _NOTE_LINE.match(lines[index])), None)
        source_line = f"{label}: {source_text}\n"
        if note is None:
            lines.append(("\n" if lines and not lines[-1].endswith("\n") else "") + source_line)
        else:
            lines.insert(note, source_line)
    return "".join(lines)


def apply_deck_citations(markdown: str, registry: SourceRegistry, language: str = "en") -> str:
    """Turn slide citations into per-slide Source lines."""
    parts = _split_slides(markdown)
    if not any(citation_occurrences(part) for part in parts):
        return markdown
    rendered: List[str] = []
    for part in parts:
        if re.fullmatch(r"---[ \t]*\n?", part):
            rendered.append(part)
        else:
            rendered.append(_deck_slide(part, registry, language))
    return "".join(rendered)


def document_markdown(ir: DocumentIR, root: Optional[Path] = None) -> str:
    """Cited Markdown for DOCX, PDF and TXT; unchanged when the draft has no citations."""
    if not citation_occurrences(ir.markdown_content):
        return ir.markdown_content
    return apply_document_citations(
        ir.markdown_content,
        load_registry_for_ir(ir, root),
        ir.frontmatter.language,
    )


def deck_markdown(ir: DocumentIR, root: Optional[Path] = None) -> str:
    """Cited Markdown for presentations; unchanged when the draft has no citations."""
    if not citation_occurrences(ir.markdown_content):
        return ir.markdown_content
    return apply_deck_citations(
        ir.markdown_content,
        load_registry_for_ir(ir, root),
        ir.frontmatter.language,
    )


def _raw_body(ir: DocumentIR) -> Tuple[str, int]:
    """The draft body before data expansion, with the line offset of its first line."""
    if ir.source_file is not None and ir.source_file.is_file():
        text = ir.source_file.read_text(encoding="utf-8")
        match = re.match(r"^---\s*\n.*?\n---\s*\n", text, re.DOTALL)
        if match:
            return text[match.end() :], text[: match.end()].count("\n")
        return text, 0
    return ir.markdown_content, 0


# An item identifier such as R-06, WL-03 or ADR-0021 names a row, not a figure.
_IDENTIFIER = re.compile(r"\b[A-Za-z][A-Za-z0-9]*-\d+(?:\.\d+)*\b")


def _figures(text: str) -> List[str]:
    text = _IDENTIFIER.sub(" ", text)
    return list(dict.fromkeys(NUMBER_PATTERN.findall(text) + PERCENT_PATTERN.findall(text)))


def _data_supports(ir: DocumentIR, root: Optional[Path], figures: Sequence[str]) -> bool:
    """Data values are their own source; data figures were not in the raw body anyway."""
    try:
        from docforge.data import load_data
    except Exception:
        return False
    if ir.source_file is None:
        return False
    try:
        data = load_data(ir.source_file, ir.frontmatter, root)
    except Exception:
        return False
    known: Set[str] = set()

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            known.add(normalize_number(str(value)))
        elif isinstance(value, str):
            known.update(normalize_number(token) for token in NUMBER_PATTERN.findall(value))
            known.update(normalize_number(token) for token in PERCENT_PATTERN.findall(value))

    visit(data)
    return bool(figures) and all(normalize_number(figure) in known for figure in figures)


class CitationChecker:
    """Citation, source and generic claim checks for every document profile."""

    def check(
        self,
        ir: DocumentIR,
        root: Optional[Path],
        report: ValidationReport,
        include_claims: bool = True,
    ) -> None:
        registry = load_registry_for_ir(ir, root)
        report.issues.extend(registry.issues)
        body, offset = _raw_body(ir)
        citations = citation_occurrences(body)
        cited = {citation.id for citation in citations}

        for citation in citations:
            line = citation.line + offset
            if citation.id in registry.retired:
                report.issues.append(
                    _issue(
                        "error",
                        "citation_retired",
                        f"Citation '{citation.id}' uses a retired source id",
                        ir.source_file,
                        line,
                    )
                )
            elif citation.id not in registry.sources:
                report.issues.append(
                    _issue(
                        "error",
                        "citation_unknown",
                        f"Citation '{citation.id}' is not in the source registry",
                        ir.source_file,
                        line,
                    )
                )

        check_source_files(registry, ir.source_file, root, report)

        for source_id in sorted(registry.draft_ids - cited):
            source = registry.sources[source_id]
            report.issues.append(
                _issue(
                    "warning",
                    "source_unused",
                    f"Source '{source_id}' is declared in the draft registry but never cited",
                    source.registry,
                    source.line,
                )
            )

        profile = profile_for(ir)
        self._check_sentences(ir, root, registry, body, offset, profile, report, include_claims)

    def _check_sentences(
        self,
        ir: DocumentIR,
        root: Optional[Path],
        registry: SourceRegistry,
        body: str,
        offset: int,
        profile: Any,
        report: ValidationReport,
        include_claims: bool,
    ) -> None:
        protected = _protected_ranges(body)
        severity = {"warn": "warning", "strict": "error"}.get(profile.evidence_mode)
        position = 0
        for line in body.splitlines(keepends=True):
            line_start = position
            position += len(line)
            if _inside(line_start, protected):
                continue
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or _SOURCE_LINE.match(stripped):
                continue
            if profile.checks.deck and _DECK_STEPS_LINE.match(stripped):
                continue
            # Keep any 'Kicker:' label, drop a leading section number such as '2 · '.
            stripped = DECK_SECTION_NUMBER.sub(lambda m: m.group("lead"), stripped)
            # A locator such as "p. 4" must not end the sentence it cites.
            clean = CITATION.sub(lambda m: f"[@{m.group(1)}]", clean_inline(stripped))
            for sentence in sentences(clean):
                found = citation_occurrences(sentence)
                without = CITATION.sub("", sentence)
                figures = _figures(without)
                if not figures:
                    continue
                if found:
                    line_number = offset + body.count("\n", 0, line_start) + 1
                    self._check_facts(sentence, found, registry, figures, ir, line_number, report)
                    continue
                if not include_claims or severity is None:
                    continue
                if _data_supports(ir, root, figures):
                    continue
                line_number = offset + body.count("\n", 0, line_start) + 1
                report.issues.append(
                    _issue(
                        severity,
                        "claim_unsupported",
                        "Figure(s) without a citation: "
                        + ", ".join(figures)
                        + f" in \"{sentence[:160]}\"",
                        ir.source_file,
                        line_number,
                    )
                )

    def _check_facts(
        self,
        sentence: str,
        citations: Sequence[Citation],
        registry: SourceRegistry,
        figures: Sequence[str],
        ir: DocumentIR,
        line_number: int,
        report: ValidationReport,
    ) -> None:
        facts: Set[str] = set()
        for citation in citations:
            source = registry.sources.get(citation.id)
            if source is None or not source.facts:
                continue
            for fact in source.facts:
                facts.update(normalize_number(token) for token in NUMBER_PATTERN.findall(fact))
                facts.update(normalize_number(token) for token in PERCENT_PATTERN.findall(fact))
        if not facts:
            return
        missing = [figure for figure in figures if normalize_number(figure) not in facts]
        if missing:
            report.issues.append(
                _issue(
                    "warning",
                    "citation_fact_mismatch",
                    "Cited figure(s) not in the source facts: "
                    + ", ".join(missing)
                    + f" in \"{sentence[:160]}\"",
                    ir.source_file,
                    line_number,
                )
            )
