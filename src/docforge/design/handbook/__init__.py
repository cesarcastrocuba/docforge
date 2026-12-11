"""The Handbook Hub's design tokens, read from the pinned ``designforge`` (its default theme).

DocForge keeps no copy of them: the web look comes from the toolkit's generators
(``docforge.design.web``) and the documents' platform layer reads the same tokens
(``docforge.design.platform_layer``). ``extensions.json`` holds DocForge's only
addition, the caution callout.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

from docforge.design import contrast_ratio

EXTENSIONS_FILE = Path(__file__).with_name("extensions.json")
SCHEMES = ("light", "dark")

# The pairs the derived theme draws, beyond the copy's own list: what reads on
# what in the navbar, links, buttons and code. (foreground, background, minimum)
THEME_PAIRS: Tuple[Tuple[str, str, float], ...] = (
    ("text", "canvas", 4.5),
    ("text", "surface", 4.5),
    ("muted", "canvas", 4.5),
    ("heading", "canvas", 4.5),
    ("accent", "canvas", 4.5),
    ("accent", "surface", 4.5),
    ("on_solid", "accent_solid", 4.5),
    ("text", "code", 4.5),
)


def handbook_tokens() -> Dict:
    """DesignForge's Handbook tokens (a fresh copy, so a caller may change it)."""
    from designforge.design import load_tokens

    return json.loads(json.dumps(load_tokens()))


CALLOUT_KINDS = ("note", "tip", "important", "warning", "caution", "review")


def callout_tokens() -> Dict[str, Dict]:
    """Accent and tint of every callout kind: the Handbook's five, plus DocForge's caution.

    The toolkit's tokens are read as they are; DocForge's additions live in ``extensions.json``.
    """
    callouts = dict(handbook_tokens()["callout"])
    callouts.update(json.loads(EXTENSIONS_FILE.read_text(encoding="utf-8"))["callout"])
    return {kind: callouts[kind] for kind in CALLOUT_KINDS}


def _color(tokens: Dict, role: str, scheme: str) -> str:
    return tokens["color"][role][scheme]


def contrast_problems(tokens: Dict | None = None) -> List[str]:
    """Every pair under its minimum, from the copy's list and the theme's own pairs."""
    tokens = tokens or handbook_tokens()
    pairs = [
        (pair["foreground"], pair["background"], scheme, float(pair["minimum"]))
        for pair in tokens.get("contrast", [])
        for scheme in pair.get("schemes", SCHEMES)
    ]
    pairs += [(fg, bg, scheme, minimum) for fg, bg, minimum in THEME_PAIRS for scheme in SCHEMES]
    problems = []
    for foreground, background, scheme, minimum in pairs:
        ratio = contrast_ratio(_color(tokens, foreground, scheme), _color(tokens, background, scheme))
        if ratio < minimum - 1e-9:
            problems.append(f"{foreground} on {background} ({scheme}) is {ratio:.2f}:1; minimum {minimum:g}:1")
    return problems


def pack_colour_css() -> str:
    """Each package's colour: ``.df-pack-<name> { --pack: … }`` and a mark beside it in the navbar menu."""
    from docforge.packs import load_packs

    rules = []
    for pack in load_packs():
        if not (pack.site and pack.site.colour):
            continue
        rules.append(f".df-pack-{pack.name} {{ --pack: {pack.site.colour}; }}")
        rules.append(
            f'.navbar .dropdown-menu a.dropdown-item[href$="packs/{pack.name}/index.html"]::before '
            f'{{ content: ""; display: inline-block; width: 12px; height: 12px; border-radius: 3px; '
            f"margin-right: .55rem; vertical-align: -1px; background: {pack.site.colour}; }}"
        )
    return "\n/* Package colours, from each pack.yaml (site.colour). */\n" + "\n".join(rules) + "\n"
