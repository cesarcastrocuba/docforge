"""Diagrams phase 17: one infrastructure model, several views."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams.infra import (
    expand_view,
    load_model,
    register_model_dir,
    register_model_source,
)
from docforge.diagrams.layout import build_scene
from docforge.diagrams.model import DiagramError, find_diagram_blocks, parse_diagram
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.validate import check_diagram_source

PHASE17 = Path(__file__).parent / "fixtures" / "diagrams" / "phase17"
MODEL = (PHASE17 / "riverside.yaml").read_text(encoding="utf-8")
runner = CliRunner()


@pytest.fixture(autouse=True)
def _model_dir():
    register_model_dir(PHASE17)


def _view(**view) -> dict:
    return {
        "type": "deployment",
        "style": "cloud",
        "relation_labels": "technology",
        "model": "riverside.yaml",
        "view": view,
    }


def _expanded(**view) -> dict:
    return expand_view(_view(**view))[0]


def _ids(expanded: dict) -> set:
    return {e["id"] for e in expanded["elements"]} | {n["id"] for n in expanded.get("nodes", ())}


def _pairs(expanded: dict) -> dict:
    return {(r["from"], r["to"]): r for r in expanded.get("relations", ())}


# R1: the model.


def test_the_model_parses_and_draws_nothing():
    model = parse_diagram(MODEL)

    assert model.type == "infra-model" and model.id == "riverside"
    assert check_diagram_source(MODEL) == []
    scene = build_scene(model)
    assert (scene.width, scene.height) == (0.0, 0.0)


@pytest.mark.parametrize(
    "change, message",
    [
        (("contains: [firewall, vpn]", "contains: [firewall, vpn, cloud]"), "cycle"),
        (("contains: [bookings, records, reminders]", "contains: [bookings, nowhere]"), "unknown"),
        (("{from: vpn, to: firewall,", "{from: vpn, to: ghost,"), "unknown element"),
        (("moves_to: stream}", "moves_to: ghost}"), "unknown"),
        (("state: moved, moves_to: care-hub,", "state: moved, moves_to: queue,"), "must be new or kept"),
    ],
)
def test_a_broken_model_is_an_error(change, message):
    source = MODEL.replace(*change)
    assert source != MODEL
    with pytest.raises(DiagramError, match=message):
        parse_diagram(source)


def test_levels_are_inferred_from_the_kinds_and_can_be_overridden():
    from docforge.diagrams.infra import element_level, zone_level

    model = load_model("riverside.yaml")
    zones = {zone.id: zone for zone in model.zones}
    elements = {element.id: element for element in model.elements}
    assert [zone_level(zones[z]) for z in ("north", "hub", "cluster")] == [1, 2, 3]
    assert element_level(elements["vpn"], "hub") == 2
    assert element_level(elements["store"], "spoke") == 3
    assert element_level(elements["north-staff"], "north") == 2
    assert element_level(elements["insurer"], None) == 1
    raised = elements["store"].model_copy(update={"level": 2})
    assert element_level(raised, "spoke") == 2


# R2: views by level, with no element written twice.


def test_the_level_one_view_shows_sites_clouds_and_outside_systems():
    expanded = _expanded(level=1)

    assert _ids(expanded) == {"north", "cloud", "care", "insurer", "sms"}
    assert "nodes" not in expanded  # every zone is a box at this level


def test_the_level_two_view_shows_networks_and_their_gateways():
    expanded = _expanded(level=2)
    ids = _ids(expanded)

    assert {"north-lan", "spoke", "care-firewall", "care-hub"} <= ids
    assert not ids & {"bookings", "records", "store", "north-desk"}


def test_the_level_three_view_shows_the_workloads():
    expanded = _expanded(level=3)

    assert {"bookings", "records", "reminders", "store", "stream"} <= _ids(expanded)
    assert "queue" not in _ids(expanded)  # retired, replaced by the stream


def test_include_and_exclude_narrow_a_view():
    included = _ids(_expanded(level=3, include=["cluster"]))
    assert {"bookings", "records", "reminders", "cluster"} <= included
    assert not included & {"store", "north-desk", "insurer", "spoke--more"}

    excluded = _ids(_expanded(level=3, exclude=["north"]))
    assert not excluded & {"north", "north-staff", "north-desk", "north-lan"}


def test_view_at_pins_an_element():
    source = yaml.safe_dump(_view(level=1, at={"care": [0, 4]}), sort_keys=False)
    cells = {e.id: tuple(e.at) for e in parse_diagram(source).elements}

    assert cells["care"] == (0, 4)


def test_an_unknown_id_in_a_view_is_an_error():
    with pytest.raises(DiagramError, match="unknown id 'ghost'"):
        expand_view(_view(level=2, include=["ghost"]))


def test_a_view_cannot_also_list_elements():
    data = _view(level=1)
    data["elements"] = [{"id": "x", "kind": "system", "label": "X"}]
    with pytest.raises(DiagramError, match="takes its elements from the model"):
        expand_view(data)


def test_an_unknown_model_is_an_error():
    data = _view(level=1)
    data["model"] = "nowhere"
    with pytest.raises(DiagramError, match="unknown model 'nowhere'"):
        expand_view(data)


# R3: aggregation.


def test_level_one_merges_lines_by_pair_with_their_ports():
    pairs = _pairs(_expanded(level=1))

    assert set(pairs) == {
        ("north", "care"), ("care", "cloud"), ("cloud", "care"), ("cloud", "sms"), ("cloud", "insurer"),
    }
    forward, back = pairs[("care", "cloud")], pairs[("cloud", "care")]
    # A two-way pair stays two single-headed lines, one per direction.
    assert not forward.get("bidirectional") and not back.get("bidirectional")
    assert forward["technology"] == "HTTPS 443, AMQP 5671"
    assert back["technology"] == "AMQP 5671, Kafka 9092"
    assert forward["label"].endswith("(+1)") and back["label"].endswith("(+1)")


def test_a_line_inside_one_folded_box_is_dropped():
    pairs = _pairs(_expanded(level=1))

    assert ("north-staff", "north-desk") not in pairs
    assert all(source != target for source, target in pairs)


def test_hidden_elements_inside_a_shown_frame_are_summed_up():
    expanded = _expanded(level=2)
    summary = next(e for e in expanded["elements"] if e["id"] == "care-hub--more")

    assert summary["label"] == "1 queue"


def test_merging_steps_is_reported():
    source = MODEL.replace(
        "{from: bookings, to: records, label: Reads records, technology: gRPC 50051}",
        "{from: bookings, to: records, label: Reads records, technology: gRPC 50051, step: 1}",
    )
    register_model_source(source.replace("id: riverside", "id: stepped"))
    data = _view(level=1)
    data["model"] = "stepped"
    rules = {p.rule for p in check_diagram_source(yaml.safe_dump(data, sort_keys=False))}

    # The step sits on a line folded inside one box: nothing to merge yet.
    assert "infra_steps_merged" not in rules
    data["view"] = {"level": 2}
    source2 = MODEL.replace(
        "{from: bookings, to: store, label: Stores bookings, technology: PostgreSQL 5432}",
        "{from: bookings, to: store, label: Stores bookings, technology: PostgreSQL 5432, step: 2}",
    ).replace(
        "{from: reminders, to: sms, label: Sends texts, technology: HTTPS 443}",
        "{from: reminders, to: sms, label: Sends texts, technology: HTTPS 443, step: 3}",
    ).replace(
        "{from: records, to: insurer, label: Checks cover, technology: HTTPS 443}",
        "{from: records, to: insurer, label: Checks cover, technology: HTTPS 443, step: 4}\n"
        "  - {from: bookings, to: sms, label: Texts directly, technology: HTTPS 443, step: 5}",
    )
    register_model_source(source2.replace("id: riverside", "id: stepped"))
    rules = {p.rule for p in check_diagram_source(yaml.safe_dump(data, sort_keys=False))}
    assert "infra_steps_merged" in rules


# R4: focus.


def test_focus_keeps_an_element_and_its_neighbours():
    assert _ids(_expanded(focus="store")) == {"store", "bookings", "records", "spoke", "cluster", "cloud"}


def test_focus_depth_two_reaches_further():
    ids = _ids(_expanded(focus="store", depth=2))

    assert {"stream", "insurer"} <= ids


# R5: states and transition.


def test_today_shows_what_exists_now():
    ids = _ids(_expanded(level=2, as_of="today"))

    assert {"south", "hub", "firewall", "vpn"} <= ids
    assert not ids & {"care", "care-hub", "care-firewall"}


def test_target_hides_retired_and_moves_lines_to_the_new_place():
    expanded = _expanded(level=2)
    ids = _ids(expanded)

    assert not ids & {"south", "hub", "firewall", "vpn"}
    assert ("north-lan", "care-firewall") in _pairs(expanded)


def test_transition_marks_each_state_and_draws_the_migration():
    expanded = _expanded(level=3, transition=True)
    labels = {e["id"]: e["label"] for e in expanded["elements"]}
    nodes = {n["id"]: n["label"] for n in expanded["nodes"]}

    assert labels["care-firewall"].startswith("New · ")
    assert labels["queue"].startswith("Retired · ")
    assert nodes["hub"].startswith("Moving · ")
    assert nodes["south"].startswith("Retired · ")
    queue = next(e for e in expanded["elements"] if e["id"] == "queue")
    assert queue["external"] is True  # the dashed outline
    migration = _pairs(expanded)[("queue", "stream")]
    assert migration["line"] == "migration"
    assert expanded["lines"]["migration"]["dash"] == "dotted"


# R6: checks.


def test_a_retired_item_still_linked_to_a_new_one_warns():
    source = MODEL + "  - {from: south-desk, to: care-firewall, label: Still tunnels, technology: IPsec 500}\n"
    rules = {p.rule: p for p in check_diagram_source(source)}

    assert rules["infra_retired_in_use"].severity == "warning"


def test_a_moved_item_without_a_target_warns():
    source = MODEL.replace(
        "kind: network, technology: 10.10.0.0/16, state: moved, moves_to: care-hub,",
        "kind: network, technology: 10.10.0.0/16, state: moved,",
    )
    rules = {p.rule for p in check_diagram_source(source)}

    assert "infra_move_target_missing" in rules


# Equivalence: a view is exactly the hand-written block.


@pytest.mark.parametrize("view", [{"level": 1}, {"level": 2}, {"level": 3}, {"focus": "store"}])
def test_a_view_renders_like_the_equivalent_hand_written_block(view):
    data = _view(**view)
    expanded, _ = expand_view(data)
    drawn = parse_diagram(yaml.safe_dump(data, sort_keys=False))
    # The hand-written block pins the cells the view chose (phase 18 R5 may
    # keep a view in the order the model's other views share).
    cells = {element.id: list(element.at) for element in drawn.elements}
    for element in expanded["elements"]:
        element["at"] = cells[element["id"]]
    expanded["layout"] = "grid"
    by_hand_diagram = parse_diagram(yaml.safe_dump(expanded, sort_keys=False))
    # A placed figure gets the phase 16 room pass, as a block the tool placed does.
    by_hand_diagram._room = True
    by_view = scene_to_svg(build_scene(drawn))
    by_hand = scene_to_svg(build_scene(by_hand_diagram))

    assert by_view == by_hand


# Drafts: an inline model, and a model file next to the draft.


def test_an_inline_model_feeds_the_views_of_its_draft(tmp_path: Path):
    model = MODEL.replace("id: riverside", "id: inline-estate")
    draft = tmp_path / "draft.md"
    draft.write_text(
        "# Estate\n\n```diagram\n" + model + "```\n\n"
        "```diagram\ntype: deployment\nstyle: cloud\nmodel: inline-estate\nview: {level: 1}\n```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft), "-o", str(tmp_path / "svg")])

    assert result.exit_code == 0, result.output
    written = sorted(path.name for path in (tmp_path / "svg").glob("*.svg"))
    assert written == ["draft-diagram-2.svg"]  # the model block draws nothing


def test_a_model_file_is_found_next_to_the_draft(tmp_path: Path):
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "estate.yaml").write_text(MODEL, encoding="utf-8")
    draft = tmp_path / "draft.md"
    draft.write_text(
        "# Estate\n\n```diagram\ntype: deployment\nstyle: cloud\nrelation_labels: technology\n"
        "model: models/estate.yaml#riverside\nview: {level: 1}\n```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft), "--check"])

    assert result.exit_code == 0, result.output


def test_find_diagram_blocks_registers_inline_models():
    model = MODEL.replace("id: riverside", "id: found-estate")
    find_diagram_blocks("```diagram\n" + model + "```\n")

    assert load_model("found-estate").title == "Riverside clinics"
