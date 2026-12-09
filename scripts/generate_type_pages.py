"""Give every document type page under docs/packs/*/types/ the same outline.

Each page reads, in this order:

1. the title and what the type is for (hand-written);
2. ``## Standards``: hand-written, or generated from the type's profile when the page has none;
3. ``## Frontmatter``, then ``## Data file`` or ``## Data files`` when the type reads one (hand-written);
4. ``## Sections``: generated from the profile, in order, with what goes in each;
5. ``## Generated content`` when the type generates tables or diagrams (hand-written);
6. any guidance of the type's own, such as a principle template (hand-written);
7. ``## Checks`` and ``## Commands``: generated from the code.

The site then adds the templates, the sample and the worked examples. Generated blocks sit
between ``<!-- generated: ... -->`` and ``<!-- /generated -->`` and are rewritten on each run.

    uv run python scripts/generate_type_pages.py          # rewrite the pages
    uv run python scripts/generate_type_pages.py --check  # fail if a page is out of date
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "packs"
PACKS = ROOT / "src" / "docforge" / "packs"

GENERATED = re.compile(r"<!-- generated: (\w+) -->\n.*?<!-- /generated -->\n", re.S)
HEADING = re.compile(r"^## (.+?)\s*$", re.M)

STANDARDS = re.compile(r"^Standards?( and Citations)?$", re.I)
FRONTMATTER = re.compile(r"^(Required )?Frontmatter( Fields| Specification)?$", re.I)
DROPPED = re.compile(
    r"^(Sections( \(.*\))?|Canonical Sections|Checks|Validation.*|Usage|CLI Usage|Commands|Scaffold|Example|Workflow"
    r")$",
    re.I,
)
GENERATED_CONTENT = re.compile(
    r"^(Generated .*|TIME from the scores|Score and bands|The context map|The `capability-map` diagram"
    r"|Checklist and generated tables)$",
    re.I,
)
DATA = re.compile(
    r"^(.* data|Data .*|Data files?|Workloads|Services|Incident instants|Work packages)$",
    re.I,
)
PLAIN_GENERATED = {"generated content", "generated marker"}

ORDER_NOTE = {
    "strict": "The sections must appear in this order; `validate` checks it.",
    "loose": "The order is a recommendation; `validate` checks that the required sections are present.",
}


def split(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """The page before its first ``##``, then each ``##`` section as (heading, body)."""
    text = GENERATED.sub("", text)
    marks = list(HEADING.finditer(text))
    if not marks:
        return text.rstrip() + "\n", []
    head = text[: marks[0].start()].rstrip() + "\n"
    sections = []
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        sections.append((mark.group(1).strip(), text[mark.end():end].strip("\n")))
    return head, sections


def demote(body: str) -> str:
    """One heading level down, for a section that becomes a ``###`` of a merged one."""
    return re.sub(r"^(#{3,5}) ", r"#\1 ", body, flags=re.M)


def merged(title: str, parts: List[Tuple[str, str]], plain: set) -> str:
    """Several hand-written sections under one ``##``: each as a ``###`` unless its name is the title's."""
    if not parts:
        return ""
    if len(parts) == 1 and parts[0][0].lower() in plain:
        return f"## {title}\n\n{parts[0][1].strip()}\n"
    blocks = [f"## {title}\n"]
    for heading, body in parts:
        if heading.lower() in plain:
            blocks.append(body.strip() + "\n")
        else:
            blocks.append(f"### {heading}\n\n{demote(body).strip()}\n")
    return "\n".join(blocks)


def block(name: str, text: str) -> str:
    return f"<!-- generated: {name} -->\n{text.rstrip()}\n<!-- /generated -->\n"


def cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def profile_of(pack: str, doc_type: str) -> Dict:
    path = PACKS / pack / "profiles" / f"{doc_type}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else {}


def sections_block(profile: Dict) -> Optional[str]:
    sections = profile.get("sections") or []
    if not sections:
        return None
    rows = []
    for number, section in enumerate(sections, 1):
        title = section.get("title", {})
        title = title.get("en", "") if isinstance(title, dict) else str(title)
        hint = section.get("hint", {})
        hint = hint.get("en", "") if isinstance(hint, dict) else str(hint or "")
        rows.append(f"| {number} | {cell(title)} | {'yes' if section.get('required') else 'no'} | {cell(hint) or '—'} |")
    note = ORDER_NOTE.get(str(profile.get("section_order", "loose")), ORDER_NOTE["loose"])
    table = "| # | Section | Required | What goes there |\n| --- | --- | --- | --- |\n" + "\n".join(rows)
    return f"## Sections\n\n{block('sections', table + chr(10) + chr(10) + note)}"


def standards_block(item: Dict) -> Optional[str]:
    standards = item.get("standards") or []
    if not standards:
        return None
    lines = "\n".join(f"- [{s['name']}]({s['url']})" if s.get("url") else f"- {s['name']}" for s in standards)
    text = f"The type follows:\n\n{lines}\n\nFollowing them is alignment with their structure and vocabulary, not a certification."
    return f"## Standards\n\n{block('standards', text)}"


def checks_block(item: Dict) -> str:
    checks = item.get("checks") or []
    if checks:
        rows = "\n".join(f"| `{c['code']}` | {c['level']} | {cell(c['when'])} |" for c in checks)
        text = ("`validate` runs these checks of the type, besides the core checks every document gets "
                "(placeholders, required sections, cross-references and page limits).\n\n"
                f"| Code | Level | When |\n| --- | --- | --- |\n{rows}")
    else:
        text = ("The type has no checks of its own; `validate` runs the core checks every document gets "
                "(placeholders, required sections, cross-references and page limits).")
    return f"## Checks\n\n{block('checks', text)}"


def commands_block(doc_type: str, numbered: bool, deck: bool) -> str:
    folder = f"workspace/{doc_type}/{'NNNN-' if numbered else ''}<slug>/"
    if deck:
        new = f'uv run docforge deck <slug> --topic "..."   # scaffold {folder.replace(doc_type, "presentation")}'
        folder = "workspace/presentation/<slug>/"
    else:
        new = f"uv run docforge new <slug> --type {doc_type}   # scaffold {folder}"
    lines = [
        new,
        f"uv run docforge build {folder}       # Word and PDF{', PowerPoint' if deck else ''}",
        f"uv run docforge validate {folder}    # structure, checks and evidence",
        f"uv run docforge lint {folder}        # depth and style warnings; never blocks",
        f"uv run docforge publish {folder}     # an immutable version with checksums",
    ]
    note = "ADR and RFC folders are numbered when they are scaffolded." if numbered else ""
    text = "```bash\n" + "\n".join(lines) + "\n```" + (f"\n\n{note}" if note else "")
    return f"## Commands\n\n{block('commands', text)}"


def page(path: Path, reference: Dict) -> str:
    pack = path.parents[1].name
    doc_type = path.stem
    item = reference["types"].get(doc_type, {})
    head, sections = split(path.read_text(encoding="utf-8"))
    standards, frontmatter, data, generated, guidance, kept_notes = [], [], [], [], [], []
    for heading, body in sections:
        if STANDARDS.match(heading):
            if body.strip():
                standards.append((heading, body))
        elif FRONTMATTER.match(heading):
            frontmatter.append(("frontmatter", body))
        elif DROPPED.match(heading):
            if heading.lower().startswith(("sections", "canonical")):
                # Prose after the list (such as a note on Spanish drafts) stays under the table.
                notes = [p for p in re.split(r"\n\s*\n", body)
                         if p.strip() and not re.match(r"\s*(- |\d+\. |\||<!--)", p)
                         and not p.lstrip().startswith(("The document skeleton", "The sections"))]
                kept_notes += notes
            continue
        elif GENERATED_CONTENT.match(heading):
            generated.append((heading, body))
        elif DATA.match(heading):
            data.append((heading, body))
        elif guidance and re.match(r"P-\d+ ", heading):
            # An example principle belongs to the principle template above it.
            last_heading, last_body = guidance[-1]
            guidance[-1] = (last_heading, f"{last_body.rstrip()}\n\n### {heading}\n\n{demote(body).strip()}")
        else:
            guidance.append((heading, body))
    parts = [head.rstrip() + "\n"]
    if standards:
        parts.append("## Standards\n\n" + "\n\n".join(b.strip() for _, b in standards) + "\n")
    else:
        generated_standards = standards_block(item)
        if generated_standards:
            parts.append(generated_standards)
    if frontmatter:
        parts.append(merged("Frontmatter", frontmatter, {"frontmatter"}))
    if data:
        plain = {"data file", "data files"}
        title = data[0][0] if len(data) == 1 and data[0][0].lower() in plain else (
            "Data file" if len(data) == 1 else "Data files")
        parts.append(merged(title, data, plain))
    profile = profile_of(pack, doc_type)
    generated_sections = sections_block(profile)
    if generated_sections:
        parts.append(generated_sections + ("\n" + "\n\n".join(n.strip() for n in kept_notes) + "\n" if kept_notes else ""))
    if generated:
        parts.append(merged("Generated content", generated, PLAIN_GENERATED))
    for heading, body in guidance:
        heading = "Templates" if heading == "Template" else heading
        parts.append(f"## {heading}\n\n{body.strip()}\n")
    parts.append(checks_block(item))
    parts.append(commands_block(doc_type, doc_type in {"adr", "rfc"}, doc_type == "presentation"))
    return "\n".join(p.rstrip() + "\n" for p in parts if p)


def main(argv: List[str]) -> int:
    sys.path.insert(0, str(ROOT / "src"))
    from docforge.catalog.reference import load_reference

    reference = load_reference()
    check = "--check" in argv
    stale = []
    for path in sorted(DOCS.glob("*/types/*.md")):
        text = page(path, reference)
        if text != path.read_text(encoding="utf-8"):
            stale.append(path.relative_to(ROOT).as_posix())
            if not check:
                path.write_text(text, encoding="utf-8")
    if check and stale:
        print("Out of date; run scripts/generate_type_pages.py:\n  " + "\n  ".join(stale))
        return 1
    print(f"{'Checked' if check else 'Wrote'} {len(list(DOCS.glob('*/types/*.md')))} type pages; {len(stale)} changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
