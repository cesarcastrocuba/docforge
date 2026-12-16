"""Write the DocForge site (a Quarto website) from docs/, the packs and the samples.

The site mirrors ``docs/`` (``docs/specs/`` and ``docs/schemas/`` are internal),
so a relative link between docs pages keeps working; a link to another file of
the repository becomes its GitHub URL. Generated pages are added around it:
the home page, the document types index, the Examples page and a page per
sample, and generated facts on each package and type page. Every count is read
from the packs, the reference data or the sample manifest.
"""

from __future__ import annotations

import json
import os
import re
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from coreforge.site import Link, llms_txt

from docforge.callouts import to_quarto
from docforge.design.portal import (
    Footer,
    example_sites,
    quarto_config,
    sites,
    type_page,
    write_root_files,
)
from docforge.design.seo import write_lastmod_sources
from docforge.docsite.links import LINK, rewrite
from docforge.docsite.samples import (
    CORE,
    EXAMPLES,
    REPO,
    Sample,
    load_match,
    load_samples,
)
from docforge.renderers.text_exports import example_tabs

DOCS = REPO / "docs"
INTERNAL = ("specs/", "schemas/")
WORKED_FILE = Path(__file__).with_name("worked-examples.json")


# --------------------------------------------------------------------------- data


def _packs():
    from docforge.packs import load_packs

    # Packages with the most types first; the fallback package (no family) last.
    return sorted(load_packs(), key=lambda p: (p.family is None, -len(p.doc_types), p.name))


def _version() -> str:
    from docforge.catalog.page import docforge_version

    return docforge_version()


def _reference() -> Dict[str, Any]:
    from docforge.catalog.reference import load_reference

    return load_reference()


def pack_of(doc_type: str) -> str:
    return type_page(doc_type).split("/")[1]


def all_types() -> List[str]:
    """Every document type of every pack, generic included (the hub's reference skips it)."""
    return [name for pack in _packs() for name in pack.doc_types]


def type_title(doc_type: str) -> str:
    item = _reference()["types"].get(doc_type)
    if item:
        return item["title"]
    page = DOCS / type_path(doc_type)
    if page.is_file():
        match = re.match(r"#\s+(.+?)(?:\s+\(`[^`]+`\))?\s*$", page.read_text(encoding="utf-8").splitlines()[0])
        if match:
            return match.group(1)
    return doc_type


def type_path(doc_type: str) -> str:
    """The type page's path on the site (and under docs/)."""
    return type_page(doc_type)[: -len(".html")] + ".md"


def templates_of(pack, doc_type: str) -> List[str]:
    folder = pack.root / "templates" / doc_type
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.suffix in {".html", ".docx", ".pptx"})


def commands_of(pack) -> List[Tuple[str, str]]:
    from docforge.packs import pack_commands

    found = []
    for command in pack_commands():
        module = getattr(command.callback, "__module__", "")
        if f".packs.{pack.name}." in f".{module}." or module.endswith(f"packs.{pack.name}.commands"):
            doc = (command.callback.__doc__ or "").strip().splitlines()
            found.append((command.name, doc[0] if doc else ""))
    return found


def worked_examples() -> Dict[str, List[Dict[str, str]]]:
    """Documents of the example sites by type, from the offline copy (see refresh_worked)."""
    if not WORKED_FILE.is_file():
        return {}
    return json.loads(WORKED_FILE.read_text(encoding="utf-8"))


def refresh_worked(catalog_path: Path) -> Path:
    """Rewrite worked-examples.json from the catalog (the build itself stays offline)."""
    catalog = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
    found: Dict[str, List[Dict[str, str]]] = {}
    for entry in catalog.get("repositories", []):
        base = entry["site_url"].rstrip("/")
        for case in entry["cases"]:
            for document in case["documents"]:
                found.setdefault(document["type"], []).append(
                    {
                        "title": document["title"],
                        "url": f"{base}/site/{case['slug']}/{document['slug']}.html",
                        "case": case["title"],
                        "site": entry["title"],
                    }
                )
    WORKED_FILE.write_text(json.dumps(found, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return WORKED_FILE


# --------------------------------------------------------------------------- docs pages


def published(path: str) -> Optional[str]:
    """The site path of the docs page ``path``; None when it is internal or missing."""
    if path.startswith(INTERNAL) or not path.endswith(".md") or not (DOCS / path).is_file():
        return None
    if path == "index.md":
        return "index.qmd"
    # Quarto draws a mermaid block only in a .qmd page; a .md page with one fails to render.
    if MERMAID_FENCE.search((DOCS / path).read_text(encoding="utf-8")):
        return path[: -len(".md")] + ".qmd"
    return path


def page_description(body: str, limit: int = 160) -> str:
    """The first prose paragraph as plain text, cut at a word near ``limit`` characters."""
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block or block.startswith(("#", "|", "```", "-", "*", ">", "<", "!", ":::", "1.")):
            continue
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", block)
        text = re.sub(r"[`*_]", "", " ".join(text.split()))
        if len(text) <= limit:
            return text
        return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return ""


def _title_header(text: str, extra: Optional[Dict[str, Any]] = None) -> str:
    """Move the page's first ``# Title`` into the YAML header Quarto reads, with a description."""
    match = re.match(r"\A#\s+(.+?)\s*\n+", text)
    title = match.group(1) if match else "DocForge"
    # "Architecture package (`architecture`)" reads "Architecture package" on the site: the code
    # name is a chip under the title (package_extras, type_extras), not part of the heading.
    title = re.sub(r"\s*\(`[^`]+`\)\s*$", "", title)
    body = text[match.end():] if match else text
    # The title is the page's only h1: a page that uses ``#`` again moves every heading down a level.
    from docforge.renderers.text_exports import page_headings

    body = page_headings(body)
    header = {"title": title, **(extra or {})}
    description = page_description(body)
    if description:
        header.setdefault("description", description)
    return "---\n" + yaml.safe_dump(header, sort_keys=False, allow_unicode=True) + "---\n\n" + body


def _html(block: str) -> str:
    return "\n```{=html}\n" + block + "\n```\n"


# --------------------------------------------------------------------------- pieces


def _sample_card(sample: Sample, wide: bool = False, depth: int = 0) -> str:
    up = "../" * depth
    alt = f"First page of {escape(sample.title)}"
    image = (
        f'<img src="{up}{escape(sample.previews[0])}" alt="{alt}" loading="lazy">'
        if sample.previews
        else ""
    )
    links = [f'<a href="{up}{escape(path)}">{escape(label)}</a>' for label, path in sample.files.items()]
    links.append(f'<a href="{escape(sample.source_url)}">Markdown</a>')
    template = f" · {escape(sample.template)}" if sample.template else ""
    title = escape(sample.title)
    if sample.page:
        page = f"{up}samples/{escape(sample.path)}/index.html"
        title = f'<a href="{page}">{title}</a>'
        if image:
            image = f'<a href="{page}" tabindex="-1" aria-hidden="true">{image}</a>'
        links.insert(0, f'<a href="{page}">Read</a>')
    return (
        f'<article class="df-sample{" df-wide" if wide else ""}" data-package="{escape(sample.package)}" '
        f'data-type="{escape(sample.doc_type)}">{image}<div><b>{title}</b>'
        f'<code>{escape(sample.doc_type)}</code>{template}'
        f'<div class="df-links">{" ".join(links)}</div></div></article>'
    )


def _sample_breadcrumb(sample: Sample, depth: str, title: str) -> str:
    """Where the sample sits, up to its type; the page's h1, just above, is the last step."""
    if sample.package == CORE:
        items = [
            f'<li><a href="{depth}concepts/core.html">The core</a></li>',
        ]
    else:
        pack = next((p for p in _packs() if p.name == sample.package), None)
        items = [f'<li><a href="{depth}concepts/packages.html">Packages</a></li>']
        if pack:
            items.append(f'<li><a href="{depth}packs/{escape(pack.name)}/index.html">{escape(pack.display_title)}</a></li>')
            if pack.site and pack.site.phases:
                phase = next((ph for ph in pack.site.phases if sample.doc_type in ph.types), None)
                if phase:
                    items.append(
                        f'<li><a href="{depth}{escape(phase_path(pack, phase)[:-4])}.html">{escape(phase.title)}</a></li>'
                    )
        if sample.doc_type in all_types():
            items.append(f'<li><a href="{depth}{escape(type_page(sample.doc_type))}">{escape(type_title(sample.doc_type))}</a></li>')
    return f'<nav aria-label="Breadcrumb"><ol class="df-breadcrumb">{"".join(items)}</ol></nav>'


def sample_page(sample: Sample, out: Path, examples: Path = EXAMPLES) -> Optional[str]:
    """The sample as a page of the site: a header card, its first pages, then the whole document."""
    from docforge.site.build import front_matter as split

    if not sample.page or not (out / sample.page).is_file():
        return None
    meta, body = split((out / sample.page).read_text(encoding="utf-8"))
    title = str(meta.get("title", sample.title))
    # A heading that repeats the title would show it twice.
    body = re.sub(rf"\A\s*#\s+{re.escape(title)}\s*\n+", "", body)
    # The page title is the document's; its top-level sections become level 2.
    if re.search(r"^# ", body, re.M):
        body = re.sub(r"^(#{1,5}) ", r"#\1 ", body, flags=re.M)
    # A link to another sample's draft opens that sample's page.
    body = re.sub(r"\]\(((?:\.\./|[\w.-]+/)*)draft\.md(#[^)]*)?\)", r"](\1index.qmd\2)", body)
    draft = examples / sample.path / "draft.md"
    if draft.is_file():
        from docforge.renderers.base import parse_draft_markdown
        from docforge.renderers.text_exports import diagram_sources, site_figure_tabs

        body = site_figure_tabs(body, diagram_sources(parse_draft_markdown(draft)))
    titles = {p.name: (p.display_title, p.site.colour if p.site else None) for p in _packs()}
    package, colour = titles.get(sample.package, ("Core features", None))
    style = f' style="--type: {colour}"' if colour else ""
    # One Download menu, as on a document page of an example site (owner review, round 3).
    rows = "".join(f'<li><a href="{escape(Path(path).name)}" download>{escape(label)}</a></li>'
                   for label, path in sample.files.items())
    rows += f'<li><a href="{escape(sample.source_url)}">DocForge source (draft.md)</a></li>'
    downloads = (f'<details class="df-download"><summary>Download</summary><div class="df-download-menu">'
                 f"<ul>{rows}</ul></div></details>")
    depth = "../" * (sample.path.count("/") + 2)
    type_link = f"{depth}{type_page(sample.doc_type)}" if sample.doc_type in all_types() else ""
    tag = (f'<a class="df-type-tag" href="{escape(type_link)}">{escape(sample.doc_type)}</a>' if type_link
           else f'<span class="df-type-tag">{escape(sample.doc_type)}</span>')
    pdf = sample.files.get("PDF")
    pdf_name = Path(pdf).name if pdf else ""
    breadcrumb = _sample_breadcrumb(sample, depth, sample.title)
    main = (
        f'<div class="df-doc-main">{breadcrumb}'
        f'<div class="df-doc-tags">{tag}' + (f"<span>{escape(sample.template)}</span>" if sample.template else "")
        + '</div><p class="df-doc-summary">An invented document, rebuilt with every DocForge release. '
        "Every person, company and figure in it is invented.</p>"
        f"{downloads}</div>"
    )
    preview_block = ""
    viewer = ""
    if sample.previews:
        total = len(sample.previews)
        caption = f"{total} {'page' if total == 1 else 'pages'} · view"
        first = escape(Path(sample.previews[0]).name)
        preview_block = (
            '<div class="df-doc-preview">'
            '<button type="button" class="df-preview-btn" aria-haspopup="dialog" aria-controls="df-sample-viewer">'
            f'<img src="{first}" alt="Page 1 of {escape(sample.title)}" loading="lazy">'
            f'<span class="df-preview-caption">{caption}</span>'
            "</button></div>"
        )
        pages = "".join(
            f'<img src="{escape(Path(p).name)}" alt="Page {i} of {escape(sample.title)}" loading="lazy" data-page="{i}"{"" if i == 1 else " hidden"}>'
            for i, p in enumerate(sample.previews, 1)
        )
        open_pdf = (
            f'<a class="btn btn-sm btn-outline-primary df-viewer-pdf" href="{escape(pdf_name)}" '
            'target="_blank" rel="noopener">Open PDF</a>'
            if pdf_name
            else ""
        )
        script = (
            "<script>(()=>{const btn=document.querySelector('.df-preview-btn');"
            "const dlg=document.getElementById('df-sample-viewer');if(!btn||!dlg)return;"
            "const imgs=[...dlg.querySelectorAll('.df-viewer-pages img')];"
            "const prev=dlg.querySelector('.df-viewer-prev'),next=dlg.querySelector('.df-viewer-next'),"
            "closeBtn=dlg.querySelector('.df-viewer-close'),status=dlg.querySelector('.df-viewer-status');"
            "let cur=0;"
            "const show=i=>{cur=Math.max(0,Math.min(imgs.length-1,i));"
            "imgs.forEach((im,idx)=>{im.hidden=idx!==cur;});"
            "status.textContent=`Page ${cur+1} of ${imgs.length}`;"
            "prev.disabled=cur===0;next.disabled=cur===imgs.length-1;};"
            "btn.addEventListener('click',()=>{show(0);dlg.showModal();closeBtn.focus();});"
            "closeBtn.addEventListener('click',()=>dlg.close());"
            "dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close();});"
            "dlg.addEventListener('close',()=>btn.focus());"
            "prev.addEventListener('click',()=>{show(cur-1);if(prev.disabled)next.focus();});"
            "next.addEventListener('click',()=>{show(cur+1);if(next.disabled)prev.focus();});"
            "document.addEventListener('keydown',e=>{if(!dlg.open)return;"
            "if(e.key==='ArrowLeft'){e.preventDefault();show(cur-1);}"
            "else if(e.key==='ArrowRight'){e.preventDefault();show(cur+1);}});})();</script>"
        )
        viewer = (
            f'<dialog id="df-sample-viewer" class="df-viewer" aria-label="{escape(sample.title)} pages">'
            '<div class="df-viewer-bar">'
            f'<span class="df-viewer-status" aria-live="polite">Page 1 of {total}</span>'
            '<div class="df-viewer-actions">'
            '<button type="button" class="df-viewer-prev" disabled>← Previous</button>'
            '<button type="button" class="df-viewer-next"' + (" disabled" if total == 1 else "") + '>Next →</button>'
            f"{open_pdf}"
            '<button type="button" class="df-viewer-close" aria-label="Close">Close</button>'
            "</div></div>"
            f'<div class="df-viewer-pages">{pages}</div>'
            "</dialog>"
            + script
        )
    head_cls = "df-doc-head df-has-preview" if sample.previews else "df-doc-head"
    card = f'<section class="{head_cls}"{style}>{main}{preview_block}</section>{viewer}'
    header: Dict[str, Any] = {"title": sample.title}
    if meta.get("subtitle"):
        header["subtitle"] = meta["subtitle"]
    if sample.path in MOVED_SAMPLES:
        header["aliases"] = MOVED_SAMPLES[sample.path]
    # The body sits in a div named after its type, as on the example sites (principles read as cards).
    body = f"::: {{.df-doc-{sample.doc_type}}}\n\n{body.strip()}\n\n:::\n"
    return "---\n" + yaml.safe_dump(header, sort_keys=False, allow_unicode=True) + "---\n" + _html(card) + "\n" + body



def _samples_grid(samples: List[Sample], depth: int) -> str:
    cards = "".join(_sample_card(s, any(f.endswith(".pptx") for f in s.files.values()), depth) for s in samples)
    return f'<div class="df-samples">{cards}</div>'


def _pack_card(pack, reference, samples: List[Sample], depth: int = 0) -> str:
    """A package as a card, like a repository on the hub: a cover in its colour and its facts."""
    from docforge.design.home import cover_card

    types = list(pack.doc_types)
    templates = sorted({t for name in types for t in templates_of(pack, name)})
    worked = [e for e in example_sites(pack.name)]
    facts = [f"{len(types)} {'type' if len(types) == 1 else 'types'}"]
    if templates:
        facts.append(f"{len(templates)} {'template' if len(templates) == 1 else 'templates'}")
    count = sum(1 for s in samples if s.package == pack.name)
    facts.append(f"{count} {'sample' if count == 1 else 'samples'}")
    names = ", ".join(type_title(t) for t in types[:3])
    more = f" and {len(types) - 3} more" if len(types) > 3 else ""
    up = "../" * depth
    page = f"{up}packs/{pack.name}/index.html"
    links = [f'<a href="{page}">Overview</a>']
    links += [f'<a href="{escape(e["url"])}">{escape(e["title"])}</a>' for e in worked]
    body = (
        f'<h3><a href="{page}">{escape(pack.display_title)}</a></h3>'
        f'<div class="df-meta">{escape(pack.name)} · {" · ".join(facts)}</div>'
        f"<p>{escape(pack.description or '')}</p>"
        f'<div class="df-meta">{escape(names + more)}</div>'
        f'<div class="df-links">{"".join(links)}</div>'
    )
    colour = pack.site.colour if pack.site else None
    return cover_card(href=page, kicker="Package", title=pack.display_title, foot=facts[0], body=body,
                      colour=colour, classes=f"df-pack-{pack.name}")


def package_cards(samples: List[Sample], depth: int = 0) -> str:
    """Every package as a card, in the hub's card grid."""
    reference = _reference()
    return '<div class="df-cards">' + "".join(_pack_card(p, reference, samples, depth) for p in _packs()) + "</div>"


def phase_slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def phase_path(pack, phase) -> str:
    """The phase page's path on the site."""
    return f"packs/{pack.name}/phases/{phase_slug(phase.title)}.qmd"


def _type_card(doc_type: str, up: str, pack_name: str) -> str:
    item = _reference()["types"].get(doc_type, {})
    purpose = re.sub(r"[`*]", "", item.get("purpose", "")).strip()
    follows = "".join(f"<span>{escape(s['name'])}</span>" for s in item.get("standards", []))
    return (
        f'<a class="df-type df-pack-{escape(pack_name)}" href="{up}{type_path(doc_type)[:-3]}.html">'
        f"<b>{escape(type_title(doc_type))}</b><span class=\"df-tag\">{escape(doc_type)}</span>"
        f'<span class="df-purpose">{escape(purpose)}</span>'
        + (f'<span class="df-follows">{follows}</span>' if follows else "")
        + "</a>"
    )


def phase_page(pack, phase, samples: List[Sample]) -> str:
    """One phase of a package: its types as cards; each type's page has its sample."""
    up = "../../../"
    cards = "".join(_type_card(t, up, pack.name) for t in phase.types)
    count = len(phase.types)
    parts = [
        "---\n" + yaml.safe_dump({"title": phase.title, "description": phase.summary}, sort_keys=False, allow_unicode=True)
        + "---\n\n",
        f"{phase.summary} The {count} {'type' if count == 1 else 'types'} below are usually written in this phase "
        f"of an initiative; any type can be written at any time. See the [{pack.display_title} package](../index.md) "
        "for how to run them.\n",
        _html(f'<div class="df-grid">{cards}</div>'),
    ]
    # Each type's page shows its sample and its worked examples; the phase lists the types only.
    return "\n".join(parts)


def _phase_grid(pack, reference, depth: int) -> str:
    up = "../" * depth
    if pack.site and pack.site.phases:
        groups = [(phase.title, phase.summary, list(phase.types), f"{up}{phase_path(pack, phase)[:-4]}.html")
                  for phase in pack.site.phases]
    else:
        groups = [(pack.display_title, "", list(pack.doc_types), "")]
    blocks = []
    for title, summary, names, href in groups:
        name = f'<a href="{href}">{escape(title)}</a>' if href else escape(title)
        items = "".join(
            f'<li><a href="{up}{type_path(n)[:-3]}.html">{escape(type_title(n))}</a>'
            f" <span><code>{escape(n)}</code></span></li>"
            for n in names
        )
        blocks.append(
            f'<div class="df-phase"><b>{name}</b>'
            + (f'<p class="df-phase-summary">{escape(summary)}</p>' if summary else "")
            + f"<ul>{items}</ul></div>"
        )
    return f'<div class="df-phases df-pack-{pack.name}">{"".join(blocks)}</div>'


# --------------------------------------------------------------------------- generated pages


def _shelf(samples: List[Sample]) -> list:
    """Three sample covers for the hero, one per package with the most types, in its colour."""
    from docforge.design.home import Cover

    covers = []
    for pack in _packs():
        mine = [s for s in samples if s.package == pack.name]
        if not mine:
            continue
        sample = mine[0]
        colour = pack.site.colour if pack.site else None
        covers.append(Cover(pack.display_title, sample.title, f"{type_title(sample.doc_type)} · sample", colour))
        if len(covers) == 3:
            break
    return covers


def home_page(samples: List[Sample]) -> str:
    """The DocForge home with DesignForge's shared components: hero and covers, doors, packages, features."""
    from docforge.design.home import (
        Door,
        doors,
        feature_cards,
        front_matter,
        html,
        page,
        site_hero,
    )

    packs = _packs()
    index = (DOCS / "index.md").read_text(encoding="utf-8")
    lead = re.sub(r"\A#.*\n+", "", index).split("\n\n")[0].replace("\n", " ")
    lead = re.sub(r"[*`]", "", lead)
    cases = "examples.html"
    top = site_hero(
        pill=f"One core · {len(packs)} packages",
        title="Checked documents",
        accent="from Markdown.",
        lede=lead.split(". ")[0] + ".",
        actions=[("Get started", "getting-started.html"), ("Browse the document types", "types/")],
        facts=[(str(len(packs)), "packages"), (str(len(all_types())), "document types"),
               (str(len(samples)), "samples")],
        covers=_shelf(samples),
    )
    routes = doors([
        Door("getting-started.html", "Authors", "Write a document",
             "Install, scaffold, build and check a first draft.", "Get started", "pencil"),
        Door("concepts/packages.html", "Teams", "Pick a package",
             "Architecture, security, career, decks, business or generic.", "See the packages", "layout"),
        Door(cases, "Readers", "Read worked cases",
             "Full scenarios written with DocForge.", "Open the cases", "chapter"),
    ])
    band = feature_cards("One core", "What DocForge does", [
        ("editions", "One draft, every format", "Word, PDF and PowerPoint from the same Markdown, in the Handbook style."),
        ("check", "Checked against its type", "Sections, evidence, placeholders and overflow before anything is published."),
        ("shield", "Reproducible releases", "Immutable versions with a manifest and SHA-256 checksums, rebuilt byte for byte."),
        ("door", "Local and open", "Runs on your machine with no network to build. MIT licence."),
    ])
    return page([
        front_matter("DocForge", DESCRIPTION),
        html(top + routes),
        "## Packages {#packages}\n",
        html(package_cards(samples)),
        html(band),
    ])


def types_index() -> str:
    reference = _reference()
    parts = [
        "---\ntitle: Document types\ndescription: Every document type DocForge builds, by package, with its "
        "standard, checks, templates and sample.\npage-layout: full\naliases:\n  - ../samples.html\n---\n\n"
        f"The {len(all_types())} document types, by package. Each page gives the type's "
        "sections, the standard it follows, its checks, its templates and its sample.\n"
    ]
    for pack in _packs():
        count = len(pack.doc_types)
        parts.append(
            _html(
                f'<div class="df-family df-pack-{pack.name}">'
                f'<h2 id="{pack.name}">{escape(pack.display_title)}</h2>'
                f'<span class="df-count">{count} {"type" if count == 1 else "types"}</span>'
                f'<a class="df-about" href="../packs/{pack.name}/index.html">The package →</a></div>'
                + _phase_grid(pack, reference, 1)
            )
        )
    return "\n".join(parts)


DIAGRAMFORGE_SITE = "https://cesarcastrocuba.github.io/diagramforge/"
# The diagram guide lives on DiagramForge's site; these DocForge pages were copies of it.
MOVED_DIAGRAM_PAGES = ("types.html", "gallery.html", "embedding-and-layout.html", "icons.html")
# Types that moved to another package keep their old URLs: page -> aliases, relative to the page.
MOVED_TYPE_PAGES: Dict[str, List[str]] = {
    "packs/security/types/threat-model.md": ["../../architecture/types/threat-model.html"],
}
MOVED_SAMPLES: Dict[str, List[str]] = {
    "security/threat-model": ["../../architecture/threat-model/index.html"],
}


def diagram_kinds_paragraph(pack_name: str) -> str:
    """The diagram kinds a package's documents draw, read from the installed DiagramForge's packs.

    DocForge and DiagramForge name their packs alike (``generic``, ``architecture``, ``security``):
    a document of a package draws the generic kinds and those of the diagram pack of the same name.
    """
    from diagramforge.packs import PACKS as ALL_PACKS

    PACKS = {pack.name: pack for pack in ALL_PACKS}

    def title(name: str) -> str:
        return f"[{name}]({DIAGRAMFORGE_SITE}pack-{name}.html)"

    names = [name for name in ("generic", pack_name) if name in PACKS]
    kinds = [kind for name in names for kind in PACKS[name].types]
    listed = ", ".join(f"`{kind}`" for kind in kinds)
    packs = " and ".join(title(name) for name in names)
    # Cloud styles draw deployment diagrams, so they come with the pack that has them.
    cloud = (", plus cloud styles for AWS, Azure, Google Cloud and Kubernetes"
             if "deployment" in kinds else "")
    return (f"Documents of this package draw {len(kinds)} kinds of diagram from a few lines of YAML, from "
            f"DiagramForge's {packs} diagram packs: {listed}{cloud}. Every kind of every pack, drawn beside its "
            f"YAML, is on DiagramForge's [Diagram types]({DIAGRAMFORGE_SITE}types.html) page; how DocForge "
            "places a diagram in a document is in [Diagrams](../../diagrams/index.md).\n")


# --------------------------------------------------------------------------- generated facts on docs pages


def package_extras(pack, samples: List[Sample]) -> Tuple[str, str]:
    """(before, after) the package page's prose."""
    reference = _reference()
    templates = {name: templates_of(pack, name) for name in pack.doc_types}
    chips = [f"<span><code>{escape(pack.name)}</code></span>",
             f"<span>{len(pack.doc_types)} document {'type' if len(pack.doc_types) == 1 else 'types'}</span>"]
    used = sorted({t for v in templates.values() for t in v})
    if used:
        chips.append(f"<span>Templates: {escape(', '.join(used))}</span>")
    if any(t.endswith(".pptx") for t in used):
        from docforge.deck import ALLOWED_LAYOUTS

        chips.append(f"<span>{len(ALLOWED_LAYOUTS)} slide layouts</span>")
    count = sum(1 for s in samples if s.package == pack.name)
    chips.append(f"<span>{count} {'sample' if count == 1 else 'samples'}</span>")
    before = _html(f'<div class="df-chiprow df-pack-{pack.name}">{"".join(chips)}</div>')
    # The overview orients; the lists live one level down (a page per phase, a page per type).
    phased = bool(pack.site and pack.site.phases)
    parts = []
    if not phased:
        parts += ["\n## Document types\n", _html(_phase_grid(pack, reference, 2))]
    if pack.site and pack.site.diagrams:
        parts += ["\n## Diagrams\n\n" + diagram_kinds_paragraph(pack.name)]
    commands = commands_of(pack)
    if commands:
        rows = "\n".join(f"| `docforge {name}` | {doc} |" for name, doc in commands)
        parts.append(
            f"\n## Commands of this package\n\n| Command | What it does |\n| --- | --- |\n{rows}\n\n"
            "Every core command works too; see the [command reference](../../reference/commands.md).\n"
        )
    if MATCH.get(pack.name):
        parts.append(_match_section(MATCH[pack.name]))
    worked = example_sites(pack.name)
    if worked:
        links = "\n".join(f"- [{e['title']}]({e['url']})" for e in worked)
        parts.append(f"\n## Worked cases\n\nWhole cases written with this package, on their own sites:\n\n{links}\n")
    return before, "\n".join(parts)


MATCH: Dict[str, Dict[str, list]] = {}
STATUS = {
    "covered": "Covered by the CV",
    "profile_only": "In the profile, not in the CV",
    "absent": "Not in the CV's wording",
    "not_claimable": "Not claimable (the profile's limits)",
}


def _match_section(results: Dict[str, list]) -> str:
    parts = [
        "\n## What `match` says about the sample\n\n"
        "`docforge match` compares each requirement of the offer with the CV and the profile, "
        "without a score. It is strict on purpose: a requirement counts as covered only when the CV "
        "uses every content word of it, so the table shows what to reword or leave out. "
        "This is its real output for the sample.\n"
    ]
    for cv, rows in results.items():
        lines = "\n".join(
            f"| {r['text']} | {STATUS.get(r['status'], r['status'])} | {', '.join(r['terms']) or '—'} |"
            for r in rows
        )
        parts.append(f"\n`docforge match {cv}`\n\n| Requirement | Result | Technical terms |\n| --- | --- | --- |\n{lines}\n")
    return "\n".join(parts)


def type_extras(doc_type: str, samples: List[Sample], text: str = "") -> Tuple[str, str]:
    reference = _reference()
    item = reference["types"].get(doc_type, {})
    pack = next(p for p in _packs() if p.name == pack_of(doc_type))
    chips = [f"<span><code>{escape(doc_type)}</code></span>",
             f'<a href="../index.html">{escape(pack.display_title)} package</a>']
    for standard in item.get("standards", []):
        chips.append(f"<span>{escape(standard['name'])}</span>")
    sections = item.get("sections", [])
    if sections:
        required = sum(1 for s in sections if s["required"])
        chips.append(f"<span>{len(sections)} sections, {required} required</span>")
    if item.get("checks"):
        chips.append(f"<span>{len(item['checks'])} type checks</span>")
    before = _html(f'<div class="df-chiprow df-pack-{pack.name}">{"".join(chips)}</div>')
    parts = []
    templates = templates_of(pack, doc_type)
    # A page that describes its templates itself keeps its own section.
    if templates and not re.search(r"^## Templates?\s*$", text, re.M):
        parts.append("\n## Templates\n\n" + ", ".join(f"`{t}`" for t in templates) + ".\n")
    mine = [s for s in samples if s.doc_type == doc_type and s.package != CORE]
    if mine:
        parts.append("\n## Sample\n")
        parts.append(_html(_samples_grid(mine, 3)))
    worked = worked_examples().get(doc_type, [])
    if worked:
        lines = "\n".join(f"- [{w['title']}]({w['url']}) ({w['case']}, {w['site']})" for w in worked)
        parts.append(f"\n## Worked examples\n\n{lines}\n")
    return before, "\n".join(parts)


# --------------------------------------------------------------------------- the site


def _pages(folder: str) -> List[str]:
    """The docs pages of a folder, in file-name order."""
    return sorted(f"{folder}/{p.name}" for p in (DOCS / folder).glob("*.md") if p.name != "index.md")


SECTION_INTROS = {
    "guides": ("Guides", "How to do one thing well with DocForge, from brands and callouts to long documents and releases."),
    "automation": ("Automation", "Running DocForge from agents, scripts and other tools: the agent workflow, JSON output and the MCP server."),
}


def section_index(folder: str) -> str:
    """A generated index of a docs folder: each page with its title and opening sentence."""
    title, intro = SECTION_INTROS[folder]
    cards = []
    for relative in _pages(folder):
        text = (DOCS / relative).read_text(encoding="utf-8")
        match = re.match(r"\A#\s+(.+?)\s*\n+", text)
        name = re.sub(r"\s*\(`[^`]+`\)$", "", match.group(1)) if match else relative
        summary = page_description(text[match.end():] if match else text)
        if summary.endswith(":"):
            # A paragraph that introduces a list or example: keep its complete sentences.
            sentences = re.split(r"(?<=[.!?])\s+", summary)
            summary = " ".join(sentences[:-1]) or summary.rstrip(":") + "."
        href = Path(relative).with_suffix(".html").name
        cards.append(
            f'<a class="df-type" href="{escape(href)}"><b>{escape(name)}</b>'
            f'<span class="df-purpose">{escape(summary)}</span></a>'
        )
    header = yaml.safe_dump({"title": title, "description": intro}, sort_keys=False, allow_unicode=True)
    return f"---\n{header}---\n\n{intro}\n" + _html('<div class="df-grid">' + "".join(cards) + "</div>")


DIAGRAM_BLOCK = re.compile(
    r"(?P<block>````markdown\n```diagram\n(?P<inner>.*?)\n```\n````|```yaml\n(?P<yaml>type: [a-z0-9-]+\n.*?)\n```)",
    re.S,
)


FRONTMATTER_FENCE = re.compile(r"^```yaml\n(?=---\n)", re.M)


MERMAID_FENCE = re.compile(r"^```mermaid[ \t]*$", re.M)


def mermaid_blocks(text: str) -> str:
    """A ``mermaid`` block, which GitHub draws, is drawn by Quarto on the site too."""
    return MERMAID_FENCE.sub("```{mermaid}", text)


def label_frontmatter(text: str) -> str:
    """A YAML block that opens with ``---`` is a draft's frontmatter: its code card says so."""
    return FRONTMATTER_FENCE.sub('```{.yaml filename="draft.md · frontmatter"}\n', text)


def draw_examples(text: str, target: Path, log=print) -> str:
    """Each diagram example in a docs page, drawn at site build beside its YAML.

    A ``diagram`` block shown as Markdown, or a YAML block that starts with a
    diagram ``type``, becomes two tabs: the drawing, then the block as written. The SVGs are written next to the page as
    ``<page>-diagram-<n>.svg``. A block that does not parse stays as it is.
    """
    from diagramforge.layout import build_scene
    from diagramforge.model import parse_diagram
    from diagramforge.svg import scene_to_svg

    count = 0

    def draw(match: re.Match) -> str:
        nonlocal count
        source = match.group("inner") or match.group("yaml")
        try:
            diagram = parse_diagram(source)
            svg = scene_to_svg(build_scene(diagram))
        except Exception as error:  # noqa: BLE001 - a docs example that cannot be drawn stays text
            log(f"  {target.name}: example not drawn ({error})")
            return match.group(0)
        count += 1
        name = f"{target.stem}-diagram-{count}.svg"
        target.parent.mkdir(parents=True, exist_ok=True)
        (target.parent / name).write_text(svg, encoding="utf-8")
        alt = (getattr(diagram, "alt", None) or getattr(diagram, "title", None) or "Diagram").replace('"', "'")
        label = "Markdown" if match.group("inner") else "YAML"
        return example_tabs(f'![]({name}){{fig-alt="{alt}"}}', match.group("block"), label)

    return DIAGRAM_BLOCK.sub(draw, text)


def _sidebar(samples: Optional[List[Sample]] = None) -> List[Any]:
    """Three sections, as the navbar: Get started, Packages (one section per package), Reference."""
    have = lambda p: (DOCS / p).is_file()  # noqa: E731
    contents: List[Any] = [
        {
            "section": "Get started",
            "contents": [p for p in ["getting-started.md", "concepts/core.md",
                                     "concepts/samples-and-cases.md", "concepts/stack.md"] if have(p)],
        }
    ]
    packages: List[Any] = []
    for pack in _packs():
        items: List[Any] = []
        extras = sorted(
            p.relative_to(DOCS).as_posix() for p in (DOCS / "packs" / pack.name).glob("*.md") if p.name != "index.md"
        )
        items += extras
        if pack.site and pack.site.phases:
            for phase in pack.site.phases:
                items.append({"section": phase.title, "href": phase_path(pack, phase),
                              "contents": [type_path(t) for t in phase.types]})
        else:
            items += [type_path(t) for t in pack.doc_types if have(type_path(t))]
        overview = {"href": f"packs/{pack.name}/index.md", "text": "Overview"}
        packages.append({"section": pack.display_title, "contents": [overview, *items]})
    contents.append({"section": "Packages", "contents": [{"href": "concepts/packages.md", "text": "All packages"}, *packages]})
    # Reference: everything that is not a package, grouped as the navbar's Reference menu.
    reference: List[Any] = [
        {"section": "Document types", "contents": ["types/index.qmd", "concepts/document-types.md"]},
        {"section": "Diagrams", "contents": [p for p in ["diagrams/index.md"] if have(p)]},
        _examples_section(samples or []),
        {"section": "Guides", "contents": ["guides/index.qmd", *_pages("guides")]},
        {"section": "Automation", "contents": ["automation/index.qmd", *_pages("automation")]},
        {"section": "Commands", "contents": [p for p in ["reference/commands.md", "packs/authoring.md",
                                                       "packs/pack-api.md", "packs/plugins.md", "contributing.md"] if have(p)]},
        {"section": "Contributors", "contents": [p for p in ["onboarding.md", "architecture.md", "codebase-guide.md",
                                                           "glossary.md"] if have(p)]},
    ]
    contents.append({"section": "Reference", "contents": reference})
    return _site_paths(contents)


def _examples_section(samples: List[Sample]) -> Dict[str, Any]:
    """Reference > Examples: the worked cases, then every sample page by package, so a sample's
    page is marked in the sidebar like any other page (owner review, 2026-12-09)."""
    titles = {p.name: p.display_title for p in _packs()}
    groups: List[Any] = []
    for package in [CORE, *titles]:
        pages = [{"href": f"samples/{s.path}/index.qmd", "text": s.title}
                 for s in sorted(samples, key=lambda s: s.title.lower()) if s.package == package]
        if pages:
            groups.append({"section": "The core" if package == CORE else titles[package], "contents": pages})
    return {"section": "Examples", "contents": [{"href": "examples.qmd", "text": "Worked cases"}, *groups]}


def _site_paths(item: Any) -> Any:
    """Docs pages in the sidebar are named by the path they are published at (some become .qmd)."""
    if isinstance(item, list):
        return [_site_paths(i) for i in item]
    if isinstance(item, dict):
        return {k: (_site_paths(v) if k in {"contents", "href"} else v) for k, v in item.items()}
    if isinstance(item, str) and item.endswith(".md") and (DOCS / item).is_file():
        return published(item) or item
    return item


def site_config(samples: Optional[List[Sample]] = None) -> str:
    data = sites()
    repository = data["docforge"]["repository"]
    facts = [f"DocForge {_version()}"]
    from docforge.design.portal import licence_fact

    licence = licence_fact(REPO, "Code")
    if licence:
        facts.append(licence)
    packages = [{"text": "All packages", "href": "concepts/packages.md"}] + [
        {"text": p.display_title, "href": f"packs/{p.name}/index.md"} for p in _packs()
    ]
    return quarto_config(
        current="docforge",
        title="DocForge",
        render=["*.qmd", "*.md", "**/*.qmd", "**/*.md"],
        resources=["samples/**"],
        nav=[
            {"text": "Get started", "href": "getting-started.md", "icon": "rocket-takeoff"},
            {"text": "Packages", "icon": "boxes", "menu": packages},
            {"text": "Examples", "href": "examples.qmd", "icon": "collection"},
            {
                "text": "Reference",
                "icon": "journal-code",
                "menu": [
                    {"text": "Document types", "href": "types/index.qmd", "icon": "file-earmark-text"},
                    {"text": "Diagrams", "href": "diagrams/index.md", "icon": "diagram-3"},
                    {"text": "Guides", "href": "guides/index.qmd", "icon": "book"},
                    {"text": "Automation", "href": "automation/index.qmd", "icon": "robot"},
                    {"text": "Commands", "href": "reference/commands.md", "icon": "terminal"},
                ],
            },
        ],
        footer=Footer("DocForge: Markdown in, checked Word, PDF and PowerPoint out.", facts, repository),
        repository=repository,
        sidebar={"style": "floating", "search": False, "collapse-level": 1, "contents": _sidebar(samples)},
        theme_dir="_theme",
        site_url=data["docforge"]["url"],
        description=DESCRIPTION,
    )


DESCRIPTION = (
    "DocForge turns Markdown drafts into Word, PDF and PowerPoint and checks each one against "
    "the rules of its type: one core and six packages."
)


def docsite_llms(samples: List[Sample]) -> str:
    """The DocForge site's llms.txt: packages, document types, guides and reference."""
    base = sites()["docforge"]["url"].rstrip("/")
    packages = [
        Link(p.display_title, f"{base}/packs/{p.name}/index.html", p.description or "") for p in _packs()
    ]
    types = [Link(type_title(t), f"{base}/{type_path(t)[:-3]}.html", f"`{t}`") for t in all_types()]
    def pages(folder: str) -> List[Link]:
        found = []
        for path in sorted((DOCS / folder).glob("*.md")):
            first = path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
            found.append(Link(first, f"{base}/{folder}/{path.stem}.html"))
        return found
    start = [Link("Getting started", f"{base}/getting-started.html", "install, check the environment, build a first document")]
    return llms_txt(
        "DocForge",
        DESCRIPTION,
        [
            ("Start", start + pages("concepts")),
            ("Packages", packages),
            ("Document types", types),
            ("Guides", pages("guides")),
            ("Reference", pages("reference") + pages("automation")),
            ("Optional", [Link("Document types", f"{base}/types/", f"every type, each with its sample ({len(samples)} samples)"),
                          Link("Source", sites()["docforge"]["repository"])]),
        ],
    )


def build_site(out: Path, log=print) -> Dict[str, int]:
    from docforge.design.web import write_theme

    out = Path(out)
    samples = load_samples(out)
    MATCH.clear()
    MATCH.update(load_match(out))
    missing = [s.path for s in samples if not s.files]
    if missing:
        raise FileNotFoundError("samples without built files: " + ", ".join(missing))
    write_theme(out, "_theme")
    pages: Dict[Path, str] = {}
    # The files each mirrored docs page comes from, for its sitemap date (docforge.design.seo).
    dated: Dict[str, List[str]] = {}
    by_pack = {p.name: p for p in _packs()}
    sources = sorted(DOCS.rglob("*.md"))
    for source in sources:
        relative = source.relative_to(DOCS).as_posix()
        target = published(relative)
        if target is None or target == "index.qmd":
            continue
        text = rewrite(source.read_text(encoding="utf-8"), relative, published)
        dated[Path(target).with_suffix(".html").as_posix()] = [os.path.relpath(source, out)]
        # GitHub alerts (> [!KIND]) read as callouts on GitHub; on the site they are Quarto callouts.
        text = mermaid_blocks(label_frontmatter(to_quarto(text)))
        if relative.startswith("diagrams/"):
            text = draw_examples(text, out / target, log)
        before = after = ""
        extra: Dict[str, Any] = {}
        if relative == "diagrams/index.md":
            # The diagram guide moved to DiagramForge's site; its old DocForge URLs land here.
            extra["aliases"] = list(MOVED_DIAGRAM_PAGES)
        if relative in MOVED_TYPE_PAGES:
            extra["aliases"] = MOVED_TYPE_PAGES[relative]
        if relative == "concepts/core.md":
            core = [s for s in samples if s.package == CORE]
            if core:
                after = ("\n## Samples of the core\n\nTwo invented documents that show what every package "
                         "shares: cover, contents, lists of figures and tables, glossary and annexes.\n"
                         + _html(_samples_grid(core, 1)))
        match = re.fullmatch(r"packs/([^/]+)/index\.md", relative)
        if match and match.group(1) in by_pack:
            before, after = package_extras(by_pack[match.group(1)], samples)
            text = _link_phases(text, by_pack[match.group(1)])
        if relative == "concepts/packages.md":
            text = _with_package_cards(text, samples)
        match = re.fullmatch(r"packs/([^/]+)/types/([^/]+)\.md", relative)
        if match:
            before, after = type_extras(match.group(2), samples, text)
        page = _title_header(text, extra)
        if before:
            head, _, body = page.partition("---\n\n")
            page = head + "---\n\n" + before + "\n" + body
        pages[out / target] = page.rstrip() + "\n" + after
    for pack in by_pack.values():
        for phase in (pack.site.phases if pack.site else None) or []:
            pages[out / phase_path(pack, phase)] = phase_page(pack, phase, samples)
    pages[out / "index.qmd"] = home_page(samples)
    # The Examples page: the example sites of every package, from the catalog this repository keeps.
    from docforge.catalog.catalog import load_catalog
    from docforge.catalog.page import CATALOG, examples_page

    pages[out / "examples.qmd"] = examples_page(load_catalog(REPO / CATALOG))
    for sample in samples:
        sample_qmd = sample_page(sample, out)
        if sample_qmd:
            pages[out / "samples" / sample.path / "index.qmd"] = sample_qmd
    pages[out / "types" / "index.qmd"] = types_index()
    for folder in SECTION_INTROS:
        pages[out / folder / "index.qmd"] = section_index(folder)
    pages[out / "_quarto.yml"] = site_config([s for s in samples if (out / "samples" / s.path / "index.qmd") in pages])
    write_root_files(out, sites()["docforge"]["url"], docsite_llms(samples))
    write_lastmod_sources(out, dated)
    for path, text in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    log(f"Wrote {len(pages)} files in {out}")
    return {"pages": len(pages), "samples": len(samples)}


def _link_phases(text: str, pack) -> str:
    """On the site, each phase named in the package's ``## Phases`` list links to its page."""
    for phase in (pack.site.phases if pack.site else None) or []:
        target = phase_path(pack, phase).split("/", 2)[2]
        text = re.sub(rf"^- \*\*{re.escape(phase.title)}\*\*:", f"- **[{phase.title}]({target})**:", text, count=1, flags=re.M)
    return text


def _with_package_cards(text: str, samples: List[Sample]) -> str:
    """The table of built-in packages becomes their cards on the site."""
    return re.sub(r"(## The built-in packages\n\n)\|.*?\n\n", lambda m: m.group(1) + _html(package_cards(samples, 1)) + "\n",
                  text, count=1, flags=re.S)


HREF = re.compile(r'href="([^"]+)"|src="([^"]+)"')


def check_site(out: Path) -> List[str]:
    """Every relative link and image of the generated pages resolves to a file of the site."""
    out = Path(out)
    problems = []
    for page in sorted(list(out.rglob("*.md")) + list(out.rglob("*.qmd"))):
        if any(part.startswith(("_", ".")) for part in page.relative_to(out).parts):
            continue
        text = page.read_text(encoding="utf-8")
        text = re.sub(r"```(?!\{=html\}).*?```", "", text, flags=re.S)
        text = re.sub(r"`[^`\n]*`", "", text)
        targets = [m.group(2) for m in LINK.finditer(text)]
        targets += [a or b for a, b in HREF.findall(text)]
        targets += re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", text)
        for href in targets:
            if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith(("#", "{")):
                continue
            path = href.split("#")[0]
            if not path:
                continue
            target = (page.parent / path).resolve()
            candidates = [target]
            if target.suffix == ".html":
                candidates += [target.with_suffix(".qmd"), target.with_suffix(".md")]
            if path.endswith("/"):
                candidates += [target / "index.qmd", target / "index.md"]
            if not any(c.exists() for c in candidates):
                problems.append(f"{page.relative_to(out)}: {href}")
    for doc_type in all_types():
        if not (out / type_path(doc_type)).is_file():
            problems.append(f"no page for the type {doc_type}")
    return problems
