"""Check that a CV or cover letter only states facts found in the candidate's profile.

Every figure, date, company and technology in the draft must appear in the
profile, ``<resources>/profile.md`` of the application pack. The "Limits" section names what must not be
claimed, and "Por confirmar" holds unverified data, so neither counts as evidence.

Sentence-initial names use an optional local Hunspell dictionary and capitalization
elsewhere in the draft. Without a dictionary, new initial-name checks only warn.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple
from urllib.parse import unquote

import yaml

from docforge.ingest.profile import FRONTMATTER_PATTERN
from docforge.models.document import DocumentIR, ValidationIssue, ValidationReport
from docforge.profiles import profile_for
from docforge.renderers.base import is_spanish
from docforge.validate.dictionary import common_words
from docforge.validate.prose import (
    Line,
    clauses,
    clean_inline,
    find_offer,
    iter_lines,
    words,
)


def profile_path(root: Optional[Path] = None) -> Path:
    """The evidence profile, relative to the project: the application pack's resources."""
    from docforge.packs import application_layout

    return application_layout(root)[1] / "profile.md"

LIMITS_SECTIONS = ("limits", "límites", "limites")
# Neither evidence nor limits: data awaiting confirmation, and the losing side of resolved conflicts.
UNCONFIRMED_SECTIONS = ("por confirmar", "to confirm", "unconfirmed", "resolved conflicts", "conflictos resueltos")

_MONTH_NAMES = (
    ("january", "jan", "enero", "ene"),
    ("february", "feb", "febrero"),
    ("march", "mar", "marzo"),
    ("april", "apr", "abril", "abr"),
    ("may", "mayo"),
    ("june", "jun", "junio"),
    ("july", "jul", "julio"),
    ("august", "aug", "agosto", "ago"),
    ("september", "sep", "sept", "septiembre", "setiembre"),
    ("october", "oct", "octubre"),
    ("november", "nov", "noviembre"),
    ("december", "dec", "diciembre", "dic"),
)
MONTHS = {name: index for index, names in enumerate(_MONTH_NAMES, start=1) for name in names}
_MONTH = "(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
_MONTH_YEAR = re.compile(rf"\b({_MONTH})\s+(?:de\s+)?((?:19|20)\d\d)\b", re.IGNORECASE)
_MONTH_RANGE = re.compile(
    rf"\b({_MONTH})\s*(?:[-–—]|to|a)\s*{_MONTH}\s+(?:de\s+)?((?:19|20)\d\d)\b", re.IGNORECASE
)
NUMBER_PATTERN = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")
PERCENT_PATTERN = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s?%")
_NEGATION = re.compile(r"\b(?:not|never|no|without|nor|sin|nunca|ni)\b|n['’]t\b", re.IGNORECASE)
_NON_CLAIMS = {"present", "current", "actualidad", "presente", "actual"}

NUMBER_WORDS = {
    "en": {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
           "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "fifty": 50, "hundred": 100},
    "es": {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
           "once": 11, "doce": 12, "quince": 15, "veinte": 20, "treinta": 30, "cincuenta": 50, "cien": 100},
}


def fold(word: str) -> str:
    """Compare ignoring case and accents, so "César" matches "Cesar"."""
    decomposed = unicodedata.normalize("NFKD", word.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def normalize_number(token: str) -> str:
    """Canonical value: 1,200 and 1.200 are 1200, while 99,99 and 99.99 are 99.99."""
    separators = re.findall(r"[.,]", token)
    if separators:
        groups = re.split(r"[.,]", token)
        if all(len(group) == 3 for group in groups[1:]) and len(groups[0]) <= 3 and groups[0] != "0":
            token = "".join(groups)
        else:
            token = "".join(groups[:-1]) + "." + groups[-1]
    if "." in token:
        return token.rstrip("0").rstrip(".") or "0"
    return token.lstrip("0") or "0"


def month_years(text: str) -> Set[Tuple[int, str]]:
    found = {(MONTHS[m.group(1).rstrip(".").lower()], m.group(2)) for m in _MONTH_YEAR.finditer(text)}
    found |= {(MONTHS[m.group(1).rstrip(".").lower()], m.group(2)) for m in _MONTH_RANGE.finditer(text)}
    return found


def _is_short_name(word: str) -> bool:
    """Short names are matched exactly: the language Go is not the verb "go"."""
    return len(word) <= 3 and (len(word) <= 2 or word.isupper())


def is_technical(word: str) -> bool:
    """Spelled like a product or acronym: PayPal, AWS, C4, .NET, C#, Node.js."""
    if word[0].isdigit():
        return False
    return (
        any(char.isupper() or char.isdigit() for char in word[1:])
        or "#" in word
        or "+" in word
        or ("." in word and (word[0].isupper() or word[0] == "."))
    )


@dataclass
class Facts:
    """What a piece of text can vouch for."""

    numbers: Set[str] = field(default_factory=set)
    percents: Set[str] = field(default_factory=set)
    dates: Set[Tuple[int, str]] = field(default_factory=set)
    exact: Set[str] = field(default_factory=set)
    folded: Set[str] = field(default_factory=set)

    def add_names(self, text: str) -> None:
        for word in words(text):
            for form in (word, word[:-1] if word.endswith("s") and len(word) > 2 else word):
                self.exact.add(form)
                self.folded.add(fold(form))

    def add(self, text: str) -> None:
        self.numbers |= {normalize_number(token) for token in NUMBER_PATTERN.findall(text)}
        self.percents |= {normalize_number(token) for token in PERCENT_PATTERN.findall(text)}
        self.dates |= month_years(text)
        self.add_names(text)

    def has_name(self, word: str) -> bool:
        options = (word, word[:-1]) if word.endswith("s") and len(word) > 2 else (word,)
        if _is_short_name(word):
            return any(option in self.exact for option in options)
        return any(fold(option) in self.folded for option in options)


def profile_sections(text: str) -> Tuple[str, str]:
    """Split the profile body into (evidence, limits); unconfirmed data goes in neither."""
    match = FRONTMATTER_PATTERN.match(text)
    body = text[match.end():] if match else text
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.MULTILINE)
    evidence: List[str] = []
    limits: List[str] = []
    for heading, content in zip(parts[1::2], parts[2::2], strict=False):
        name = heading.casefold()
        if name.startswith(UNCONFIRMED_SECTIONS):
            continue
        (limits if name.startswith(LIMITS_SECTIONS) else evidence).append(f"{heading}\n{content}")
    return "\n".join(evidence), "\n".join(limits)


def name_candidates(
    line: Line, is_letter: bool, initial_names: Optional[Set[str]] = None
) -> Iterable[Tuple[str, str]]:
    """Yield (word, clause) for each word that names a company or technology."""
    for clause in clauses(line.text):
        clause_words = words(clause)
        if is_letter and len(clause_words) <= 6 and clause.endswith(","):
            continue  # salutations and sign-offs
        for position, word in enumerate(clause_words):
            if len(word) < 2 or fold(word) in MONTHS or fold(word) in _NON_CLAIMS:
                continue
            opens_clause = position == 0 and not line.is_entry
            is_proper = word[0].isupper() and not opens_clause and line.kind != "tagline"
            initial = opens_clause and word[0].isupper() and fold(word) in (initial_names or ())
            if is_technical(word) or is_proper or initial:
                yield word, clause



def _initial_names(lines: List[Line], is_letter: bool, language: str) -> Tuple[Set[str], bool]:
    """Find initial proper-name candidates without treating normal capitalization as evidence."""
    from docforge.validate.language import language_stopwords

    mid_sentence = {fold(word) for line in lines for word, _ in name_candidates(line, is_letter)
                    if word[0].isupper()}
    stop = set.union(*language_stopwords().values())
    initial = set()
    with common_words(language) as common:
        for line in lines:
            if line.kind == "tagline":
                continue
            for clause in clauses(line.text):
                tokens = words(clause)
                if not tokens or (is_letter and len(tokens) <= 6 and clause.endswith(",")):
                    continue
                first = tokens[0]
                folded = fold(first)
                if len(first) < 2 or not first[0].isupper() or folded in stop | set(MONTHS) | _NON_CLAIMS:
                    continue
                if folded in mid_sentence or common is None or not common(first):
                    initial.add(folded)
        return initial, common is not None


def _unique(items: Iterable[str]) -> List[str]:
    return list(dict.fromkeys(items))


class EvidenceChecker:
    """Adds an error for every claim in a draft that the profile does not support."""

    def check(self, ir: DocumentIR, root: Optional[Path], report: ValidationReport) -> None:
        profile = profile_for(ir)
        if not profile.checks.evidence:
            return
        from docforge.packs import PackError

        try:
            relative = profile_path(root)
        except PackError as error:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="evidence_unchecked",
                message=f"{error} The draft's facts were not checked.",
            ))
            return
        path = None if root is None else root / relative
        if path is None or not path.is_file():
            report.issues.append(ValidationIssue(
                level="warning",
                rule="evidence_unchecked",
                message=f"{relative.as_posix()} was not found, so the draft's facts were not checked",
            ))
            return

        try:
            evidence_text, limits_text = profile_sections(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
            report.issues.append(ValidationIssue(
                level="error",
                rule="evidence_unreadable",
                message=f"Could not read {relative.as_posix()}: {error}",
            ))
            return

        evidence = Facts()
        evidence.add(evidence_text)
        limits = Facts()
        limits.add_names(limits_text)
        self._check_contact(ir, evidence_text, report)

        target = Facts()
        frontmatter = ir.frontmatter
        allowed = list(getattr(frontmatter, "evidence_allow", []) or [])
        for value in (
            frontmatter.title,
            getattr(frontmatter, "target_company", None),
            getattr(frontmatter, "target_role", None),
            *allowed,
        ):
            if value:
                target.add(value)
        names_only = Facts()
        is_letter = profile.letter
        offer = find_offer(ir.source_file) if is_letter and ir.source_file else None
        if offer is not None:
            names_only.add_names(offer.read_text(encoding="utf-8", errors="replace"))

        lines = list(iter_lines(ir.markdown_content, include_diagram_text=True))
        checked = [line for line in lines if line.kind not in ("h1", "h2")]
        if frontmatter.subtitle:
            checked.append(Line("tagline", clean_inline(frontmatter.subtitle), ""))
        text = "\n".join(line.text for line in checked)

        self._check_figures(text, evidence, target, report)
        self._check_names(checked, is_letter, evidence, limits, target, names_only, report, frontmatter.language)
        self._check_number_words(text, frontmatter, evidence, target, report)
        if allowed:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="evidence_allowed",
                message="Accepted without evidence through evidence_allow: " + ", ".join(allowed),
            ))

    def _check_contact(self, ir: DocumentIR, evidence_text: str, report: ValidationReport) -> None:
        compact = re.sub(r"\s+", "", unquote(evidence_text)).casefold()
        contact = ir.frontmatter.contact or {}
        missing = []
        for key in ("email", "phone", "linkedin"):
            value = contact.get(key)
            if not value:
                continue
            bare = re.sub(r"^(?:https?://)?(?:www\.)?", "", unquote(str(value)).strip().rstrip("/"))
            if re.sub(r"\s+", "", bare).casefold() not in compact:
                missing.append(f"{key}: {value}")
        self._error(report, "evidence_contact", "Contact details not in profile.md", missing)

    def _check_figures(self, text: str, evidence: Facts, target: Facts, report: ValidationReport) -> None:
        self._error(report, "evidence_number", "Figures not in profile.md", _unique(
            token for token in NUMBER_PATTERN.findall(text)
            if normalize_number(token) not in evidence.numbers | target.numbers
        ))
        self._error(report, "evidence_percent", "Percentages not in profile.md", _unique(
            f"{token}%" for token in PERCENT_PATTERN.findall(text)
            if normalize_number(token) not in evidence.percents
        ))
        missing_dates = sorted(month_years(text) - evidence.dates - target.dates, key=lambda d: (d[1], d[0]))
        self._error(report, "evidence_date", "Month and year not in profile.md",
                    [f"{month:02d}/{year}" for month, year in missing_dates])

    def _check_names(
        self,
        lines: List[Line],
        is_letter: bool,
        evidence: Facts,
        limits: Facts,
        target: Facts,
        names_only: Facts,
        report: ValidationReport,
        language: str = "en",
    ) -> None:
        missing: List[str] = []
        forbidden: List[str] = []
        uncertain: List[str] = []
        initial_names, dictionary_available = _initial_names(lines, is_letter, language)
        if not dictionary_available:
            report.issues.append(ValidationIssue(
                level="warning", rule="evidence_dictionary_unavailable",
                message=f"Hunspell dictionary or library unavailable for '{language}'; "
                        "additional sentence-initial name checks will warn instead of failing",
            ))
        for line in lines:
            existing = set(name_candidates(line, is_letter))
            for word, clause in name_candidates(line, is_letter, initial_names):
                if evidence.has_name(word) or target.has_name(word):
                    continue
                warning_only = not dictionary_available and (word, clause) not in existing
                if limits.has_name(word):
                    if not _NEGATION.search(clause):
                        (uncertain if warning_only else forbidden).append(word)
                elif not names_only.has_name(word):
                    (uncertain if warning_only else missing).append(word)
        self._error(report, "evidence_forbidden", "Claims the profile lists under Limits", _unique(forbidden))
        self._error(report, "evidence_name", "Companies or technologies not in profile.md", _unique(missing))
        if uncertain:
            report.issues.append(ValidationIssue(
                level="warning", rule="evidence_initial_name",
                message="Check sentence-initial names against profile.md: " + ", ".join(_unique(uncertain)),
                details={"items": _unique(uncertain)},
            ))

    def _check_number_words(self, text, frontmatter, evidence: Facts, target: Facts, report) -> None:
        table = NUMBER_WORDS["es" if is_spanish(frontmatter) else "en"]
        known = evidence.numbers | target.numbers
        unsupported = _unique(
            word for word in (fold(item) for item in words(text))
            if word in table and str(table[word]) not in known and word not in evidence.folded
        )
        if unsupported:
            report.issues.append(ValidationIssue(
                level="warning",
                rule="evidence_number_word",
                message="Check these quantities written as words against profile.md: " + ", ".join(unsupported),
            ))

    @staticmethod
    def _error(report: ValidationReport, rule: str, label: str, items: List[str]) -> None:
        if items:
            report.issues.append(ValidationIssue(
                level="error",
                rule=rule,
                message=f"{label}: {', '.join(items)}. Add them to the profile if they are true, "
                        "or remove them from the draft.",
                details={"items": items},
            ))
