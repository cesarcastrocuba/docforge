"""Write docs/reference/commands.md from the DocForge command line.

Run ``uv run python scripts/generate_command_reference.py``; a test fails when the
page no longer matches the CLI.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

import typer

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "reference" / "commands.md"


def _root_command():
    from docforge.cli import app  # noqa: F401  (registers every command)
    from docforge.cli.common import app as typer_app

    return typer.main.get_command(typer_app)


def _first_line(text: str) -> str:
    return " ".join((text or "").strip().split("\n\n")[0].split()).replace("|", "\\|")


def _options(command) -> List[str]:
    rows = []
    for param in command.params:
        kind = getattr(param, "param_type_name", "")
        if kind == "option":
            if param.hidden or param.name == "help":
                continue
            names = ", ".join(f"`{name}`" for name in param.opts + param.secondary_opts)
            rows.append(f"| {names} | {_first_line(param.help or '')} |")
        elif kind == "argument":
            rows.append(f"| `{param.human_readable_name}` | {'required' if param.required else 'optional'} argument |")
    return rows


def _command_section(path: str, command, level: int) -> List[str]:
    lines = [f"{'#' * level} `docforge {path}`", "", _first_line(command.help or command.short_help or ""), ""]
    rows = _options(command)
    if rows:
        lines += ["| Argument or option | Meaning |", "| --- | --- |", *rows, ""]
    if hasattr(command, "commands"):
        for name in sorted(command.commands):
            sub = command.commands[name]
            if not sub.hidden:
                lines += _command_section(f"{path} {name}", sub, level + 1)
    return lines


def render() -> str:
    root = _root_command()
    ctx = typer.Context(root)
    names = [name for name in root.list_commands(ctx) if not root.get_command(ctx, name).hidden]
    lines = [
        "# Command reference",
        "",
        "Generated from `docforge --help` by `scripts/generate_command_reference.py`; do not edit by hand.",
        "Every command also accepts `--help`.",
        "",
        "| Command | What it does |",
        "| --- | --- |",
    ]
    for name in names:
        command = root.get_command(ctx, name)
        lines.append(f"| [`{name}`](#docforge-{name}) | {_first_line(command.short_help or command.help or '')} |")
    lines.append("")
    for name in names:
        lines += _command_section(name, root.get_command(ctx, name), 2)
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(render(), encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
