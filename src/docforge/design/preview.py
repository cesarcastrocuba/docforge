"""Fictional, deterministic brand review artifacts for every output format."""

from __future__ import annotations

from html import escape
from pathlib import Path

from . import Tokens, css_variables, using_tokens


def create_preview(tokens: Tokens, output: Path | str) -> list[Path]:
    from diagramforge import build_scene, parse_diagram, scene_to_svg
    from weasyprint import HTML

    from docforge.models.document import DocumentFrontmatter, DocumentIR
    from docforge.profiles import deck_types, get_profile
    from docforge.renderers.docx_renderer import DocxRenderer
    from docforge.renderers.pptx_renderer import PptxRenderer

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    source = """type: c4-container
title: Fictional brand workflow
elements:
  - id: user
    kind: person
    label: Example reviewer
    description: Reviews fictional material
    at: [0, 0]
  - id: app
    kind: container
    label: Example toolkit
    description: Generates deterministic documents
    technology: Python
    at: [1, 0]
relations:
  - from: user
    to: app
    label: Reviews output
"""
    with using_tokens(tokens):
        diagrams = []
        for style in ("classic", "outline", "cloud"):
            svg = scene_to_svg(build_scene(parse_diagram(source), style=style))
            (output / f"{style}.svg").write_text(svg, encoding="utf-8")
            diagrams.append(f"<h2>{style.title()} diagrams</h2>{svg}")
        swatches = "".join(
            f'<tr><td>{escape(role)}</td><td style="background:{value.print};width:7em">&nbsp;</td><td>{value.print}</td></tr>'
            for role, value in tokens.color.items()
        )
        html = (
            '<!doctype html><html lang="en"><meta charset="utf-8"><title>Fictional brand preview</title><style>'
            + css_variables(tokens)
            + """
@page {size:A4; margin:15mm;} body {font-family:var(--df-text-family);color:var(--df-text);background:var(--df-canvas);font-size:var(--df-body-size);}
h1,h2,h3 {font-family:var(--df-display-family);color:var(--df-heading);} h1 {font-size:var(--df-h1-15);} h2 {font-size:var(--df-h2-12);} h3 {font-size:var(--df-h3-10-5);}
table {border-collapse:collapse;} td {padding:3px 10px;border:1px solid var(--df-border);} svg {width:100%;height:auto;} section {break-inside:avoid;} code {font-family:var(--df-code-family);background:var(--df-code);} .muted {color:var(--df-muted);}
</style><body><h1>Fictional brand preview</h1><p>Example organization · No real personal data.</p><section><h2>Color roles (print)</h2><table>"""
            + swatches
            + '</table></section><section><h2>Type scale</h2><h3>Third-level heading</h3><p>Body text for the Example organization.</p><p class="muted">Muted text and <code>monospace code</code>.</p></section>'
            + "".join(diagrams)
            + "</body></html>"
        )
        (output / "swatches.html").write_text(html, encoding="utf-8")
        HTML(string=html, base_url=str(output.resolve())).write_pdf(
            output / "swatches.pdf"
        )
        # Save the exact resolved brand as an explicit document input. This keeps
        # renderer scopes, nested PDF/PPTX calls and later rebuilds consistent.
        brand = output / "tokens.json"
        brand.write_text(
            tokens.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
        )
        body = (
            "# Example heading\n\nA fictional document demonstrating the selected brand.\n\n## Review checklist\n\n- Verify the heading and body fonts.\n- Review table and diagram colors.\n\n| Item | State |\n| --- | --- |\n| Example document | Ready |\n\n```diagram\n"
            + source
            + "```\n\n```diagram\nstyle: outline\n"
            + source
            + "```\n\n```diagram\nstyle: cloud\n"
            + source
            + "```\n"
        )
        for domain, renderer, extension in [
            ("generic", DocxRenderer(), "docx"),
            (deck_types()[0], PptxRenderer(), "pptx"),
        ]:
            content = (
                body
                if domain == "generic"
                else "# Fictional brand preview\n\nExample organization\n\n---\n\n# Brand diagram\n\n```diagram\n"
                + source
                + "```\n\n---\n\n# Outline diagram\n\n```diagram\nstyle: outline\n"
                + source
                + "```\n\n---\n\n# Cloud diagram\n\n```diagram\nstyle: cloud\n"
                + source
                + "```\n"
            )
            ir = DocumentIR.model_validate(
                {
                    "frontmatter": DocumentFrontmatter.model_validate(
                        {
                            "title": "Fictional brand preview",
                            "doc_type": domain,
                            "language": "en",
                            "brand": str(brand.resolve()),
                        }
                    ),
                    "markdown_content": content,
                    "profile": get_profile(domain),
                }
            )
            result = renderer.render(ir, output / f"sample.{extension}", output)
            if not result.success:
                raise ValueError(result.error_message)
    return sorted(p for p in output.iterdir() if p.is_file())
