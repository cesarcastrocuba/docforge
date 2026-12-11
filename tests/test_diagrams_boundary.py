"""The diagram package keeps one door into DocForge, and DocForge a known list into it.

``src/docforge/diagrams/`` is on its way to a standalone package (owner decision of
2026-12-11: first an internal boundary, then its own repository). Two rules keep the
boundary from eroding meanwhile:

* Inward: a module of the package imports nothing from ``docforge.*`` outside
  ``docforge.diagrams``, except ``diagrams/host.py``, which may reach only the
  modules in ``HOST_MAY_IMPORT``. That file is the list of what a standalone
  package would have to be given by its caller.
* Outward: the rest of DocForge imports from the package only the names in
  ``PUBLIC_SURFACE``. A new name is a deliberate change: add it here in the same
  pull request, so the surface the standalone package must keep stays visible.
  A name no longer used must be removed, so the list only shrinks by accident.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, Iterator, Set, Tuple

SRC = Path(__file__).resolve().parents[1] / "src" / "docforge"
PACKAGE = SRC / "diagrams"
HOST = PACKAGE / "host.py"

HOST_MAY_IMPORT = {"docforge.design", "docforge.renderers.package_meta"}

PUBLIC_SURFACE: Dict[str, Set[str]] = {
    "docforge.diagrams": {
        "Diagram", "DiagramBlock", "DiagramError", "build_scene", "check_diagram",
        "check_diagram_source", "diagram_to_yaml", "draft_diagram_style", "draft_icon_theme",
        "find_diagram_blocks", "import_file", "parse_diagram", "place_diagram", "scene_to_svg",
    },
    "docforge.diagrams.capability": {"CapabilityDiagram"},
    "docforge.diagrams.compare": {"compare"},
    "docforge.diagrams.crossblock": {"document_problems"},
    "docforge.diagrams.docx": {"DiagramIds", "EMU_PER_PT", "add_scene_paragraph"},
    "docforge.diagrams.embed": {"embed_png", "embed_svg"},
    "docforge.diagrams.exports": {
        "DEFAULT_WIDTH", "FORMATS", "SUFFIXES", "export_suffix", "write_export",
    },
    "docforge.diagrams.extended5": {"EXTENDED_TYPES"},
    "docforge.diagrams.icons": {
        "IconPackError", "IconTermsError", "available_packs", "cache_root", "find_icons",
        "icon_files", "icon_problems", "icon_size_from_svg", "icons_used", "index_entry",
        "load_index", "pack_rows", "resolve_icon", "sync_pack",
    },
    "docforge.diagrams.icons.catalog": {"available_packs"},
    "docforge.diagrams.icons.theme": {"freeze_diagram_icons"},
    "docforge.diagrams.infra": {"register_model_dir"},
    "docforge.diagrams.layout": {
        "CELL_W", "GAP_X", "MARGIN", "build_scene", "max_safe_diagram_width",
    },
    "docforge.diagrams.mermaid_export": {"HEADER", "diagram_to_mermaid", "mermaid_dropped"},
    "docforge.diagrams.model": {
        "DIAGRAM_TYPES", "DiagramError", "diagram_caption", "diagram_visible_text",
        "find_diagram_blocks", "parse_diagram", "strip_diagram_blocks",
    },
    "docforge.diagrams.page": {
        "CAPTION_HEADROOM", "DEFAULT_GEOMETRY", "LANDSCAPE_LEAD_HEADROOM", "PaperGeometry",
        "figure_height", "fit_diagram", "page_geometry_for_docx", "page_geometry_for_template",
        "resolve_orientation",
    },
    "docforge.diagrams.placement": {"suggested_source"},
    "docforge.diagrams.pptx": {
        "MIN_DIAGRAM_FONT_PT", "draw_scene_on_slide", "fit_scale", "scene_min_font_size",
    },
    "docforge.diagrams.preview": {"render_scene_png"},
    "docforge.diagrams.recognise": {"with_confidence"},
    "docforge.diagrams.report": {"compare", "format_table", "measure"},
    "docforge.diagrams.svg": {"scene_description", "scene_to_svg"},
    "docforge.diagrams.validate": {"check_diagram"},
}


def _module_name(path: Path) -> str:
    parts = list(path.relative_to(SRC.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imports(path: Path) -> Iterator[Tuple[str, str, int]]:
    """Each imported (module, name, line) of a file, relative imports resolved."""
    package = _module_name(path)
    if path.name != "__init__.py":
        package = package.rpartition(".")[0]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, "*", node.lineno
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")
                base = base[: len(base) - (node.level - 1)]
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            for alias in node.names:
                yield module, alias.name, node.lineno


def _inside(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def test_the_package_reaches_docforge_only_through_its_host():
    problems = []
    for path in sorted(PACKAGE.rglob("*.py")):
        for module, _, line in _imports(path):
            if not _inside(module, "docforge") or _inside(module, "docforge.diagrams"):
                continue
            where = f"{path.relative_to(SRC)}:{line} imports {module}"
            if path != HOST:
                problems.append(f"{where}; go through docforge.diagrams.host")
            elif not any(_inside(module, allowed) for allowed in HOST_MAY_IMPORT):
                problems.append(f"{where}; host.py may import only {sorted(HOST_MAY_IMPORT)}")
    assert not problems, "\n".join(problems)


def _used_surface() -> Dict[str, Set[str]]:
    used: Dict[str, Set[str]] = {}
    for path in sorted(SRC.rglob("*.py")):
        if PACKAGE in path.parents:
            continue
        for module, name, _ in _imports(path):
            if _inside(module, "docforge.diagrams"):
                used.setdefault(module, set()).add(name)
    return used


def test_docforge_uses_only_the_listed_public_surface():
    used = _used_surface()
    extra = {m: sorted(n - PUBLIC_SURFACE.get(m, set())) for m, n in used.items()}
    extra = {m: n for m, n in extra.items() if n}
    assert not extra, f"names used outside docforge.diagrams but not in PUBLIC_SURFACE: {extra}"


def test_the_public_surface_lists_only_names_still_used():
    used = _used_surface()
    stale = {m: sorted(n - used.get(m, set())) for m, n in PUBLIC_SURFACE.items()}
    stale = {m: n for m, n in stale.items() if n}
    assert not stale, f"PUBLIC_SURFACE names no longer used outside the package: {stale}"
