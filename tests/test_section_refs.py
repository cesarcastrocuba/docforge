"""Section references survive the trip from a draft to a site page."""

from docforge.site.build import section_refs

DRAFT = """# Introduction {#sec-intro}

## Quality Goals {#sec-quality_goals}

See @sec-quality_goals and [@sec-intro], mail a@sec-x, and @sec-unknown.

```text
# Introduction
@sec-intro stays as written
```
"""

# What the md and qmd exports produce: the same text without the heading ids.
EXPORT = """# Introduction

## Quality Goals

See @sec-quality_goals and [@sec-intro], mail a@sec-x, and @sec-unknown.

```text
# Introduction
@sec-intro stays as written
```
"""


def test_headings_get_their_ids_back():
    page = section_refs(EXPORT, DRAFT)
    assert "# Introduction {#sec-intro}\n\n## Quality Goals {#sec-quality_goals}\n" in page


def test_references_become_links_titled_with_the_section():
    page = section_refs(EXPORT, DRAFT)
    assert "See [Quality Goals](#sec-quality_goals) and [Introduction](#sec-intro)," in page


def test_unknown_references_and_addresses_are_left_alone():
    page = section_refs(EXPORT, DRAFT)
    assert "mail a@sec-x, and @sec-unknown." in page


def test_code_blocks_keep_their_text():
    page = section_refs(EXPORT, DRAFT)
    assert "```text\n# Introduction\n@sec-intro stays as written\n```" in page


def test_a_draft_without_section_ids_changes_nothing():
    assert section_refs(EXPORT, "# Plain\n\nNo ids here.\n") == EXPORT


def test_only_a_heading_that_repeats_the_title_is_dropped():
    from docforge.renderers.text_exports import without_title_heading

    assert without_title_heading("# Report\n\nText\n", "Report") == "Text\n"
    assert without_title_heading("# Report {#sec-report}\n\nText\n", "Report") == "Text\n"
    section = "# Introduction and Goals {#sec-intro}\n\nText\n"
    assert without_title_heading(section, "Checkout Architecture") == section
