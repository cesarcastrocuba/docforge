"""DocForge CLI entrypoint.

Each command lives in the module for its area. They are registered here, in one
place and in a fixed order, so that ``docforge --help`` lists them in the order
a user meets them. Packs add commands too: each one names the core command it
follows, so the order stays stable when a new domain is installed.
"""

from __future__ import annotations

from typing import Any

import typer

from docforge.cli.applications import (  # noqa: F401 - registers the commands
    match,
    prep,
    track,
)
from docforge.cli.authoring import import_document, new, voice
from docforge.cli.brand import brand_app
from docforge.cli.catalog import catalog_app
from docforge.cli.common import app
from docforge.cli.data import data_app
from docforge.cli.documents import ats_check, build, diagram, lint, validate
from docforge.cli.environment import (  # noqa: F401 - registers the commands
    convert,
    doctor,
    ingest,
)
from docforge.cli.icons import icons_app
from docforge.cli.initiative import initiative_app
from docforge.cli.lock import lock_app
from docforge.cli.mcp_server import mcp
from docforge.cli.packs import register as register_pack_commands
from docforge.cli.releases import diff_versions, publish, release, status, verify
from docforge.cli.share import share
from docforge.cli.site import init_repo, site_app
from docforge.cli.sources import sources_app
from docforge.packs import pack_commands
from docforge.project import find_project_root

# Core commands, in the order users meet them. A pack command is inserted after
# the command it names in ``after``; the callbacks come from the case module.
CORE_COMMANDS: list[tuple[str, Any]] = [
    ("doctor", doctor),
    ("convert", convert),
    ("new", new),
    ("import", import_document),
    ("build", build),
    ("diagram", diagram),
    ("validate", validate),
    ("lint", lint),
    ("voice", voice),
    ("ats-check", ats_check),
    ("publish", publish),
    ("share", share),
    ("release", release),
    ("verify", verify),
    ("status", status),
    ("diff", diff_versions),
    ("mcp", mcp),
    ("init-repo", init_repo),
]

# Typer sub-apps keep their place in the help output too.
packs_app = typer.Typer(help="List and inspect the installed domain packs.")
register_pack_commands(packs_app)
SUBAPPS = {"validate": [(sources_app, "sources"), (data_app, "data")]}
# A top-level sub-app that belongs after one core command, for example icons.
ANCHORED_SUBAPPS = {"diagram": [(icons_app, "icons")]}
TRAILING_SUBAPPS = [(site_app, "site"), (catalog_app, "catalog"), (lock_app, "lock"), (packs_app, "packs"), (brand_app, "brand"), (initiative_app, "initiative")]


def _register_commands() -> None:
    contributed = list(pack_commands(find_project_root()))
    for name, callback in CORE_COMMANDS:
        app.command(name)(callback)
        following = sorted(
            (item for item in contributed if item.after == name),
            key=lambda item: item.order,
        )
        for item in following:
            app.command(item.name)(item.callback)
            contributed.remove(item)
        for sub_app, sub_name in SUBAPPS.get(name, []):
            app.add_typer(sub_app, name=sub_name)
        for sub_app, sub_name in ANCHORED_SUBAPPS.get(name, []):
            app.add_typer(sub_app, name=sub_name)
    # A pack command with no anchor is listed after the core commands.
    for item in sorted(contributed, key=lambda item: (item.order, item.name)):
        app.command(item.name)(item.callback)
    for sub_app, sub_name in TRAILING_SUBAPPS:
        app.add_typer(sub_app, name=sub_name)


_register_commands()

__all__ = ["app"]
