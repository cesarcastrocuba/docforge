"""The callout marker every renderer reads."""

from __future__ import annotations

import pytest

from docforge.callouts import TITLES, parse_marker, unknown_marker
from docforge.design.handbook import CALLOUT_KINDS


def test_every_kind_has_a_title_in_handbook_order():
    assert tuple(TITLES) == CALLOUT_KINDS


@pytest.mark.parametrize("kind", CALLOUT_KINDS)
def test_a_marker_opens_its_kind_with_the_default_title(kind):
    callout = parse_marker(f"[!{kind.upper()}]")
    assert callout.kind == kind and callout.title == TITLES[kind] and not callout.custom_title


def test_a_marker_may_carry_a_title_and_any_case():
    callout = parse_marker("[!Tip] Faster builds  ")
    assert (callout.kind, callout.title, callout.custom_title) == ("tip", "Faster builds", True)


def test_plain_quotes_and_unknown_kinds_are_not_callouts():
    assert parse_marker("**Note:** an old-style quote") is None
    assert parse_marker("[!DANGER]") is None
    assert unknown_marker("[!DANGER]") == "DANGER"
    assert unknown_marker("[!NOTE]") is None
