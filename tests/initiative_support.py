"""Fictional projects and packages shared by the initiative tests.

Every document is short and invented, so the tests exercise the package without
reading anything from the repository's own ``workspace/`` or ``resources/``.
"""

from __future__ import annotations

from pathlib import Path

from docforge.initiative import create_initiative

SLUG = "order-move"
PACKAGE_DATE = "2026-11-26"

ASSUMPTIONS = """\
- id: A-01
  statement: The fictional platform team owns the landing zone.
  status: assumed
  owner: A. Architect
  date: 2026-11-20
- id: A-02
  statement: The invented queue keeps the current message format.
  status: confirmed
  owner: D. Reviewer
  source: Fictional design review
  date: 2026-11-21
- id: A-03
  statement: The example runtime supports the neutral deployment.
  status: corrected
  owner: D. Reviewer
  source: Fictional review
  date: 2026-11-20
  correction: The fictional runtime runs on the invented platform.
  affects:
    - ADR-0002
"""

SAD_DRAFT = """\
---
title: "Order service architecture"
doc_type: sad
system: Order Service
version: 0.1.0
status: draft
owner: A. Architect
language: en
date: 2026-11-26
document_control:
  version: 0.1.0
  status: Draft
  owner: A. Architect
  history:
    - version: 0.1.0
      date: 2026-11-26
      author: A. Architect
      changes: Initial fictional skeleton
---

# Introduction and Goals {#sec-introduction_and_goals}

A fictional order service moves from virtual machines to containers.

# Architecture Constraints {#sec-architecture_constraints}

The invented platform keeps its neutral network boundary.

# Context and Scope {#sec-context_and_scope}

The example system talks to one neighbouring fictional service.

```diagram
type: c4-context
id: fig-c4-context
title: Order Service
elements:
  - id: user
    kind: person
    label: Customer
    description: Places fictional orders
  - id: orders
    kind: system
    label: Order Service
    description: Holds invented orders
relations:
  - from: user
    to: orders
    label: Places orders
```

# Solution Strategy {#sec-solution_strategy}

The fictional service runs in one container platform.

# Building Block View {#sec-building_block_view}

```diagram
type: c4-container
id: fig-c4-container
title: Order Service
elements:
  - id: api
    kind: container
    label: Order API
    technology: Neutral runtime
    description: Serves invented orders
  - id: db
    kind: database
    label: Order Store
    technology: Example database
    description: Keeps fictional orders
relations:
  - from: api
    to: db
    label: Reads and writes
```

# Runtime View {#sec-runtime_view}

A neutral request path describes the fictional runtime.

# Deployment View {#sec-deployment_view}

One example environment runs the invented containers.

# Cross-cutting Concepts {#sec-cross_cutting_concepts}

Logging and configuration follow the fictional platform convention.

# Architecture Decisions {#sec-architecture_decisions}

ADR-0001 and ADR-0002 record the invented decisions.

# Quality Requirements {#sec-quality_requirements}

The example service answers a fictional request within one second.

# Risks and Technical Debts {#sec-risks_and_technical_debt}

The neutral migration carries one fictional risk.

# Glossary {#sec-glossary}

- Order: an invented unit of work.
"""


def adr_draft(
    directory: Path,
    *,
    number: int,
    title: str,
    option: str,
    alternative: str,
) -> Path:
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        f"""\
---
title: "{title}"
doc_type: adr
adr_id: {number}
status: proposed
date: 2026-11-26
decision_makers:
  - A. Architect
consulted: []
informed: []
tags:
  - architecture
language: en
---

# Context and Problem Statement {{#sec-context}}

A fictional order service needs a neutral choice.

# Considered Options {{#sec-considered_options}}

- Option 1: {option}
- Option 2: {alternative}

# Decision Outcome {{#sec-decision_outcome}}

Chosen option: "Option 1: {option}", because the invented example fits.

# Pros and Cons of the Options {{#sec-pros_and_cons}}

### Option 1: {option}

- Good, because the fictional option is simple.
""",
        encoding="utf-8",
    )
    return draft


def deck_draft(directory: Path) -> Path:
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        """---
title: "Order service platform move"
doc_type: presentation
language: en
template: modern
---

<!-- layout: title -->
# Order service platform move
A fictional architecture case

---

<!-- layout: content -->
# Four phases, one package
- Assess the fictional estate
- Plan the neutral landing zone
- Deploy the example service
- Optimise the invented cost

Note:
Spoken script kept here for the full build.
""",
        encoding="utf-8",
    )
    return draft


MEMBERS = [
    "workspace/presentation/order-move",
    "workspace/sad/order-move",
    "workspace/adr/0001-keep-the-broker",
    "workspace/adr/0002-runtime-choice",
]


def make_members(root: Path) -> list[str]:
    """One deck, one SAD and two ADRs, all invented."""
    deck_draft(root / "workspace" / "presentation" / "order-move")
    sad = root / "workspace" / "sad" / "order-move" / "draft.md"
    sad.parent.mkdir(parents=True)
    sad.write_text(SAD_DRAFT, encoding="utf-8")
    adr_draft(
        root / "workspace" / "adr" / "0001-keep-the-broker",
        number=1,
        title="Keep the broker",
        option="Keep the broker",
        alternative="Replace the broker",
    )
    adr_draft(
        root / "workspace" / "adr" / "0002-runtime-choice",
        number=2,
        title="Runtime choice",
        option="Use the neutral runtime",
        alternative="Keep the example runtime",
    )
    return list(MEMBERS)


def build_members(root: Path, members: list[str] | None = None) -> None:
    """Build every member once, for tests that only need fresh artifacts."""
    from docforge import api

    for path in members or MEMBERS:
        result = api.build(root / path / "draft.md")
        assert result.ok, result.problems


_BUILT_CACHE: Path | None = None


def ensure_built_members(tmp_path_factory) -> Path:
    """A session-wide copy of the members, built once for every test module."""
    global _BUILT_CACHE
    if _BUILT_CACHE is None:
        root = tmp_path_factory.mktemp("initiative-built-members")
        make_members(root)
        build_members(root)
        _BUILT_CACHE = root
    return _BUILT_CACHE


def initiative_from_members(
    root: Path, members: list[str] | None = None
) -> Path:
    """Create the package for drafts that already exist under ``root``."""
    initiative = create_initiative(
        root,
        SLUG,
        title="Order service platform move",
        owner="A. Architect",
        date=PACKAGE_DATE,
        member_paths=members or MEMBERS,
    )
    initiative.assumptions_path.write_text(ASSUMPTIONS, encoding="utf-8")
    return initiative.directory


def make_initiative(root: Path, members: list[str] | None = None) -> Path:
    """A valid package with one deck, one SAD and two ADRs, before any build."""
    (root / "workspace").mkdir(parents=True, exist_ok=True)
    (root / "published").mkdir(exist_ok=True)
    make_members(root)
    return initiative_from_members(root, members)
