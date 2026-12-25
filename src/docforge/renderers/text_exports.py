"""Markdown, Quarto and HTML exports (platform N R1–R3).

These outputs let a draft leave DocForge as text other tools read: Markdown for
a repository or wiki, Quarto for a site or book, and one self-contained HTML
page. They never change the DOCX, PDF, PPTX or TXT outputs.

- ``md`` and ``qmd`` write into their own folder next to the draft (``md/`` and
  ``qmd/``), so the export never overwrites the source ``draft.md``. Each
  diagram becomes ``draft_files/diagram-N.svg``.
- ``html`` writes one page with every diagram inline and loads nothing from
  outside.

A deck becomes one document with one section per slide; its kicker is a small
label above the slide title and its speaker notes are folded under the slide.
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from docforge.models.document import DocumentIR, RenderResult
from docforge.renderers.base import BaseRenderer, DraftError, markdown_to_html

# Where diagrams and other files of a Markdown or Quarto export go.
FILES_SUFFIX = "_files"
# How diagrams appear in Markdown: the faithful SVG, Mermaid that GitHub and
# GitLab draw themselves, or both (SVG with its Mermaid source folded below).
DIAGRAM_MODES = ("svg", "mermaid", "both")
# Front matter fields every exported file keeps; the rest only DocForge reads.
KEPT_FIELDS = ("title", "subtitle", "author", "date", "language")
# Headings above this count get a table of contents in the HTML page.
TOC_MIN_HEADINGS = 4

_COMMENT = re.compile(r"<!--.*?-->\s*\n?", re.DOTALL)
_SLIDE_BREAK = re.compile(r"^---\s*$", re.MULTILINE)
_HEADING_ATTRS = re.compile(r"^(#{1,6}\s+.*?)\s*\{[^{}\n]*\}\s*$", re.MULTILINE)
_KICKER = re.compile(r"^Kicker:\s*(.+)$", re.MULTILINE)
_NOTE = re.compile(r"^Note:\s*$|^Note:\s+", re.MULTILINE)
# A heading with an id: ``## Quality goals {#sec-quality}``.
_ID_HEADING = re.compile(r"^(#{1,6}\s+(.*?))\s*\{[^{}\n]*?#((?:sec|fig|tbl)-[A-Za-z0-9_-]+)[^{}\n]*\}\s*$", re.MULTILINE)
_SECTION_REF = re.compile(r"(?<![\[\w@])@(sec-[A-Za-z0-9][A-Za-z0-9_-]*)")
_FIGURE_REF = re.compile(r"(?<![\[\w@])@(fig-[A-Za-z0-9][A-Za-z0-9_-]*)")


_DIAGRAM_FIGURE = re.compile(
    r'(<figure\b[^>]*data-diagram-index[^>]*>)(.*?)<figcaption>(.*?)</figcaption>', re.DOTALL
)


@dataclass
class ExportedFigure:
    """One diagram written as a file for a Markdown or Quarto export."""

    index: int
    file_name: str
    svg: str
    caption: str
    alt: str
    figure_id: str
    source: str = ""
    mermaid: Optional[str] = None


def is_deck(ir: DocumentIR) -> bool:
    """True when the draft is a slide deck: its headings are slide titles, not an outline."""
    profile = ir.profile
    formats = list(getattr(profile, "default_formats", ()) or ())
    # A slide profile builds PPTX or runs the deck checks.
    return "pptx" in formats or bool(getattr(getattr(profile, "checks", None), "deck", False))


def _project_root(ir: DocumentIR):
    from docforge.project import find_project_root

    return find_project_root(ir.source_file.parent) if ir.source_file else None


def source_markdown(ir: DocumentIR) -> str:
    """The draft body with citations applied, as DOCX and PPTX print it."""
    from docforge.sources import deck_markdown, document_markdown

    root = _project_root(ir)
    return deck_markdown(ir, root) if is_deck(ir) else document_markdown(ir, root)


def _figure_id(diagram, number: int) -> str:
    raw = getattr(diagram, "id", None) or f"diagram-{number}"
    slug = re.sub(r"[^a-z0-9-]+", "-", str(raw).lower()).strip("-") or f"diagram-{number}"
    return slug if slug.startswith("fig-") else f"fig-{slug}"


def export_figures(
    text: str,
    ir: DocumentIR,
    mermaid: Optional[Callable[[object], str]] = None,
) -> Tuple[str, List[ExportedFigure]]:
    """Replace each diagram block with a token and return the drawn figures.

    The token ``@@FIGURE_N@@`` stands alone on its line; the caller swaps it for
    the flavour's figure markup. A model block (``infra-model``) draws nothing
    and leaves nothing behind.
    """
    from diagramforge.layout import build_scene
    from diagramforge.model import (
        DiagramError,
        diagram_caption,
        find_diagram_blocks,
        parse_diagram,
    )
    from diagramforge.svg import scene_description, scene_to_svg
    from diagramforge.validate import check_diagram

    fm = ir.frontmatter
    figures: List[ExportedFigure] = []
    pieces: List[str] = []
    cursor = 0
    for block in find_diagram_blocks(text):
        pieces.append(text[cursor : block.start])
        cursor = block.end
        try:
            diagram = parse_diagram(block.source)
        except DiagramError as error:
            raise DraftError(f"Diagram {block.index + 1} (line {block.line}): {error}") from error
        if getattr(diagram, "type", None) == "infra-model":
            continue
        errors = [
            problem
            for problem in check_diagram(diagram, icon_theme=fm.icon_theme)
            if problem.severity == "error"
        ]
        if errors:
            detail = "; ".join(problem.message for problem in errors)
            raise DraftError(f"Diagram {block.index + 1} (line {block.line}): {detail}")
        scene = build_scene(diagram, caption=False, style=fm.diagram_style, icon_theme=fm.icon_theme)
        number = len(figures) + 1
        figures.append(
            ExportedFigure(
                index=number,
                file_name=f"diagram-{number}.svg",
                svg=scene_to_svg(scene),
                caption=diagram_caption(diagram),
                alt=getattr(diagram, "alt", None) or scene_description(scene),
                figure_id=_figure_id(diagram, number),
                source=block.source,
                mermaid=mermaid(diagram) if mermaid else None,
            )
        )
        pieces.append(f"\n\n@@FIGURE_{number}@@\n\n")
    pieces.append(text[cursor:])
    return "".join(pieces), figures


@dataclass
class Slide:
    """One slide of a deck as the text exports see it."""

    kicker: str
    body: str
    notes: str

    @property
    def title(self) -> str:
        match = re.search(r"^#{1,6}\s+(.+?)\s*$", self.body, re.MULTILINE)
        return match.group(1).strip() if match else ""


def deck_slides(text: str) -> List[Slide]:
    """The slides of a deck's Markdown, in order: kicker, body and speaker notes apart."""
    slides = []
    for slide in _SLIDE_BREAK.split(text):
        slide = slide.strip("\n")
        if not slide.strip():
            continue
        body, note = slide, ""
        match = _NOTE.search(slide)
        if match:
            body, note = slide[: match.start()], slide[match.end() :]
        kicker = ""
        found = _KICKER.search(body)
        if found:
            kicker = found.group(1).strip()
            body = body[: found.start()] + body[found.end() :]
        slides.append(Slide(kicker=kicker, body=body.strip(), notes=note.strip()))
    return slides


def speaker_notes(notes: str, flavour: str) -> str:
    """Speaker notes folded under their slide: a collapsed callout on a site, ``<details>`` on GitHub."""
    if flavour == "qmd":
        return f'::: {{.callout-note collapse="true" title="Speaker notes"}}\n{notes}\n:::'
    return f"<details>\n<summary>Speaker notes</summary>\n\n{notes}\n\n</details>"


def _deck_sections(text: str, notes: bool, flavour: str = "md") -> str:
    """One section per slide: its kicker as an eyebrow, headings one level down, notes folded."""
    parts = []
    for slide in deck_slides(text):
        body = re.sub(r"^(#{1,5})(\s)", r"#\1\2", slide.body, flags=re.MULTILINE)
        if slide.kicker:
            # The kicker is the small label above a slide title, not a paragraph of its own.
            eyebrow = f"[{slide.kicker}]{{.df-slide-kicker}}" if flavour == "qmd" else f"<sub>{slide.kicker.upper()}</sub>"
            body = f"{eyebrow}\n\n{body}"
        if notes and slide.notes:
            body += "\n\n" + speaker_notes(slide.notes, flavour)
        parts.append(body.strip())
    return "\n\n".join(parts) + "\n"


# A DocForge attribute block on a heading, a table cell or a line:
# ``{.highlight}``, ``{.highlight badge="Key decision"}``.
_ATTRIBUTES = re.compile(r"[ \t]*\{\.[A-Za-z][^{}\n]*\}")


def _without_attributes(text: str) -> str:
    """Drop DocForge attribute blocks outside code fences and diagram blocks."""
    out: List[str] = []
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line.strip()):
            fenced = not fenced
        out.append(line if fenced else _ATTRIBUTES.sub("", line))
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def prepared_body(
    ir: DocumentIR, notes: bool = True, flavour: str = "md", anchors: bool = False, ids: bool = False
) -> str:
    """The body every text export starts from, without DocForge-only markup.

    With ``anchors`` a heading's ``{#sec-...}`` id stays as an HTML anchor above it, so a
    Markdown reader can follow a section reference. With ``ids`` it stays as written, for
    ``numbered_html``.
    """
    text = source_markdown(ir)
    text = _COMMENT.sub("", text)
    if anchors:
        text = _ID_HEADING.sub(lambda m: f'<a id="{m.group(3)}"></a>\n\n{m.group(1)}', text)
    text = _HEADING_ATTRS.sub(lambda m: m.group(0) if ids and _ID_HEADING.match(m.group(0)) else m.group(1), text)
    text = _without_attributes(text)
    if is_deck(ir):
        text = _deck_sections(text, notes, flavour)
        # The title slide repeats the document title, which the front matter holds.
        title = ir.frontmatter.title or ""
        text = re.sub(r"^##\s+" + re.escape(title) + r"\s*\n", "", text, count=1, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


_FENCE = re.compile(r"^(```|~~~)")


def spaced_headings(text: str) -> str:
    """A blank line before and after every heading, outside code fences.

    Drafts often put a heading straight on top of its text; Markdown linters
    and some renderers want the blank lines.
    """
    out: List[str] = []
    fenced = False
    lines = text.splitlines()
    for number, line in enumerate(lines):
        if _FENCE.match(line.strip()):
            fenced = not fenced
        heading = not fenced and re.match(r"^#{1,6}\s", line)
        if heading and out and out[-1].strip():
            out.append("")
        out.append(line)
        if heading and number + 1 < len(lines) and lines[number + 1].strip():
            out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"


def _yaml_value(value) -> str:
    text = str(value)
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def front_matter(ir: DocumentIR, flavour: str) -> str:
    fm = ir.frontmatter
    values = {
        "title": fm.title,
        "subtitle": fm.subtitle,
        "author": fm.author,
        "date": ir.raw_frontmatter.get("date") or getattr(fm, "date", None),
        "lang" if flavour == "qmd" else "language": fm.language,
    }
    lines = ["---"]
    for key, value in values.items():
        if value not in (None, ""):
            lines.append(f"{key}: {_yaml_value(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


_TABLE_CAPTION = re.compile(r"^(?::|Table:)\s+(.*\S)\s*$", re.IGNORECASE)
_CAPTION_ID = re.compile(r"\s*\{#([A-Za-z0-9:_-]+)\}\s*$")
_CAPTION_NUMBER = re.compile(r"^(?:Tabla|Table)\s+[\dA-Z.]+(?::|\.|\s*[-—])\s*")
_TABLE_REF = re.compile(r"(?<![\[\w@])@(tbl-[A-Za-z0-9][A-Za-z0-9_-]*)")


def _is_table_row(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 1


def table_captions(text: str, language: str = "en") -> str:
    """Pandoc table captions as GitHub Markdown shows them.

    A caption line after a table (``: Utility tree {#tbl-utility-tree}``) is
    printed literally by GitHub. It moves above its table as a numbered line,
    ``**Table 3.** Utility tree``, with an anchor for its id, and each
    ``@tbl-...`` reference becomes a link to it, numbered like the Word and PDF
    outputs number tables without chapters.
    """
    word = "Tabla" if (language or "en").startswith("es") else "Table"
    lines = text.splitlines()
    out: List[str] = []
    numbers: Dict[str, int] = {}
    count = 0
    fenced = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FENCE.match(line.strip()):
            fenced = not fenced
        if fenced or not _is_table_row(line):
            out.append(line)
            i += 1
            continue
        start = i
        while i < len(lines) and _is_table_row(lines[i]):
            i += 1
        table = lines[start:i]
        count += 1
        caption = None
        for offset in (0, 1):
            j = i + offset
            if j < len(lines) and (offset == 0 or not lines[i].strip()):
                match = _TABLE_CAPTION.match(lines[j].strip())
                if match:
                    caption, i = match.group(1), j + 1
                    break
        if caption is not None:
            found = _CAPTION_ID.search(caption)
            table_id = found.group(1) if found else ""
            words = _CAPTION_NUMBER.sub("", _CAPTION_ID.sub("", caption)).strip()
            label = f"**{word} {count}.**" + (f" {words}" if words else "")
            if table_id:
                numbers[table_id] = count
                label = f'<a id="{table_id}"></a>{label}'
            if out and out[-1].strip():
                out.append("")
            out += [label, ""]
        out += table

    def link(match: re.Match) -> str:
        number = numbers.get(match.group(1))
        return f"[{word} {number}](#{match.group(1)})" if number else match.group(0)

    fenced = False
    for index, line in enumerate(out):
        if _FENCE.match(line.strip()):
            fenced = not fenced
        elif not fenced:
            out[index] = _TABLE_REF.sub(link, line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _caption_line(figure: ExportedFigure, language: str) -> str:
    word = "Figura" if (language or "en").startswith("es") else "Figure"
    return f"{word} {figure.index}. {figure.caption}"


def cross_references(text: str, figures: List[ExportedFigure], language: str = "en") -> str:
    """``@fig-...`` and ``@sec-...`` as links GitHub can follow, as Word and PDF print them.

    A figure reference reads "Figure 2" and opens the figure; a section reference reads the
    section's title and opens it. A reference to nothing in the document stays as written.
    """
    word = "Figura" if (language or "en").startswith("es") else "Figure"
    numbers = {figure.figure_id: figure.index for figure in figures}
    titles: Dict[str, str] = {}
    for match in re.finditer(r'<a id="(sec-[^"]+)"></a>\s*\n+#{1,6}\s+(.+?)\s*$', text, re.MULTILINE):
        titles[match.group(1)] = re.sub(r"[*_`]", "", match.group(2)).strip()

    def figure(match: re.Match) -> str:
        number = numbers.get(match.group(1))
        return f"[{word} {number}](#{match.group(1)})" if number else match.group(0)

    def section(match: re.Match) -> str:
        title = titles.get(match.group(1))
        return f"[{title}](#{match.group(1)})" if title else match.group(0)

    out: List[str] = []
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line.strip()):
            fenced = not fenced
        elif not fenced:
            line = _SECTION_REF.sub(section, _FIGURE_REF.sub(figure, line))
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def numbered_html(text: str, fm: Any) -> str:
    """Draft Markdown as HTML with numbered captions and resolved ``@fig-``, ``@tbl-`` and ``@sec-``.

    The HTML page and the plain text number figures and tables as the Markdown export does.
    ``text`` still has its headings' ``{#sec-...}`` ids.
    """
    from diagramforge.model import DiagramError, find_diagram_blocks, parse_diagram

    language = fm.language or "en"
    text = _ID_HEADING.sub(lambda m: f'<a id="{m.group(3)}"></a>\n\n{m.group(1)}', text)
    text = table_captions(text, language)
    figures: List[ExportedFigure] = []
    for block in find_diagram_blocks(text):
        try:
            diagram = parse_diagram(block.source)
        except DiagramError:
            continue  # markdown_to_html reports it
        if getattr(diagram, "type", None) != "infra-model":
            number = len(figures) + 1
            figures.append(ExportedFigure(number, "", "", "", "", _figure_id(diagram, number)))
    text = cross_references(text, figures, language)
    rendered = markdown_to_html(text, diagram_style=fm.diagram_style, icon_theme=fm.icon_theme)
    word = "Figura" if language.startswith("es") else "Figure"
    remaining = iter(figures)

    def number_figure(match: re.Match) -> str:
        figure = next(remaining, None)
        if figure is None:
            return match.group(0)
        opening = re.sub(r'\sid="[^"]*"', "", match.group(1))
        caption = match.group(3)
        label = f"{word} {figure.index}. {caption}" if caption else f"{word} {figure.index}"
        return f'{opening[:-1]} id="{figure.figure_id}">{match.group(2)}<figcaption>{label}</figcaption>'

    return _DIAGRAM_FIGURE.sub(number_figure, rendered)


def _md_figure(figure: ExportedFigure, files: str, diagrams: str, language: str = "en") -> str:
    caption = _caption_line(figure, language)
    image = f'<a id="{figure.figure_id}"></a>\n\n![{_escape_alt(figure.alt)}]({files}/{figure.file_name})\n\n{caption}'
    if diagrams == "svg" or not figure.mermaid:
        return image
    fenced = f"```mermaid\n{figure.mermaid.rstrip()}\n```"
    if diagrams == "mermaid":
        return f"{fenced}\n\n{caption}"
    return (
        f"{image}\n\n<details>\n<summary>Mermaid source</summary>\n\n{fenced}\n\n</details>"
    )


def example_tabs(preview: str, source: str, label: str) -> str:
    """A drawn example and its source as two tabs (Quarto's panel-tabset): the drawing first."""
    # Level-6 tab headings stay out of the page's table of contents.
    return (
        f"::: {{.panel-tabset .df-example}}\n\n###### Preview\n\n{preview}\n\n"
        f"###### {label}\n\n{source}\n\n:::"
    )


def _qmd_figure(figure: ExportedFigure, files: str) -> str:
    alt = figure.alt.replace('"', "'")
    return f'![{figure.caption}]({files}/{figure.file_name}){{#{figure.figure_id} fig-alt="{alt}"}}'


def diagram_sources(ir: DocumentIR) -> Dict[str, str]:
    """Map each drawn figure's id (matching export_figures, models skipped) to its block source."""
    from diagramforge.model import find_diagram_blocks, parse_diagram

    sources: Dict[str, str] = {}
    number = 0
    for block in find_diagram_blocks(prepared_body(ir, notes=True)):
        diagram = parse_diagram(block.source)
        if getattr(diagram, "type", None) == "infra-model":
            continue
        number += 1
        sources[_figure_id(diagram, number)] = block.source
    return sources


_QMD_FIGURE_LINE = re.compile(
    r"^(!\[[^\n]*\]\([^\n)]+\)\{#(?P<id>[a-z0-9-]+)(?:[ \t][^\n}]*)?\})$",
    re.MULTILINE,
)


def site_figure_tabs(body: str, sources: Dict[str, str]) -> str:
    """Wrap each Quarto figure whose id is in ``sources`` in Preview | YAML tabs."""
    if not sources:
        return body

    def wrap(match: re.Match) -> str:
        source = sources.get(match.group("id"))
        if source is None:
            return match.group(0)
        return example_tabs(match.group(1), f"```yaml\n{source.rstrip()}\n```", "YAML")

    return _QMD_FIGURE_LINE.sub(wrap, body)


def _escape_alt(text: str) -> str:
    return text.replace("[", "(").replace("]", ")").replace("\n", " ")


def without_title_heading(text: str, title: str) -> str:
    """Drop a top heading that repeats the title, which the front matter prints.

    Only that heading goes: a draft whose first heading is a section, such as a
    SAD's "Introduction and Goals", keeps it."""
    if not title:
        return text
    return re.sub(
        rf"\A\s*#[ \t]+{re.escape(str(title).strip())}[ \t]*(?:\{{[^}}\n]*\}})?[ \t]*\n+", "", text, count=1
    )


def page_headings(text: str) -> str:
    """Headings for a web page whose title is the page's only ``h1``.

    A body that uses ``#`` for its sections moves every heading one level down
    (``#`` to ``##`` … ``#####`` to ``######``), outside code fences, so the
    page keeps one ``h1`` and its sections are ``h2``. A body without ``#``
    headings is returned unchanged.
    """
    lines = text.splitlines(keepends=True)
    fenced = False
    top = False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and re.match(r"#[ \t]", line):
            top = True
            break
    if not top:
        return text
    out = []
    fenced = False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,5}[ \t]", line):
            line = "#" + line
        out.append(line)
    return "".join(out)


def write_text_export(
    ir: DocumentIR,
    output_path: Path,
    flavour: str,
    diagrams: str = "svg",
    notes: bool = True,
) -> Path:
    """Write a Markdown (``md``) or Quarto (``qmd``) export; return its path.

    ``output_path`` is the path the build asks for (``<draft>.<flavour>`` next to
    the draft). The file goes into a ``<flavour>/`` folder beside it, with its
    figures in ``<stem>_files/``.
    """
    if diagrams not in DIAGRAM_MODES:
        raise DraftError(f"--diagrams must be one of {', '.join(DIAGRAM_MODES)}")
    mermaid: Any = None
    if diagrams != "svg":
        try:
            from diagramforge.mermaid_export import diagram_to_mermaid

            mermaid = diagram_to_mermaid
        except ImportError as error:  # pragma: no cover - until the exporter lands
            raise DraftError("the Mermaid diagram export is not available") from error
    folder = output_path.parent / flavour
    target = folder / f"{output_path.stem}.{flavour}"
    if ir.source_file is not None and target.resolve() == Path(ir.source_file).resolve():
        raise DraftError("the export would overwrite the draft itself")
    files_name = f"{output_path.stem}{FILES_SUFFIX}"
    text = prepared_body(ir, notes, flavour, anchors=flavour == "md")
    if flavour == "qmd":
        # Quarto prints the title from the front matter.
        text = without_title_heading(text, ir.frontmatter.title or "")
        from docforge.callouts import to_quarto

        text = to_quarto(text)
    else:
        if is_deck(ir) and ir.frontmatter.title:
            # GitHub and most viewers do not show front matter; a deck has no H1 of its own.
            text = f"# {ir.frontmatter.title}\n\n{text}"
        text = table_captions(text, ir.frontmatter.language)
    body, figures = export_figures(text, ir, mermaid if flavour == "md" else None)
    for figure in figures:
        markup = (
            _qmd_figure(figure, files_name)
            if flavour == "qmd"
            else _md_figure(figure, files_name, diagrams, ir.frontmatter.language)
        )
        body = body.replace(f"@@FIGURE_{figure.index}@@", markup)
    if flavour == "md":
        body = cross_references(body, figures, ir.frontmatter.language)
    body = spaced_headings(body)
    folder.mkdir(parents=True, exist_ok=True)
    files_dir = folder / files_name
    if figures:
        files_dir.mkdir(exist_ok=True)
        for figure in figures:
            (files_dir / figure.file_name).write_text(figure.svg, encoding="utf-8")
    target.write_text(front_matter(ir, flavour) + body, encoding="utf-8")
    return target


class MarkdownRenderer(BaseRenderer):
    """CommonMark with GitHub tables, diagrams as SVG files (platform N R1)."""

    diagrams = "svg"
    notes = True

    @property
    def target_format(self) -> str:
        return "md"

    def render(self, ir, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            path = write_text_export(ir, output_path, "md", self.diagrams, self.notes)
            return RenderResult(format="md", output_path=path, success=True)
        except Exception as error:  # noqa: BLE001 - reported as a failed render
            return RenderResult(format="md", output_path=output_path, success=False, error_message=str(error))


class QuartoRenderer(BaseRenderer):
    """Quarto Markdown with numbered figures and alt text (platform N R2)."""

    notes = True

    @property
    def target_format(self) -> str:
        return "qmd"

    def render(self, ir, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            path = write_text_export(ir, output_path, "qmd", "svg", self.notes)
            return RenderResult(format="qmd", output_path=path, success=True)
        except Exception as error:  # noqa: BLE001 - reported as a failed render
            return RenderResult(format="qmd", output_path=output_path, success=False, error_message=str(error))


# Screen styles for the HTML page. Colours come from the brand tokens; the
# diagrams keep a white ground in both themes because they are drawn for one.
_PAGE_CSS = """
:root {{ {light} color-scheme: light; }}
@media (prefers-color-scheme: dark) {{ :root {{ {dark} color-scheme: dark; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--canvas); color: var(--text);
  font-family: {text_family}, system-ui, sans-serif; font-size: 16px; line-height: 1.6; }}
main {{ max-width: 46rem; margin: 0 auto; padding: 2.5rem 1rem 4rem; }}
h1, h2, h3, h4 {{ color: var(--heading); font-family: {display_family}, system-ui, sans-serif;
  line-height: 1.25; text-wrap: balance; }}
h1 {{ font-size: 2rem; margin: 0 0 .25rem; }}
.subtitle {{ color: var(--muted); font-size: 1.15rem; margin: 0 0 2rem; }}
a {{ color: var(--accent); }}
code, pre {{ font-family: {code_family}, ui-monospace, monospace; background: var(--code); }}
code {{ padding: 0 .25em; border-radius: 3px; }}
pre {{ padding: .75rem 1rem; overflow-x: auto; border-radius: 4px; }}
table {{ border-collapse: collapse; width: 100%; display: block; overflow-x: auto; }}
th, td {{ border: 1px solid var(--border); padding: .4rem .6rem; text-align: left; vertical-align: top; }}
th {{ background: var(--surface); }}
blockquote {{ margin: 1rem 0; padding: .25rem 1rem; border-left: 3px solid var(--border); color: var(--muted); }}
figure.diagram {{ margin: 1.5rem 0; }}
figure.diagram svg {{ display: block; max-width: 100%; height: auto; background: #FFFFFF;
  border: 1px solid var(--border); border-radius: 4px; padding: .5rem; }}
figcaption {{ color: var(--muted); font-size: .9rem; margin-top: .4rem; }}
nav.toc {{ border: 1px solid var(--border); border-radius: 4px; padding: .5rem 1rem; margin: 0 0 2rem;
  background: var(--surface); }}
nav.toc ol {{ margin: .25rem 0; padding-left: 1.25rem; }}
section.slide {{ border-top: 1px solid var(--border); padding-top: 1rem; margin-top: 2rem; }}
:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
"""

# Screen roles and the token each one takes; dark values come from the token's
# ``dark`` field, or a fixed fallback that keeps AA contrast.
_ROLES = {
    "canvas": ("canvas", "#12161C"),
    "surface": ("surface", "#1A2029"),
    "text": ("text", "#E2E8F0"),
    "muted": ("muted", "#B8C2CF"),
    "heading": ("heading", "#C3DAFE"),
    "accent": ("accent", "#90CDF4"),
    "border": ("border", "#2D3748"),
    "code": ("code", "#1F2733"),
}


def _theme_css(tokens) -> Tuple[str, str]:
    light, dark = [], []
    for name, (role, fallback) in _ROLES.items():
        values = tokens.color.get(role)
        light.append(f"--{name}: {values.light if values else '#000000'};")
        dark.append(f"--{name}: {(values.dark if values and values.dark else fallback)};")
    return " ".join(light), " ".join(dark)


def _slug(text: str, used: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"
    slug, number = base, 2
    while slug in used:
        slug, number = f"{base}-{number}", number + 1
    used.add(slug)
    return slug


def _with_heading_ids(body_html: str) -> Tuple[str, List[Tuple[int, str, str]]]:
    used: set = set()
    headings: List[Tuple[int, str, str]] = []

    def name(match):
        level, attrs, inner = int(match.group(1)), match.group(2) or "", match.group(3)
        text = re.sub(r"<[^>]+>", "", inner)
        slug = _slug(html_lib.unescape(text), used)
        headings.append((level, slug, text))
        return f'<h{level}{attrs} id="{slug}">{inner}</h{level}>'

    return re.sub(r"<h([2-4])((?:\s+(?!id=)[^>]*)?)>(.*?)</h\1>", name, body_html, flags=re.DOTALL), headings


def html_page(ir: DocumentIR, notes: bool = True) -> str:
    """One self-contained page: brand colours, light and dark themes, inline SVG."""
    from docforge.design import current_tokens

    fm = ir.frontmatter
    tokens = current_tokens()
    body = prepared_body(ir, notes, ids=True)
    # The page title is printed once, from the front matter.
    if not is_deck(ir):
        body = without_title_heading(body, fm.title or "")
    rendered = numbered_html(body, fm)
    rendered, headings = _with_heading_ids(rendered)
    toc = ""
    if len(headings) >= TOC_MIN_HEADINGS:
        items = "".join(
            f'<li><a href="#{slug}">{text}</a></li>' for level, slug, text in headings if level == 2
        )
        label = "Contenido" if (fm.language or "en").startswith("es") else "Contents"
        toc = f'<nav class="toc" aria-label="{label}"><strong>{label}</strong><ol>{items}</ol></nav>'
    light, dark = _theme_css(tokens)
    typ = tokens.type
    css = _PAGE_CSS.format(
        light=light,
        dark=dark,
        text_family=_font(typ.text_family),
        display_family=_font(typ.display_family),
        code_family=_font(typ.code_family),
    ) + _callout_screen_css()
    title = html_lib.escape(fm.title or "")
    subtitle = f'<p class="subtitle">{html_lib.escape(fm.subtitle)}</p>' if fm.subtitle else ""
    lang = html_lib.escape((fm.language or "en").replace("_", "-"))
    return (
        "<!doctype html>\n"
        f'<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title}</title>\n<style>{css}</style>\n</head>\n<body>\n<main>\n"
        f"<h1>{title}</h1>\n{subtitle}\n{toc}\n{rendered}\n</main>\n</body>\n</html>\n"
    )


def _callout_screen_css() -> str:
    """Callout boxes for the HTML page, in the light scheme and in the dark one."""
    from docforge.design.handbook import callout_tokens

    light: list[str]
    dark: list[str]
    light, dark = [
        "blockquote.callout { color: var(--text); border-left-width: 4px; border-radius: 4px; padding: .6rem 1rem; }",
        "blockquote.callout > p.callout-title { font-weight: 700; margin: 0 0 .25rem; }",
    ], []
    for kind, colours in callout_tokens().items():
        for scheme, rules in (("light", light), ("dark", dark)):
            accent, tint = colours["accent"][scheme], colours["tint"][scheme]
            rules.append(f"blockquote.callout-{kind} {{ border-left-color: {accent}; background: {tint}; }}")
            rules.append(f"blockquote.callout-{kind} > p.callout-title {{ color: {accent}; }}")
    return "\n".join(light) + "\n@media (prefers-color-scheme: dark) {\n" + "\n".join(dark) + "\n}\n"


def _font(family: str) -> str:
    return '"' + family.replace('"', "") + '"'


class HtmlRenderer(BaseRenderer):
    """A self-contained HTML page (platform N R3)."""

    notes = True

    @property
    def target_format(self) -> str:
        return "html"

    def render(self, ir, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(html_page(ir, self.notes), encoding="utf-8")
            return RenderResult(format="html", output_path=output_path, success=True)
        except Exception as error:  # noqa: BLE001 - reported as a failed render
            return RenderResult(format="html", output_path=output_path, success=False, error_message=str(error))
