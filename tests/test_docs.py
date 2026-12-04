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
