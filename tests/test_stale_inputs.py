"""Additional render inputs are tracked without changing rendered documents."""

import json
import shutil
from pathlib import Path

import pytest
import yaml
from docx import Document
from pptx import Presentation
from typer.testing import CliRunner
from PIL import Image

from docforge.build_state import artifact_problems, record_build
from docforge.cli import app
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

TEMPLATES = builtin_templates()
runner = CliRunner()


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / 'project'
    root.mkdir()
    shutil.copytree(TEMPLATES, root / 'templates')
    (root / 'profiles').mkdir()
    directory = root / 'workspace' / 'generic' / 'sample'
    directory.mkdir(parents=True)
    draft = directory / 'draft.md'
    draft.write_text('---\ntitle: Example report\ndoc_type: generic\n---\n\n## Report\n\n'
                     'A fictional report with enough content to validate the rendered document.\n\n![Logo](logo.png)\n')
    Image.new('RGB', (40, 40), 'navy').save(directory / 'logo.png')
    monkeypatch.chdir(root)
    return root, draft


def build(draft, formats='docx,pdf'):
    result = runner.invoke(app, ['build', str(draft), '-f', formats])
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize('change', ['modify', 'delete'])
def test_local_image_changed_or_deleted_marks_every_format_stale(project, change):
    root, draft = project
    build(draft, 'docx,pdf,txt')
    record = json.loads((draft.parent / '.build.json').read_text())
    reference = 'workspace/generic/sample/logo.png'
    for fmt in ('docx', 'pdf', 'txt'):
        assert record['draft'][fmt]['input_sha256'][reference]
        assert all(not Path(path).is_absolute() for path in record['draft'][fmt]['input_sha256'])
    image = draft.with_name('logo.png')
    if change == 'modify':
        Image.new('RGB', (40, 40), 'red').save(image)
    else:
        image.unlink()
    problems = artifact_problems(draft, draft.parent, root=root, formats=('docx', 'pdf', 'txt'))
    assert len(problems) == 3
    assert all(p['rule'] == 'stale_artifact' and reference in p['message'] for p in problems)
    assert all(('changed' if change == 'modify' else 'disappeared') in p['message'] for p in problems)


@pytest.mark.parametrize('base', ['base_docx', 'base_pptx'])
def test_base_templates_are_tracked(project, base):
    root, draft = project
    path = root / ('base.docx' if base == 'base_docx' else 'base.pptx')
    (Document() if base == 'base_docx' else Presentation()).save(path)
    profile = root / 'profiles' / 'generic.yaml'
    profile.write_text(yaml.safe_dump({base: path.name}))
    build(draft)
    path.write_bytes(path.read_bytes() + b'changed')
    problems = artifact_problems(draft, draft.parent, root=root)
    assert len(problems) == 2
    assert all(path.name in p['message'] and 'changed' in p['message'] for p in problems)


@pytest.mark.parametrize('change', ['modify', 'delete', 'create'])
def test_project_profile_changes_are_tracked(project, change):
    root, draft = project
    path = root / 'profiles' / 'generic.yaml'
    if change != 'create':
        path.write_text('docx:\n  margin_inches: 0.6\n')
    build(draft)
    if change == 'delete':
        path.unlink()
    else:
        path.write_text('docx:\n  margin_inches: 0.7\n')
    problems = artifact_problems(draft, draft.parent, root=root)
    assert len(problems) == 2
    assert all('profiles/generic.yaml' in p['message'] for p in problems)


def test_old_build_records_without_input_fields_remain_current(project):
    root, draft = project
    build(draft)
    path = draft.with_name('.build.json')
    record = json.loads(path.read_text())
    for entry in record['draft'].values():
        entry.pop('input_sha256')
    path.write_text(json.dumps(record))
    draft.with_name('logo.png').unlink()
    assert artifact_problems(draft, draft.parent, root=root) == []


def test_status_validate_publish_report_stale_inputs(project):
    root, draft = project
    build(draft)
    Image.new('RGB', (40, 40), 'red').save(draft.with_name('logo.png'))
    result = runner.invoke(app, ['status'])
    assert result.exit_code == 0 and 'stale' in result.output
    report = DocumentValidator().validate_package(draft, root=root, generate_previews=False)
    assert not report.is_valid
    assert any(i.rule == 'stale_artifact' and 'logo.png' in i.message for i in report.issues)
    result = runner.invoke(app, ['publish', str(draft)])
    assert result.exit_code == 1 and 'stale_artifact' in result.output
    assert not (root / 'published').exists()


def test_release_checks_inputs_after_both_builds(project, monkeypatch):
    from docforge import api
    from test_functions import draft as application_draft

    root, _ = project
    cv = application_draft(root)
    application_draft(root, 'cover_letter', body='Dear team,\n\nI design reliable systems with partners and delivery teams across Europe.\n')
    Image.new('RGB', (40, 40), 'navy').save(cv.with_name('logo.png'))
    cv.write_text(cv.read_text() + '\n![Logo](logo.png)\n')
    build = api.build

    def compile_then_change(draft_file, *args, **kwargs):
        result = build(draft_file, *args, **kwargs)
        if draft_file == cv:
            Image.new('RGB', (40, 40), 'red').save(cv.with_name('logo.png'))
        return result

    monkeypatch.setattr(api, 'build', compile_then_change)
    result = runner.invoke(app, ['release', 'acme'])
    assert result.exit_code == 1 and 'stale_artifact' in result.output
    assert not (root / 'published').exists()
