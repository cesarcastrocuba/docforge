"""Phase 10d: icons in C4 shapes, themes, D2 and the three emitters."""

from __future__ import annotations

import base64
import json

import pytest
import yaml
from diagramforge.icons import catalog

# A 1x1 transparent PNG: enough for python-pptx to read the fallback's size.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)

ALPHA_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    b'<defs><linearGradient id="paint"><stop offset="0" stop-color="#4477aa"/>'
    b'</linearGradient></defs><rect id="body" width="24" height="24" '
    b'fill="url(#paint)"/></svg>'
)
BETA_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 16">'
    b'<defs><linearGradient id="paint"><stop offset="0" stop-color="#aa4477"/>'
    b'</linearGradient></defs><rect id="body" width="32" height="16" '
    b'fill="url(#paint)"/></svg>'
)


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """A synthetic pack, a temporary cache and the two icons it indexes."""
    packs = tmp_path / "packs"
    pack = packs / "demo"
    (pack / "svg").mkdir(parents=True)
    (pack / "svg" / "alpha.svg").write_bytes(ALPHA_SVG)
    (pack / "pack.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "demo",
                "title": "Demo icons",
                "release": "1.0",
                "source_url": "",
                "archive": "zip",
                "archive_layout": "demo/<name>.svg",
                "terms": "Synthetic artwork written for this test suite.",
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (pack / "index.yaml").write_text(
        yaml.safe_dump(
            {
                "pack": "demo",
                "release": "1.0",
                "icons": [
                    {
                        "id": "demo/alpha",
                        "file": "demo/alpha.svg",
                        "title": "Alpha Service",
                        "aliases": ["alpha"],
                        "technologies": ["Kubernetes"],
                    },
                    {
                        "id": "demo/beta",
                        "file": "demo/Beta-Service.svg",
                        "title": "Beta Service",
                        "aliases": ["beta", "beta service"],
                        "technologies": ["PostgreSQL"],
                    },
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (pack / "SOURCE.md").write_text("# Synthetic demo icons\n", encoding="utf-8")
    cache = tmp_path / "cache"
    release = cache / "demo" / "1.0"
    release.mkdir(parents=True)
    (release / "alpha.svg").write_bytes(ALPHA_SVG)
    (release / "alpha@2x.png").write_bytes(PNG)
    (release / "beta.svg").write_bytes(BETA_SVG)
    (release / "beta@2x.png").write_bytes(PNG)
    (release / "manifest.json").write_text(
        json.dumps({"release": "1.0", "icons": {}}), encoding="utf-8"
    )
    monkeypatch.setattr(catalog, "PACKS_DIR", packs)
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(cache))
    catalog.clear_caches()
    yield type("Demo", (), {"packs": packs, "cache": cache, "tmp": tmp_path})
    catalog.clear_caches()


# 1. Scene geometry


# 2. Themes


# 3. SVG


# 4. DOCX and PPTX


# 5. D2


def test_print_layout_freezes_the_icon_a_frontmatter_theme_resolved(demo, tmp_path):
    from docforge import api

    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Theme probe\n"
        "doc_type: generic\n"
        "icon_theme: demo\n"
        "---\n\n"
        "```diagram\n"
        "type: c4-container\n"
        "elements:\n"
        "  - {id: api, kind: container, label: API, technology: Kubernetes}\n"
        "```\n",
        encoding="utf-8",
    )
    result = api.diagram(draft, print_layout=True)
    assert result.ok
    assert "icon: demo/alpha" in result.data["layouts"][0]
