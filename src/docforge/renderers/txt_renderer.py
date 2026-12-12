"""Plain text export for application forms, using the shared Markdown parser."""

from pathlib import Path

from lxml import html

from docforge.models.document import RenderResult
from docforge.profiles import profile_for
from docforge.project import find_project_root
from docforge.renderers.base import BaseRenderer, closing_text, markdown_to_html
from docforge.sources import document_markdown


def _inline(node) -> str:
    pieces = [node.text or '']
    for child in node:
        if isinstance(child.tag, str) and child.tag not in ('script', 'style'):
            pieces.append('\n' if child.tag == 'br' else _inline(child))
        pieces.append(child.tail or '')
    return ''.join(pieces)


def plain_body(markdown: str, diagram_style: str | None = None, icon_theme=None) -> str:
    root = html.fragment_fromstring(
        markdown_to_html(markdown, diagram_style=diagram_style, icon_theme=icon_theme),
        create_parent='div',
    )
    blocks = []

    def walk(node, depth=0):
        if not isinstance(node.tag, str) or node.tag in ('script', 'style'):
            return
        if node.tag in ('ul', 'ol'):
            start = int(node.get('start', '1'))
            for index, item in enumerate(node):
                if item.tag != 'li':
                    continue
                marker = f'{start + index}.' if node.tag == 'ol' else '•'
                inline = (item.text or '') + ''.join(
                    (_inline(child) if child.tag not in ('ul', 'ol') else '') + (child.tail or '')
                    for child in item if isinstance(child.tag, str))
                blocks.append('  ' * depth + marker + ' ' + inline.strip())
                for child in item:
                    if child.tag in ('ul', 'ol'):
                        walk(child, depth + 1)
            blocks.append('')
        elif node.tag == 'table':
            for row in node.xpath('.//tr'):
                blocks.append(' | '.join(_inline(cell).strip() for cell in row if cell.tag in ('th', 'td')))
            blocks.append('')
        elif node.tag in ('p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'pre', 'dt', 'dd'):
            blocks.extend([_inline(node).strip(), ''])
        else:
            if (node.text or '').strip():
                blocks.extend([node.text.strip(), ''])
            for child in node:
                walk(child, depth)
                if (child.tail or '').strip():
                    blocks.extend([child.tail.strip(), ''])
    walk(root)
    return '\n'.join(blocks).strip()


def plain_document(ir) -> str:
    fm = ir.frontmatter
    profile = profile_for(ir)
    lines = [fm.title]
    if fm.subtitle:
        lines.append(fm.subtitle)
    contact = fm.contact or {}
    lines.extend(str(contact[key]) for key in profile.contact_keys if contact.get(key))
    if profile.recipient:
        lines.extend(
            [
                '',
                getattr(fm, 'target_company', '') or '',
                getattr(fm, 'target_role', '') or '',
            ]
        )
    root = find_project_root(ir.source_file.parent) if ir.source_file else None
    lines.extend(['', plain_body(document_markdown(ir, root), fm.diagram_style, fm.icon_theme)])
    if profile.signature:
        lines.extend(['', closing_text(fm, profile), '', fm.title])
    return '\n'.join(lines).strip() + '\n'


class TxtRenderer(BaseRenderer):
    """Export readable UTF-8 text without Markdown formatting or HTML tags."""

    @property
    def target_format(self) -> str:
        return 'txt'

    def render(self, ir, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(plain_document(ir), encoding='utf-8')
            return RenderResult(format='txt', output_path=output_path, success=True)
        except Exception as error:
            return RenderResult(format='txt', output_path=output_path, success=False, error_message=str(error))
