"""Commands owned by the curriculum pack."""

from __future__ import annotations

from typing import List

from docforge.packs import PackCommand


def commands() -> List[PackCommand]:
    """The application commands, in the order the CLI lists them."""
    from docforge.cli.applications import match, prep, track
    from docforge.cli.environment import ingest

    return [
        PackCommand("ingest", ingest, after="doctor"),
        PackCommand("match", match, after="status", order=0),
        PackCommand("track", track, after="status", order=1),
        PackCommand("prep", prep, after="diff"),
    ]
