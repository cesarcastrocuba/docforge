"""Deterministic application comparison, history, diffs and interview notes."""

from __future__ import annotations

import difflib
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from docforge.packs import application_doc_types, application_layout
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import ScaffoldError, validate_slug
from docforge.synonyms import load_synonyms
from docforge.validate.evidence import (
    Facts,
    fold,
    is_technical,
    name_candidates,
    normalize_number,
    profile_sections,
)
from docforge.validate.language import language_stopwords
from docforge.validate.prose import clauses, clean_inline, find_offer, iter_lines, words

VERSION = re.compile(r'v[1-9]\d*\Z')
REQUIREMENT_SECTION = re.compile(r'requirements|qualifications|what you bring|skills|requisitos|cualificaciones|perfil|competencias', re.I)
REQUIREMENT_LINE = re.compile(r'\b(?:must|required|requires?|essential|experience|proficien\w*|knowledge|requisit\w*|experiencia|dominio|conocimiento\w*|imprescindible)\b', re.I)
TECHNOLOGIES = set('azure aws gcp python java javascript typescript kubernetes docker terraform sql postgresql mysql redis linux git react angular blazor kafka rabbitmq graphql rest soap scrum kanban agile'.split())
BOILERPLATE = set('experience experienced knowledge working required requires must strong excellent skills skill years year years’ ability proven minimum least preferred proficiency proficient experiencia conocimientos conocimiento obligatorio obligatoria requisitos requisito dominio capacidad habilidades años año deseable solida sólida sólidos'.split())


def check_slug(slug: str) -> None:
    try:
        validate_slug(slug)
    except ScaffoldError as error:
        raise ValueError(str(error)) from error


@dataclass(frozen=True)
class Requirement:
    text: str
    terms: tuple[str, ...]
    group: str
    forbidden: bool = False
    synonyms: tuple[str, ...] = ()


def _facts(text: str) -> Facts:
    result = Facts()
    result.add(text)
    return result


def _positive_clauses(text: str):
    for line in text.splitlines():
        for clause in clauses(clean_inline(line)):
            if not re.search(r"\b(?:no|not|never|without|sin|nunca)\b|n['’]t\b", clause, re.I):
                yield clause


def _positive_facts(text: str) -> Facts:
    facts = Facts()
    for clause in _positive_clauses(text):
        facts.add(clause)
    return facts


def _probes(text: str) -> tuple[list[str], list[str]]:
    stop = set.union(*language_stopwords().values()) | {fold(w) for w in BOILERPLATE}
    candidates = [w for w in words(text) if fold(w) not in stop]
    technical = list(dict.fromkeys(w for w in candidates if is_technical(w) or fold(w) in TECHNOLOGIES))
    # A product mention alone must not cover a compound requirement's other skills.
    return technical, candidates


def _is_limited(word: str, limits: Facts, evidence: Facts) -> bool:
    """Limits is written in prose, so only a name absent from the evidence is off limits."""
    return limits.has_name(word) and not evidence.has_name(word)


def _supports(facts: Facts, probes: list[str], text: str) -> bool:
    numbers = {normalize_number(n) for n in re.findall(r'(?<!\w)\d+(?:[.,]\d+)*', text)}
    return bool(probes or numbers) and all(facts.has_name(p) for p in probes) and numbers <= facts.numbers


def match_requirements(root: Path, slug: str) -> tuple[list[Requirement], bool]:
    check_slug(slug)
    main, resources = application_layout(root)
    draft = root / 'workspace' / main / slug / 'draft.md'
    if not draft.is_file():
        raise ValueError(f'CV not found: {draft}')
    offer = find_offer(draft)
    if offer is None:
        raise ValueError(f'Offer not found for {slug}; add offer.md beside the CV')
    ir = parse_draft_markdown(draft, root=root)
    cv_text = '\n'.join(line.text for line in iter_lines(ir.markdown_content)) + '\n' + (ir.frontmatter.subtitle or '')
    cv = _positive_facts(cv_text)
    profile_path = root / resources / 'profile.md'
    has_profile = profile_path.is_file()
    try:
        evidence, limits = profile_sections(profile_path.read_text(encoding='utf-8')) if has_profile else ('', '')
    except (OSError, UnicodeError):
        evidence, limits, has_profile = '', '', False
    profile, excluded = _positive_facts(evidence), _facts(limits)
    synonyms = load_synonyms(root)
    # Filter denials before equivalences, so project aliases cannot erase a negation.
    supported_cv_text = '\n'.join(_positive_clauses(cv_text))
    supported_profile_text = '\n'.join(_positive_clauses(evidence))
    normalized_cv = _positive_facts(synonyms.canonicalize(supported_cv_text))
    normalized_profile = _positive_facts(synonyms.canonicalize(supported_profile_text))
    # Equivalences may translate wording, never manufacture supporting quantities.
    normalized_cv.numbers = cv.numbers
    normalized_profile.numbers = profile.numbers
    result = []
    seen = set()
    section = ''
    offer_lines = [line for raw in offer.read_text(encoding='utf-8').splitlines() for line in iter_lines(raw)]
    for line in offer_lines:
        if line.kind.startswith('h'):
            section = line.text
            continue
        if line.kind != 'bullet' and not REQUIREMENT_SECTION.search(section) and not REQUIREMENT_LINE.search(line.text):
            continue
        if not line.text or line.text in seen:
            continue
        seen.add(line.text)
        technical, probes = _probes(line.text)
        names = [probe for probe in probes if probe in technical or probe[0].isupper()]
        forbidden = any(_is_limited(name, excluded, profile) for name in names)
        canonical = synonyms.canonicalize(line.text)
        _, expanded_probes = _probes(canonical)
        group = ('covered' if _supports(normalized_cv, expanded_probes, line.text) else
                 'profile' if _supports(normalized_profile, expanded_probes, line.text) else 'absent')
        forbidden = forbidden or synonyms.limited(line.text, limits, supported_profile_text)
        explanations: tuple[str, ...] = ()
        if forbidden:
            group = 'absent'
        elif group == 'covered' and not _supports(cv, probes, line.text):
            explanations = synonyms.explanations(line.text, supported_cv_text)
        elif group == 'profile' and not _supports(profile, probes, line.text):
            explanations = synonyms.explanations(line.text, supported_profile_text)
        result.append(Requirement(line.text, tuple(technical), group, forbidden, explanations))
    return result, has_profile


def _version(value: str) -> str:
    if not VERSION.fullmatch(value):
        raise ValueError(f'Invalid version {value!r}; use v1, v2, ...')
    return value


def load_applications(root: Path) -> dict:
    path = root / 'published' / 'applications.yaml'
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
    except (OSError, yaml.YAMLError) as error:
        raise ValueError(f'Cannot read application history: {error}') from error
    if not isinstance(data, dict) or any(not isinstance(slug, str) or not isinstance(entries, list) or
            any(not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) for k in ('sent', 'date', 'to', 'status')) for entry in entries)
            for slug, entries in data.items()):
        raise ValueError('Invalid applications.yaml; expected a mapping of slugs to history entries')
    return data


def track_application(root: Path, slug: str, sent: str, recipient: str, status: str,
                      sent_date: str | None = None, notes: str | None = None) -> dict:
    check_slug(slug)
    _version(sent)
    domains = application_doc_types(root)
    if not any((root / 'published' / domain / slug / sent).is_dir() for domain in domains):
        raise ValueError(
            f'Published version {sent} not found for {slug} in ' + ' or '.join(domains)
        )
    if not recipient.strip() or not status.strip():
        raise ValueError('Recipient and status cannot be empty')
    try:
        if sent_date is not None and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', sent_date):
            raise ValueError()
        when = date.fromisoformat(sent_date) if sent_date is not None else date.today()
    except ValueError as error:
        raise ValueError('Invalid date; use a valid YYYY-MM-DD date') from error
    entry = dict(sent=sent, date=when.isoformat(), to=recipient.strip(), status=status.strip())
    if notes is not None:
        entry['notes'] = notes
    data = load_applications(root)
    data.setdefault(slug, []).append(entry)
    path = root / 'published' / 'applications.yaml'
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replace only after a complete YAML write; malformed history is never overwritten.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            yaml.safe_dump(data, file, allow_unicode=True, sort_keys=False)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return entry


def published_diff(root: Path, slug: str, before: str, after: str, domain: str | None = None) -> list[str]:
    check_slug(slug)
    _version(before)
    _version(after)
    domains = application_doc_types(root)
    if domain is not None and domain not in domains:
        raise ValueError('Domain must be ' + ' or '.join(domains))
    outputs = []
    for name in (domain,) if domain else domains:
        directory = root / 'published' / name / slug
        if domain is None and not directory.exists():
            continue
        paths = [directory / version / 'draft.md' for version in (before, after)]
        for path in paths:
            if not path.is_file():
                raise ValueError(f'Published draft not found: {path.relative_to(root)}')
        parts = difflib.unified_diff(
            paths[0].read_text(encoding='utf-8').splitlines(keepends=True),
            paths[1].read_text(encoding='utf-8').splitlines(keepends=True),
            fromfile=f'{name}/{slug}/{before}/draft.md', tofile=f'{name}/{slug}/{after}/draft.md',
        )
        diff = ''.join(part if part.endswith('\n') else part + '\n\\ No newline at end of file\n' for part in parts)
        outputs.append(diff or f'{name}: no changes\n')
    if not outputs:
        raise ValueError(f'No published versions found for {slug}')
    return outputs


def prepare_interview(root: Path, slug: str, force: bool = False) -> Path:
    check_slug(slug)
    main, resources = application_layout(root)
    directory = root / 'workspace' / main / slug
    output = directory / 'interview-prep.md'
    if output.exists() and not force:
        raise ValueError(f'{output.name} already exists; use --force to replace it')
    draft, profile = directory / 'draft.md', root / resources / 'profile.md'
    if not draft.is_file() or not profile.is_file():
        raise ValueError(f'Interview preparation requires a CV and {(resources / "profile.md").as_posix()}')
    ir = parse_draft_markdown(draft, root=root)
    raw_profile = profile.read_text(encoding='utf-8')
    evidence, limits = profile_sections(raw_profile)
    supporting = [(index, line, _positive_facts(line)) for index, line in enumerate(raw_profile.splitlines(), 1)
                  if line.strip() and line in evidence.splitlines()]
    excluded, profile_facts = _facts(limits), _positive_facts(evidence)
    lines = ['# Interview preparation', '', 'Generated locally from the CV and verified profile sections. No claims are added.', '']
    for claim in iter_lines(ir.markdown_content):
        if claim.kind in ('h1', 'h2'):
            continue
        names = list(dict.fromkeys(word for word, _ in name_candidates(claim, False)))
        first = next(iter(words(claim.text)), '')
        # Evidence's sentence-start heuristic deliberately misses names there. Prep
        # must still review a claim such as "Acme supported the migration".
        openers = {'built', 'designed', 'delivered', 'led', 'reviewed', 'managed', 'maintained',
                   'created', 'implemented', 'developed', 'reduced', 'increased', 'worked',
                   'responsible', 'current', 'present', 'actualidad'}
        stop = set.union(*language_stopwords().values())
        if first[:1].isupper() and fold(first) not in stop | openers:
            names = list(dict.fromkeys([first, *names]))
        numeric = bool(re.search(r'\d', claim.text))
        if not names and not numeric:
            continue
        evidence_lines = [] if any(_is_limited(name, excluded, profile_facts) for name in names) else [
            (index, text) for index, text, facts in supporting if _supports(facts, names, claim.text)
        ]
        lines.extend(['## Claim', '', f'> {claim.text}', ''])
        if evidence_lines:
            for index, text in evidence_lines:
                lines.append(f'Profile line {index}: {text}')
        else:
            lines.append('No supporting profile line found. Confirm or remove this claim before discussing it.')
        question = ('How was this figure measured, and what was your contribution?' if numeric else
                    'What did you do personally, and which concrete example supports this claim?')
        lines.extend(['', f'Possible question: {question}', ''])
    content = '\n'.join(lines)
    # Exclusive creation is also safe if another process creates the file after the check.
    with output.open('w' if force else 'x', encoding='utf-8') as file:
        file.write(content)
    return output
