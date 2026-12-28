"""Reading the YAML files that configure DocForge: profiles and pack manifests."""

from __future__ import annotations

import copy
from functools import lru_cache
from typing import Any

import yaml


def parse_configuration(text: str) -> Any:
    """Return what the YAML ``text`` says, as data the caller may change.

    One build asks for every profile and manifest several times, and a program that prints
    through DocForge asks for them again with each document. The same text is parsed once. The
    text itself is the key, so an edited file is always read as it is now.
    """
    return copy.deepcopy(_parse(text))


@lru_cache(maxsize=512)
def _parse(text: str) -> Any:
    return yaml.safe_load(text)
