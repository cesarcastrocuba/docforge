"""Evidence for sentence-initial names, with local dictionary and safe fallbacks."""

from contextlib import contextmanager
from pathlib import Path

import pytest

from docforge.models.document import ValidationReport
from docforge.renderers.base import parse_draft_markdown
from docforge.validate import dictionary, evidence
from docforge.validate.evidence import EvidenceChecker


@pytest.fixture
def project(tmp_path):
    (tmp_path / 'resources' / 'curriculum').mkdir(parents=True)
    (tmp_path / 'resources' / 'curriculum' / 'profile.md').write_text('## Skills\n\nPython and Northwind.\n')
    return tmp_path


def report(root, body, language='en'):
    path = root / 'workspace' / 'curriculum' / 'example' / 'draft.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'---\ntitle: Jane Doe\ndoc_type: curriculum\nlanguage: {language}\n---\n\n{body}\n')
    ir = parse_draft_markdown(path, root=root)
    result = ValidationReport(target_path=path, is_valid=True)
    EvidenceChecker().check(ir, root, result)
    return result


@pytest.fixture
def known_dictionary(monkeypatch):
    @contextmanager
    def common(language):
        known = {'delivered', 'designing', 'reliable', 'entregamos', 'disenamos', 'mejoramos', 'oracle'}
        yield lambda word: evidence.fold(word) in known
    monkeypatch.setattr(evidence, 'common_words', common)


@pytest.mark.parametrize('language,body,name', [
    ('en', 'Kubernetes runs reliably.', 'Kubernetes'),
    ('es', 'Fabrikam fue utilizado.', 'Fabrikam'),
])
def test_unknown_initial_name_is_an_error_with_dictionary(project, known_dictionary, language, body, name):
    result = report(project, body, language)
    assert any(i.rule == 'evidence_name' and name in i.details['items'] for i in result.issues)


@pytest.mark.parametrize('language,body', [('en', 'Delivered reliable systems.'), ('es', 'Entregamos sistemas fiables.')])
def test_common_word_at_start_is_not_a_name(project, known_dictionary, language, body):
    result = report(project, body, language)
    assert not [i for i in result.issues if i.level == 'error']


def test_supported_name_at_start_is_not_flagged(project, known_dictionary):
    assert not [i for i in report(project, 'Northwind delivered reliable systems.').issues if i.level == 'error']


def test_initial_word_capitalized_elsewhere_is_checked_even_if_common(project, known_dictionary):
    result = report(project, 'Oracle runs reliably.\n\nI worked with Oracle.')
    assert any(i.rule == 'evidence_name' and 'Oracle' in i.details['items'] for i in result.issues)


def test_missing_dictionary_warns_for_new_initial_checks(project, monkeypatch):
    @contextmanager
    def missing(language):
        yield None
    monkeypatch.setattr(evidence, 'common_words', missing)
    result = report(project, 'Kubernetes runs reliably.', 'es')
    assert not [i for i in result.issues if i.level == 'error']
    assert {'evidence_dictionary_unavailable', 'evidence_initial_name'} <= {i.rule for i in result.issues}


def test_missing_dictionary_does_not_weaken_existing_technical_checks(project, monkeypatch):
    @contextmanager
    def missing(language):
        yield None
    monkeypatch.setattr(evidence, 'common_words', missing)
    assert any(i.rule == 'evidence_name' and i.level == 'error' for i in report(project, 'AWS runs reliably.').issues)


def test_local_spanish_dictionary_and_library(tmp_path, monkeypatch, project):
    if dictionary._library() is None:
        pytest.skip('System Hunspell library is unavailable')
    (tmp_path / 'es_ES.aff').write_text('SET UTF-8\n')
    (tmp_path / 'es_ES.dic').write_text('2\nentregamos\nmejoramos\n')
    monkeypatch.setattr(dictionary, 'DICTIONARY_DIRS', (tmp_path,))
    with dictionary.common_words('es') as common:
        assert common is not None
        assert common('Entregamos')
        assert not common('Oracle')
    result = report(project, 'Oracle fue utilizado.', 'es')
    assert any(i.rule == 'evidence_name' and 'Oracle' in i.details['items'] for i in result.issues)


def test_dictionary_missing_on_disk_has_safe_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(dictionary, 'DICTIONARY_DIRS', (tmp_path,))
    with dictionary.common_words('en') as common:
        assert common is None
