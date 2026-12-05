"""docforge lint reports what a review board would still ask of an architecture draft."""

from docforge.packs.architecture.depth import review


def rules(doc_type, markdown):
    return {rule for rule, _ in review(doc_type, markdown)}


THIN_ADR = """# Use a queue

## Context and Problem Statement

Orders are lost.

## Considered Options

- A queue
- Direct calls

## Decision Outcome

Chosen option: "A queue".

### Consequences

- Good, because orders survive.
"""


def test_a_thin_adr_is_flagged_for_each_gap():
    found = rules("adr", THIN_ADR)
    assert {"depth_thin", "depth_adr_options", "depth_adr_drivers", "depth_adr_consequences",
            "depth_adr_confirmation"} <= found


def test_a_full_adr_section_list_clears_the_structural_rules():
    full = THIN_ADR.replace("- Direct calls", "- Direct calls\n- Do nothing") + (
        "\n- Bad, because a broker must be run.\n\n### Confirmation\n\nA contract test.\n\n"
        "## Decision Drivers\n\n- No lost orders\n\n## Pros and Cons of the Options\n\nGood, because.\n"
    )
    assert rules("adr", full) == {"depth_thin"}


def test_a_sad_without_failure_path_or_scenarios_is_flagged():
    sad = "# SAD\n\n## Runtime View\n\nThe order flows.\n\n## Quality Requirements\n\nFast.\n"
    found = rules("sad", sad)
    assert {"depth_sad_failure", "depth_sad_scenarios", "depth_sad_sections"} <= found


def test_code_does_not_count_but_hand_written_tables_do():
    code = "```yaml\n" + "x: y\n" * 500 + "```\n"
    assert "depth_thin" in rules("adr", code)
    table = "| a | b |\n|---|---|\n" + "| word word word |\n" * 200
    assert "depth_thin" not in rules("adr", table)


def test_types_without_a_floor_or_checks_are_left_alone():
    assert review("capability-map", "Short.") == []


def test_lint_reports_depth_warnings_for_an_architecture_draft(tmp_path):
    from docforge import api

    folder = tmp_path / "workspace" / "adr" / "0001-queue"
    folder.mkdir(parents=True)
    (folder / "draft.md").write_text("---\ntitle: Use a queue\ndoc_type: adr\nadr_id: 1\ndate: 2026-12-05\nstatus: accepted\n---\n\n" + THIN_ADR)
    result = api.lint(folder)
    assert any(p.code == "depth_adr_options" and p.severity == "warning" for p in result.problems)
