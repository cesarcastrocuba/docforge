"""Every diagram type takes ``alt:``; an unknown field never suggests itself."""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams.layout import build_scene
from docforge.diagrams.model import DiagramError, parse_diagram
from docforge.diagrams.svg import scene_to_svg

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"


@pytest.mark.parametrize("name", ["phase4/sequence.yaml", "swimlane.yaml", "dataflow.yaml", "container.yaml"])
def test_alt_is_the_text_alternative_of_every_type(name):
    source = (FIXTURES / name).read_text() + "alt: An invented text alternative.\n"
    assert "An invented text alternative." in scene_to_svg(build_scene(parse_diagram(source)))


def test_an_unknown_field_hint_never_names_the_same_field():
    source = (FIXTURES / "phase4" / "sequence.yaml").read_text() + "titel: Typo\n"
    with pytest.raises(DiagramError) as error:
        parse_diagram(source)
    assert "did you mean 'titel'" not in str(error.value)



def test_a_zone_drawn_as_one_box_takes_a_description(tmp_path):
    from docforge.diagrams.infra import register_model_dir
    from docforge.diagrams.validate import check_diagram_source

    (tmp_path / "estate.yaml").write_text(
        "type: infra-model\nid: estate\ntitle: Invented estate\nzones:\n"
        "  - {id: cloud, label: Cloud, kind: cloud, contains: [tenant, net]}\n"
        "  - {id: tenant, label: Tenant, kind: network, description: Licensed with no flows yet, contains: [flows]}\n"
        "  - {id: net, label: Net, kind: network, contains: [app]}\n"
        "elements:\n"
        "  - {id: flows, kind: workload, label: Flows, description: Moves files, state: new}\n"
        "  - {id: app, kind: workload, label: App, description: Serves users}\n"
    )
    register_model_dir(tmp_path)
    view = "type: deployment\nmodel: estate.yaml\nview: {as_of: today, level: 3}\n"
    # A small box prints no description, but the author can give one, so the
    # C4 check has nothing to ask for.
    assert build_scene(parse_diagram(view)).width > 0
    codes = [problem.rule for problem in check_diagram_source(view)]
    assert "diagram_missing_description" not in codes
