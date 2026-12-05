"""Draw the sites' social images (1200x630 PNG) and favicon from the design tokens.

Run once after changing the look; the files are committed under
src/docforge/design/social/ and copied into each site's theme folder.

    uv run --with playwright python scripts/generate_social_images.py
"""

from __future__ import annotations

from pathlib import Path

from docforge.design import FONTS_DIRECTORY

OUT = Path(__file__).resolve().parents[1] / "src" / "docforge" / "design" / "social"
PAPER, INK, ACCENT, MUTED = "#F6F1E7", "#1E2A2B", "#0B5D5F", "#55666A"
CARDS = {
    "docforge": ("One core · five packages", "DocForge", "Markdown in, checked Word, PDF and PowerPoint out."),
    "hub": ("Catalog", "DocForge Hub", "Repositories built with DocForge, grouped by package."),
    "examples": ("Worked cases", "DocForge examples", "Whole scenarios, from the problem to the documents that record it."),
}
FAVICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    f'<rect width="64" height="64" rx="14" fill="{ACCENT}"/>'
    '<path d="M20 16h13c10 0 17 7 17 16s-7 16-17 16H20z" fill="none" stroke="#F6F1E7" stroke-width="6"/>'
    "</svg>\n"
)


def page(kicker: str, title: str, lead: str) -> str:
    import base64

    def face(name: str) -> str:
        data = base64.b64encode((FONTS_DIRECTORY / "inter" / name).read_bytes()).decode()
        return f'url("data:font/ttf;base64,{data}")'

    return f"""<html><head><style>
@font-face {{ font-family: Inter; src: {face("Inter-Regular.ttf")}; font-weight: 400; }}
@font-face {{ font-family: Inter; src: {face("Inter-Bold.ttf")}; font-weight: 700; }}
body {{ margin: 0; width: 1200px; height: 630px; background: {PAPER}; font-family: Inter; color: {INK};
  display: flex; flex-direction: column; justify-content: center; padding: 0 96px; box-sizing: border-box;
  border-left: 28px solid {ACCENT}; }}
.k {{ color: {ACCENT}; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; font-size: 28px; }}
h1 {{ font-size: 104px; margin: 18px 0 24px; letter-spacing: -.02em; }}
p {{ font-size: 40px; color: {MUTED}; margin: 0; max-width: 960px; line-height: 1.25; }}
.mark {{ position: absolute; right: 96px; bottom: 72px; width: 96px; height: 96px; }}
</style></head><body><div class="k">{kicker}</div><h1>{title}</h1><p>{lead}</p>
<div class="mark">{FAVICON}</div></body></html>"""


def main() -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={"width": 1200, "height": 630})
        for name, (kicker, title, lead) in CARDS.items():
            tab.set_content(page(kicker, title, lead))
            tab.wait_for_timeout(300)
            tab.screenshot(path=str(OUT / f"og-{name}.png"))
        browser.close()


if __name__ == "__main__":
    main()
