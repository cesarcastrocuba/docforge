"""The core does not know any concrete pack (docs/pack-api.md, "The boundary").

Core is every module under src/docforge/ outside src/docforge/packs/<name>/. It
may not import a pack's modules, and may not hold a string that is exactly the
name of a built-in pack or one of its document types. ``generic`` is the core's
own fallback pack. The few exceptions are listed below, each with its reason.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, Iterator, List, Set, Tuple

import yaml

SRC = Path(__file__).resolve().parents[1] / "src" / "docforge"
PACKS = SRC / "packs"
CORE_PACK = "generic"

# file (relative to src/docforge) -> names it may still use, and why.
EXCEPTIONS: Dict[str, Tuple[Set[str], str]] = {
    "deck.py": (
        {"presentation"},
        "presentation authoring and `docforge deck` still live in the core (follow-up)",
    ),
    "importing.py": (
        {"presentation"},
        "`docforge import --type presentation` scaffolds a deck through deck.py (follow-up)",
    ),
    "design/preview.py": (
        {"presentation"},
        "the brand preview renders a sample deck through deck.py's profile (follow-up)",
    ),
    "api.py": (
        {"proposal"},
        "names the profile check flags (checks.ats, checks.proposal, ...), a core capability",
    ),
    "cli/environment.py": (
        {"curriculum"},
        "public CLI: `docforge ingest --domain` shows curriculum as its default",
    ),
    "cli/site.py": (
        {"architecture"},
        "public CLI: `docforge site init --family` shows architecture as its default",
    ),
    "site/template.py": (
        {"architecture"},
        "the Python default of init_repo(family=...) matches the CLI default",
    ),
}


def _diagram_types() -> Set[str]:
    """Diagram types; capability-map is one, beside the document type of that name."""
    from docforge.diagrams.extended5 import EXTENDED_TYPES
    from docforge.diagrams.model import DIAGRAM_TYPES

    return set(DIAGRAM_TYPES) | set(EXTENDED_TYPES)


def _concrete_names() -> Tuple[Set[str], Set[str]]:
    """Built-in pack names and their document types, without the core's own pack."""
    packs: Set[str] = set()
    types: Set[str] = set()
    for manifest in sorted(PACKS.glob("*/pack.yaml")):
        data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        if data["name"] == CORE_PACK:
            continue
        packs.add(data["name"])
        types.update(data["doc_types"])
    return packs, types


def _core_files() -> Iterator[Path]:
    for path in sorted(SRC.rglob("*.py")):
        relative = path.relative_to(SRC)
        if relative.parts[0] == "packs" and len(relative.parts) > 2:
            continue
        yield path


def _docstrings(tree: ast.AST) -> Set[int]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                found.add(id(body[0].value))
    return found


def _file_violations(path: Path, relative: str) -> List[str]:
    packs, types = _concrete_names()
    names = packs | types
    pack_modules = tuple(f"docforge.packs.{pack}" for pack in packs)
    allowed = EXCEPTIONS.get(relative, (set(), ""))[0]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = _docstrings(tree)
    found: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith(pack_modules):
                found.append(f"{relative}:{node.lineno} imports {node.module}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(pack_modules):
                    found.append(f"{relative}:{node.lineno} imports {alias.name}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) in docstrings:
                continue
            value = node.value
            if value.startswith(pack_modules):
                found.append(f"{relative}:{node.lineno} names module {value!r}")
            elif relative.startswith("diagrams/") and value in _diagram_types():
                continue
            elif value in names and value not in allowed:
                found.append(f"{relative}:{node.lineno} names {value!r}")
    return found


def _violations() -> List[str]:
    found: List[str] = []
    for path in _core_files():
        found.extend(_file_violations(path, path.relative_to(SRC).as_posix()))
    return found


def test_the_core_neither_imports_nor_names_a_concrete_pack():
    assert _violations() == []


def test_every_exception_is_still_needed():
    packs, types = _concrete_names()
    names = packs | types
    for relative, (allowed, reason) in EXCEPTIONS.items():
        assert reason, relative
        source = (SRC / relative).read_text(encoding="utf-8")
        used = {
            node.value
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        assert allowed <= names, relative
        assert allowed & used, f"{relative} no longer needs its exception"


def test_the_check_sees_a_planted_coupling(tmp_path):
    probe = tmp_path / "probe.py"
    probe.write_text(
        'from docforge.packs.architecture.adr_registry import get_known_adr_ids\n'
        'import importlib\n'
        'KIND = "adr"\n'
        'MODULE = importlib.import_module("docforge.packs.curriculum.fields")\n',
        encoding="utf-8",
    )
    problems = _file_violations(probe, "probe.py")
    assert problems == [
        "probe.py:1 imports docforge.packs.architecture.adr_registry",
        "probe.py:3 names 'adr'",
        "probe.py:4 names module 'docforge.packs.curriculum.fields'",
    ]
