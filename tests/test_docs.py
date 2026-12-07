"""The documentation stays complete and in step with the code.

Every package has a page, every document type has its own page, the command
reference matches the CLI, and no relative link in the user documentation is
broken.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from docforge.packs import pack_for
from docforge.profiles import load_profiles

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _types():
    return sorted(load_profiles())


@pytest.mark.parametrize("doc_type", _types())
def test_every_type_has_a_page(doc_type):
    pack = pack_for(doc_type).name
    assert (DOCS / "packs" / pack / "index.md").is_file(), f"docs/packs/{pack}/index.md is missing"
    page = DOCS / "packs" / pack / "types" / f"{doc_type}.md"
    assert page.is_file(), f"{page.relative_to(ROOT)} is missing"
    assert f"(`{doc_type}`)" in page.read_text(encoding="utf-8").splitlines()[0]


def test_command_reference_matches_the_cli():
    spec = importlib.util.spec_from_file_location("gen_ref", ROOT / "scripts" / "generate_command_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    current = (DOCS / "reference" / "commands.md").read_text(encoding="utf-8")
    assert current == module.render(), "run `uv run python scripts/generate_command_reference.py`"


def _user_pages():
    pages = [p for p in DOCS.rglob("*.md") if "specs" not in p.relative_to(DOCS).parts]
    return pages + [ROOT / "README.md"]


def test_relative_links_resolve():
    broken = []
    for page in _user_pages():
        text = re.sub(r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S)
        text = re.sub(r"`[^`\n]*`", "", text)
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"^(https?:|mailto:|#)", target):
                continue
            path = target.split("#", 1)[0]
            if path and not (page.parent / path).exists():
                broken.append(f"{page.relative_to(ROOT)}: {target}")
    assert not broken, "broken links:\n" + "\n".join(broken)


def _headings(path):
    """(level, line) of each Markdown heading outside code fences and front matter."""
    text = path.read_text(encoding="utf-8")
    if text.startswith("---\n"):
        text = text[text.find("\n---", 4) + 4:]
    out, fenced = [], False
    for line in text.splitlines():
        if line.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,6}\s+\S", line):
            out.append((len(line) - len(line.lstrip("#")), line))
    return out


def test_every_page_has_one_title_and_headings_in_order():
    # Owner review 2026-12-06: the page outline comes from the Markdown. One "#" title, then
    # sections that never skip a level (## then ####), so every site page has one h1.
    problems = []
    for page in _user_pages():
        headings = _headings(page)
        if [level for level, _ in headings].count(1) != 1 or headings[0][0] != 1:
            problems.append(f"{page.relative_to(ROOT)}: one '#' title first")
        previous = 1
        for level, line in headings[1:]:
            if level > previous + 1:
                problems.append(f"{page.relative_to(ROOT)}: '{line}' skips a level")
            previous = level
    assert problems == []


def test_every_page_opens_with_a_paragraph():
    # Round 3: the opening paragraph is the page's summary on its card and in search results;
    # a page that starts with a list or a heading left an empty card ("Coding agents").
    from docforge.docsite.build import page_description

    missing = []
    for page in _user_pages():
        text = page.read_text(encoding="utf-8")
        body = re.sub(r"\A#\s+.+\n+", "", text)
        first = re.split(r"\n\s*\n", body.strip(), maxsplit=1)[0]
        if not page_description(body) or first.startswith(("-", "*", "|", "```", "#", ">", "<", "1.")):
            missing.append(str(page.relative_to(ROOT)))
    assert missing == []
