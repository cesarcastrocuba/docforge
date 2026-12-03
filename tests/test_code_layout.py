"""Guards on how the source tree is organised."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "docforge"


def test_no_module_imports_another_modules_private_names():
    offenders = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("docforge"):
                private = [alias.name for alias in node.names if alias.name.startswith("_")]
                if private:
                    offenders.append(f"{path.relative_to(SRC)}:{node.lineno} imports {', '.join(private)}")
    assert not offenders, "Give these names a public name in their own module:\n" + "\n".join(offenders)


def test_every_cli_command_is_registered_once_in_a_fixed_order():
    from docforge.cli import app

    names = [command.name or command.callback.__name__ for command in app.registered_commands]
    assert names == [
        "doctor", "ingest", "convert", "new", "deck", "import", "build", "diagram", "validate", "lint",
        "voice", "ats-check", "publish", "share", "release", "verify", "status", "match", "track", "diff", "prep", "mcp",
        "init-repo",
    ]
