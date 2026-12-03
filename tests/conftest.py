"""Shared pytest options.

One opt-in test downloads the vendor icon archives. It never runs by default:
``pytest --run-network`` is the explicit request.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _hermetic_icon_cache(tmp_path_factory, monkeypatch):
    """Keep the user's synced vendor icon packs out of every test.

    Without this, a developer who ran ``docforge icons sync`` sees different
    geometry from CI (and from a machine with no cache). A test that needs its
    own pack sets ``DOCFORGE_ICON_DIR`` itself, which wins over this fixture.
    """
    home = tmp_path_factory.mktemp("hermetic-cache")
    icons = home / "icons"
    icons.mkdir()
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(icons))
    monkeypatch.setenv("XDG_CACHE_HOME", str(home))


def pytest_addoption(parser):
    parser.addoption(
        "--run-network",
        action="store_true",
        default=False,
        help="Run tests marked network (downloads the vendor icon archives)",
    )


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "network: opt-in test that downloads a vendor archive"
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-network"):
        return
    skip = pytest.mark.skip(reason="network test; run with --run-network")
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip)
