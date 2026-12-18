"""Tests for the learning pack: flashcards and quiz built from a book's study data."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from docforge.longdoc.validator import LongDocValidator
from docforge.packs import clear_cache, family_of, pack_for
from docforge.packs.learning.checks import TYPE_CHECKS
from docforge.packs.learning.flashcards import (
    build_cards,
    expand_flashcards,
    render_cards,
)
from docforge.packs.learning.infographic import infographic
from docforge.packs.learning.quiz import build_questions, expand_quiz
from docforge.packs.learning.reports import briefing, executive_summary, study_guide
from docforge.packs.learning.study import StudyError, load_study, section_link
from docforge.renderers.base import DraftError, parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "learning"
TYPES = ("flashcards", "quiz", "study-guide", "briefing", "executive-summary", "infographic")

STUDY = {
    "schema": "handbookforge.study/1",
    "book": {"id": "test-handbook", "title": "Test Handbook", "edition": "1.0.0"},
    "language": "en",
    "glossary": [],
    "chapters": [
        {
            "number": 1,
            "title": "Basics",
            "file": "manuscript/chapters/01-basics.qmd",
            "id": "sec-basics",
            "when_to_use": ["A team starts a new service."],
            "key_takeaway": "Start small. Then grow.",
            "review_checklist": ["Tests run in CI.", "Releases are small.", "Stores are chosen."],
            "sections": [
                {"section": "1.1", "title": "Alpha", "id": "sec-alpha", "level": 2},
                {"section": "1.2", "title": "Beta", "id": "sec-beta", "level": 2},
                {"section": "1.3", "title": "Gamma", "id": "sec-gamma", "level": 2},
                {"section": "1.4", "title": "Delta", "id": "sec-delta", "level": 2},
            ],
            "terms": [
                {"term": "Alpha", "meaning": "The first thing.", "sections": ["1.1"]},
                {"term": "Beta", "meaning": "The second thing.", "sections": ["1.2"]},
                {"term": "Gamma", "meaning": "The third thing.", "sections": ["1.3"]},
                {"term": "Delta", "meaning": "The fourth thing.", "sections": ["1.4"]},
            ],
            "pitfalls": [
                {"name": "Skipping tests", "text": "Teams skip tests. Run them in CI.",
                 "where": {"section": "1.1", "id": "sec-alpha"}},
                {"name": "Big releases", "text": "Releases grow. Ship small changes.",
                 "where": {"section": "1.2", "id": "sec-beta"}},
            ],
            "decisions": [
                {"question": "Choose a store.",
                 "options": [{"option": "Files", "choose_when": "Few writers"},
                             {"option": "Database", "choose_when": "Many writers"}],
                 "where": {"section": "1.3", "id": "sec-gamma"}},
            ],
            # As handbookforge.practice writes them.
            "cards": [
                {"kind": "terms", "front": "Alpha", "back": "The first thing.", "where": {"section": "1.1", "id": "sec-alpha"}},
                {"kind": "terms", "front": "Beta", "back": "The second thing.", "where": {"section": "1.2", "id": "sec-beta"}},
                {"kind": "terms", "front": "Gamma", "back": "The third thing.", "where": {"section": "1.3", "id": "sec-gamma"}},
                {"kind": "terms", "front": "Delta", "back": "The fourth thing.", "where": {"section": "1.4", "id": "sec-delta"}},
                {"kind": "pitfalls", "front": "Skipping tests", "back": "Run them in CI.",
                 "where": {"section": "1.1", "id": "sec-alpha"}},
                {"kind": "pitfalls", "front": "Big releases", "back": "Ship small changes.",
                 "where": {"section": "1.2", "id": "sec-beta"}},
                {"kind": "decisions", "front": "Choose a store.", "back": "Files: when Few writers; Database: when Many writers",
                 "where": {"section": "1.3", "id": "sec-gamma"}},
            ],
            "questions": [
                {"kind": "terms", "context": "1.1 Alpha", "question": "Which term is this? The first thing.",
                 "options": ["Beta", "Alpha", "Gamma", "Delta"], "answer": 1, "explanation": "Alpha: The first thing.",
                 "where": {"section": "1.1", "title": "Alpha", "id": "sec-alpha"}},
                {"kind": "pitfalls", "context": "1.1 Alpha", "question": "Which practice avoids this pitfall: Skipping tests?",
                 "options": ["Ship small changes.", "Run them in CI."], "answer": 1,
                 "explanation": "Teams skip tests. Run them in CI.", "where": {"section": "1.1", "id": "sec-alpha"}},
                {"kind": "decisions", "context": "1.3 Gamma", "question": "Choose a store. Which option fits when: Few writers?",
                 "options": ["Database", "Files"], "answer": 1, "explanation": "Files: Simple\nDatabase: Queries",
                 "where": {"section": "1.3", "id": "sec-gamma"}},
                {"kind": "terms", "context": "1.2 Beta", "question": "Which term is this? The second thing.",
                 "options": ["Beta", "Alpha"], "answer": 0, "explanation": "Beta: The second thing.",
                 "where": {"section": "1.2", "id": "sec-beta"}},
            ],
        },
        {"number": 2, "title": "Empty", "file": "chapters/02-empty.qmd"},
    ],
}


def fm(**values):
    base = {"language": "en", "chapters": None, "book_url": "https://example.org/book"}
    base.update(values)
    return SimpleNamespace(**base)


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def test_types_are_in_the_learning_pack():
    for doc_type in TYPES:
        assert pack_for(doc_type).name == "learning", doc_type
        assert family_of(doc_type).id == "learning", doc_type
        assert doc_type in TYPE_CHECKS


def test_cards_quote_the_book_and_link_its_sections():
    cards = build_cards(STUDY, fm())
    assert [card["kind"] for card in cards] == ["terms"] * 4 + ["pitfalls"] * 2 + ["decisions"]
    assert cards[0]["back"] == "The first thing."
    assert cards[0]["link"] == "https://example.org/book/manuscript/chapters/01-basics.html#sec-alpha"
    assert cards[4]["back"] == "Run them in CI."
    assert cards[-1]["back"] == "Files: when Few writers; Database: when Many writers"
    table = render_cards(cards, "en")
    assert "## Chapter 1: Basics" in table and "Chapter 2" not in table


def test_cards_follow_the_chosen_kinds_and_chapters():
    assert build_cards(STUDY, fm(cards=["decisions"], chapters=[1])) == build_cards(STUDY, fm(cards=["decisions"]))[:1]
    assert build_cards(STUDY, fm(chapters=[2])) == []


def test_quiz_reads_the_study_questions_with_context_and_explanation():
    questions = build_questions(STUDY, fm(per_chapter=10))
    assert [q["kind"] for q in questions] == ["terms", "pitfalls", "decisions", "terms"]
    assert questions[0]["options"][questions[0]["answer"]] == "Alpha"
    assert questions[2]["context"] == "1.3 Gamma" and questions[2]["explanation"] == "Files: Simple\nDatabase: Queries"
    assert [q["kind"] for q in build_questions(STUDY, fm(questions=["terms"]))] == ["terms", "terms"]


def test_quiz_limits_questions_per_chapter():
    assert len(build_questions(STUDY, fm(per_chapter=2))) == 2


def test_section_link_needs_a_book_url():
    chapter = STUDY["chapters"][0]
    assert section_link(chapter, {"id": "sec-x"}, None) is None
    assert section_link(chapter, {"id": "sec-x"}, "https://e.org/b/").endswith("/b/manuscript/chapters/01-basics.html#sec-x")


def test_load_study_rejects_other_files(tmp_path: Path):
    (tmp_path / "study.json").write_text(json.dumps({"schema": "other"}), encoding="utf-8")
    with pytest.raises(StudyError):
        load_study(fm(study="study.json"), tmp_path / "draft.md", None)
    with pytest.raises(StudyError):
        load_study(fm(study="missing.json"), tmp_path / "draft.md", None)


def test_markers_expand(tmp_path: Path):
    (tmp_path / "study.json").write_text(json.dumps(STUDY), encoding="utf-8")
    draft = tmp_path / "draft.md"
    cards = expand_flashcards(markdown="<!-- flashcards -->", frontmatter=fm(doc_type="flashcards", study="study.json"),
                              draft_path=draft)
    assert "| Term | Alpha | The first thing." in cards
    quiz = expand_quiz(markdown="<!-- quiz -->\n\n<!-- quiz-answers -->",
                       frontmatter=fm(doc_type="quiz", study="study.json"), draft_path=draft)
    assert "**1.** Which term is this? The first thing. *(1.1 Alpha)*" in quiz and "Answer key" in quiz
    assert "Files: Simple / Database: Queries" in quiz


@pytest.mark.parametrize("doc_type", TYPES)
@pytest.mark.parametrize("language", ["en", "es"])
def test_scaffold_has_no_errors(tmp_path: Path, doc_type: str, language: str):
    draft = create_document_scaffold(tmp_path, "case", doc_type=doc_type, language=language)[0]
    (draft.parent / "study.json").write_text(json.dumps(STUDY), encoding="utf-8")
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    TYPE_CHECKS[doc_type](ir, tmp_path, report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors


@pytest.mark.parametrize("doc_type", TYPES)
def test_example_has_no_findings(tmp_path: Path, doc_type: str):
    folder = tmp_path / doc_type
    shutil.copytree(EXAMPLES / doc_type, folder, ignore=shutil.ignore_patterns("*.pdf", "*.docx", "previews"))
    ir = parse_draft_markdown(folder / "draft.md", root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    TYPE_CHECKS[doc_type](ir, tmp_path, report)
    findings = [issue for issue in report.issues if issue.level in {"error", "warning"}]
    assert findings == [], findings


def test_missing_study_stops_the_build(tmp_path: Path):
    draft = create_document_scaffold(tmp_path, "case", doc_type="quiz", language="en")[0]
    with pytest.raises(DraftError, match="handbookforge study"):
        parse_draft_markdown(draft, root=tmp_path)


@pytest.mark.parametrize(("doc_type", "mode"), [("flashcards", "cards"), ("quiz", "quiz")])
def test_viewer_shows_cards_and_questions(tmp_path: Path, doc_type: str, mode: str):
    from docforge.renderers.viewer_renderer import ViewerRenderer

    folder = tmp_path / doc_type
    shutil.copytree(EXAMPLES / doc_type, folder, ignore=shutil.ignore_patterns("*.pdf", "*.docx", "previews", "*.viewer"))
    (folder / "draft.pdf").write_bytes(b"%PDF-1.7\n")
    ir = parse_draft_markdown(folder / "draft.md", root=tmp_path)
    result = ViewerRenderer().render(ir, folder / "draft.viewer", folder)
    assert result.success, result.error_message
    manifest = json.loads((folder / "draft.viewer" / "viewer.json").read_text(encoding="utf-8"))
    assert manifest["mode"] == mode
    assert manifest["downloads"] == [{"href": "../draft.pdf", "format": "pdf", "label": "PDF"}]
    first = manifest["items"][0]
    assert first["cite"] and first["link"].startswith("https://")
    assert ("front" in first) if mode == "cards" else (first["options"][first["answer"]])
    assert manifest["related"][0]["title"].startswith("Chapter 6") and manifest["related"][0]["links"][0]["href"].startswith("https://")
    # A cited section and every listed section open a preview of the book's own text.
    assert manifest["book"]["title"] == "Security Architecture Handbook"
    preview = manifest["sections"][first["cite"]]
    assert preview["trail"].startswith("Chapter 6") and preview["text"] and preview["href"].startswith("https://")
    assert all(link["section"] in manifest["sections"] for link in manifest["related"][0]["links"])


def test_a_report_has_no_viewer(tmp_path: Path):
    from docforge.renderers.viewer_renderer import NO_VIEWER, ViewerRenderer

    folder = tmp_path / "infographic"
    shutil.copytree(EXAMPLES / "infographic", folder, ignore=shutil.ignore_patterns("*.pdf", "*.docx", "previews", "*.viewer"))
    ir = parse_draft_markdown(folder / "draft.md", root=tmp_path)
    result = ViewerRenderer().render(ir, folder / "draft.viewer", folder)
    assert not result.success and result.error_message == NO_VIEWER


def test_study_guide_quotes_every_callout():
    guide = study_guide(STUDY, fm())
    assert "## Chapter 1: Basics" in guide
    assert "- A team starts a new service." in guide
    assert "> Start small. Then grow." in guide
    assert "[1.1 Alpha](https://example.org/book/manuscript/chapters/01-basics.html#sec-alpha)" in guide
    assert "| Skipping tests | Run them in CI." in guide
    assert "Files: when Few writers" in guide
    assert "- ☐ Releases are small." in guide


def test_briefing_keeps_the_first_items():
    text = briefing(STUDY, fm(items=1))
    assert "Start small. Then grow." in text
    assert "Skipping tests" in text and "Big releases" not in text
    assert "Tests run in CI." in text and "Releases are small." not in text


def test_executive_summary_has_one_row_per_chapter():
    table = executive_summary(STUDY, fm())
    assert ("[1. Basics](https://example.org/book/manuscript/chapters/01-basics.html#sec-basics) | Start small. "
            "| A team starts a new service. | Choose a store. |") in table
    assert "02-empty.html) | — | — | — |" in table


# As handbookforge.infographic writes them: items keep ``where``, the product adds the link.
FIGURES = [
    {"id": "fig-steps-1", "type": "steps", "title": "Chapter 1 in 2 steps", "alt": "Sections.",
     "items": [{"label": "Alpha", "text": "1.1", "note": "Alpha comes first.",
                "where": {"section": "1.1", "title": "Alpha", "id": "sec-alpha"}},
               {"label": "Beta", "text": "1.2", "where": {"section": "1.2", "title": "Beta", "id": "sec-beta"}}]},
    {"id": "fig-cycle-1", "type": "cycle", "title": "Key takeaway", "alt": "Takeaway.",
     "items": [{"label": "Start small"}, {"label": "Test early"}, {"label": "Ship often"}]},
    {"id": "fig-compare-1-1", "type": "compare", "title": "Choose a store.", "alt": "Options.",
     "items": [{"label": "Files", "text": "Choose when: Few writers", "where": {"section": "1.3", "id": "sec-gamma"}},
               {"label": "Database", "text": "Choose when: Many writers", "where": {"section": "1.3", "id": "sec-gamma"}}]},
    {"id": "fig-compare-1-2", "type": "compare", "title": "Choose a queue.", "alt": "Options.",
     "items": [{"label": "A", "text": "Choose when: x"}, {"label": "B", "text": "Choose when: y"}]},
]


def test_infographic_draws_the_study_data_figures_with_links():
    import copy

    import yaml
    from diagramforge import find_diagram_blocks, parse_diagram

    data = copy.deepcopy(STUDY)
    data["chapters"][0]["infographic"] = FIGURES
    out = infographic(data, fm(decisions=1))
    blocks = find_diagram_blocks(out)
    kinds = [yaml.safe_load(block.source)["type"] for block in blocks]
    assert kinds == ["steps", "cycle", "compare"]
    for block in blocks:
        parse_diagram(block.source)
    steps = yaml.safe_load(blocks[0].source)
    assert steps["items"][0] == {"label": "Alpha", "text": "1.1", "note": "Alpha comes first.",
                                 "link": "https://example.org/book/manuscript/chapters/01-basics.html#sec-alpha"}
    cycle = yaml.safe_load(blocks[1].source)
    assert cycle["items"][0]["link"] == "https://example.org/book/manuscript/chapters/01-basics.html#sec-basics"
    assert yaml.safe_load(blocks[2].source)["title"] == "Choose a store."
    # Every decision is listed as a linked question; decisions: 2 also draws both comparisons.
    assert ("- [Choose a store.](https://example.org/book/manuscript/chapters/01-basics.html#sec-gamma) (1.3)"
            in out)
    assert out.index("### Decisions this chapter frames") < out.index("fig-compare-1-1")
    assert len(find_diagram_blocks(infographic(data, fm(decisions=2)))) == 4
    kinds = [yaml.safe_load(b.source)["type"] for b in find_diagram_blocks(infographic(data, fm(decisions=0)))]
    assert kinds == ["steps", "cycle"]


def test_infographic_asks_for_a_newer_study_file():
    assert "handbookforge study" in infographic(STUDY, fm())


def _poster_study() -> dict:
    return json.loads((EXAMPLES / "infographic-models" / "study.json").read_text(encoding="utf-8"))


def test_infographic_draws_the_chapter_posters():
    data = _poster_study()
    out = infographic(data, fm(chapters=[6]))
    # One sheet in the chapter's default model, styled once, its headings kept out of the TOC.
    assert out.count('class="df-poster-sheet df-own-headings"') == 1
    assert out.count("<style>") == 1
    assert "site-poster-model-road" in out
    five = infographic(data, fm(chapters=[6], model=["road", "cycle", "compare", "timeline", "levels"]))
    for model in ("road", "cycle", "compare", "timeline", "levels"):
        assert f"site-poster-model-{model}" in five
    assert five.count('class="df-poster-sheet df-own-headings"') == 5
    assert "https://example.org/book/" in five


def test_infographic_skips_a_model_the_chapter_lacks():
    data = _poster_study()
    for chapter in data["chapters"]:
        chapter.get("posters", {}).get("models", {}).pop("timeline", None)
    out = infographic(data, fm(chapters=[6], model=["road", "timeline"]))
    assert "site-poster-model-road" in out
    assert "site-poster-model-timeline" not in out


def test_poster_docx_keeps_the_text_without_styles_or_drawings(tmp_path: Path):
    import docx

    from docforge.renderers.docx_renderer import DocxRenderer

    folder = tmp_path / "infographic"
    shutil.copytree(EXAMPLES / "infographic", folder,
                    ignore=shutil.ignore_patterns("*.pdf", "*.docx", "previews", "*.viewer"))
    ir = parse_draft_markdown(folder / "draft.md", root=tmp_path)
    result = DocxRenderer().render(ir, folder / "draft.docx", folder)
    assert result.success, result.error_message
    text = "\n".join(p.text for p in docx.Document(folder / "draft.docx").paragraphs)
    assert "Choose the target workforce identity topology." in text
    assert "--pc:" not in text and ".site-poster" not in text
    assert "123456" not in text
