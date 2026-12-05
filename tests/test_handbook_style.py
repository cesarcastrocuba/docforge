"""R11: the platform's web style comes from the pinned Handbook Hub tokens."""

from __future__ import annotations

from docforge.design.handbook import (
    TOKENS_FILE,
    contrast_problems,
    handbook_tokens,
    quarto_scss,
    write_quarto_theme,
)
from docforge.site.template import QUARTO


def test_every_pair_meets_wcag_aa_in_light_and_dark():
    assert contrast_problems() == []


def test_a_pair_under_its_minimum_is_named():
    tokens = handbook_tokens()
    tokens["color"]["muted"]["dark"] = tokens["color"]["canvas"]["dark"]
    problems = contrast_problems(tokens)
    assert any(problem.startswith("muted on canvas (dark)") for problem in problems)


def test_the_theme_uses_the_hub_roles_for_each_scheme():
    tokens = handbook_tokens()
    light, dark = quarto_scss("light"), quarto_scss("dark")
    assert f"$body-bg: {tokens['color']['canvas']['light']};" in light
    assert f"$link-color: {tokens['color']['accent']['dark']};" in dark
    assert light.startswith("/*-- scss:defaults --*/")


def test_the_copy_records_where_it_comes_from(tmp_path):
    provenance = (TOKENS_FILE.parent / "PROVENANCE.md").read_text(encoding="utf-8")
    assert "handbooks-hub" in provenance and "MIT" in provenance and "Commit" in provenance
    written = write_quarto_theme(tmp_path / "_theme")
    names = [path.name for path in written]
    assert names[:2] == ["light.scss", "dark.scss"] and "portal.css" in names
    assert {"favicon.svg", "og-docforge.png", "og-hub.png", "og-examples.png"} <= set(names)
    assert "Inter-Regular.ttf" in names
    portal = (tmp_path / "_theme" / "portal.css").read_text(encoding="utf-8")
    assert portal.startswith("@font-face") and 'url("fonts/Inter-Regular.ttf")' in portal


def test_example_sites_and_the_hub_load_the_theme(tmp_path):
    from docforge.hub.build import hub_config

    hub = hub_config(tmp_path, {"updated": "2026-12-04", "repositories": []})
    for text in (QUARTO, hub):
        assert "site/_theme/light.scss" in text and "site/_theme/dark.scss" in text


def test_every_callout_kind_reads_on_its_tint_and_on_the_canvas():
    from docforge.design import contrast_ratio
    from docforge.design.handbook import CALLOUT_KINDS, callout_tokens

    tokens = handbook_tokens()
    callouts = callout_tokens()
    assert tuple(callouts) == CALLOUT_KINDS
    for kind, colours in callouts.items():
        for scheme in ("light", "dark"):
            accent, tint = colours["accent"][scheme], colours["tint"][scheme]
            assert contrast_ratio(accent, tint) >= 4.5, (kind, scheme)
            assert contrast_ratio(tokens["color"]["text"][scheme], tint) >= 4.5, (kind, scheme)
