"""PDF Renderer using WeasyPrint with Jinja2 HTML/CSS templates."""

from __future__ import annotations

import os
import re
from datetime import timezone
from pathlib import Path

import jinja2
import pypdf
from diagramforge.page import page_geometry_for_template

from docforge.design import document_brand
from docforge.models.document import DocumentIR, RenderResult
from docforge.profiles import profile_for
from docforge.project import find_project_root
from docforge.renderers.base import (
    BaseRenderer,
    document_author,
    document_display_title,
    draft_date,
    markdown_to_html,
    resolve_template,
    restore_svg_attributes,
    wants_list,
)
from docforge.renderers.package_meta import finalize_pdf
from docforge.sources import document_markdown
from docforge.tables import PRINT_TABLES_CSS, lay_out_tables


def set_pdf_metadata(ir: DocumentIR, output_path: Path, date) -> None:
    """Write honest PDF properties after WeasyPrint has finished the file."""
    profile = profile_for(ir)
    frontmatter = ir.frontmatter
    finalize_pdf(
        Path(output_path),
        title=document_display_title(frontmatter, profile),
        author=document_author(frontmatter, profile),
        date=date,
        language=frontmatter.language,
        application=frontmatter.application,
        subject=frontmatter.subtitle,
    )


def is_spanish(fm) -> bool:
    return (getattr(fm, "language", "") or "es").lower().startswith("es")


def wrap_two_column_body(body_html: str) -> str:
    """Keep a landscape diagram out of the two-column flow.

    WeasyPrint cannot change the page inside a column container, so the body is
    wrapped in a column ``div`` and each landscape figure is left at the top
    level, where its named landscape page applies. Without a landscape figure the
    HTML is returned untouched.
    """
    from lxml import html as lxml_html

    def landscape_block(child) -> bool:
        classes = (child.get("class") or "").split()
        if child.tag == "figure":
            return "landscape" in classes
        return child.tag == "div" and "landscape-block" in classes

    root = lxml_html.fragment_fromstring(body_html, create_parent="div")
    children = list(root)
    if not any(landscape_block(child) for child in children):
        return body_html

    pieces = []
    columns = None
    for child in children:
        if landscape_block(child):
            columns = None
            pieces.append(child)
            continue
        if columns is None:
            columns = lxml_html.Element("div", {"class": "content-columns"})
            pieces.append(columns)
        columns.append(child)
    return restore_svg_attributes(
        "".join(lxml_html.tostring(piece, encoding="unicode") for piece in pieces)
    )



_LINK_HREF = re.compile(r"(<a\b[^>]*?)\s+href=(\"[^\"]*\"|'[^']*')", re.IGNORECASE)


def without_local_links(html: str) -> str:
    """Drop link targets that would point into this machine.

    WeasyPrint resolves a relative link against the template folder, so an
    empty link ``[text](#)`` or a relative path became ``file:///home/...`` in
    the PDF: a local path in a document meant to be sent. External URLs
    (``https:``, ``mailto:`` ...) and anchors inside the document (``#id``)
    stay; anything else keeps its text and loses the link.
    """

    def keep(match: "re.Match[str]") -> str:
        target = match.group(2)[1:-1].strip()
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) and not target.lower().startswith("file:"):
            return match.group(0)
        if target.startswith("#") and len(target) > 1:
            return match.group(0)
        return match.group(1)

    return _LINK_HREF.sub(keep, html)

_TABLE_SIZE = re.compile(r"\n\s*(?:table|th, td)\s*\{[^}]*font-size:\s*var\(--df-size-([\d-]+)\)")


def table_type_size(template_css: str) -> float:
    """The type size, in points, that a template gives its tables."""
    from docforge.design import current_tokens

    named = _TABLE_SIZE.findall(template_css) or ["9"]
    return float(named[-1].replace("-", ".")) * current_tokens().type.body_size_pt / 10


class PdfRenderer(BaseRenderer):
    """Renders DocumentIR to styled PDF using WeasyPrint and Jinja2 templates."""

    @property
    def target_format(self) -> str:
        return "pdf"

    @document_brand
    def render(self, ir: DocumentIR, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            profile = profile_for(ir)
            if "pptx" in profile.default_formats:
                from docforge.renderers.pptx_renderer import render_pdf_from_pptx

                return render_pdf_from_pptx(ir, output_path, template_dir)

            root = find_project_root(ir.source_file.parent) if ir.source_file else None
            # Imported here because it is slow and fails with OSError when Pango is absent.
            from weasyprint import DEFAULT_OPTIONS, HTML

            is_proposal = profile.cover_page or profile.table_of_contents or profile.section_numbering
            has_cover_page = bool(profile.cover_page or ir.frontmatter.cover_page)
            has_toc = bool(profile.table_of_contents or ir.frontmatter.table_of_contents or ir.frontmatter.toc)
            has_lof = wants_list(ir.frontmatter.list_of_figures, profile.list_of_figures)
            has_lot = wants_list(ir.frontmatter.list_of_tables, profile.list_of_tables)
            has_doc_control = bool(ir.frontmatter.document_control)
            has_glossary = bool(ir.frontmatter.glossary or profile.glossary)
            is_longdoc = (
                is_proposal
                or has_cover_page
                or has_toc
                or has_lof
                or has_lot
                or has_doc_control
                or has_glossary
                or bool(ir.frontmatter.caption_numbering or profile.caption_numbering)
                or bool(ir.frontmatter.annexes_from or profile.annexes_from)
            )

            # 1. Locate the template, so its paper size drives a wide diagram's page
            template_path = resolve_template(ir.frontmatter, template_dir, root)
            geometry = page_geometry_for_template(template_path)

            draft_dir = ir.source_file.parent if ir.source_file else None
            root = find_project_root(draft_dir) if draft_dir else None

            md_content = document_markdown(ir, root)
            if has_glossary:
                from docforge.longdoc.processor import (
                    inject_glossary_markdown,
                    load_glossary_terms,
                )

                glossary_str = ir.frontmatter.glossary or profile.glossary
                terms = load_glossary_terms(glossary_str or "", draft_dir, root)
                md_content = inject_glossary_markdown(
                    md_content,
                    terms,
                    is_spanish(ir.frontmatter),
                    ir.frontmatter.annexes_from or profile.annexes_from,
                )

            from docforge.longdoc.processor import (
                extract_table_captions_from_markdown,
                process_longdoc_headings_and_captions,
            )

            md_content, tbl_captions = extract_table_captions_from_markdown(md_content)

            # 2. Convert markdown content to HTML
            body_html = markdown_to_html(
                md_content,
                geometry,
                diagram_style=ir.frontmatter.diagram_style,
                icon_theme=ir.frontmatter.icon_theme,
                print_look=ir.frontmatter.print_look,
            )
            toc_items = []
            lof_items = []
            lot_items = []
            ldoc_context = None

            if is_proposal or is_longdoc:
                from docforge.proposals import get_restricted_url_fetcher_cls

                body_html, ldoc_context = process_longdoc_headings_and_captions(
                    body_html, ir, profile, table_captions=tbl_captions
                )
                toc_depth = ir.frontmatter.toc_depth or profile.toc_depth or 3
                toc_items = [item for item in ldoc_context.toc_items if item.level <= toc_depth]
                lof_items = ldoc_context.lof_items
                lot_items = ldoc_context.lot_items

                if ir.source_file:
                    from lxml import html as lxml_html

                    root_el = lxml_html.fragment_fromstring(body_html, create_parent="div")
                    for img_el in root_el.xpath(".//img"):
                        src = img_el.get("src")
                        if src and not (
                            src.startswith(("http://", "https://", "ftp://", "data:"))
                            or src.startswith("//")
                        ):
                            img_path = (draft_dir / src).resolve()
                            img_el.set("src", img_path.as_uri())
                    body_html = restore_svg_attributes(
                        "".join(lxml_html.tostring(c, encoding="unicode") for c in root_el)
                    )

            if ir.frontmatter.template == "two-column":
                body_html = wrap_two_column_body(body_html)

            # Half the width for a two-column body, which has no landscape tables either.
            text_width = geometry.portrait_text_width
            landscape_width: float | None = geometry.landscape_text_width
            if ir.frontmatter.template == "two-column":
                text_width, landscape_width = text_width / 2, None
            template_css = template_path.read_text(encoding="utf-8")
            if "@page diagram-landscape" not in template_css:
                landscape_width = None
            if profile.fits_tables:
                body_html = lay_out_tables(
                    body_html, text_width, landscape_width, table_type_size(template_css)
                )

            env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(str(template_path.parent)),
                autoescape=jinja2.select_autoescape(["html", "xml"])
            )
            template = env.get_template(template_path.name)

            from diagramforge.page import figure_height

            from docforge.design import (
                css_overrides,
                css_variables,
                font_face_css,
                handbook_components_css,
                paper_css,
            )

            render_kwargs = {
                "brand_css": font_face_css() + "\n" + css_variables() + "\n" + paper_css(),
                "brand_overrides": css_overrides(),
                "frontmatter": ir.frontmatter,
                "author": document_author(ir.frontmatter, profile),
                "body_html": body_html,
                "raw": ir.raw_frontmatter,
                # The template's own paper, turned: never a hard-coded size.
                "landscape_page_size": f"{geometry.height:.3f}pt {geometry.width:.3f}pt",
                # A landscape page is shorter: its text height caps the drawing,
                # minus the caption and the heading that introduces it.
                "landscape_figure_height": f"{figure_height(geometry, 'landscape'):.3f}pt",
                # A tall drawing is scaled down to the portrait text height, so
                # the figure, its key and its caption stay on one page.
                "portrait_figure_height": f"{figure_height(geometry, 'portrait'):.3f}pt",
                "is_es": is_spanish(ir.frontmatter),
                "cover_page": has_cover_page,
                "table_of_contents": has_toc,
                "toc_items": toc_items,
                "list_of_figures": has_lof,
                "lof_items": lof_items,
                "list_of_tables": has_lot,
                "lot_items": lot_items,
                "document_control": ldoc_context.document_control if ldoc_context else None,
            }

            date = draft_date(ir)
            iso_date = date.strftime("%Y-%m-%dT%H:%M:%SZ")

            rendered_html = template.render(**render_kwargs)
            components = handbook_components_css()
            if profile.fits_tables:
                components += PRINT_TABLES_CSS
            if "</head>" in rendered_html:
                # After the template's own rules, so its specific classes still win.
                rendered_html = rendered_html.replace("</head>", f"<style>{components}</style>\n</head>", 1)
            if '<meta name="dcterms.created"' not in rendered_html:
                meta_tags = f'<meta name="dcterms.created" content="{iso_date}"><meta name="dcterms.modified" content="{iso_date}">'
                if "<head>" in rendered_html:
                    rendered_html = rendered_html.replace("<head>", f"<head>{meta_tags}", 1)
                elif "<head " in rendered_html:
                    # In case <head class="...">
                    rendered_html = re.sub(r"(<head\b[^>]*>)", rf"\1{meta_tags}", rendered_html, count=1)
                else:
                    rendered_html = f"<head>{meta_tags}</head>" + rendered_html

            rendered_html = without_local_links(rendered_html)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # 3. Compile to PDF with WeasyPrint
            if is_proposal:
                project_root = find_project_root(ir.source_file.parent) if ir.source_file else None
                allowed_roots = [template_path.parent]
                if project_root:
                    allowed_roots.append(project_root)
                if ir.source_file:
                    allowed_roots.append(ir.source_file.parent)
                fetcher_cls = get_restricted_url_fetcher_cls()
                fetcher = fetcher_cls(allowed_roots=allowed_roots)
                html_doc = HTML(string=rendered_html, base_url=str(template_path.parent), url_fetcher=fetcher)
            else:
                html_doc = HTML(string=rendered_html, base_url=str(template_path.parent))
            tagged = profile_for(ir).tagged_pdf
            if tagged and "pdf_tags" not in DEFAULT_OPTIONS:
                raise ValueError("This WeasyPrint version does not support pdf_tags; upgrade WeasyPrint")

            orig_epoch = os.environ.get("SOURCE_DATE_EPOCH")
            try:
                if orig_epoch is None:
                    epoch_val = int(date.replace(tzinfo=timezone.utc).timestamp())
                    os.environ["SOURCE_DATE_EPOCH"] = str(epoch_val)
                html_doc.write_pdf(target=str(output_path), pdf_tags=tagged)
            finally:
                if orig_epoch is None:
                    os.environ.pop("SOURCE_DATE_EPOCH", None)
                else:
                    os.environ["SOURCE_DATE_EPOCH"] = orig_epoch

            # 4. Count pages with pypdf
            page_count = 0
            if output_path.exists():
                set_pdf_metadata(ir, output_path, date)
                reader = pypdf.PdfReader(str(output_path))
                page_count = len(reader.pages)

            return RenderResult(
                format="pdf",
                output_path=output_path,
                page_count=page_count,
                success=True
            )
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:
            return RenderResult(
                format="pdf",
                output_path=output_path,
                page_count=0,
                success=False,
                error_message=str(e)
            )
