"""``docforge site read-edition``: the GitHub edition of the cases, Markdown that github.com renders.

Run after ``docforge site build`` (with or without --documents-only), which exports every
document to `<document>/md/draft.md` with its diagrams in `md/draft_files/`. This script copies
each export to the document's own path, `<document>/draft.md`, so the relative links between
documents (`../other/draft.md`) keep working, and writes one README per case and one for the
repository. The result is published on the `read` branch by the Release workflow; nothing here
is committed to main. It moved here from the identical ``.github/scripts/read_edition.py`` of
each example repository.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)


class ReadEditionError(ValueError):
    """The edition cannot be written: the output exists or a case has no Markdown export."""


def site_url(repository: str | None = None) -> str:
    """``https://<owner>.github.io/<name>/`` for ``owner/name`` (default ``$GITHUB_REPOSITORY``)."""
    repository = os.environ.get("GITHUB_REPOSITORY", "") if repository is None else repository
    if "/" not in repository:
        return ""
    owner, name = repository.split("/", 1)
    return f"https://{owner.lower()}.github.io/{name}/"


FIELD = re.compile(r"^([A-Za-z_]+):\s*(.*)$")


def front_matter(text: str) -> tuple[dict[str, str], str]:
    """The top-level scalar fields of a YAML front matter block, and the body after it."""
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        found = FIELD.match(line)
        if found and found.group(2):
            value = found.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            fields[found.group(1)] = value
    return fields, text[match.end():].lstrip("\n")


def nested(text: str, key: str) -> dict[str, str]:
    """The scalar fields of one mapping in the front matter, such as `source:`."""
    match = FRONT_MATTER.match(text)
    if not match:
        return {}
    fields: dict[str, str] = {}
    inside = False
    for line in match.group(1).splitlines():
        if re.match(rf"^{key}:\s*$", line):
            inside = True
            continue
        if inside:
            found = re.match(r"^\s+([A-Za-z_]+):\s*(.*)$", line)
            if not found:
                break
            value = found.group(2).strip().strip("\"'")
            fields[found.group(1)] = value
    return fields


def document_page(export: Path) -> tuple[str, str]:
    """The document's title and its page: a title heading in place of the front matter."""
    fields, body = front_matter(export.read_text(encoding="utf-8"))
    title = fields.get("title", export.parent.parent.name)
    lines = [f"# {title}", ""]
    if fields.get("subtitle"):
        lines += [f"*{fields['subtitle']}*", ""]
    details = [fields[key] for key in ("author", "date") if fields.get(key)]
    if details:
        lines += [" · ".join(details), ""]
    return title, "\n".join(lines) + body


def write_edition(repo: Path, output: Path, tag: str = "", site: str = "") -> int:
    """Write the edition of ``repo`` into the new folder ``output``; return the documents written."""
    cases_dir = repo / "cases"
    if output.exists():
        raise ReadEditionError(f"{output} already exists")
    output.mkdir(parents=True)
    cases = []
    pages = 0
    for case_file in sorted(cases_dir.glob("*/case.md")):
        case = case_file.parent
        documents = []
        for export in sorted(case.rglob("md/draft.md")):
            folder = export.parent.parent
            relative = folder.relative_to(repo)
            target = output / relative
            target.mkdir(parents=True, exist_ok=True)
            title, page = document_page(export)
            (target / "draft.md").write_text(page, encoding="utf-8")
            files = export.parent / "draft_files"
            if files.is_dir():
                shutil.copytree(files, target / "draft_files")
            documents.append((folder.relative_to(case).as_posix(), title))
            pages += 1
        if not documents:
            raise ReadEditionError(f"{case.name} has no Markdown export; run docforge site build first")
        text = case_file.read_text(encoding="utf-8")
        fields, body = front_matter(text)
        source = nested(text, "source")
        lines = [body.rstrip(), "", "## Documents", ""]
        lines += [f"- [{title}]({path}/draft.md)" for path, title in documents]
        if source.get("url"):
            label = source.get("title", "Source")
            section = f", section {source['section']}" if source.get("section") else ""
            from docforge.site.build import source_web_url

            lines += ["", f"Source: [{label}]({source_web_url(source)}){section}."]
        (output / case.relative_to(repo)).mkdir(parents=True, exist_ok=True)
        (output / case.relative_to(repo) / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        cases.append((case.name, fields.get("title", case.name), fields.get("summary", "")))
    catalog = json.loads((repo / "catalog-entry.json").read_text(encoding="utf-8"))
    lines = [f"# {catalog.get('title', repo.name)}", "", catalog.get("summary", ""), ""]
    edition = f"This branch is the GitHub edition of release `{tag}`" if tag else "This branch is the GitHub edition"
    lines += [
        f"> [!NOTE]\n> {edition}: every document as Markdown with its diagrams, generated by the "
        "Release workflow. It is replaced with each release; edit the sources on `main`, not here. "
        + (f"The website with the Word, PDF and slide downloads is {site}." if site else ""),
        "",
        "| Case | Summary |",
        "| --- | --- |",
    ]
    lines += [f"| [{title}](cases/{slug}/README.md) | {summary} |" for slug, title, summary in cases]
    licence = catalog.get("licence")
    if licence:
        lines += ["", f"Content licence: {licence}. See `LICENSE` and `NOTICE.md`."]
    (output / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name in ("LICENSE", "LICENSE-CODE", "NOTICE.md"):
        if (repo / name).is_file():
            shutil.copy2(repo / name, output / name)
    return pages

