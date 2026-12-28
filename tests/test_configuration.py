"""Profiles and pack manifests are parsed once, and read again when they change."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from docforge import configuration
from docforge.configuration import parse_configuration
from docforge.profiles import ProfileError, get_profile, load_profiles


@pytest.fixture
def parsed(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The texts really parsed, from an empty memory."""
    texts: list[str] = []
    real = yaml.safe_load

    def safe_load(text: str) -> object:
        texts.append(text)
        return real(text)

    configuration._parse.cache_clear()
    monkeypatch.setattr(configuration.yaml, "safe_load", safe_load)
    return texts


def test_profiles_are_parsed_once(parsed: list[str]) -> None:
    first = load_profiles()
    assert parsed
    assert len(parsed) == len(set(parsed))
    count = len(parsed)
    assert load_profiles() == first
    assert len(parsed) == count


def test_changing_the_answer_does_not_change_the_next_one() -> None:
    text = "styles: {h1: {size: 12}}\nformats: [pdf]\n"
    answer = parse_configuration(text)
    answer["styles"]["h1"]["size"] = 99
    answer["formats"].append("docx")
    assert parse_configuration(text) == {"styles": {"h1": {"size": 12}}, "formats": ["pdf"]}


def test_an_edited_profile_is_read_again(tmp_path: Path) -> None:
    profile = tmp_path / "profiles" / "note.yaml"
    profile.parent.mkdir()
    profile.write_text("default_formats: [pdf]\n", encoding="utf-8")
    assert get_profile("note", tmp_path).spec.default_formats == ["pdf"]
    profile.write_text("default_formats: [docx]\n", encoding="utf-8")
    assert get_profile("note", tmp_path).spec.default_formats == ["docx"]


def test_a_wrong_file_fails_every_time_and_names_the_file(tmp_path: Path) -> None:
    profile = tmp_path / "profiles" / "note.yaml"
    profile.parent.mkdir()
    profile.write_text("default_formats: [pdf\n", encoding="utf-8")
    for _ in range(2):
        with pytest.raises(ProfileError, match=r"note\.yaml"):
            load_profiles(tmp_path)
