"""Validated semantic design tokens shared by every document renderer."""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from functools import lru_cache, wraps
from importlib.util import find_spec
from pathlib import Path
from typing import Literal

from coreforge.contrast import contrast_ratio
from coreforge.contrast import relative_luminance as relative_luminance  # re-exported
from designforge.assets import asset_dir
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict

DIRECTORY = Path(__file__).resolve().parent


# The key palette has one copy, in DiagramForge (the document token model both forges read).
# Located through the import system without importing the package: importing `diagramforge`
# loads its layout, which asks this host for tokens while this module is still initialising.
# Same file as `diagramforge.host.packaged_tokens_path("builtin.json")`
# (tests/test_design_import.py).
def _diagramforge_dir() -> Path:
    spec = find_spec("diagramforge")
    if spec is None or not spec.submodule_search_locations:
        raise ModuleNotFoundError("diagramforge is not installed")
    return Path(next(iter(spec.submodule_search_locations)))


BUILTIN_TOKENS = _diagramforge_dir() / "tokens" / "builtin.json"


class TokenError(ValueError):
    """All independently broken token rules, in deterministic order."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ColorRole(StrictModel):
    light: str
    print: str
    dark: str | None = None


class TypeTokens(StrictModel):
    text_family: str
    display_family: str
    code_family: str
    docx_text_family: str
    docx_display_family: str
    body_size_pt: float
    small_size_pt: float
    heading_scale: list[float]
    line_height: float
    executive_family: str = "Arial"
    pptx_family: str = "Arial"


class SpaceTokens(StrictModel):
    page_margin_mm: float
    paragraph_after_pt: float
    section_gap_pt: float


class ContrastPair(StrictModel):
    foreground: str
    background: str
    scheme: Literal["light", "print", "dark"]
    minimum: float


class Tokens(StrictModel):
    color: dict[str, ColorRole]
    type: TypeTokens
    space: SpaceTokens
    diagram: dict[str, dict[str, dict[str, str]]]
    contrast: list[ContrastPair]

    def color_value(self, role: str, scheme: str = "print") -> str:
        value = getattr(self.color[role], scheme)
        if value is None:
            raise TokenError([f"color.{role}.{scheme}: scheme is not defined"])
        return value


def deep_merge(base: dict, patch: dict) -> dict:
    merged = deepcopy(base)
    for key, value in patch.items():
        merged[key] = (
            deep_merge(merged[key], value)
            if isinstance(value, dict) and isinstance(merged.get(key), dict)
            else deepcopy(value)
        )
    return merged


def validate_data(data: dict) -> Tokens:
    schema = json.loads((DIRECTORY / "tokens.schema.json").read_text(encoding="utf-8"))
    errors = [
        f"{'.'.join(map(str, e.absolute_path)) or '$'}: {e.message}"
        for e in Draft202012Validator(schema).iter_errors(data)
    ]
    # Shape failures can make semantic checks meaningless, so report each schema
    # rule first and inspect role references/contrast only when shape is sound.
    if not errors:
        for index, pair in enumerate(data["contrast"]):
            values = []
            for field in ("foreground", "background"):
                role = pair[field]
                if role not in data["color"]:
                    errors.append(
                        f"contrast.{index}.{field}: unknown color role {role}"
                    )
                elif pair["scheme"] not in data["color"][role]:
                    errors.append(
                        f"contrast.{index}.{field}: {role} has no {pair['scheme']} scheme"
                    )
                else:
                    values.append(data["color"][role][pair["scheme"]])
            if len(values) == 2:
                ratio = contrast_ratio(*values)
                if ratio + 1e-9 < pair["minimum"]:
                    errors.append(
                        f"contrast.{index}: {pair['foreground']} on {pair['background']} ({pair['scheme']}) is {ratio:.2f}:1; minimum {pair['minimum']}:1"
                    )
    if errors:
        raise TokenError(sorted(errors))
    return Tokens.model_validate(data)


@lru_cache(maxsize=1)
def builtin_data() -> dict:
    """The key palette: templates and renderers hard-code these values, and a brand replaces them."""
    return json.loads(BUILTIN_TOKENS.read_text(encoding="utf-8"))


# DocForge role -> Handbook Hub role. Every document takes the platform style
# from the Handbook tokens of the pinned designforge, like the web.
HANDBOOK_ROLES = {
    "canvas": "surface",
    "surface": "canvas",
    "text": "text",
    "muted": "muted",
    "heading": "heading",
    "accent": "accent",
    "accent_solid": "accent_solid",
    "on_solid": "on_solid",
    "border": "border",
    "code": "code",
    "rule": "border",
    "strong": "text",
    "muted_soft": "muted",
    "executive": "accent_solid",
    "pptx_dk2": "text",
    "pptx_lt2": "canvas",
    # The page itself: Handbook print editions are painted with the cream canvas.
    "paper": "canvas",
    "pptx_accent1": "accent",
    "pptx_hlink": "accent",
}
DOCUMENT_TEXT_FAMILY = "Inter"
DOCUMENT_CODE_FAMILY = "JetBrains Mono"


@lru_cache(maxsize=1)
def platform_layer() -> dict:
    """The Handbook look as a brand patch, applied over the key palette before a project brand."""
    from docforge.design.handbook import handbook_tokens

    handbook = handbook_tokens()
    colors = handbook["color"]
    patch_colors = {
        role: {"light": colors[source]["light"], "print": colors[source]["print"]}
        for role, source in HANDBOOK_ROLES.items()
    }
    patch_colors["stripe"] = {"light": colors["canvas"]["light"], "print": colors["canvas"]["print"]}
    # A quote is boxed like the Handbook's default callout, the note.
    note = handbook["callout"]["note"]
    patch_colors["quote_accent"] = {"light": note["accent"]["light"], "print": note["accent"]["print"]}
    patch_colors["quote_tint"] = {"light": note["tint"]["light"], "print": note["tint"]["print"]}
    body = handbook["type"]["body"]
    return {
        "color": patch_colors,
        "type": {
            "text_family": DOCUMENT_TEXT_FAMILY,
            "display_family": DOCUMENT_TEXT_FAMILY,
            "code_family": DOCUMENT_CODE_FAMILY,
            "docx_text_family": DOCUMENT_TEXT_FAMILY,
            "docx_display_family": DOCUMENT_TEXT_FAMILY,
            "executive_family": DOCUMENT_TEXT_FAMILY,
            "pptx_family": DOCUMENT_TEXT_FAMILY,
            "body_size_pt": body["print_size_pt"],
            "line_height": body["line_height"],
        },
    }


# The document fonts are DesignForge's (Inter, JetBrains Mono; SIL OFL 1.1, see each folder's
# OFL.txt there): DocForge keeps no copy (CF-DEC-005).
FONTS_DIRECTORY = Path(str(asset_dir("fonts")))
# (family, file under FONTS_DIRECTORY, weight, style).
DOCUMENT_FONTS = (
    (DOCUMENT_TEXT_FAMILY, "inter/Inter-Regular.ttf", 400, "normal"),
    (DOCUMENT_TEXT_FAMILY, "inter/Inter-SemiBold.ttf", 600, "normal"),
    (DOCUMENT_TEXT_FAMILY, "inter/Inter-Bold.ttf", 700, "normal"),
    (DOCUMENT_TEXT_FAMILY, "inter/Inter-Italic.ttf", 400, "italic"),
    (DOCUMENT_TEXT_FAMILY, "inter/Inter-BoldItalic.ttf", 700, "italic"),
    (DOCUMENT_CODE_FAMILY, "jetbrains-mono/JetBrainsMono-Regular.ttf", 400, "normal"),
    (DOCUMENT_CODE_FAMILY, "jetbrains-mono/JetBrainsMono-Bold.ttf", 700, "normal"),
    (DOCUMENT_CODE_FAMILY, "jetbrains-mono/JetBrainsMono-Italic.ttf", 400, "italic"),
)


def font_face_css() -> str:
    """@font-face rules for the bundled document fonts, so a PDF embeds them on any machine."""
    return "\n".join(
        f'@font-face {{font-family: "{family}"; src: url("{(FONTS_DIRECTORY / name).as_uri()}") '
        f'format("truetype"); font-weight: {weight}; font-style: {style};}}'
        for family, name, weight, style in DOCUMENT_FONTS
    )


def bundled_font_file(family: str, bold: bool = False, italic: bool = False) -> Path | None:
    """The bundled TTF for a document font, or None for any other family."""
    weight = 700 if bold else 400
    style = "italic" if italic else "normal"
    for name, relative, font_weight, font_style in DOCUMENT_FONTS:
        if name == family and font_weight == weight and font_style == style:
            return FONTS_DIRECTORY / relative
    return None


def ensure_fontconfig() -> None:
    """Let fontconfig tools and LibreOffice find the bundled fonts, unless the user set FONTCONFIG_FILE."""
    import os
    import tempfile

    if os.environ.get("FONTCONFIG_FILE"):
        return
    system = Path("/etc/fonts/fonts.conf")
    include = f"<include ignore_missing=\"yes\">{system}</include>" if system.is_file() else ""
    conf = Path(tempfile.gettempdir()) / f"docforge-fonts-{os.getuid() if hasattr(os, 'getuid') else 0}.conf"
    text = (
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>'
        f"{include}<dir>{FONTS_DIRECTORY}</dir>"
        # The folder also holds subset web fonts (WOFF2); documents must use the full TTFs.
        f"<selectfont><rejectfont><glob>{FONTS_DIRECTORY}/*/*.woff2</glob></rejectfont></selectfont>"
        "</fontconfig>\n"
    )
    if not conf.is_file() or conf.read_text(encoding="utf-8") != text:
        conf.write_text(text, encoding="utf-8")
    os.environ["FONTCONFIG_FILE"] = str(conf)


def key_tokens() -> Tokens:
    """The key palette alone: what base templates are drawn in, so a brand can replace it."""
    return validate_data(deepcopy(builtin_data()))


def platform_data() -> dict:
    """The default document tokens: the key palette with the Handbook look applied."""
    return deep_merge(deepcopy(builtin_data()), platform_layer())


def load_tokens(path: Path | str | None = None) -> Tokens:
    data = platform_data()
    if path is not None:
        try:
            patch = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise TokenError([f"{path}: {error}"]) from error
        if not isinstance(patch, dict):
            raise TokenError([f"{path}: expected a JSON object"])
        data = deep_merge(data, patch)
    return validate_data(data)


def resolve_brand_path(
    frontmatter=None, root: Path | None = None, draft: Path | None = None
) -> Path | None:
    if root is None and draft is not None:
        from docforge.project import find_project_root

        root = find_project_root(draft.parent)
    brand = getattr(frontmatter, "brand", None)
    if brand:
        path = Path(brand)
        return (
            path
            if path.is_absolute()
            else (root or (draft.parent if draft else Path.cwd())) / path
        )
    candidate = root / "resources/brand/tokens.json" if root is not None else None
    return candidate if candidate is not None and candidate.is_file() else None


def resolve_tokens(
    frontmatter=None, root: Path | None = None, draft: Path | None = None
) -> Tokens:
    return load_tokens(resolve_brand_path(frontmatter, root, draft))


_ACTIVE: ContextVar[Tokens | None] = ContextVar("docforge_design_tokens", default=None)


def current_tokens() -> Tokens:
    return _ACTIVE.get() or default_tokens()


@contextmanager
def using_tokens(tokens: Tokens):
    """Scope a document's brand without process globals or cross-request leakage."""
    marker = _ACTIVE.set(tokens)
    try:
        yield tokens
    finally:
        _ACTIVE.reset(marker)


STANDARD_FONT_KEYS = (
    "text_family",
    "display_family",
    "code_family",
    "docx_text_family",
    "docx_display_family",
    "executive_family",
    "pptx_family",
    "body_size_pt",
    "line_height",
)


def standard_fonts(tokens: Tokens) -> Tokens:
    """Put back the key palette's fonts and metrics the platform layer changed; a brand's own stay."""
    key, platform = builtin_data()["type"], platform_data()["type"]
    update = {
        name: key[name]
        for name in STANDARD_FONT_KEYS
        if getattr(tokens.type, name) == platform[name]
    }
    changes: dict[str, object] = {"type": tokens.type.model_copy(update=update)}
    # Standard documents keep white paper too, unless a brand chose its own.
    if tokens.color_value("paper") == platform_data()["color"]["paper"]["print"]:
        color = dict(tokens.color)
        color["paper"] = color["paper"].model_copy(update=builtin_data()["color"]["paper"])
        changes["color"] = color
    return tokens.model_copy(update=changes)


def handbook_components(tokens: Tokens | None = None) -> bool:
    """Documents on Handbook paper take its tables, code blocks and quote boxes.

    Standard documents (CVs and letters) and white-paper brands keep their templates' own.
    """
    return (tokens or current_tokens()).color_value("paper").upper() != "#FFFFFF"


HANDBOOK_COMPONENTS_CSS = """
/* Handbook print components: the same tables, code blocks and boxes as the handbooks. */
table { border-collapse: separate; border-spacing: 0; }
table th, table td { border: 0; border-bottom: 0.5pt solid var(--df-border); padding: 6pt 7pt;
    background: var(--df-surface); vertical-align: top; }
table thead th, .control-history-table tr:first-child > th {
    background: var(--df-accent-solid); color: var(--df-on-solid);
    font-weight: 700; border-bottom-color: var(--df-accent-solid); }
.control-fields-table th, .control-fields-table td,
.control-history-table th, .control-history-table td {
    border: 0; border-bottom: 0.5pt solid var(--df-border); padding: 6pt 7pt;
    background: var(--df-surface); }
.control-fields-table th { color: var(--df-heading); font-weight: 700; }
.control-history-table tr:first-child > th { background: var(--df-accent-solid); color: var(--df-on-solid);
    border-bottom-color: var(--df-accent-solid); }
table tr:first-child > :first-child { border-top-left-radius: 6pt; }
table tr:first-child > :last-child { border-top-right-radius: 6pt; }
table tr:last-child > :first-child { border-bottom-left-radius: 6pt; }
table tr:last-child > :last-child { border-bottom-right-radius: 6pt; }
pre { background: var(--df-surface); border: 0.5pt solid var(--df-border); border-radius: 2pt;
    padding: 8pt; font-size: 8.8pt; line-height: 1.5; }
pre code { background: none; padding: 0; border-radius: 0; }
blockquote { background: var(--df-quote-tint); border: 0.5pt solid var(--df-border);
    border-left: 4pt solid var(--df-quote-accent); border-radius: 0; padding: 8pt 10pt;
    margin: 10pt 0; color: var(--df-text); font-style: normal; }
blockquote > :first-child { margin-top: 0; }
blockquote > :last-child { margin-bottom: 0; }
"""


def callout_css() -> str:
    """One rule per callout kind, from the Handbook tokens and DocForge's caution."""
    from docforge.design.handbook import callout_tokens

    rules = [
        "blockquote.callout { border-left-width: 4pt; page-break-inside: auto; }",
        "blockquote.callout > p.callout-title { font-weight: 700; margin: 0 0 4pt; }",
    ]
    for kind, colours in callout_tokens().items():
        accent, tint = colours["accent"]["print"], colours["tint"]["print"]
        rules.append(
            f"blockquote.callout-{kind} {{ border-left-color: {accent}; background: {tint}; }}"
        )
        rules.append(f"blockquote.callout-{kind} > p.callout-title {{ color: {accent}; }}")
    return "\n".join(rules) + "\n"


def handbook_components_css(tokens: Tokens | None = None) -> str:
    """The components sheet, placed after a template's own rules; empty for standard documents."""
    return HANDBOOK_COMPONENTS_CSS + callout_css() if handbook_components(tokens) else ""


def paper_css(tokens: Tokens | None = None) -> str:
    """Paint every PDF page with the paper colour, as the Handbook print editions do."""
    paper = (tokens or current_tokens()).color_value("paper")
    return "" if paper.upper() == "#FFFFFF" else f"@page {{ background: {paper}; }}"


def _wants_standard_fonts(ir) -> bool:
    try:
        from docforge.profiles import profile_for

        return bool(profile_for(ir).spec.standard_fonts)
    except Exception:  # noqa: BLE001 - no profile means the document default
        return False


def document_brand(function):
    """Resolve a renderer's document brand and keep nested renderers in scope."""

    @wraps(function)
    def render(self, ir, output_path, template_dir):
        from docforge.models.document import RenderResult

        try:
            tokens = resolve_tokens(ir.frontmatter, draft=ir.source_file)
            if _wants_standard_fonts(ir):
                tokens = standard_fonts(tokens)
            with using_tokens(tokens):
                return function(self, ir, output_path, template_dir)
        except TokenError as error:
            return RenderResult(
                format=self.target_format,
                success=False,
                output_path=output_path,
                error_message=str(error),
            )

    return render


def css_variables(tokens: Tokens | None = None) -> str:
    tokens = tokens or current_tokens()
    declarations = [
        f"--df-{role.replace('_', '-')}: {values.print};"
        for role, values in tokens.color.items()
    ]
    typ = tokens.type
    for role, value in (
        ("text-family", typ.text_family),
        ("display-family", typ.display_family),
        ("code-family", typ.code_family),
        ("executive-family", typ.executive_family),
    ):
        declarations.append(f"--df-{role}: {json.dumps(value)}, sans-serif;")
    # Length variants preserve each template's established hierarchy while one
    # base token changes the whole scale. No CSS calc support is required.
    for size in (
        7.5,
        8,
        8.5,
        8.7,
        8.8,
        9,
        9.2,
        9.5,
        9.8,
        10,
        10.2,
        10.5,
        10.8,
        11,
        12,
        13,
        14,
        15,
        18,
        18.5,
        19,
        22,
        26,
    ):
        declarations.append(
            f"--df-size-{str(size).replace('.', '-')}: {size * typ.body_size_pt / 10:g}pt;"
        )
    for index, baseline in enumerate((12, 10.8, 9), 1):
        for size in (9, 9.8, 10.2, 10.5, 10.8, 12, 14, 15):
            declarations.append(
                f"--df-h{index}-{str(size).replace('.', '-')}: {size * typ.heading_scale[index - 1] / baseline:g}pt;"
            )
    declarations += [
        f"--df-body-size: {typ.body_size_pt:g}pt;",
        f"--df-small-size: {typ.small_size_pt:g}pt;",
        f"--df-line-height: {typ.line_height:g};",
        f"--df-page-margin: {tokens.space.page_margin_mm:g}mm;",
        f"--df-paragraph-after: {tokens.space.paragraph_after_pt:g}pt;",
        f"--df-section-gap: {tokens.space.section_gap_pt:g}pt;",
    ]
    return ":root {\n" + "\n".join(declarations) + "\n}"


def docx_values(tokens: Tokens | None = None) -> dict:
    tokens = tokens or current_tokens()
    return {
        **{role: values.print for role, values in tokens.color.items()},
        "body_font": tokens.type.docx_text_family,
        "display_font": tokens.type.docx_display_family,
        "code_font": tokens.type.code_family,
    }


def color_replacements(tokens: Tokens | None = None) -> dict[str, str]:
    tokens = tokens or current_tokens()
    # Equal default values can serve different roles; use the first semantic
    # role here. Explicit surfaces such as table headers use their named role.
    result: dict = {}
    for role, values in builtin_data()["color"].items():
        result.setdefault(values["print"].upper(), tokens.color_value(role))
    return result


@lru_cache(maxsize=1)
def default_tokens() -> Tokens:
    return load_tokens()


def css_overrides(tokens: Tokens | None = None) -> str:
    """Apply changed metrics without flattening the built-in template variants."""
    tokens = tokens or current_tokens()
    defaults = builtin_data()
    rules = []
    if tokens.type.line_height != defaults["type"]["line_height"]:
        rules.append(f"body {{line-height: {tokens.type.line_height:g};}}")
    if tokens.type.small_size_pt != defaults["type"]["small_size_pt"]:
        rules.append(
            f".contact, .footer {{font-size: {tokens.type.small_size_pt:g}pt;}}"
        )
    if tokens.type.heading_scale != defaults["type"]["heading_scale"]:
        rules.extend(
            f"h{i} {{font-size: {size:g}pt;}}"
            for i, size in enumerate(tokens.type.heading_scale, 1)
        )
    if tokens.space.page_margin_mm != defaults["space"]["page_margin_mm"]:
        rules.append(f"@page {{margin: {tokens.space.page_margin_mm:g}mm;}}")
    if tokens.space.paragraph_after_pt != defaults["space"]["paragraph_after_pt"]:
        rules.append(f"p {{margin-bottom: {tokens.space.paragraph_after_pt:g}pt;}}")
    if tokens.space.section_gap_pt != defaults["space"]["section_gap_pt"]:
        rules.append(f"h2 {{margin-top: {tokens.space.section_gap_pt:g}pt;}}")
    return "\n".join(rules)
