"""Phase 6 integration tests. All application and profile data is fictional."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml
from docx import Document
from typer.testing import CliRunner

from docforge.cli import app
from docforge.functions import match_requirements
from docforge.publish.manager import ReleaseManager
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.validate.ats import ATSValidator
from docforge.validate.checker import DocumentValidator
from docforge.validate.language import check_language
from docforge.models.document import ValidationReport

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = builtin_templates()
runner = CliRunner()
BODY = '''## Profile

I design reliable applications for partners and I work with the teams that build them.

## Experience

### Acme Corp | Solution Architect

January 2020 – Present

- Delivered 20 APIs with Python for Acme Corp.
- Reviewed designs with the teams and maintained the systems for our partners.

## Education

Computer Science, Example University, 2015–2019.
'''
FM = dict(title='Jane Doe', doc_type='curriculum', language='en', template='modern',
          contact=dict(email='jane@example.com', phone='+34 600 123 456', linkedin='linkedin.com/in/jane'))
PROFILE = '''## Contact

Jane Doe, jane@example.com, +34 600 123 456, linkedin.com/in/jane

## Experience

Acme Corp | Solution Architect | January 2020 – Present
Delivered 20 APIs with Python for Acme Corp.
Reviewed designs with the teams and maintained the systems for our partners.

## Education

Computer Science, Example University, 2015–2019.

## Skills

Python and Kubernetes.

## Limits

No EDI experience.

## Por confirmar

Terraform and 99% availability.
'''


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / 'project'
    root.mkdir()
    shutil.copytree(TEMPLATES, root / 'templates')
    (root / 'resources' / 'curriculum').mkdir(parents=True)
    (root / 'resources' / 'curriculum' / 'profile.md').write_text(PROFILE, encoding='utf-8')
    (root / 'workspace').mkdir()
    (root / 'published').mkdir()
    monkeypatch.chdir(root)
    return root


def draft(root, domain='curriculum', body=BODY, **overrides):
    path = root / 'workspace' / domain / 'acme' / 'draft.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    fm = {**FM, 'doc_type': domain, **overrides}
    path.write_text('---\n' + yaml.safe_dump(fm, allow_unicode=True) + '---\n\n' + body, encoding='utf-8')
    return path


def invoke(*args):
    return runner.invoke(app, [str(a) for a in args])


def published(root, domain='curriculum', version='v1', body='old text\n'):
    directory = root / 'published' / domain / 'acme' / version
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'draft.md').write_text(body, encoding='utf-8')
    return directory


def test_match_three_groups_limits_unconfirmed_and_requirement_lines(project):
    cv = draft(project)
    offer = cv.with_name('offer.md')
    offer.write_text('''# Offer

## Requirements

- Python experience required
- Kubernetes required
- EDI required
- Terraform required
SQL knowledge required
Experience with Azure
''')
    result = invoke('match', 'acme')
    assert result.exit_code == 0, result.output
    items, exists = match_requirements(project, 'acme')
    assert exists
    assert {item.terms[0]: item.group for item in items} == {
        'Python': 'covered', 'Kubernetes': 'profile', 'EDI': 'absent',
        'Terraform': 'absent', 'SQL': 'absent', 'Azure': 'absent'}
    assert next(item for item in items if 'EDI' in item.terms).forbidden
    assert 'NOT CLAIMABLE' in result.output
    assert 'Covered by CV' in result.output
    assert 'Supported by profile' in result.output
    assert '%' not in result.output


def test_match_uses_sibling_offer_and_missing_profile_still_exits_zero(project):
    draft(project)
    letter = draft(project, 'cover_letter')
    letter.with_name('offer.md').write_text('- Python required\n')
    (project / 'resources' / 'curriculum' / 'profile.md').unlink()
    result = invoke('match', 'acme')
    assert result.exit_code == 0, result.output
    assert 'Profile not found' in result.output
    assert 'Python' in result.output


def test_match_does_not_treat_negated_cv_as_coverage(project):
    cv = draft(project, body='I have no direct Azure experience.\n')
    cv.with_name('offer.md').write_text('- Azure required\n')
    items, _ = match_requirements(project, 'acme')
    assert items[0].group == 'absent'


@pytest.mark.parametrize('missing', ['cv', 'offer'])
def test_match_missing_input_is_clear_error(project, missing):
    if missing == 'offer':
        draft(project)
    result = invoke('match', 'acme')
    assert result.exit_code == 1
    assert ('CV not found' if missing == 'cv' else 'Offer not found') in result.output


def test_track_appends_history_and_status_shows_latest(project):
    draft(project)
    published(project, version='v6')
    published(project, 'cover_letter', 'v7')
    assert invoke('track', 'acme', '--sent', 'v6', '--to', 'Acme', '--status', 'sent', '--date', '2026-10-01').exit_code == 0
    result = invoke('track', 'acme', '--sent', 'v7', '--to', 'Recruiter', '--status', 'interview', '--notes', 'Call agreed')
    assert result.exit_code == 0, result.output
    path = project / 'published' / 'applications.yaml'
    data = yaml.safe_load(path.read_text())
    assert len(data['acme']) == 2
    assert data['acme'][0]['date'] == '2026-10-01'
    assert data['acme'][1] == dict(sent='v7', date=date.today().isoformat(), to='Recruiter', status='interview', notes='Call agreed')
    before = path.read_bytes()
    assert 'Call agreed' in invoke('track', 'acme').output
    assert path.read_bytes() == before
    result = invoke('status')
    assert result.exit_code == 0, result.output
    assert 'v7' in result.output and 'interview' in result.output


@pytest.mark.parametrize('arguments,expected', [
    (['--sent', 'v99', '--to', 'Acme', '--status', 'sent'], 'not found'),
    (['--sent', 'v1', '--to', 'Acme', '--status', 'sent', '--date', '2026-02-30'], 'Invalid date'),
    (['--sent', 'v1', '--to', 'Acme', '--status', 'sent', '--date', '20260101'], 'Invalid date'),
    (['--sent', 'v1'], 'requires --sent'),
    (['--sent', '../v1', '--to', 'Acme', '--status', 'sent'], 'Invalid version'),
])
def test_track_rejects_invalid_input_without_history_write(project, arguments, expected):
    published(project)
    result = invoke('track', 'acme', *arguments)
    assert result.exit_code == 1
    assert expected in result.output
    assert not (project / 'published' / 'applications.yaml').exists()


def test_track_preserves_other_slugs_and_rejects_corrupt_history(project):
    published(project)
    path = project / 'published' / 'applications.yaml'
    data = {'other': [dict(sent='v1', date='2026-01-01', to='Other', status='sent')]}
    path.write_text(yaml.safe_dump(data))
    assert invoke('track', 'acme', '--sent', 'v1', '--to', 'Acme', '--status', 'sent').exit_code == 0
    assert yaml.safe_load(path.read_text())['other'] == data['other']
    path.write_text('not: [valid')
    result = invoke('track', 'acme', '--sent', 'v1', '--to', 'Acme', '--status', 'sent')
    assert result.exit_code == 1
    assert path.read_text() == 'not: [valid'


def test_track_empty_history_does_not_write(project):
    assert 'No history recorded' in invoke('track', 'acme').output
    assert not (project / 'published' / 'applications.yaml').exists()


def test_diff_both_domains_and_domain_filter_are_read_only(project):
    for domain in ('curriculum', 'cover_letter'):
        published(project, domain, 'v5', 'old text\n')
        published(project, domain, 'v6', 'new text\n')
    before = {p: p.read_bytes() for p in (project / 'published').rglob('*') if p.is_file()}
    result = invoke('diff', 'acme', 'v5', 'v6')
    assert result.exit_code == 0, result.output
    assert 'curriculum/acme/v5/draft.md' in result.output
    assert 'cover_letter/acme/v6/draft.md' in result.output
    assert '-old text' in result.output and '+new text' in result.output
    result = invoke('diff', 'acme', 'v5', 'v6', '--domain', 'curriculum')
    assert result.exit_code == 0 and 'cover_letter' not in result.output
    assert {p: p.read_bytes() for p in before} == before


def test_diff_missing_version_and_invalid_domain(project):
    published(project, version='v5')
    result = invoke('diff', 'acme', 'v5', 'v6')
    assert result.exit_code == 1 and 'Published draft not found' in result.output
    assert invoke('diff', 'acme', 'v5', 'v5', '--domain', '../private').exit_code == 1


def test_txt_plain_export_and_build_record(project):
    path = draft(project, body=BODY + '\nRead **carefully**, *then* use `Python` and [our site](https://example.com).\n')
    result = invoke('build', path.parent, '-f', 'docx,pdf,txt')
    assert result.exit_code == 0, result.output
    text = path.with_suffix('.txt').read_text()
    assert 'Jane Doe' in text and 'Experience' in text and '• Delivered 20 APIs' in text
    assert 'Read carefully' in text and 'our site' in text
    assert not any(marker in text for marker in ('##', '**', '`', '[our site]', '<p>', 'doc_type:'))
    record = json.loads((path.parent / '.build.json').read_text())
    assert 'txt' in record['draft'] and record['draft']['txt']['artifact_sha256']
    release = ReleaseManager(project).publish_release(path)
    assert (release / 'Jane_Doe_CV.txt').read_text() == text
    assert 'Jane_Doe_CV.txt' in json.loads((release / 'release.json').read_text())['files']


@pytest.mark.parametrize('stale', ['draft', 'artifact', 'record'])
def test_stale_txt_is_never_published(project, stale):
    path = draft(project)
    assert invoke('build', path.parent, '-f', 'docx,pdf,txt').exit_code == 0
    if stale == 'draft':
        path.write_text(path.read_text() + '\nAdditional details.\n')
        assert invoke('build', path.parent).exit_code == 0
    elif stale == 'artifact':
        path.with_suffix('.txt').write_text('manual changes')
    else:
        record = json.loads((path.parent / '.build.json').read_text())
        del record['draft']['txt']
        (path.parent / '.build.json').write_text(json.dumps(record))
    release = ReleaseManager(project).publish_release(path)
    assert not [p for p in release.glob('*.txt') if p.name != 'SHA256SUMS.txt']


def test_default_build_does_not_add_txt(project):
    path = draft(project)
    assert invoke('build', path.parent).exit_code == 0
    assert not path.with_suffix('.txt').exists()


def test_release_copies_only_fresh_optional_txt(project, monkeypatch):
    # Real release builds and gates, with only the irrelevant LibreOffice page check disabled.
    monkeypatch.setattr(DocumentValidator, '_count_docx_pages', lambda *args: 1)
    cv = draft(project)
    letter = draft(project, 'cover_letter', body='Dear team,\n\nI design reliable applications for partners and I work with the teams that build them.\n')
    for path in (cv, letter):
        assert invoke('build', path.parent, '-f', 'docx,pdf,txt').exit_code == 0
    letter.with_suffix('.txt').write_text('old export')
    result = invoke('release', 'acme')
    assert result.exit_code == 0, result.output
    assert (project / 'published' / 'curriculum' / 'acme' / 'v1' / 'Jane_Doe_CV.txt').exists()
    assert not [
        p
        for p in (project / 'published' / 'cover_letter' / 'acme' / 'v1').glob('*.txt')
        if p.name != 'SHA256SUMS.txt'
    ]


def language_report(path):
    ir = parse_draft_markdown(path)
    report = ValidationReport(target_path=path, is_valid=True)
    check_language(ir, report)
    return report


def test_language_mismatch_warns_and_validation_includes_it(project):
    spanish = ('En mi trabajo con los equipos de la empresa, he trabajado para que los sistemas sean fiables y para que todos tengan la información. ' * 4)
    path = draft(project, body=spanish)
    report = language_report(path)
    assert [i.rule for i in report.issues] == ['language_mismatch']
    report = DocumentValidator().validate_package(path, generate_previews=False, root=project)
    assert any(i.rule == 'language_mismatch' and i.level == 'warning' for i in report.issues)


def test_mixed_headings_and_dates_warn(project):
    path = draft(project, body='## Profile\n\nText.\n\n## Experiencia\n\nJanuary 2020 – Enero 2021\n')
    report = language_report(path)
    assert {i.rule for i in report.issues} == {'language_headings', 'language_dates'}
    assert report.is_valid and all(i.level == 'warning' for i in report.issues)


@pytest.mark.parametrize('language,body', [
    ('en', BODY), ('es', '## Perfil\n\nTrabajo con el equipo para mejorar los sistemas y la calidad.\n\n## Experiencia\n\nEnero 2020 – Abril 2021\n'),
    ('en', 'Azure AWS APIs SQL Python'),
])
def test_coherent_and_short_text_does_not_warn(project, language, body):
    assert language_report(draft(project, body=body, language=language)).issues == []


def test_generic_skips_language_checks(project):
    path = draft(project, body='## Profile\n\n## Experiencia\n\nJanuary 2020 Enero 2021', doc_type='generic')
    assert language_report(path).issues == []


def test_docx_themes_have_same_text_and_pass_ats(project):
    path = draft(project)
    texts, appearances = [], []
    for template in sorted((project / 'templates' / 'curriculum').glob('*.html')):
        path = draft(project, template=template.stem)
        result = invoke('build', path.parent)
        assert result.exit_code == 0, result.output
        report = ATSValidator().validate_package(path)
        assert report.is_valid, report.issues
        doc = Document(path.with_suffix('.docx'))
        texts.append('\n'.join(p.text for p in doc.paragraphs))
        title, body = doc.paragraphs[0].runs[0], next(p for p in doc.paragraphs if p.text.startswith('I design')).runs[0]
        appearances.append((title.font.name, title.font.size.pt, str(title.font.color.rgb), body.font.size.pt))
        assert not doc.tables
        assert any(p.style.name == 'Heading 1' for p in doc.paragraphs)
        assert any(p.style.name == 'List Bullet' for p in doc.paragraphs)
        original = path.with_suffix('.docx').read_bytes()
        ir = parse_draft_markdown(path)
        result = DocxRenderer().render(ir, path.with_suffix('.docx'), project / 'templates')
        assert result.success and path.with_suffix('.docx').read_bytes() == original
    assert len(set(texts)) == 1
    assert len(set(appearances)) == len(appearances) == 2


def test_letter_template_passes_ats(project):
    path = draft(project, 'cover_letter', body='Dear team,\n\nI design reliable applications for partners and I work with the teams that build them.\n')
    assert invoke('build', path.parent).exit_code == 0
    assert ATSValidator().validate_package(path).is_valid


def test_prep_quotes_supported_claims_excludes_unconfirmed_and_never_overwrites(project):
    path = draft(project, body=BODY + '\n- Maintained 99% availability with Terraform.\n')
    result = invoke('prep', 'acme')
    assert result.exit_code == 0, result.output
    output = path.with_name('interview-prep.md')
    text = output.read_text()
    assert 'Delivered 20 APIs with Python for Acme Corp.' in text
    assert 'Profile line ' in text and 'Possible question:' in text
    assert 'No supporting profile line found' in text
    assert 'Por confirmar' not in text
    original = output.read_bytes()
    result = invoke('prep', 'acme')
    assert result.exit_code == 1 and '--force' in result.output
    assert output.read_bytes() == original
    assert invoke('prep', 'acme', '--force').exit_code == 0
    assert output.read_bytes() == original


@pytest.mark.parametrize('command,extra', [('match', []), ('track', []), ('diff', ['v1', 'v2']), ('prep', [])])
def test_new_commands_reject_path_traversal(project, command, extra):
    result = invoke(command, '../escape', *extra)
    assert result.exit_code == 1
    assert 'Invalid offer slug' in result.output


def test_workspace_txt_ignored_but_offer_remains_trackable():
    ignored = (REPO_ROOT / '.gitignore').read_text()
    assert 'workspace/**/*.txt' in ignored.splitlines()
    assert 'workspace/**/*.md' not in ignored.splitlines()


def test_match_compound_requirement_needs_all_skills(project):
    cv = draft(project)
    cv.with_name('offer.md').write_text('- Python and leadership required\n')
    items, _ = match_requirements(project, 'acme')
    assert items[0].group == 'absent'
    assert items[0].terms == ('Python',)


def test_match_unreadable_profile_reports_warning_without_failure(project):
    cv = draft(project)
    cv.with_name('offer.md').write_text('- Python required\n')
    (project / 'resources' / 'curriculum' / 'profile.md').write_bytes(b'\xff\xfe')
    result = invoke('match', 'acme')
    assert result.exit_code == 0, result.output
    assert 'unreadable' in result.output


def test_prep_includes_sentence_initial_proper_name(project):
    path = draft(project, body='Acme supported the migration.\n')
    (project / 'resources' / 'curriculum' / 'profile.md').write_text('## Experience\n\nAcme supported the migration.\n')
    result = invoke('prep', 'acme')
    assert result.exit_code == 0, result.output
    text = path.with_name('interview-prep.md').read_text()
    assert '> Acme supported the migration.' in text
    assert 'Profile line 3: Acme supported the migration.' in text


def test_diff_without_final_newline_stays_unified(project):
    published(project, version='v1', body='old')
    published(project, version='v2', body='new')
    result = invoke('diff', 'acme', 'v1', 'v2')
    assert result.exit_code == 0, result.output
    assert '-old\n' in result.output and '+new\n' in result.output
    assert 'No newline at end of file' in result.output


def test_ordinary_words_in_limits_prose_do_not_block_a_requirement(project):
    profile = project / 'resources' / 'curriculum' / 'profile.md'
    profile.write_text(PROFILE.replace(
        'No EDI experience.',
        'Experience with Mainframe: documentation of batch jobs was read-only.\n\n'
        'Reviewed documentation for the design teams.',
    ) + '', encoding='utf-8')
    text = profile.read_text(encoding='utf-8').replace(
        '## Limits', 'Wrote documentation for partners.\n\n## Limits', 1)
    profile.write_text(text, encoding='utf-8')
    draft(project).with_name('offer.md').write_text(
        '## Requirements\n\n- Python documentation\n- Mainframe experience required\n', encoding='utf-8')
    items, _ = match_requirements(project, 'acme')
    by_text = {item.text: item for item in items}
    assert not by_text['Python documentation'].forbidden
    assert by_text['Python documentation'].group == 'profile'
    assert by_text['Mainframe experience required'].forbidden


def test_executive_docx_uses_a_font_available_in_word(project):
    path = draft(project, template='executive')
    output = path.with_name('draft.docx')
    assert DocxRenderer().render(parse_draft_markdown(path), output, TEMPLATES).success
    fonts = {run.font.name for paragraph in Document(str(output)).paragraphs for run in paragraph.runs}
    assert fonts == {'Arial'}


def test_executive_docx_uses_the_pdf_colours(project):
    path = draft(project, template='executive')
    output = path.with_name('draft.docx')
    assert DocxRenderer().render(parse_draft_markdown(path), output, TEMPLATES).success
    colours = {
        str(run.font.color.rgb)
        for paragraph in Document(str(output)).paragraphs
        for run in paragraph.runs
        if run.font.color is not None and run.font.color.type is not None
    }
    assert '25473A' not in colours
    assert '1D2A2C' in colours  # executive.html's heading colour, now the Handbook heading
