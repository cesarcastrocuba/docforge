"""Every architecture type says which standards it follows (`<!-- standards -->`)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from docforge.longdoc.validator import LongDocValidator
from docforge.packs.architecture.checks import check_standards_stated
from docforge.packs.architecture.standards import STANDARDS_MARKER, expand_standards
from docforge.profiles import load_profiles
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

PACK = Path(__file__).resolve().parents[1] / "src" / "docforge" / "packs" / "architecture"
TYPES = sorted(path.stem for path in (PACK / "profiles").glob("*.yaml"))


def test_every_architecture_profile_declares_its_standards():
    profiles = load_profiles()
    missing = [name for name in TYPES if not profiles[name].standards]
    assert missing == []
    assert [item.name for item in profiles["sad"].standards][:2] == ["arc42 9.1", "C4 model"]
    assert profiles["arch-review"].standards[0].name.startswith("SEI Architecture Tradeoff Analysis Method")


@pytest.mark.parametrize("doc_type", TYPES)
def test_every_scaffold_states_its_standards(doc_type):
    assert STANDARDS_MARKER in (PACK / "scaffolds" / f"{doc_type}.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "language, expected",
    [
        ("en", "This document follows [arc42 9.1](https://arc42.org), [C4 model](https://c4model.com) and "
               "ISO/IEC/IEEE 42010:2022 (viewpoints annex). It is aligned with their structure and "
               "vocabulary; it is not a certification of conformance."),
        ("es", "Este documento sigue [arc42 9.1](https://arc42.org), [C4 model](https://c4model.com) y "
               "ISO/IEC/IEEE 42010:2022 (viewpoints annex). Se alinea con su estructura y su "
               "vocabulario; no es una certificación de conformidad."),
    ],
)
def test_the_marker_names_the_standards_and_says_it_is_not_a_certification(language, expected):
    frontmatter = SimpleNamespace(doc_type="sad", language=language)
    text = expand_standards(markdown=f"Intro.\n\n{STANDARDS_MARKER}\n", frontmatter=frontmatter, draft_path=Path("draft.md"))
    assert text == f"Intro.\n\n{expected}\n"


def test_a_single_standard_reads_as_one_name():
    frontmatter = SimpleNamespace(doc_type="adr", language="en")
    text = expand_standards(markdown=STANDARDS_MARKER, frontmatter=frontmatter, draft_path=Path("draft.md"))
    assert text.startswith("This document follows [MADR 4.0.0](https://adr.github.io/madr/). ")


def test_a_scaffold_validates_without_the_warning_and_a_draft_without_the_marker_gets_it(tmp_path):
    (tmp_path / "resources").mkdir()
    draft = create_document_scaffold(tmp_path, "order-intake", doc_type="lld", language="en")[0]
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    assert "standards_not_stated" not in {issue.rule for issue in report.issues}

    draft.write_text(draft.read_text(encoding="utf-8").replace(STANDARDS_MARKER, ""), encoding="utf-8")
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = SimpleNamespace(issues=[])
    check_standards_stated(ir, tmp_path, report)
    assert [issue.rule for issue in report.issues] == ["standards_not_stated"]
    assert "IEEE Std 1016-2009" in report.issues[0].message
