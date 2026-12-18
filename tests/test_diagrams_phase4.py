"""Tests for phase 4: C4 component, deployment and sequence diagrams."""

from __future__ import annotations

import shutil
from pathlib import Path

from docforge.validate.checker import DocumentValidator

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"


# Examples and rendering


# Validation


# Geometry


# Evidence and imports


def test_evidence_sees_a_technology_only_in_a_deployment_node(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "published").mkdir()
    (tmp_path / "resources" / "curriculum").mkdir(parents=True)
    shutil.copyfile(FIXTURES / "profile.md", tmp_path / "resources" / "curriculum" / "profile.md")
    draft = tmp_path / "workspace" / "curriculum" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Deployment evidence\ndoc_type: curriculum\nlanguage: en\n---\n\n"
        "## Experience\n\nDesigned the payments platform.\n\n"
        "```diagram\n"
        "type: deployment\n"
        "nodes:\n"
        "  - {id: cloud, label: Cloud, technology: Kubernetes, contains: [api]}\n"
        "elements:\n"
        "  - {id: api, kind: container, label: API, at: [0, 0]}\n"
        "```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    issue = next(issue for issue in report.issues if issue.rule == "evidence_name")
    assert "Kubernetes" in issue.message
