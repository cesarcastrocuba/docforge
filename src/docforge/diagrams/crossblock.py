"""Checks that look at several diagram blocks of one document together.

Phase 17: an element of a model that no view in the document shows is an info
``infra_element_unshown``. Phase 18 R6: two views of one model, or a block and
the block it names in ``compare_with``, must agree on the labels of their
shared elements and on the direction of their shared relations; otherwise a
warning ``infra_view_inconsistent``.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

import yaml

STATE_PREFIX = re.compile(r"^(New|Retired|Moving) · ")


def _data(source: str) -> Optional[dict]:
    try:
        data = yaml.safe_load(source)
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def _drawn(source: str):
    """Labels by id and directed relation pairs of one block, or None."""
    from docforge.diagrams.model import parse_diagram

    try:
        diagram = parse_diagram(source)
    except Exception:  # noqa: BLE001 - the block's own check reports it
        return None
    if not hasattr(diagram, "elements"):
        return None
    labels: Dict[str, str] = {}
    for element in diagram.elements:
        if element.id.endswith("--more"):
            continue  # a summary box is not a model element
        labels[element.id] = STATE_PREFIX.sub("", element.label)
    for frame in getattr(diagram, "boundaries", None) or getattr(diagram, "nodes", None) or ():
        labels[frame.id] = STATE_PREFIX.sub("", frame.label)
    pairs: Set[Tuple[str, str]] = set()
    two_way: Set[frozenset] = set()
    for relation in getattr(diagram, "relations", ()) or ():
        if getattr(relation, "line", None) == "migration":
            continue
        if relation.bidirectional:
            two_way.add(frozenset((relation.from_, relation.to)))
        else:
            pairs.add((relation.from_, relation.to))
    return getattr(diagram, "id", None), labels, pairs, two_way


def _disagreements(first, second) -> List[str]:
    _, labels_a, pairs_a, two_a = first
    _, labels_b, pairs_b, two_b = second
    found = []
    for element in sorted(set(labels_a) & set(labels_b)):
        if labels_a[element] != labels_b[element]:
            found.append(
                f"'{element}' is labelled '{labels_a[element]}' in one and "
                f"'{labels_b[element]}' in the other"
            )
    for source, target in sorted(pairs_a):
        reverse = (target, source)
        if (
            reverse in pairs_b
            and (source, target) not in pairs_b
            and reverse not in pairs_a
            and frozenset((source, target)) not in two_a | two_b
        ):
            found.append(f"the line between '{source}' and '{target}' points the other way")
    return found


def document_problems(sources: Sequence[str]):
    """Problems that need every block of a document, as (block index, problem)."""
    from docforge.diagrams.validate import DiagramProblem

    problems: List[Tuple[int, DiagramProblem]] = []
    datas = [_data(source) for source in sources]
    views: Dict[str, List[int]] = {}
    model_blocks: Dict[str, int] = {}
    for index, data in enumerate(datas):
        if data is None:
            continue
        if data.get("type") == "infra-model" and isinstance(data.get("id"), str):
            model_blocks[data["id"]] = index
        elif data.get("type") == "deployment" and isinstance(data.get("model"), str):
            views.setdefault(data["model"].strip(), []).append(index)

    drawn: Dict[int, object] = {}

    def drawn_of(index: int):
        if index not in drawn:
            drawn[index] = _drawn(sources[index])
        return drawn[index]

    from docforge.diagrams.infra import load_model, shown_ids

    for reference, indexes in views.items():
        try:
            model = load_model(reference)
        except Exception:  # noqa: BLE001 - each view reports its own model error
            continue
        shown: Set[str] = set()
        for index in indexes:
            try:
                shown |= shown_ids(datas[index])
            except Exception:  # noqa: BLE001
                continue
        unshown = [e.id for e in model.elements if e.id not in shown]
        if unshown:
            at = model_blocks.get(reference.split("#")[-1], indexes[0])
            problems.append(
                (
                    at,
                    DiagramProblem(
                        "infra_element_unshown",
                        f"no view of model '{model.id}' in this document shows "
                        + ", ".join(f"'{e}'" for e in unshown),
                        "info",
                        tuple(unshown),
                    ),
                )
            )
        for position, first in enumerate(indexes):
            for second in indexes[position + 1 :]:
                _report(problems, first, second, drawn_of, DiagramProblem)

    ids = {}
    for index in range(len(sources)):
        if datas[index] is not None and isinstance(datas[index].get("id"), str):
            ids[datas[index]["id"]] = index
    for index, data in enumerate(datas):
        if data is None or not data.get("compare_with"):
            continue
        other = ids.get(str(data["compare_with"]))
        if other is None:
            problems.append(
                (
                    index,
                    DiagramProblem(
                        "infra_view_inconsistent",
                        f"compare_with names '{data['compare_with']}', which is no block id "
                        "in this document",
                        "warning",
                    ),
                )
            )
            continue
        _report(problems, index, other, drawn_of, DiagramProblem)
    return problems


def _report(problems, first: int, second: int, drawn_of, problem_type) -> None:
    a, b = drawn_of(first), drawn_of(second)
    if a is None or b is None:
        return
    for text in _disagreements(a, b):
        problems.append(
            (
                second if first < second else first,
                problem_type(
                    "infra_view_inconsistent",
                    f"diagrams {first + 1} and {second + 1} disagree: {text}",
                    "warning",
                ),
            )
        )
