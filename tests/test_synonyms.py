"""Phrase synonyms apply to matching, never to evidence approval."""

import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.functions import match_requirements
from docforge.models.document import ValidationReport
from docforge.renderers.base import parse_draft_markdown
from docforge.synonyms import load_synonyms
from docforge.validate.evidence import EvidenceChecker

runner = CliRunner()


@pytest.fixture
def project(tmp_path, monkeypatch):
    directory = tmp_path / 'workspace' / 'curriculum' / 'acme'
    directory.mkdir(parents=True)
    (tmp_path / 'resources' / 'curriculum').mkdir(parents=True)
    (tmp_path / 'resources' / 'curriculum' / 'profile.md').write_text('## Skills\n\nPython.\n')
    monkeypatch.chdir(tmp_path)
    return tmp_path, directory


def set_text(project, cv, requirement, profile='## Skills\n\nPython.\n'):
    root, directory = project
    (directory / 'draft.md').write_text('---\ntitle: Jane Doe\ndoc_type: curriculum\nlanguage: en\n---\n\n' + cv)
    (directory / 'offer.md').write_text('## Requirements\n\n- ' + requirement + '\n')
    (root / 'resources' / 'curriculum' / 'profile.md').write_text(profile)
    return match_requirements(root, 'acme')[0][0]


@pytest.mark.parametrize('cv,requirement', [
    ('CI/CD.', 'continuous integration required'),
    ('continuous integration.', 'CI/CD required'),
    ('microservices.', 'microservicios required'),
    ('arquitectura de soluciones.', 'solution architecture required'),
    ('AzureDevOps.', 'Azure DevOps required'),
])
def test_equivalence_translation_and_multiword_phrases(project, cv, requirement):
    item = set_text(project, cv, requirement)
    assert item.group == 'covered'
    assert item.synonyms
    output = runner.invoke(app, ['match', 'acme'])
    assert output.exit_code == 0, output.output
    assert 'Matched synonym:' in output.output


def test_profile_only_equivalence(project):
    item = set_text(project, 'Python.', 'continuous delivery required', '## Skills\n\nCI/CD.\n')
    assert item.group == 'profile' and item.synonyms


def test_project_groups_extend_builtin_equivalences_transitively(project):
    root, _ = project
    (root / 'resources' / 'synonyms.yaml').write_text(yaml.safe_dump({'groups': [['CI/CD', 'automated delivery']]}))
    item = set_text(project, 'Automated delivery.', 'continuous integration required')
    assert item.group == 'covered'
    assert 'Automated delivery ↔ continuous integration' in item.synonyms


def test_exact_match_does_not_claim_synonym_usage(project):
    item = set_text(project, 'continuous integration.', 'continuous integration required')
    assert item.group == 'covered' and item.synonyms == ()


def test_synonyms_do_not_cover_other_missing_skills_or_quantities(project):
    assert set_text(project, 'CI/CD.', 'continuous integration and leadership required').group == 'absent'
    assert set_text(project, 'CI/CD for 2 years.', '5 years continuous integration required').group == 'absent'


def test_no_substring_matching_or_negated_synonym_support(project):
    assert set_text(project, 'microservicesplus.', 'microservicios required').group == 'absent'
    assert set_text(project, 'No CI/CD experience.', 'continuous integration required').group == 'absent'


@pytest.mark.parametrize('section', ['Limits', 'Por confirmar'])
def test_excluded_sections_never_back_equivalent_claims(project, section):
    item = set_text(project, 'Python.', 'continuous integration required', f'## {section}\n\nCI/CD.\n')
    assert item.group == 'absent'
    assert item.forbidden == (section == 'Limits')


@pytest.mark.parametrize('contents', [
    'groups: not-a-list', 'groups: [[one]]', 'groups: [[one, 2]]',
    'groups: [[one, ""]]', 'unknown: true', 'groups: [', 'null',
])
def test_invalid_project_yaml_is_a_clear_cli_error(project, contents):
    root, _ = project
    set_text(project, 'Python.', 'Python required')
    (root / 'resources' / 'synonyms.yaml').write_text(contents)
    result = runner.invoke(app, ['match', 'acme'])
    assert result.exit_code == 1
    assert 'synonyms' in result.output and 'synonyms.yaml' in result.output
    assert 'Traceback' not in result.output


def test_project_equivalences_do_not_change_evidence_gate(project):
    root, directory = project
    (root / 'resources' / 'synonyms.yaml').write_text('groups:\n  - [AWS, Azure]\n')
    item = set_text(project, 'Azure.', 'AWS required', '## Skills\n\nAzure.\n')
    assert item.group == 'covered'
    path = directory / 'draft.md'
    path.write_text(path.read_text().replace('Azure.', 'AWS runs reliably.'))
    report = ValidationReport(target_path=path, is_valid=True)
    EvidenceChecker().check(parse_draft_markdown(path, root=root), root, report)
    assert any(issue.rule == 'evidence_name' and 'AWS' in issue.details['items'] for issue in report.issues)


def test_project_alias_cannot_turn_a_denial_into_positive_coverage(project):
    root, _ = project
    (root / 'resources' / 'synonyms.yaml').write_text('groups:\n  - [CI/CD, no prior experience]\n')
    item = set_text(project, 'No prior experience.', 'CI/CD required')
    assert item.group == 'absent'


def test_project_alias_cannot_manufacture_a_supporting_quantity(project):
    root, _ = project
    (root / 'resources' / 'synonyms.yaml').write_text('groups:\n  - [5 years, 10 years]\n')
    item = set_text(project, 'Python for 10 years.', 'Python for 5 years required')
    assert item.group == 'absent'
