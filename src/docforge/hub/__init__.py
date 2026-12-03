"""docforge-hub: the catalog and portal of the example repositories (phase 21c).

The hub reads one ``catalog-entry.json`` per released example repository (R9),
and builds a Quarto website from it (R8): a home page, one page per document
type, a diagram gallery and a guidance page. The type pages come from the
installed DocForge, so the portal always describes the version in its footer
(R10).
"""

from docforge.hub.catalog import CatalogError, add_entry, check_catalog, load_catalog

__all__ = ["CatalogError", "add_entry", "check_catalog", "load_catalog"]
