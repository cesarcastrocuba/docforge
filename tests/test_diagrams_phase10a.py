"""Diagrams phase 10a: relation labels, frames and the visual check."""

from __future__ import annotations

import pytest


class _Diagram:
    """The minimum a scene builder reads from a diagram, for the key test."""

    type = "c4-context"
    legend = "auto"


# 1. The check sees labels that overlap


# 2. Resolution steps: slide, other side, narrower wrap, marker


# 3. Frames: headers, borders and routes


# 4. Clipped text


# 5. JSON ids


def test_json_problems_carry_the_element_and_relation_ids(tmp_path):
    from docforge import api

    path = tmp_path / "diagram.yaml"
    path.write_text(
        """
type: deployment
nodes:
  - {id: zone, label: Zone, technology: Region, contains: [aks, sql]}
  - {id: aks, label: AKS, technology: One, contains: [api]}
  - {id: sql, label: SQL, technology: Two, contains: [db]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
  - {id: db, kind: database, label: DB, at: [1, 0]}
relations:
  - from: api
    to: db
    label: Sends every shipment event to the warehouse and confirms each acknowledgement before the next batch starts, then sends every shipment event to the warehouse and confirms each acknowledgement before the next batch starts
""",
        encoding="utf-8",
    )
    result = api.diagram(path)
    payload = [problem.model_dump() for problem in result.problems]
    marker = next(problem for problem in payload if problem["code"] == "diagram_marker_used")
    assert marker["severity"] == "warning"
    assert marker["ids"] == ["api", "db"]


# 6. The visual check in validate


def test_validate_writes_one_png_preview_per_diagram(tmp_path, monkeypatch):
    from diagramforge.preview import preview_tools

    from docforge import api

    missing = preview_tools()
    if missing is not None:
        pytest.skip(f"{missing} is not available")

    draft = tmp_path / "workspace" / "generic" / "example" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        """---
title: Example report
doc_type: generic
language: en
---

## Findings

A fictional report with two diagrams, for the preview check.

```diagram
type: c4-context
id: fig-context
elements:
  - {id: a, kind: system, label: Alpha, description: One, at: [0, 0]}
  - {id: b, kind: system, label: Beta, description: Two, at: [1, 0]}
relations:
  - {from: a, to: b, label: Sends events, technology: HTTPS}
```

```diagram
type: c4-context
elements:
  - {id: c, kind: system, label: Gamma, description: One, at: [0, 0]}
```
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    result = api.validate(draft)
    previews = draft.parent / "previews" / "diagrams"
    assert (previews / "fig-context.png").is_file()
    assert (previews / "2.png").is_file()
    assert any(path.endswith("previews/diagrams/fig-context.png") for path in result.artifacts)


# 7. Review regressions: frames, clearances and label context
