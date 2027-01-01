"""Abstract base renderer and document parsing utilities."""

from __future__ import annotations

import difflib
import html
import os
import re
import unicodedata
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional

import markdown
import yaml
from diagramforge import (
    DiagramBlock,
    DiagramError,
    build_scene,
    check_diagram,
    find_diagram_blocks,
    parse_diagram,
    scene_to_svg,
)
from diagramforge.model import diagram_caption
from diagramforge.page import (
    DEFAULT_GEOMETRY,
    PaperGeometry,
    resolve_orientation,
)
from lxml import html as lxml_html
from pydantic import ValidationError

from docforge.data import DataError
from docforge.data import expand_data as _expand_data
from docforge.models.document import DocumentFrontmatter, DocumentIR, RenderResult
from docforge.packs import PackError, frontmatter_field_names, frontmatter_model
from docforge.profiles import DocumentProfile, ProfileError, get_profile

# Date used for generated files when the draft has no file on disk or no date specified.
FALLBACK_DATE = datetime(2026, 1, 1)

# A landscape figure takes the heading(s) just above it onto its own page, so the
# heading never stands alone at the bottom of a portrait page. A short paragraph
# between the heading and the figure belongs with them.
LANDSCAPE_LEAD_HEADINGS = frozenset({"h1", "h2", "h3", "h4"})
LANDSCAPE_LEAD_WORDS = 40
# A phrase that introduces the diagram (a sentence, or a line ending in a colon)
# travels with it; a word or two is the section's own body and stays where it is.
LANDSCAPE_LEAD_MIN_WORDS = 4
LANDSCAPE_BLOCK_CLASS = "landscape-block"

# lxml's HTML parser lowercases attribute names, and SVG is case-sensitive:
# without its capital B the viewBox is ignored and the drawing shrinks.
_SVG_OPEN_TAG = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)

MARKDOWN_EXTENSIONS = ["extra", "tables", "sane_lists", "smarty"]


class DraftError(ValueError):
    """A draft cannot be used as written; the message is meant for the end user."""


def _diagram_figure(
    block: DiagramBlock,
    geometry: PaperGeometry = DEFAULT_GEOMETRY,
    diagram_style: Optional[str] = None,
    icon_theme=None,
    print_look: Optional[str] = None,
) -> str:
    """Validate one diagram block and turn it into a figure with inline SVG.

    ``geometry`` is the paper the template prints on: a diagram too wide to read
    in the portrait text width gets the landscape class, which the templates
    send to their named ``diagram-landscape`` page. ``diagram_style`` is the
    draft's ``diagram_style`` default; a diagram's own ``style`` still wins.
    ``icon_theme`` is the draft's icon theme default. ``print_look`` ``book`` recolours the
    figure in the books' sober look (PDF and Word only; the web keeps its colours).
    """
    try:
        diagram = parse_diagram(block.source)
    except DiagramError as error:
        raise DraftError(f"Diagram {block.index + 1} (line {block.line}): {error}") from error
    if getattr(diagram, "type", None) == "infra-model":
        # The model feeds the views and is not printed (phase 17).
        return ""

    problems = [
        problem
        for problem in check_diagram(diagram, icon_theme=icon_theme)
        if problem.severity == "error"
    ]
    if problems:
        detail = "; ".join(problem.message for problem in problems)
        raise DraftError(f"Diagram {block.index + 1} (line {block.line}): {detail}")

    scene = print_scene(
        build_scene(diagram, caption=False, style=diagram_style, icon_theme=icon_theme),
        print_look,
        diagram.type,
    )
    svg = scene_to_svg(scene)
    title = diagram.title or ""
    caption_text = diagram_caption(diagram)
    caption = f"<figcaption>{html.escape(caption_text)}</figcaption>"
    orientation = resolve_orientation(getattr(diagram, "orientation", "auto"), scene, geometry)
    classes = "diagram landscape" if orientation == "landscape" else "diagram"
    attributes = (
        f' class="{classes}" data-diagram-index="{block.index}"'
        f' data-diagram-type="{html.escape(diagram.type)}"'
    )
    if title:
        attributes += f' data-diagram-title="{html.escape(title)}"'
    diagram_id = getattr(diagram, "id", None)
    if diagram_id:
        attributes += f' id="{html.escape(diagram_id)}"'
    return f"<figure{attributes}>{svg}{caption}</figure>"


def print_scene(scene, print_look: Optional[str] = None, diagram_type: str = ""):
    """A diagram scene in the draft's print look: ``book`` is the books' sober look (DG-DEC-016)."""
    if print_look == "book":
        from diagramforge.bookfigure import document_scene

        return document_scene(scene, diagram_type)
    return scene


def restore_svg_attributes(html_text: str) -> str:
    """Give the ``viewBox`` attribute its capital B back after an HTML round trip."""
    return _SVG_OPEN_TAG.sub(
        lambda match: match.group(0).replace("viewbox=", "viewBox="), html_text
    )


def wants_list(draft: Optional[bool], profile: bool) -> bool:
    """Is a list of figures or tables printed? What the draft says wins over its document type."""
    return bool(profile if draft is None else draft)


def landscape_figure(node) -> bool:
    """Is this node a diagram figure that needs its own landscape page?"""
    if not isinstance(node.tag, str) or node.tag != "figure":
        return False
    classes = (node.get("class") or "").split()
    return "diagram" in classes and "landscape" in classes


def _introduces_figure(paragraph) -> bool:
    """Is this short paragraph an introduction to the figure below it?"""
    words = " ".join(paragraph.itertext()).split()
    if not words or len(words) > LANDSCAPE_LEAD_WORDS:
        return False
    if len(words) < LANDSCAPE_LEAD_MIN_WORDS and not " ".join(words).endswith(":"):
        return False
    previous = paragraph.getprevious()
    return previous is not None and previous.tag in LANDSCAPE_LEAD_HEADINGS


def landscape_lead_nodes(figure) -> list:
    """The heading(s) and short intro directly before a landscape figure.

    The run is moved onto the landscape page with the figure: a heading that
    introduces a diagram must not stay alone at the bottom of the page before it.
    """
    leads: list = []
    previous = figure.getprevious()
    if previous is not None and previous.tag == "p" and _introduces_figure(previous):
        leads.insert(0, previous)
        previous = previous.getprevious()
    while previous is not None and previous.tag in LANDSCAPE_LEAD_HEADINGS:
        if previous.getprevious() is None and previous.tag == "h1":
            # The first heading of the document is its title, not the diagram's.
            break
        leads.insert(0, previous)
        previous = previous.getprevious()
    return leads


def wrap_landscape_figures(html_text: str) -> str:
    """Group each landscape figure with its lead-in inside one named-page block."""
    if "landscape" not in html_text:
        return html_text
    root = lxml_html.fragment_fromstring(html_text, create_parent="div")
    changed = False
    for figure in list(root.iter("figure")):
        if not landscape_figure(figure):
            continue
        parent = figure.getparent()
        if parent is None or LANDSCAPE_BLOCK_CLASS in (parent.get("class") or "").split():
            continue
        leads = landscape_lead_nodes(figure)
        wrapper = lxml_html.Element("div", {"class": LANDSCAPE_BLOCK_CLASS})
        (leads[0] if leads else figure).addprevious(wrapper)
        for node in leads + [figure]:
            wrapper.append(node)
        changed = True
    if not changed:
        return html_text
    return restore_svg_attributes(
        "".join(lxml_html.tostring(child, encoding="unicode") for child in root)
    )


def markdown_to_html(
    text: str,
    geometry: PaperGeometry = DEFAULT_GEOMETRY,
    diagram_style: Optional[str] = None,
    icon_theme=None,
    print_look: Optional[str] = None,
) -> str:
    """Convert draft Markdown to HTML. Every renderer goes through this parser.

    Pass the template's ``PaperGeometry`` so a diagram that needs a landscape
    page says so in its figure class; without it the A4 fallback is used.
    ``diagram_style`` is the draft's ``diagram_style`` default; a diagram with
    its own ``style`` still wins. ``icon_theme`` is the draft's icon theme.
    ``print_look`` is the draft's ``print_look``, passed by the PDF renderer only.
    """
    from docforge.callouts import expand_callouts

    text = expand_callouts(text)
    blocks = find_diagram_blocks(text)
    if not blocks:
        return markdown.markdown(text, extensions=MARKDOWN_EXTENSIONS)

    figures: List[str] = []
    pieces: List[str] = []
    cursor = 0
    for block in blocks:
        pieces.append(text[cursor : block.start])
        token = f"@@DOCFORGE_DIAGRAM_{block.index}@@"
        pieces.append(f"\n\n{token}\n\n")
        figures.append(_diagram_figure(block, geometry, diagram_style, icon_theme, print_look))
        cursor = block.end
    pieces.append(text[cursor:])

    rendered = markdown.markdown("".join(pieces), extensions=MARKDOWN_EXTENSIONS)
    for block, figure in zip(blocks, figures, strict=False):
        token = f"@@DOCFORGE_DIAGRAM_{block.index}@@"
        rendered = rendered.replace(f"<p>{token}</p>", figure).replace(token, figure)
    return wrap_landscape_figures(rendered)


def _describe_frontmatter_errors(
    file_path: Path, error: ValidationError, known_fields: Optional[List[str]] = None
) -> str:
    known_fields = known_fields or list(DocumentFrontmatter.model_fields)
    problems = []
    for item in error.errors():
        field = ".".join(str(part) for part in item["loc"])
        if item["type"] == "extra_forbidden":
            close = difflib.get_close_matches(field, known_fields, n=1)
            hint = f" (did you mean '{close[0]}'?)" if close else ""
            problems.append(f"unknown field '{field}'{hint}")
        else:
            problems.append(f"{field}: {item['msg']}")
    return f"Invalid frontmatter in {file_path}: " + "; ".join(problems)


def _required_fields_error(
    file_path: Path, profile: DocumentProfile, raw_frontmatter: dict
) -> Optional[str]:
    missing = [
        field
        for field in profile.required_frontmatter
        if raw_frontmatter.get(field) in (None, "", [], {})
    ]
    if not missing:
        return None
    return (
        f"Invalid frontmatter in {file_path}: missing required field(s) "
        f"{', '.join(missing)} for doc_type '{profile.name}' (profile: {profile.source})"
    )


def _apply_pack_preprocessors(
    markdown: str, frontmatter: DocumentFrontmatter, file_path: Path, root: Optional[Path]
) -> str:
    from docforge.packs import PackError, apply_preprocessors

    try:
        return apply_preprocessors(markdown, frontmatter=frontmatter, draft_path=file_path, root=root)
    except PackError as error:
        raise DraftError(f"Invalid draft {file_path}: {error}") from error


def parse_draft_markdown(
    file_path: Path, root: Optional[Path] = None, expand_data: bool = True
) -> DocumentIR:
    """Parse a Markdown draft file with YAML frontmatter into a DocumentIR instance."""
    text = file_path.read_text(encoding="utf-8")
    from diagramforge.infra import register_model_dir

    # A view may name a model file next to the draft (phase 17).
    register_model_dir(file_path.parent)

    # Check for YAML frontmatter block --- ... ---
    frontmatter_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
    if frontmatter_match:
        yaml_text, md_body = frontmatter_match.groups()
        try:
            raw_fm = yaml.safe_load(yaml_text) or {}
        except yaml.YAMLError as e:
            raise DraftError(f"Failed to parse YAML frontmatter in {file_path}: {e}") from e
        if not isinstance(raw_fm, dict):
            raise DraftError(f"Frontmatter in {file_path} must be a mapping of fields to values")
    else:
        raw_fm = {}
        md_body = text

    # Extract first level-1 heading as title if missing
    if "title" not in raw_fm:
        title_match = re.search(r"^#\s+(.+)$", md_body, re.MULTILINE)
        raw_fm["title"] = title_match.group(1).strip() if title_match else file_path.stem

    if root is None:
        from docforge.project import find_project_root

        root = find_project_root(file_path.parent)
    doc_type = str(raw_fm.get("doc_type") or "generic").strip()
    try:
        profile = get_profile(doc_type, root)
    except ProfileError as error:
        raise DraftError(f"Invalid frontmatter in {file_path}: {error}") from error

    if "template" not in raw_fm:
        raw_fm["template"] = profile.default_template

    if raw_fm.get("template") == "two-column" and "two-column" not in profile.docx.themes:
        raise DraftError(
            f"The 'two-column' theme is not supported for '{profile.name}'. "
            "It is only available to profiles that declare that theme, such as 'proposal'."
        )

    missing = _required_fields_error(file_path, profile, raw_fm)
    if missing:
        raise DraftError(missing)

    try:
        frontmatter_type = frontmatter_model(doc_type, root)
    except PackError as error:
        raise DraftError(f"Invalid frontmatter in {file_path}: {error}") from error
    try:
        fm: Any = frontmatter_type.model_validate(raw_fm)
    except ValidationError as e:
        raise DraftError(
            _describe_frontmatter_errors(
                file_path, e, frontmatter_field_names(doc_type, root)
            )
        ) from e

    body_start_line = (
        text[: frontmatter_match.start(2)].count("\n") + 1 if frontmatter_match else 1
    )
    leading = md_body[: len(md_body) - len(md_body.lstrip())]
    leading_lines = leading.count("\n")
    body_line_offset = body_start_line + leading_lines - 1
    if expand_data and fm.data:
        try:
            md_body = _expand_data(
                md_body,
                fm.data,
                fm.language,
                file_path,
                root=root,
                line_offset=body_start_line - 1,
            )
        except DataError as error:
            raise DraftError(str(error)) from error
    if expand_data:
        md_body = _apply_pack_preprocessors(md_body, fm, file_path, root)

    return DocumentIR(
        frontmatter=fm,
        raw_frontmatter=raw_fm,
        markdown_content=md_body.strip(),
        source_file=file_path.resolve(),
        body_line_offset=body_line_offset,
        profile=profile,
    )


def resolve_template(
    frontmatter: DocumentFrontmatter,
    template_dir: Path,
    root: Optional[Path] = None,
) -> Path:
    """Locate the template a draft asks for, or fail instead of substituting another one."""
    doc_type = frontmatter.doc_type
    file_name = f"{frontmatter.template}.html"
    template_dir = Path(template_dir)
    project_type_dir = template_dir / doc_type
    candidates = [project_type_dir / file_name, template_dir / file_name]
    # Only a type with no templates of its own borrows the generic ones.
    if not project_type_dir.is_dir():
        candidates.append(template_dir / "generic" / file_name)
    pack_dir: Optional[Path] = None
    try:
        from docforge.packs import PackError, pack_for

        pack = pack_for(doc_type, root)
        pack_dir = pack.template_dir(doc_type)
        if pack_dir is not None:
            candidates.append(pack_dir / file_name)
        else:
            generic_dir = pack_for("generic", root).template_dir("generic")
            if generic_dir is not None:
                candidates.append(generic_dir / file_name)
    except PackError:
        # A type declared only by a project profile borrows the generic templates.
        try:
            from docforge.packs import pack_for

            generic_dir = pack_for("generic", root).template_dir("generic")
            if generic_dir is not None:
                candidates.append(generic_dir / file_name)
        except (PackError, ValueError):
            pass
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    listing_dir = project_type_dir if project_type_dir.is_dir() else pack_dir
    available = (
        sorted(path.stem for path in listing_dir.glob("*.html"))
        if listing_dir is not None
        else []
    )
    listing = ", ".join(available) if available else "none"
    raise DraftError(
        f"Template '{frontmatter.template}' not found for doc_type '{doc_type}' "
        f"in {template_dir}. Available: {listing}"
    )


def _ascii_token(text: str) -> str:
    """Reduce text to ASCII letters and digits joined by underscores."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]+", "_", folded).strip("_")


def _short_company(frontmatter: DocumentFrontmatter) -> str:
    """Company name without the department that may follow a comma."""
    company = (
        getattr(frontmatter, "client", None)
        or getattr(frontmatter, "target_company", None)
        or ""
    )
    return company.split(",")[0].strip()


def is_spanish(frontmatter: DocumentFrontmatter) -> bool:
    return (frontmatter.language or "").lower().startswith("es")


def language_key(frontmatter: DocumentFrontmatter) -> str:
    return "es" if is_spanish(frontmatter) else "en"


def closing_text(frontmatter: DocumentFrontmatter, profile: DocumentProfile) -> str:
    """Closing line for the draft's language, falling back to English."""
    return profile.closing.get(language_key(frontmatter), profile.closing.get("en", ""))


def document_author(
    frontmatter: DocumentFrontmatter, profile: Optional[DocumentProfile] = None
) -> str:
    """Author for file metadata; in CVs and letters the title is the person's name."""
    if frontmatter.author:
        return frontmatter.author
    profile = profile or get_profile(frontmatter.doc_type)
    if profile.author_from_title:
        return frontmatter.title
    return str((frontmatter.contact or {}).get("name", ""))


def document_display_title(
    frontmatter: DocumentFrontmatter, profile: Optional[DocumentProfile] = None
) -> str:
    """Human-readable document title for file metadata."""
    profile = profile or get_profile(frontmatter.doc_type)
    parts = [frontmatter.title]
    label = profile.display_title.get(language_key(frontmatter))
    if label:
        parts.append(label)
    company = _short_company(frontmatter)
    if company:
        parts.append(company)
    return " - ".join(parts)


def final_output_stem(
    frontmatter: DocumentFrontmatter, profile: Optional[DocumentProfile] = None
) -> str:
    """File name, without extension, for published artifacts."""
    if frontmatter.output_name:
        custom = _ascii_token(frontmatter.output_name)
        if custom:
            return custom

    profile = profile or get_profile(frontmatter.doc_type)
    parts = [_ascii_token(frontmatter.title)]
    label = profile.file_label.get(language_key(frontmatter))
    if label:
        parts.append(_ascii_token(label))
    parts.append(_ascii_token(_short_company(frontmatter)))
    return "_".join(part for part in parts if part) or "document"


class BaseRenderer(ABC):
    """Abstract base renderer for all output document formats."""

    @property
    @abstractmethod
    def target_format(self) -> str:
        """The format identifier, e.g., 'docx', 'pdf', 'html', 'pptx'."""
        pass

    @abstractmethod
    def render(self, ir: DocumentIR, output_path: Path, template_dir: Path) -> RenderResult:
        """Render DocumentIR into target output format."""
        pass

def language_tag(language: Optional[str]) -> str:
    """Expand a frontmatter language code into a Word language tag."""
    code = (language or "en").replace("_", "-")
    if "-" in code:
        return code
    regional = {"es": "es-ES", "en": "en-US"}
    return regional.get(code.lower(), f"{code.lower()}-{code.upper()}")


def zip_entry_datetime() -> datetime:
    """Fixed timestamp for ZIP entries: 1980-01-01 or SOURCE_DATE_EPOCH when set."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is not None:
        try:
            return datetime.fromtimestamp(int(epoch), tz=timezone.utc).replace(microsecond=0, tzinfo=None)
        except (ValueError, OverflowError):
            pass
    return datetime(1980, 1, 1, 0, 0, 0)


def draft_date(ir: DocumentIR) -> datetime:
    """Core properties date: frontmatter date if present, else SOURCE_DATE_EPOCH, else FALLBACK_DATE."""
    raw_date = ir.frontmatter.date or ir.raw_frontmatter.get("date")
    if raw_date:
        try:
            if hasattr(raw_date, "isoformat"):
                raw_date = raw_date.isoformat()
            dt = datetime.fromisoformat(str(raw_date))
            return dt.replace(microsecond=0, tzinfo=None)
        except (ValueError, TypeError):
            pass
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is not None:
        try:
            return datetime.fromtimestamp(int(epoch), tz=timezone.utc).replace(microsecond=0, tzinfo=None)
        except (ValueError, OverflowError):
            pass
    return FALLBACK_DATE
