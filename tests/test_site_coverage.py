"""``docforge site coverage`` (platform O D2). All content is invented."""

from __future__ import annotations

from pathlib import Path

from docforge.site.coverage import coverage, expected, report
from docforge.site.template import init_repo

SWIMLANE = """```diagram
type: swimlane
title: "Invented bake"
lanes:
  - {id: baker, label: Baker}
steps:
  - {id: knead, lane: baker, kind: task, label: Kneads}
flows: []
```
"""


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "examples"
    init_repo(repo, title="Bakery examples")
    doc = repo / "cases" / "bakery" / "roadmap"
    doc.mkdir(parents=True)
    (doc / "draft.md").write_text(
        '---\ntitle: "Bakery roadmap"\ndoc_type: "roadmap"\ndiagram_style: "outline"\n---\n\n'
        "# Plan\n\nThe bakery bakes.\n\n" + SWIMLANE
    )
    (doc.parent / "model.yaml").write_text(
        "type: infra-model\nid: m\nelements:\n  - {id: oven, kind: workload, label: Oven, icon: azure/virtual-machine}\n"
    )
    (doc / "draft.md").write_text(
        (doc / "draft.md").read_text()
        + "\n```diagram\ntype: deployment\nstyle: cloud\nmodel: ../model.yaml\nview: {level: 3}\n```\n"
    )
    return repo


def test_coverage_finds_types_styles_models_and_packs(tmp_path):
    result = coverage(_repo(tmp_path))
    found = result.found
    assert "roadmap" in found["document_types"]
    assert {"swimlane", "deployment", "infra-model"} <= set(found["diagram_types"])
    assert {"outline", "cloud"} <= set(found["styles"])
    assert "azure" in found["icon_packs"]  # read from the model file the view names
    assert "sad" in result.missing["document_types"]
    assert not result.ok
    assert "✗ sad: no example" in report(result)


def test_pending_items_pass_and_stale_pending_items_fail(tmp_path):
    repo = _repo(tmp_path)
    groups = expected()
    pending = {group: [item for item in items] for group, items in groups.items()}
    (repo / "coverage.yaml").write_text(
        "pending:\n" + "".join(f"  {group}: {items}\n" for group, items in pending.items())
    )
    result = coverage(repo)
    assert not any(result.missing.values())
    assert "roadmap" in result.stale["document_types"]  # covered, so it must leave the list
    assert not result.ok
    for group, items in pending.items():
        pending[group] = [item for item in items if item not in result.found.get(group, {})]
    (repo / "coverage.yaml").write_text(
        "pending:\n" + "".join(f"  {group}: {items}\n" for group, items in pending.items())
    )
    assert coverage(repo).ok


def test_the_template_ci_runs_the_coverage_check(tmp_path):
    init_repo(tmp_path / "r")
    assert "docforge site coverage ." in (tmp_path / "r" / ".github" / "workflows" / "ci.yml").read_text()


def test_a_family_narrows_what_the_repository_must_show(tmp_path):
    security = expected("security")
    assert "incident-report" in security["document_types"]
    assert "adr" not in security["document_types"]
    assert {"attack-tree", "coverage-matrix", "incident-timeline", "dataflow"} <= set(security["diagram_types"])
    assert "deployment" not in security["diagram_types"] and "infra-model" not in security["diagram_types"]
    assert security["icon_packs"] == [] and "cloud" not in security["styles"]

    architecture = expected("architecture")
    assert "adr" in architecture["document_types"] and "incident-report" not in architecture["document_types"]
    assert "attack-tree" not in architecture["diagram_types"]
    assert {"deployment", "infra-model"} <= set(architecture["diagram_types"])
    assert "cloud" in architecture["styles"]


def test_the_catalog_entry_family_is_read(tmp_path):
    repo = _repo(tmp_path)
    (repo / "catalog-entry.json").write_text('{"family": "security"}', encoding="utf-8")
    result = coverage(repo)
    assert result.family == "security"
    assert "sad" not in result.missing["document_types"]
    assert "threat-model" in result.missing["document_types"]
