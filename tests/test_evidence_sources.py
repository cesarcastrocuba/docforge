"""Tests for the generic sources registry, citations and claim checks."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml
from docx import Document
from pypdf import PdfReader
from pptx import Presentation
from typer.testing import CliRunner

from docforge import api
from docforge.cli import app
from docforge.deck import parse_deck_slides
from docforge.models.document import ValidationReport
from docforge.renderers.base import markdown_to_html, parse_draft_markdown
from docforge.renderers.pptx_renderer import PptxRenderer
from docforge.sources import (
    apply_document_citations,
    citation_occurrences,
    deck_markdown,
    document_markdown,
    load_registry_for_ir,
)
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = builtin_templates()
runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    (root / "workspace").mkdir()
    (root / "resources").mkdir()
    monkeypatch.chdir(root)
    return root


def write_file(root: Path, relative: str, content: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_sources(root: Path, relative: str, sources: list[dict], retired: list[str] | None = None) -> Path:
    data = {"sources": sources, "retired": retired} if retired is not None else sources
    return write_file(root, relative, yaml.safe_dump(data, sort_keys=False))


def write_draft(
    root: Path,
    body: str,
    doc_type: str = "generic",
    slug: str = "doc",
    language: str = "en",
    sources: str | None = None,
    **extra,
) -> Path:
    folder = root / "workspace" / doc_type / slug
    folder.mkdir(parents=True, exist_ok=True)
    frontmatter = {"title": "Fictional report", "doc_type": doc_type, "language": language}
    if sources:
        frontmatter["sources"] = sources
    frontmatter.update(extra)
    draft = folder / "draft.md"
    draft.write_text(
        "---\n" + yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False) + "---\n\n" + body,
        encoding="utf-8",
    )
    return draft


def source(source_id: str = "gartner", **overrides) -> dict:
    data = {
        "id": source_id,
        "title": "Forecast: Public Cloud Services",
        "publisher": "Gartner",
        "date": "2025-11-19",
        "url": "https://example.com/report",
    }
    data.update(overrides)
    return data


def line_of(draft: Path, needle: str) -> int:
    for index, line in enumerate(draft.read_text(encoding="utf-8").splitlines(), start=1):
        if needle in line:
            return index
    raise AssertionError(f"{needle!r} not found in {draft}")


def issues(project: Path, draft: Path):
    return DocumentValidator().validate_package(draft, generate_previews=False, root=project).issues


def build(project: Path, draft: Path, *formats: str):
    return runner.invoke(app, ["build", str(draft.parent), "-f", ",".join(formats)])


# Registry


def test_registry_loads_draft_project_and_merged_ids(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source("draft-source")])
    write_sources(project, "resources/sources.yaml", [source("project-source")])
    draft = write_draft(project, "Body [@draft-source] [@project-source].\n", sources="sources.yaml")
    ir = parse_draft_markdown(draft, root=project)

    registry = load_registry_for_ir(ir, project)

    assert set(registry.sources) == {"draft-source", "project-source"}
    assert registry.sources["draft-source"].origin == "draft"
    assert registry.sources["project-source"].origin == "project"
    assert registry.draft_ids == {"draft-source"}
    assert registry.project_ids == {"project-source"}


def test_duplicate_source_ids_are_an_error(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source("same")])
    write_sources(project, "resources/sources.yaml", [source("same")])
    draft = write_draft(project, "Body [@same].\n", sources="sources.yaml")

    found = issues(project, draft)

    assert any(issue.rule == "source_duplicate" and issue.level == "error" for issue in found)


def test_retired_ids_from_yaml_and_retired_ids_txt(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source("old")], retired=["old"])
    draft = write_draft(project, "Body [@old].\n", sources="sources.yaml")
    assert any(issue.rule == "citation_retired" for issue in issues(project, draft))

    write_sources(project, "workspace/generic/doc/sources.yaml", [source("old")])
    write_file(project, "workspace/generic/doc/retired-ids.txt", "old\n# comment\n")
    draft = write_draft(project, "Body [@old].\n", sources="sources.yaml")
    assert any(issue.rule == "citation_retired" for issue in issues(project, draft))


# Rendering


def test_citation_syntax_with_locator_and_first_use_numbering(project):
    write_sources(
        project,
        "workspace/generic/doc/sources.yaml",
        [source("a"), source("b")],
    )
    markdown = "First [@b], second [@a, p. 12], again [@b].\n"

    rendered = apply_document_citations(
        markdown,
        load_registry_for_ir(parse_draft_markdown(write_draft(project, markdown, sources="sources.yaml"), root=project), project),
        "en",
    )

    assert "First [1], second [2, p. 12], again [1]." in rendered
    assert "## References" in rendered
    assert "1. Gartner (2025). *Forecast: Public Cloud Services*. https://example.com/report" in rendered


def test_citations_in_code_and_diagrams_are_not_rendered(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source("a")])
    markdown = """Inline `[@a]` stays.

```
[@a]
```

```diagram
[@a]
```

Rendered [@a].
"""
    draft = write_draft(project, markdown, sources="sources.yaml")
    ir = parse_draft_markdown(draft, root=project)

    rendered = document_markdown(ir, project)

    assert "`[@a]`" in rendered
    assert "```\n[@a]\n```" in rendered
    assert "Rendered [1]." in rendered


def test_references_render_in_docx_pdf_html_and_txt_before_annexes(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source()])
    draft = write_draft(
        project,
        "# Findings\n\nCloud spending reached $723 billion [@gartner].\n\n# Annexes\n\nAnnex text.\n",
        sources="sources.yaml",
    )

    assert build(project, draft, "docx", "pdf", "txt").exit_code == 0

    document = Document(str(draft.parent / "draft.docx"))
    texts = [paragraph.text for paragraph in document.paragraphs]
    # The references are a top-level section, like the H1 sections around them.
    assert "References" in texts
    assert any("Gartner (2025). Forecast: Public Cloud Services." in text for text in texts)
    assert texts.index("References") < texts.index("Annexes")

    pdf_text = "".join(page.extract_text() or "" for page in PdfReader(str(draft.parent / "draft.pdf")).pages)
    assert "References" in pdf_text and "Gartner (2025)" in pdf_text
    assert pdf_text.index("References") < pdf_text.index("Annexes")

    html = markdown_to_html(document_markdown(parse_draft_markdown(draft, root=project), project))
    assert "<h1>References</h1>" in html and "Gartner (2025)" in html

    txt = (draft.parent / "draft.txt").read_text(encoding="utf-8")
    assert "References" in txt and "Gartner (2025)" in txt
    assert txt.index("References") < txt.index("Annexes")


def test_references_use_spanish_heading(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source()])
    draft = write_draft(project, "# Hallazgos\n\nDato [@gartner].\n", sources="sources.yaml", language="es")

    assert build(project, draft, "txt").exit_code == 0
    text = (draft.parent / "draft.txt").read_text(encoding="utf-8")
    assert "Referencias" in text and "References" not in text


def test_pptx_citations_become_source_lines(project):
    write_sources(project, "workspace/presentation/deck/sources.yaml", [source()])
    draft = write_draft(
        project,
        """<!-- layout: content -->
# Market
Cloud spending reached $723 billion [@gartner, p. 4].

Note: Explain the figure.

---
<!-- layout: content -->
# Existing source
Manual source stays.

Source: Manual reference
""",
        doc_type="presentation",
        slug="deck",
        sources="sources.yaml",
    )
    ir = parse_draft_markdown(draft, root=project)

    slides = parse_deck_slides(deck_markdown(ir, project))

    assert "[@" not in slides[0].raw_markdown
    assert slides[0].source_citation == "Gartner (2025). *Forecast: Public Cloud Services*. https://example.com/report p. 4"
    assert slides[1].source_citation == "Manual reference"

    result = PptxRenderer().render(ir, draft.parent / "draft.pptx", project / "templates")
    assert result.success, result.error_message
    presentation = Presentation(str(draft.parent / "draft.pptx"))
    assert any("Gartner" in shape.text_frame.text for shape in presentation.slides[0].shapes if shape.has_text_frame)


# Checks


def test_citation_unknown_reports_line(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source()])
    draft = write_draft(project, "Body [@missing].\n", sources="sources.yaml")

    issue = next(issue for issue in issues(project, draft) if issue.rule == "citation_unknown")

    assert issue.level == "error"
    assert issue.details["line"] == line_of(draft, "[@missing]")
    assert "missing" in issue.message


def test_citation_retired_reports_line(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source("old")], retired=["old"])
    draft = write_draft(project, "Body [@old].\n", sources="sources.yaml")

    issue = next(issue for issue in issues(project, draft) if issue.rule == "citation_retired")

    assert issue.level == "error"
    assert issue.details["line"] == line_of(draft, "[@old]")


def test_source_file_missing_reports_file_and_line(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source(file="material/nope.pdf")])
    draft = write_draft(project, "Body [@gartner].\n", sources="sources.yaml")

    issue = next(issue for issue in issues(project, draft) if issue.rule == "source_file_missing")

    assert issue.level == "error"
    assert "sources.yaml" in issue.details["file"]
    assert issue.details["line"] == line_of(project / "workspace/generic/doc/sources.yaml", "file:")


def test_source_unused_warns_only_for_draft_sources(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source("used"), source("unused")])
    write_sources(project, "resources/sources.yaml", [source("project-only")])
    draft = write_draft(project, "Body [@used].\n", sources="sources.yaml")

    found = issues(project, draft)

    unused = next(issue for issue in found if issue.rule == "source_unused" and "unused" in issue.message)
    assert unused.level == "warning"
    assert unused.details["line"] == line_of(project / "workspace/generic/doc/sources.yaml", "id: unused")
    assert not any(issue.rule == "source_unused" and "project-only" in issue.message for issue in found)


def test_claim_unsupported_follows_evidence_mode(project):
    write_sources(project, "workspace/proposal/proposal/sources.yaml", [source()])
    draft = write_draft(
        project,
        "# Summary\n\nRevenue reached €723 billion.\n",
        doc_type="proposal",
        slug="proposal",
        sources="sources.yaml",
        client="Acme",
        reference="P-1",
        date="2026-01-01",
        valid_until="2026-02-01",
    )

    # Proposals default to off: their own prices and quantities are not claims.
    assert not any(issue.rule == "claim_unsupported" for issue in issues(project, draft))

    write_file(project, "profiles/proposal.yaml", "evidence_mode: warn\n")
    warned = next(issue for issue in issues(project, draft) if issue.rule == "claim_unsupported")
    assert warned.level == "warning"
    assert warned.details["line"] == line_of(draft, "Revenue reached")

    write_file(project, "profiles/proposal.yaml", "evidence_mode: strict\n")
    strict = next(issue for issue in issues(project, draft) if issue.rule == "claim_unsupported")
    assert strict.level == "error"

    generic = write_draft(project, "Revenue reached €723 billion.\n", doc_type="generic", slug="off")
    assert not any(issue.rule == "claim_unsupported" for issue in issues(project, generic))


def test_deck_directives_and_section_numbering_are_not_claims(project):
    body = (
        "<!-- layout: section -->\n"
        "# 2 · Where we start\n"
        "Kicker: 2 · Where we start\n"
        "Steps: 4, 5\n"
        "Part 3: The move\n"
        "The pipeline handles a peak of 1200 scans a second.\n"
    )
    draft = write_draft(project, body, doc_type="presentation", slug="deck")

    claims = [issue for issue in issues(project, draft) if issue.rule == "claim_unsupported"]

    assert len(claims) == 1, [issue.message for issue in claims]
    assert claims[0].details["line"] == line_of(draft, "1200 scans")
    assert "1200" in claims[0].message


def test_steps_lines_are_structure_only_in_presentations(project):
    write_file(project, "profiles/proposal.yaml", "evidence_mode: warn\n")
    report = write_draft(
        project,
        "Steps: 4, 5 of 1200 scans\n",
        doc_type="proposal",
        slug="proposal",
        client="Acme",
        reference="P-1",
        date="2026-01-01",
        valid_until="2026-02-01",
    )

    claims = [issue for issue in issues(project, report) if issue.rule == "claim_unsupported"]

    assert claims, [issue.message for issue in issues(project, report)]
    assert "1200" in claims[0].message

    deck = write_draft(
        project, "Steps: 4, 5 of 1200 scans\n", doc_type="presentation", slug="deck-steps"
    )
    deck_claims = [
        issue for issue in issues(project, deck) if issue.rule == "claim_unsupported"
    ]
    assert not deck_claims, [issue.message for issue in deck_claims]


def test_citation_fact_mismatch_is_a_warning(project):
    write_sources(
        project,
        "workspace/generic/doc/sources.yaml",
        [source(facts=["spending will reach $700 billion"])],
    )
    draft = write_draft(project, "Spending reached $723 billion [@gartner].\n", sources="sources.yaml")

    issue = next(issue for issue in issues(project, draft) if issue.rule == "citation_fact_mismatch")

    assert issue.level == "warning"
    assert issue.details["line"] == line_of(draft, "Spending reached")


def test_data_bound_figures_are_supported(project):
    pytest.importorskip("docforge.data")
    write_file(project, "workspace/generic/doc/data/costs.csv", "item,amount\nA,723\n")
    draft = write_draft(
        project,
        "Revenue reached {{ costs | sum('amount') }} billion.\n\n"
        '<!-- table: costs columns="item,amount" -->\n',
        data={"costs": "data/costs.csv"},
        doc_type="proposal",
        slug="data-proposal",
        client="Acme",
        reference="P-2",
        date="2026-01-01",
        valid_until="2026-02-01",
    )
    assert not any(issue.rule == "claim_unsupported" for issue in issues(project, draft))


# No citations, and existing CV evidence


def test_draft_without_citations_is_unchanged(project):
    draft = write_draft(project, "# Findings\n\nA plain paragraph with no citations.\n")
    ir = parse_draft_markdown(draft, root=project)
    assert document_markdown(ir, project) == ir.markdown_content

    assert build(project, draft, "docx", "pdf", "txt").exit_code == 0
    before = {
        suffix: (draft.parent / f"draft.{suffix}").read_bytes()
        for suffix in ("docx", "txt")
    }
    before_pdf = "".join(
        page.extract_text() or ""
        for page in PdfReader(str(draft.parent / "draft.pdf")).pages
    )

    import docforge.renderers.docx_renderer as docx_renderer
    import docforge.renderers.pdf_renderer as pdf_renderer
    import docforge.renderers.txt_renderer as txt_renderer

    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setattr(docx_renderer, "document_markdown", lambda ir, root=None: ir.markdown_content)
        monkeypatch.setattr(pdf_renderer, "document_markdown", lambda ir, root=None: ir.markdown_content)
        monkeypatch.setattr(txt_renderer, "document_markdown", lambda ir, root=None: ir.markdown_content)
        assert build(project, draft, "docx", "pdf", "txt").exit_code == 0
    finally:
        monkeypatch.undo()

    for suffix, content in before.items():
        assert (draft.parent / f"draft.{suffix}").read_bytes() == content
    after_pdf = "".join(
        page.extract_text() or ""
        for page in PdfReader(str(draft.parent / "draft.pdf")).pages
    )
    assert after_pdf == before_pdf


def test_presentation_without_citations_is_unchanged(project):
    draft = write_draft(
        project,
        "<!-- layout: content -->\n# Plain\nNo citations here.\n",
        doc_type="presentation",
        slug="plain-deck",
    )
    ir = parse_draft_markdown(draft, root=project)
    assert deck_markdown(ir, project) == ir.markdown_content

    output = draft.parent / "draft.pptx"
    assert PptxRenderer().render(ir, output, project / "templates").success
    before = output.read_bytes()

    import docforge.renderers.pptx_renderer as pptx_renderer

    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setattr(pptx_renderer, "deck_markdown", lambda ir, root=None: ir.markdown_content)
        assert PptxRenderer().render(ir, output, project / "templates").success
    finally:
        monkeypatch.undo()

    assert output.read_bytes() == before


def test_cv_evidence_check_is_unchanged(project):
    write_file(project, "resources/curriculum/profile.md", "## Experience\n\nArchitecture work.\n")
    draft = write_draft(
        project,
        "## Experience\n\n### Acme | Architect\n\nJanuary 2020 – Present\n\nBuilt 99 systems.\n",
        doc_type="curriculum",
        slug="cv",
        contact={"email": "ana@example.com", "phone": "+34 600 123 456", "linkedin": "linkedin.com/in/ana"},
    )

    found = issues(project, draft)

    assert any(issue.rule == "evidence_number" and issue.level == "error" for issue in found)
    assert not any(issue.rule == "claim_unsupported" for issue in found)


# Commands and API


def test_sources_check_includes_fact_mismatch_but_not_claim_checks(project):
    write_sources(
        project,
        "workspace/generic/doc/sources.yaml",
        [source(facts=["spending will reach $700 billion"])],
    )
    draft = write_draft(
        project,
        "Spending reached $723 billion [@gartner].\n\nAnother figure is 99 units.\n",
        sources="sources.yaml",
    )

    result = runner.invoke(app, ["sources", "check", str(draft)])

    assert result.exit_code == 0, result.output
    assert "citation_fact_mismatch" in result.output
    assert "claim_unsupported" not in result.output


def test_sources_list_without_target_uses_the_project_registry(project):
    write_sources(project, "resources/sources.yaml", [source()])

    result = runner.invoke(app, ["sources", "list"])

    assert result.exit_code == 0, result.output
    assert "gartner" in result.output
    assert "project" in result.output


def test_changing_the_source_registry_marks_the_build_stale(project):
    sources = write_sources(project, "workspace/generic/doc/sources.yaml", [source()])
    draft = write_draft(
        project,
        "# Findings\n\nCloud spending reached $723 billion [@gartner].\n",
        sources="sources.yaml",
    )
    assert build(project, draft, "docx", "pdf").exit_code == 0

    sources.write_text(
        yaml.safe_dump([source(title="Forecast, revised")], sort_keys=False),
        encoding="utf-8",
    )
    from docforge.build_state import artifact_problems

    problems = artifact_problems(draft, draft.parent, root=project, formats=("docx", "pdf"))

    assert problems
    assert any("sources.yaml" in problem["message"] for problem in problems)


def test_sources_list_and_check_commands_and_api(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source()])
    draft = write_draft(project, "Body [@gartner].\n", sources="sources.yaml")

    listed = runner.invoke(app, ["sources", "list", str(draft), "--json"])
    assert listed.exit_code == 0, listed.output
    payload = json.loads(listed.stdout)
    assert payload["command"] == "sources"
    assert payload["data"]["sources"][0]["used"] == 1

    checked = runner.invoke(app, ["sources", "check", str(draft), "--json"])
    assert checked.exit_code == 0, checked.output
    assert json.loads(checked.stdout)["ok"] is True

    unknown = write_draft(project, "Body [@nope].\n", sources="../doc/sources.yaml", slug="unknown")
    failed = runner.invoke(app, ["sources", "check", str(unknown)])
    assert failed.exit_code == 1
    assert "citation_unknown" in failed.output

    result = api.sources(draft)
    assert result.ok
    assert result.data["sources"][0]["id"] == "gartner"


def test_a_locator_does_not_split_the_cited_sentence(project):
    write_sources(project, "workspace/proposal/located/sources.yaml", [source()])
    draft = write_draft(
        project,
        "# Summary\n\nRevenue reached €723 billion in 2025 [@gartner, p. 4].\n",
        doc_type="proposal",
        slug="located",
        sources="sources.yaml",
        client="Acme",
        reference="P-1",
        date="2026-01-01",
        valid_until="2026-02-01",
    )
    assert not any(issue.rule == "claim_unsupported" for issue in issues(project, draft))


def test_references_take_the_level_of_the_top_headings(project):
    write_sources(project, "workspace/generic/doc/sources.yaml", [source()])
    draft = write_draft(project, "# Findings\n\nA fact [@gartner].\n\n## Detail\n\nMore.\n", sources="sources.yaml")
    ir = parse_draft_markdown(draft, root=project)
    from docforge.sources import apply_document_citations, load_registry_for_ir

    rendered = apply_document_citations(ir.markdown_content, load_registry_for_ir(ir, project), "en")
    assert "\n# References\n" in rendered


def test_bare_yaml_off_is_accepted_as_evidence_mode(project):
    write_file(project, "profiles/proposal.yaml", "evidence_mode: off\n")
    draft = write_draft(
        project,
        "# Summary\n\nRevenue reached €723 billion.\n",
        doc_type="proposal",
        slug="bare",
        client="Acme",
        reference="P-1",
        date="2026-01-01",
        valid_until="2026-02-01",
    )
    assert not any(issue.rule == "claim_unsupported" for issue in issues(project, draft))


def test_an_item_identifier_is_not_a_cited_figure(project):
    write_sources(
        project,
        "workspace/generic/doc/sources.yaml",
        [source(facts=["spending will reach $700 billion"])],
    )
    draft = write_draft(
        project,
        "R-06 and WL-03 follow the forecast of $700 billion [@gartner].\n",
        sources="sources.yaml",
    )

    assert not any(issue.rule == "citation_fact_mismatch" for issue in issues(project, draft))


def test_a_diagram_note_key_is_not_the_slides_note_line(project):
    write_sources(project, "workspace/presentation/units-deck/sources.yaml", [source()])
    draft = write_draft(
        project,
        """<!-- layout: content -->
# Two stamps by June

```diagram
type: units
id: fig-rings
title: "Stamps per ring"
alt: "One stamp, then two."
unit: "one stamp"
note: "illustrative"
steps: ["1", "2"]
series:
  - {label: "Pooled", counts: [1, 2]}
```

Note:
The forecast comes from the report [@gartner].
""",
        doc_type="presentation",
        slug="units-deck",
        sources="sources.yaml",
    )
    ir = parse_draft_markdown(draft, root=project)

    cited = deck_markdown(ir, project)

    block = cited.split("```diagram", 1)[1].split("```", 1)[0]
    assert "Source:" not in block
    assert "Source:" in cited.split("```diagram", 1)[1].split("```", 1)[1]
    assert PptxRenderer().render(ir, draft.parent / "draft.pptx", project / "templates").success
