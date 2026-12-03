"""Import PlantUML as diagram YAML (platform N R10).

Two kinds of PlantUML file are read:

- C4-PlantUML (``Person``, ``System``, ``Container``, ``Component``, ``Rel``,
  ``System_Boundary``, ``Deployment_Node`` ...). Its macros are the ones the
  Mermaid C4 syntax copied, so the file is cleaned of PlantUML directives and
  read by the Mermaid C4 importer;
- sequence diagrams (``participant``, ``actor``, ``A -> B : message``), whose
  arrows are translated to Mermaid's before the Mermaid sequence importer reads
  them.

Any other PlantUML diagram is an error that names its type. Aliases such as
``webApp`` become DocForge ids (``web-app``).
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from docforge.diagrams.importers import (
    C4_BIDIRECTIONAL,
    C4_BOUNDARIES,
    C4_ELEMENTS,
    C4_RELATIONS,
    DiagramImportError,
    ImportedDiagram,
    split_arguments,
    import_mermaid,
)

PLANTUML_SUFFIXES = (".puml", ".plantuml", ".pu", ".iuml")
_CALL = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\((?P<args>.*)\)\s*(?P<brace>\{)?\s*$")
_START = re.compile(r"^@start(?P<kind>[a-z]+)\b", re.IGNORECASE)
_DEPLOYMENT_NODES = {"Deployment_Node", "Deployment_Node_L", "Deployment_Node_R", "Node", "Node_L", "Node_R"}
_IGNORED_CALLS = re.compile(
    r"^(LAYOUT_[A-Z_]+|SHOW_[A-Z_]+|HIDE_[A-Z_]+|AddElementTag|AddRelTag|AddBoundaryTag|"
    r"UpdateElementStyle|UpdateRelStyle|UpdateBoundaryStyle|UpdateLayoutConfig|Lay_[A-Z]+|SetPropertyHeader|AddProperty)\b"
)
_PARTICIPANT_KINDS = ("participant", "actor", "boundary", "control", "entity", "database", "collections", "queue")
_PARTICIPANT = re.compile(
    r"^(?P<kind>" + "|".join(_PARTICIPANT_KINDS) + r")\s+"
    r"(?:\"(?P<quoted>[^\"]+)\"\s+as\s+(?P<alias>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<id>[A-Za-z_][A-Za-z0-9_]*)(?:\s+as\s+(?:\"(?P<label>[^\"]+)\"|(?P<code>[A-Za-z_][A-Za-z0-9_]*)))?)"
    r"(?:\s+order\s+\d+)?(?:\s+#\S+)?\s*$"
)
_MESSAGE = re.compile(
    r"^(?P<from>[A-Za-z_][A-Za-z0-9_]*)\s*(?P<arrow>-->>|->>|-->|->|<--|<-)\s*"
    r"(?P<to>[A-Za-z_][A-Za-z0-9_]*)\s*(?::\s*(?P<label>.*))?$"
)
_ARROWS = {"->": "->>", "-->": "-->>", "->>": "-)", "-->>": "-->>"}
_FRAGMENTS = ("alt", "opt", "loop", "par", "critical", "group")
_DROPPED_SEQUENCE = re.compile(
    r"^(else\b|note\b|end note\b|activate\b|deactivate\b|autonumber\b|return\b|hnote\b|rnote\b|"
    r"ref\b|create\b|destroy\b|\.\.\.|\|\|\||==|newpage\b|box\b|end box\b)",
    re.IGNORECASE,
)
_OTHER_TYPES = [
    (re.compile(r"^(abstract\s+)?(class|interface|enum)\s"), "class"),
    (re.compile(r"^(usecase\s|\([^)]*\)\s*$|rectangle\s)"), "use case"),
    (re.compile(r"^(state\s|\[\*\])"), "state"),
    (re.compile(r"^(start|stop|:[^;]*;|if\s*\(|while\s*\()"), "activity"),
    (re.compile(r"^(component\s|\[[^\]]+\]|node\s|artifact\s|cloud\s)"), "component"),
    (re.compile(r"^object\s"), "object"),
]


def _kebab(name: str) -> str:
    """``webApp`` and ``Web_App`` become ``web-app`` (a DocForge element id)."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", name)
    return re.sub(r"[^a-z0-9_-]+", "-", text.replace("_", "-").lower()).strip("-")


def _quote(value: str) -> str:
    return '"' + value.replace('"', "'") + '"'


def _clean_lines(source: str) -> Tuple[List[Tuple[int, str]], Optional[str]]:
    """Lines without directives, comments and the @start/@end markers."""
    kept: List[Tuple[int, str]] = []
    start_kind = None
    in_block_comment = False
    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if in_block_comment:
            if "'/" in line:
                in_block_comment = False
            continue
        if line.startswith("/'"):
            in_block_comment = "'/" not in line[2:]
            continue
        if not line or line.startswith("'"):
            continue
        started = _START.match(line)
        if started:
            start_kind = started.group("kind").lower()
            continue
        if line.lower().startswith("@end"):
            continue
        if line.startswith("!") or line.lower().startswith(("skinparam", "hide ", "show ", "left to right", "top to bottom", "scale ", "caption ", "legend", "endlegend", "header", "footer")):
            continue
        kept.append((number, line))
    return kept, start_kind


def _c4_to_mermaid(lines: List[Tuple[int, str]], notes: List[str]) -> str:
    names = set()
    out: List[str] = []
    title = None
    for number, line in lines:
        if line.lower().startswith("title"):
            title = line[5:].strip().lstrip(":").strip()
            continue
        if line == "}":
            out.append("}")
            continue
        if _IGNORED_CALLS.match(line):
            notes.append(f"line {number}: ignored {line.split('(')[0]} (layout or styling only)")
            continue
        call = _CALL.match(line)
        if call is None:
            raise DiagramImportError(f"line {number}: unsupported C4-PlantUML statement '{line}'")
        name, brace = call.group("name"), call.group("brace")
        arguments = split_arguments(call.group("args"))
        # Named arguments ($tags=..., $link=..., $descr=...) are PlantUML-only.
        positional = [a for a in arguments if not a.startswith("$")]
        if len(positional) != len(arguments):
            notes.append(f"line {number}: ignored the named arguments of {name}")
        if name in _DEPLOYMENT_NODES:
            name = "Deployment_Node"
        names.add(name)
        if name in C4_RELATIONS or name in C4_BIDIRECTIONAL or name.startswith(("Rel", "BiRel")):
            if name not in C4_RELATIONS and name not in C4_BIDIRECTIONAL:
                name = "BiRel" if name.startswith("BiRel") else "Rel"
            positional[:2] = [_kebab(value) for value in positional[:2]]
        elif name in C4_ELEMENTS or name in C4_BOUNDARIES or name == "Deployment_Node":
            positional[:1] = [_kebab(value) for value in positional[:1]]
        else:
            raise DiagramImportError(f"line {number}: unsupported C4-PlantUML macro '{name}'")
        rendered = f"{name}({', '.join(_quote(value) if index else value for index, value in enumerate(positional))})"
        out.append(rendered + (" {" if brace else ""))
    if "Deployment_Node" in names:
        header = "C4Deployment"
    elif any(name.startswith("Component") for name in names):
        header = "C4Component"
    elif any(name.startswith("Container") and name != "Container_Boundary" for name in names):
        header = "C4Container"
    else:
        header = "C4Context"
    body = [header] + ([f"title {title}"] if title else []) + out
    return "\n".join(body) + "\n"


def _sequence_to_mermaid(lines: List[Tuple[int, str]], notes: List[str]) -> str:
    out = ["sequenceDiagram"]
    title = None
    for number, line in lines:
        if line.lower().startswith("title"):
            title = line[5:].strip().lstrip(":").strip()
            continue
        declared = _PARTICIPANT.match(line)
        if declared:
            kind = "actor" if declared.group("kind") == "actor" else "participant"
            if declared.group("alias"):
                identifier, label = declared.group("alias"), declared.group("quoted")
            elif declared.group("code"):
                # "participant Orders as orderDb": shown as Orders, called orderDb.
                identifier, label = declared.group("code"), declared.group("id")
            else:
                identifier, label = declared.group("id"), declared.group("label")
            text = f"{kind} {_kebab(identifier)}"
            if label or identifier != _kebab(identifier):
                text += f" as {label or identifier}"
            out.append(text)
            continue
        message = _MESSAGE.match(line)
        if message:
            source, target, arrow = message.group("from"), message.group("to"), message.group("arrow")
            if arrow.startswith("<"):
                # "B <- A" is A's message to B.
                source, target = target, source
                arrow = "->" if arrow == "<-" else "-->"
            label = (message.group("label") or "").strip() or "message"
            out.append(f"{_kebab(source)}{_ARROWS[arrow]}{_kebab(target)}: {label}")
            continue
        keyword = line.split()[0].lower()
        if keyword in _FRAGMENTS:
            kind = "critical" if keyword == "group" else keyword
            out.append(f"{kind} {line[len(keyword):].strip()}".rstrip())
            continue
        if keyword == "end":
            out.append("end")
            continue
        if _DROPPED_SEQUENCE.match(line):
            notes.append(f"line {number}: ignored '{line}' (no DocForge sequence equivalent)")
            continue
        raise DiagramImportError(f"line {number}: unsupported PlantUML sequence statement '{line}'")
    if title:
        out.insert(1, f"title {title}")
    return "\n".join(out) + "\n"


def _other_type(lines: List[Tuple[int, str]], start_kind: Optional[str]) -> Optional[str]:
    if start_kind and start_kind != "uml":
        return start_kind
    for _, line in lines:
        for pattern, name in _OTHER_TYPES:
            if pattern.match(line):
                return name
    return None


def import_plantuml(source: str, diagram_type: Optional[str] = None) -> ImportedDiagram:
    lines, start_kind = _clean_lines(source)
    if not lines:
        raise DiagramImportError("the PlantUML source is empty")
    notes: List[str] = []
    calls = [_CALL.match(line) for _, line in lines]
    names = {match.group("name") for match in calls if match}
    is_c4 = bool(
        names & (set(C4_ELEMENTS) | set(C4_BOUNDARIES) | C4_RELATIONS | _DEPLOYMENT_NODES)
        or any(name.startswith("Rel") for name in names)
    )
    if start_kind not in (None, "uml"):
        raise DiagramImportError(
            f"PlantUML @start{start_kind} diagrams are not imported; "
            "use C4-PlantUML or a sequence diagram"
        )
    if is_c4:
        mermaid = _c4_to_mermaid(lines, notes)
    elif any(_PARTICIPANT.match(line) or _MESSAGE.match(line) for _, line in lines):
        mermaid = _sequence_to_mermaid(lines, notes)
    else:
        kind = _other_type(lines, start_kind) or "unknown"
        raise DiagramImportError(
            f"PlantUML {kind} diagrams are not imported; use C4-PlantUML or a sequence diagram"
        )
    imported = import_mermaid(mermaid, diagram_type=diagram_type)
    return ImportedDiagram(imported.diagram, tuple(notes) + tuple(imported.notes))
