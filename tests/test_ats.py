"""ATS regression fixtures are generated locally, without personal source data."""

from pathlib import Path
import shutil
import subprocess

import pypdf
import pytest
import yaml
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pypdf.generic import BooleanObject, DecodedStreamObject, DictionaryObject, NameObject
from typer.testing import CliRunner
from weasyprint import HTML

from docforge.cli import app
from docforge.validate import ats
from docforge.validate.ats import ATSValidator, _ordered_coverage
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

TEMPLATES = builtin_templates()
runner = CliRunner()
BODY = '''## Profile

Solution architect delivering reliable integration systems for international teams.

## Experience

### Acme | Solution Architect

January 2020 – Present

- Designed secure APIs for payment services.
- Reviewed designs and coached delivery teams.

## Education

Computer Science degree, Example University, 2015–2019.
'''


@pytest.fixture(scope='module')
def clean_package(tmp_path_factory):
    directory = tmp_path_factory.mktemp('ats-clean')
    fm = dict(title='Jane Doe', doc_type='curriculum', language='en',
              contact=dict(email='jane@example.com', phone='+34 600 123 456',
                           linkedin='linkedin.com/in/jane'))
    (directory / 'draft.md').write_text('---\n' + yaml.safe_dump(fm) + '---\n\n' + BODY, encoding='utf-8')
    result = runner.invoke(app, ['build', str(directory), '--templates', str(TEMPLATES)])
    assert result.exit_code == 0, result.output
    return directory


@pytest.fixture
def package(clean_package, tmp_path):
    directory = tmp_path / 'doc'
    shutil.copytree(clean_package, directory)
    return directory


def check(package):
    return ATSValidator().validate_package(package / 'draft.md')


def assert_issue(report, rule, level='error'):
    assert any(i.rule == 'ats_' + rule and i.level == level for i in report.issues), report.issues
    if level == 'error':
        assert not report.is_valid


def edit_docx(package, mutate):
    path = package / 'draft.docx'
    doc = Document(path)
    mutate(doc)
    doc.save(path)


def edit_pdf(package, mutate):
    path = package / 'draft.pdf'
    writer = pypdf.PdfWriter(clone_from=path)
    mutate(writer)
    writer.write(path)


def test_clean_package_and_real_tagged_pdf(package):
    report = check(package)
    assert report.is_valid, report.issues
    assert report.issues == []
    assert report.page_counts == {'pdf': 1}
    root = pypdf.PdfReader(package / 'draft.pdf').trailer['/Root']
    assert root['/MarkInfo']['/Marked'].value is True
    assert root['/StructTreeRoot']['/K']
    assert runner.invoke(app, ['ats-check', str(package)]).exit_code == 0
    assert runner.invoke(app, ['ats-check', str(package / 'draft.md')]).exit_code == 0
    assert not (package / 'previews').exists()


def test_docx_table_content_fails(package):
    edit_docx(package, lambda doc: setattr(doc.add_table(rows=1, cols=1).cell(0, 0), 'text', 'Skills'))
    assert_issue(check(package), 'docx_table')


def test_docx_text_box_fails(package):
    def add(doc):
        box = OxmlElement('w:txbxContent')
        paragraph = OxmlElement('w:p')
        run = OxmlElement('w:r')
        text = OxmlElement('w:t')
        text.text = 'Hidden in a text box'
        run.append(text)
        paragraph.append(run)
        box.append(paragraph)
        doc.paragraphs[0]._p.append(box)
    edit_docx(package, add)
    assert_issue(check(package), 'docx_textbox')


@pytest.mark.parametrize('story', ['header', 'footer'])
def test_docx_header_and_footer_content_fail(package, story):
    edit_docx(package, lambda doc: setattr(getattr(doc.sections[0], story).paragraphs[0], 'text', 'Contact information'))
    assert_issue(check(package), 'docx_header_footer')


@pytest.mark.parametrize('kind', ['hidden', 'style_hidden', 'white', 'tiny', 'webHidden'])
def test_docx_hidden_text_fails(package, kind):
    def hide(doc):
        run = doc.add_paragraph('Invisible keywords').runs[0]
        if kind == 'hidden':
            run.font.hidden = True
        elif kind == 'style_hidden':
            doc.styles['Normal'].font.hidden = True
        elif kind == 'white':
            from docx.shared import RGBColor
            run.font.color.rgb = RGBColor(255, 255, 255)
        elif kind == 'tiny':
            from docx.shared import Pt
            run.font.size = Pt(0.5)
        else:
            run._r.get_or_add_rPr().append(OxmlElement('w:webHidden'))
    edit_docx(package, hide)
    assert_issue(check(package), 'hidden_text')


def test_scanned_pdf_fails(package):
    # Raster-only PDF fixture, not merely an empty blank page.
    from PIL import Image, ImageDraw
    image = Image.new('RGB', (600, 200), 'white')
    ImageDraw.Draw(image).text((20, 20), 'Jane Doe - Solution Architect - Acme', fill='black')
    image.save(package / 'draft.pdf', 'PDF')
    report = check(package)
    assert_issue(report, 'pdf_text_layer')
    assert_issue(report, 'reading_order')


@pytest.mark.parametrize('commands', [b'3 Tr', b'7 Tr', b'1 1 1 rg', b'/Zero gs', b'/F1 0.5 Tf'])
def test_pdf_hidden_text_fails(package, commands):
    def hide(writer):
        page = writer.pages[0]
        resources = page['/Resources']
        resources[NameObject('/ExtGState')] = DictionaryObject({
            NameObject('/Zero'): DictionaryObject({NameObject('/ca'): pypdf.generic.FloatObject(0)})})
        # Reuse an existing embedded font when the fixture changes font size.
        font = next(iter(resources['/Font']))
        commands_with_font = commands.replace(b'/F1', str(font).encode())
        stream = DecodedStreamObject()
        stream.set_data(page.get_contents().get_data() + b'\nBT ' + commands_with_font + b' (secret) Tj ET\n')
        page[NameObject('/Contents')] = writer._add_object(stream)
    edit_pdf(package, hide)
    assert_issue(check(package), 'hidden_text')


def test_encrypted_pdf_fails(package):
    edit_pdf(package, lambda writer: writer.encrypt('password'))
    assert_issue(check(package), 'pdf_encrypted')


def test_javascript_pdf_fails(package):
    def add(writer):
        writer._root_object[NameObject('/OpenAction')] = DictionaryObject({
            NameObject('/S'): NameObject('/JavaScript'),
            NameObject('/JS'): pypdf.generic.TextStringObject('app.alert("test");'),
        })
    edit_pdf(package, add)
    assert_issue(check(package), 'pdf_javascript')


@pytest.mark.parametrize('change', ['missing', 'false'])
def test_untagged_pdf_fails(package, change):
    def untag(writer):
        if change == 'missing':
            del writer._root_object['/StructTreeRoot']
        else:
            writer._root_object['/MarkInfo'][NameObject('/Marked')] = BooleanObject(False)
    edit_pdf(package, untag)
    assert_issue(check(package), 'pdf_tags')


@pytest.mark.parametrize('key', ['/ToUnicode', '/FontFile2'])
def test_pdf_fonts_require_embedding_and_unicode(package, key):
    def remove(writer):
        font = next(iter(writer.pages[0]['/Resources']['/Font'].values())).get_object()
        if key == '/ToUnicode':
            del font[key]
        else:
            descriptor = font['/DescendantFonts'][0].get_object()['/FontDescriptor']
            for font_key in ('/FontFile', '/FontFile2', '/FontFile3'):
                descriptor.pop(font_key, None)
    edit_pdf(package, remove)
    assert_issue(check(package), 'pdf_fonts')


@pytest.mark.parametrize('text,rule', [('secure\u200bAPI', 'zero_width'), ('secure\ufeffAPI', 'zero_width'),
                                      ('Pаyment', 'homoglyph'), ('Azure ' * 25, 'keyword_stuffing'),
                                      ('cloud platform ' * 12, 'keyword_stuffing')])
def test_prohibited_text_fails_in_draft(package, text, rule):
    path = package / 'draft.md'
    path.write_text(path.read_text() + '\n' + text, encoding='utf-8')
    assert_issue(check(package), rule)


def test_nonstandard_sections_warn(package):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('## Experience', '## My Journey'), encoding='utf-8')
    report = check(package)
    assert_issue(report, 'section_name', 'warning')
    assert_issue(report, 'sections', 'warning')
    assert not any(i.level == 'error' and i.rule in {'ats_section_name', 'ats_sections'} for i in report.issues)


@pytest.mark.parametrize('replacement', ['### Solution Architect', '### Acme |', '### | Solution Architect'])
def test_missing_job_fields_fail(package, replacement):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('### Acme | Solution Architect', replacement), encoding='utf-8')
    assert_issue(check(package), 'job_fields')


def test_missing_job_date_fails(package):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('January 2020 – Present', 'Madrid, Spain'), encoding='utf-8')
    assert_issue(check(package), 'job_fields')


def test_inconsistent_date_formats_fail(package):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('January 2020 – Present', 'January 2020 – 2024-02'), encoding='utf-8')
    assert_issue(check(package), 'date_format')


def test_spanish_sections_and_compact_earlier_career(package):
    path = package / 'draft.md'
    text = path.read_text().replace('## Profile', '## Perfil profesional').replace('## Experience', '## Experiencia profesional')
    text = text.replace('## Education', '### Experiencia anterior\n\n- Otra Empresa | Desarrollador | 2015–2019\n\n## Formación')
    path.write_text(text, encoding='utf-8')
    result = runner.invoke(app, ['build', str(package), '--templates', str(TEMPLATES)])
    assert result.exit_code == 0, result.output
    report = check(package)
    assert report.is_valid, report.issues
    assert_issue(report, 'date_precision', 'warning')
    assert not any(i.rule == 'ats_job_fields' for i in report.issues)


@pytest.mark.parametrize('kind', ['headings', 'lists'])
def test_docx_requires_semantic_styles(package, kind):
    def remove(doc):
        for p in doc.paragraphs:
            if (kind == 'headings' and p.style.name.startswith('Heading ')) or (kind == 'lists' and 'List' in p.style.name):
                p.style = doc.styles['Normal']
    edit_docx(package, remove)
    assert_issue(check(package), 'docx_' + kind)


def test_broken_numbering_definition_fails(package):
    def remove(doc):
        numbering = doc.part.numbering_part.element
        for node in list(numbering):
            numbering.remove(node)
    edit_docx(package, remove)
    assert_issue(check(package), 'docx_lists')


@pytest.mark.parametrize('mutation', ['remove', 'reorder'])
def test_real_extraction_detects_docx_loss_and_reordering(package, mutation):
    def change(doc):
        p = next(p for p in doc.paragraphs if 'Designed secure' in p.text)
        p._p.getparent().remove(p._p)
        if mutation == 'reorder':
            doc.element.body.insert(0, p._p)
    edit_docx(package, change)
    assert_issue(check(package), 'reading_order')


def test_real_extraction_detects_pdf_loss(package):
    HTML(string='<h1>Jane Doe</h1><p>Short incomplete content</p>').write_pdf(package / 'draft.pdf', pdf_tags=True)
    assert_issue(check(package), 'reading_order')


def test_coverage_ignores_typography_but_preserves_order():
    assert _ordered_coverage('Office team’s work in Europe', 'Oﬃce team\'s work in Europe') == 1
    assert _ordered_coverage('alpha beta gamma delta', 'gamma delta alpha beta') < .98
    assert _ordered_coverage('international work', 'inter-\nnational work') == 1
    assert _ordered_coverage(' '.join(f'word{i}' for i in range(100)), ' '.join(f'word{i}' for i in range(99))) == .99


def test_contact_must_appear_early_in_both_outputs(package):
    def late(doc):
        p = next(p for p in doc.paragraphs if 'jane@example.com' in p.text)
        p._p.getparent().remove(p._p)
        doc.add_paragraph('padding ' * 130)
        doc.element.body.append(p._p)
    edit_docx(package, late)
    assert_issue(check(package), 'contact')


def test_non_ascii_url_warns_but_accents_are_not_homoglyphs(package):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('Jane Doe', 'María Núñez').replace('linkedin.com/in/jane', 'linkedin.com/in/maría'), encoding='utf-8')
    assert runner.invoke(app, ['build', str(package), '--templates', str(TEMPLATES)]).exit_code == 0
    report = check(package)
    assert report.is_valid, report.issues
    assert_issue(report, 'url_ascii', 'warning')
    assert not any(i.rule == 'ats_homoglyph' for i in report.issues)


@pytest.mark.parametrize('suffix', ['pdf', 'docx'])
def test_file_size_limit(package, suffix):
    with (package / f'draft.{suffix}').open('ab') as file:
        file.write(b' ' * ats.MAX_FILE_BYTES)
    assert_issue(check(package), 'file_size')


def test_filename_ascii_without_spaces(package):
    for suffix in ('md', 'pdf', 'docx'):
        (package / f'draft.{suffix}').rename(package / f'mí cv.{suffix}')
    report = ATSValidator().validate_package(package / 'mí cv.md')
    assert_issue(report, 'filename')


def test_missing_artifacts_and_invalid_draft_are_cli_errors(tmp_path):
    missing = runner.invoke(app, ['ats-check', str(tmp_path)])
    assert missing.exit_code == 1
    assert 'ats_draft' in missing.output
    (tmp_path / 'draft.md').write_text('---\ntitle: Jane\ndoc_type: curriculum\n---\nContent')
    missing = runner.invoke(app, ['ats-check', str(tmp_path)])
    assert missing.exit_code == 1
    assert 'ats_missing_artifact' in missing.output


@pytest.mark.parametrize('failure', ['missing', 'timeout', 'exit'])
def test_pdftotext_is_required_and_failures_are_reported(package, monkeypatch, failure):
    if failure == 'missing':
        monkeypatch.setattr(ats.shutil, 'which', lambda name: None)
    else:
        def fail(*args, **kwargs):
            if failure == 'timeout':
                raise subprocess.TimeoutExpired(args[0], 30)
            raise subprocess.CalledProcessError(1, args[0])
        monkeypatch.setattr(ats.subprocess, 'run', fail)
    assert_issue(check(package), 'pdftotext')


def test_generic_has_no_ats_checks_even_without_artifacts(tmp_path):
    (tmp_path / 'draft.md').write_text('---\ntitle: Report\ndoc_type: generic\n---\nText\u200b')
    report = ATSValidator().validate_package(tmp_path / 'draft.md')
    assert report.is_valid and not report.issues


def test_letter_skips_sections_and_jobs_but_checks_readability(package):
    path = package / 'draft.md'
    text = path.read_text().replace('doc_type: curriculum', 'doc_type: cover_letter')
    text = text[:text.index('## Profile')] + 'Dear team,\n\nI design reliable integration systems for international teams.\n'
    path.write_text(text, encoding='utf-8')
    assert runner.invoke(app, ['build', str(package), '--templates', str(TEMPLATES)]).exit_code == 0
    report = check(package)
    assert report.is_valid, report.issues
    assert not any(i.rule in {'ats_sections', 'ats_job_fields'} for i in report.issues)
    edit_docx(package, lambda doc: setattr(doc.sections[0].header.paragraphs[0], 'text', 'Contact'))
    assert_issue(check(package), 'docx_header_footer')


def test_validate_and_publish_block_ats_failure(package, monkeypatch):
    edit_docx(package, lambda doc: setattr(doc.add_table(rows=1, cols=1).cell(0, 0), 'text', 'Keywords'))
    report = DocumentValidator().validate_package(package / 'draft.md', generate_previews=False)
    assert_issue(report, 'docx_table')
    # Guard the publishing boundary: failure must occur before calling the manager.
    def unexpected(*args, **kwargs):
        pytest.fail('ATS failure reached the release manager')
    monkeypatch.setattr('docforge.publish.manager.ReleaseManager.publish_release', unexpected)
    result = runner.invoke(app, ['publish', str(package)])
    assert result.exit_code == 1
    assert 'ats_docx_table' in result.output


@pytest.mark.parametrize('html_text', [
    '<span hidden>secret keywords</span>',
    '<span style="display: none">secret keywords</span>',
    '<span style="visibility: hidden">secret keywords</span>',
])
def test_hidden_html_is_rejected_before_extraction(package, html_text):
    path = package / 'draft.md'
    path.write_text(path.read_text() + '\n' + html_text, encoding='utf-8')
    assert_issue(check(package), 'hidden_text')


def test_stylized_homoglyph_is_rejected(package):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('Solution', '𝖲olution'), encoding='utf-8')
    assert_issue(check(package), 'homoglyph')


@pytest.mark.parametrize('domain,pages', [('curriculum', 2), ('cover_letter', 1)])
def test_realistic_application_passes_and_tagging_preserves_pages(tmp_path, monkeypatch, domain, pages):
    source = Path(__file__).parent / 'fixtures' / 'applications' / domain / 'draft.md'
    original_bytes = source.read_bytes()
    draft = tmp_path / 'draft.md'
    shutil.copy2(source, draft)
    write_pdf = HTML.write_pdf

    def untagged(self, *args, **kwargs):
        kwargs['pdf_tags'] = False
        return write_pdf(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(HTML, 'write_pdf', untagged)
        result = runner.invoke(app, ['build', str(tmp_path), '--templates', str(TEMPLATES), '--formats', 'pdf'])
        assert result.exit_code == 0, result.output
    assert len(pypdf.PdfReader(tmp_path / 'draft.pdf').pages) == pages
    result = runner.invoke(app, ['build', str(tmp_path), '--templates', str(TEMPLATES)])
    assert result.exit_code == 0, result.output
    report = ATSValidator().validate_package(draft)
    assert report.is_valid, report.issues
    assert report.page_counts['pdf'] == pages
    assert runner.invoke(app, ['ats-check', str(tmp_path)]).exit_code == 0
    assert source.read_bytes() == original_bytes


def test_pdf_hidden_form_inherits_parent_state(package):
    def add(writer):
        page = writer.pages[0]
        form = DecodedStreamObject()
        form.set_data(b'BT /F1 12 Tf (secret) Tj ET')
        form[NameObject('/Type')] = NameObject('/XObject')
        form[NameObject('/Subtype')] = NameObject('/Form')
        form[NameObject('/BBox')] = pypdf.generic.ArrayObject([pypdf.generic.NumberObject(v) for v in (0, 0, 100, 100)])
        resources = page['/Resources']
        resources[NameObject('/XObject')] = writer._add_object(DictionaryObject({
            NameObject('/Secret'): writer._add_object(form),
        }))
        page[NameObject('/Resources')] = writer._add_object(resources)
        stream = DecodedStreamObject()
        stream.set_data(page.get_contents().get_data() + b'\nq 3 Tr /Secret Do Q\n')
        page[NameObject('/Contents')] = writer._add_object(stream)
    edit_pdf(package, add)
    assert_issue(check(package), 'hidden_text')


@pytest.mark.parametrize('date', ['Present', '13/2020 – Present', '2020-13 – Present'])
def test_invalid_employment_dates_are_rejected(package, date):
    path = package / 'draft.md'
    path.write_text(path.read_text().replace('January 2020 – Present', date), encoding='utf-8')
    assert_issue(check(package), 'job_fields' if date == 'Present' else 'date_format')


# False positives found in review


def _review_report(tmp_path, contact_lines, extra="", doc_type="curriculum"):
    from docforge.renderers.base import parse_draft_markdown as parse
    from docforge.renderers.docx_renderer import DocxRenderer as Docx
    from docforge.renderers.pdf_renderer import PdfRenderer as Pdf
    from docforge.validate.ats import ATSValidator as Validator

    templates = builtin_templates()
    draft = tmp_path / "draft.md"
    draft.write_text(
        f"---\ntitle: Ana Ruiz\ndoc_type: {doc_type}\nlanguage: en\ntemplate: modern\ncontact:\n{contact_lines}---\n\n"
        "## Experience\n\n### Acme Corp | Solution Architect\n\nJanuary 2020 – Present\n\n"
        "- Built integration platforms for partners across Europe.\n\n" + extra,
        encoding="utf-8",
    )
    ir = parse(draft)
    assert Docx().render(ir, tmp_path / "draft.docx", templates).success
    assert Pdf().render(ir, tmp_path / "draft.pdf", templates).success
    return Validator().validate_package(draft)


EMAIL_AND_PHONE = "  email: ana@example.com\n  phone: '+34 600 123 456'\n"


def test_cv_without_linkedin_only_warns(tmp_path):
    report = _review_report(tmp_path, EMAIL_AND_PHONE)
    assert report.is_valid is True, report.issues
    assert any(i.rule == "ats_contact" and i.level == "warning" and "linkedin" in i.message for i in report.issues)


def test_cv_without_phone_is_an_error(tmp_path):
    report = _review_report(tmp_path, "  email: ana@example.com\n  linkedin: linkedin.com/in/ana\n")
    assert report.is_valid is False
    assert any(i.rule == "ats_contact" and i.level == "error" and "phone" in i.message for i in report.issues)


def test_cover_letter_without_phone_only_warns(tmp_path):
    report = _review_report(tmp_path, "  email: ana@example.com\n", doc_type="cover_letter")
    assert not any(i.rule == "ats_contact" and i.level == "error" for i in report.issues)


def test_compound_words_broken_at_line_end_keep_coverage(tmp_path):
    compound = " ".join(f"part{i}-whole{i}" for i in range(400))
    report = _review_report(tmp_path, EMAIL_AND_PHONE + "  linkedin: linkedin.com/in/ana\n", compound + "\n")
    assert not any(i.rule == "ats_reading_order" for i in report.issues), report.issues


def test_section_warning_names_the_heading(tmp_path):
    report = _review_report(tmp_path, EMAIL_AND_PHONE + "  linkedin: linkedin.com/in/ana\n", "## Odd Things\n\nSome text.\n")
    assert any(i.rule == "ats_section_name" and "Odd Things" in i.message for i in report.issues)


def test_wrapped_linkedin_url_warns_instead_of_blocking(tmp_path):
    from docforge.models.document import ValidationReport
    from docforge.renderers.base import parse_draft_markdown as parse
    from docforge.validate.ats import ATSValidator as Validator

    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: Ana\ndoc_type: curriculum\ncontact:\n  email: ana@example.com\n  phone: '+34 600 123 456'\n"
        "  linkedin: linkedin.com/in/ana-maria-ruiz-fernandez\n---\n\nBody.\n",
        encoding="utf-8",
    )
    report = ValidationReport(target_path=draft, is_valid=True)
    extracted = "Ana +34 600 123 456 ana@example.com linkedin.com/in/ana-maria-ruiz\nfernandez"
    Validator()._contacts(parse(draft), extracted, ".pdf", report)
    assert report.is_valid is True
    assert [i.rule for i in report.issues] == ["ats_contact_wrapped"]


def test_absent_declared_linkedin_is_still_an_error(tmp_path):
    from docforge.models.document import ValidationReport
    from docforge.renderers.base import parse_draft_markdown as parse
    from docforge.validate.ats import ATSValidator as Validator

    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: Ana\ndoc_type: curriculum\ncontact:\n  email: ana@example.com\n  phone: '+34 600 123 456'\n"
        "  linkedin: linkedin.com/in/ana\n---\n\nBody.\n",
        encoding="utf-8",
    )
    report = ValidationReport(target_path=draft, is_valid=True)
    Validator()._contacts(parse(draft), "Ana +34 600 123 456 ana@example.com", ".pdf", report)
    assert report.is_valid is False
