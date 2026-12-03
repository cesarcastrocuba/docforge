"""Validated phrase equivalences for match only. No evidence rules are changed."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, StrictStr, ValidationError, field_validator

from docforge.validate.evidence import fold

BUNDLED_SYNONYMS = Path(__file__).with_name('synonyms.yaml')
# Preserve technology punctuation and numeric claims while locating whole phrases.
TOKEN = re.compile(r'\.?[^\W_]+(?:\.[^\W_]+|[+#]+)*', re.UNICODE)


def _key(phrase: str) -> tuple[str, ...]:
    return tuple(fold(token.group()) for token in TOKEN.finditer(phrase))


class SynonymSpec(BaseModel):
    model_config = ConfigDict(extra='forbid')
    groups: list[list[StrictStr]]

    @field_validator('groups')
    @classmethod
    def validate_groups(cls, groups):
        for index, group in enumerate(groups):
            if len(group) < 2 or any(not _key(phrase) for phrase in group):
                raise ValueError(f'group {index + 1} needs at least two non-empty phrases')
            if len({_key(phrase) for phrase in group}) != len(group):
                raise ValueError(f'group {index + 1} contains duplicate equivalent phrases')
        return [[phrase.strip() for phrase in group] for group in groups]


def _read(path: Path, root: Path | None = None) -> list[list[str]]:
    label = path.relative_to(root) if root is not None and path.is_relative_to(root) else path
    try:
        return SynonymSpec.model_validate(yaml.safe_load(path.read_text(encoding='utf-8'))).groups
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise ValueError(f'Cannot read synonyms {label}: {error}') from error
    except ValidationError as error:
        details = '; '.join(f"{'.'.join(str(part) for part in item['loc']) or '<root>'}: {item['msg']}"
                            for item in error.errors())
        raise ValueError(f'Invalid synonyms {label}: {details}') from error


class Synonyms:
    def __init__(self, groups: list[list[str]]):
        # Overlapping project groups extend built-ins transitively, retaining a
        # deterministic representative and the original user-facing spellings.
        self.groups: list[list[str]] = []
        for group in groups:
            keys = {_key(alias) for alias in group}
            overlapping = [index for index, existing in enumerate(self.groups)
                           if keys & {_key(alias) for alias in existing}]
            merged = [alias for index in overlapping for alias in self.groups[index]] + group
            seen = set()
            combined = []
            for alias in merged:
                key = _key(alias)
                if key not in seen:
                    seen.add(key)
                    combined.append(alias)
            if overlapping:
                first = overlapping[0]
                self.groups[first] = combined
                self.groups = [value for index, value in enumerate(self.groups)
                               if index == first or index not in overlapping]
            else:
                self.groups.append(combined)
        self.aliases = sorted([(_key(alias), index) for index, group in enumerate(self.groups) for alias in group],
                              key=lambda item: -len(item[0]))

    def matches(self, text: str) -> list[tuple[int, int, int, str]]:
        tokens = list(TOKEN.finditer(text))
        keys = [fold(token.group()) for token in tokens]
        found = []
        position = 0
        while position < len(tokens):
            for alias, group in self.aliases:
                end = position + len(alias)
                if tuple(keys[position:end]) == alias:
                    start_pos, end_pos = tokens[position].start(), tokens[end - 1].end()
                    found.append((start_pos, end_pos, group, text[start_pos:end_pos]))
                    position = end
                    break
            else:
                position += 1
        return found

    def canonicalize(self, text: str) -> str:
        pieces, start = [], 0
        for left, right, group, _ in self.matches(text):
            pieces.extend([text[start:left], self.groups[group][0]])
            start = right
        return ''.join([*pieces, text[start:]])

    def explanations(self, requirement: str, support: str) -> tuple[str, ...]:
        source = self.matches(support)
        result = []
        for _, _, group, required in self.matches(requirement):
            for _, _, other_group, present in source:
                if group == other_group and _key(required) != _key(present):
                    result.append(f"{' '.join(present.split())} ↔ {' '.join(required.split())}")
        return tuple(dict.fromkeys(result))

    def limited(self, requirement: str, limits: str, evidence: str) -> bool:
        requested = {group for _, _, group, _ in self.matches(requirement)}
        forbidden = {group for _, _, group, _ in self.matches(limits)}
        supported = {group for _, _, group, _ in self.matches(evidence)}
        return bool((requested & forbidden) - supported)


def load_synonyms(root: Path) -> Synonyms:
    groups = _read(BUNDLED_SYNONYMS)
    extension = root / 'resources' / 'synonyms.yaml'
    if extension.is_file():
        groups.extend(_read(extension, root))
    return Synonyms(groups)
