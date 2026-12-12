"""The catalog of example repositories and the DocForge site's Examples page.

Each released example repository publishes a ``catalog-entry.json``;
``docforge catalog add`` lists it in ``catalog/catalog.json`` of the DocForge
repository, and the DocForge site's Examples page is written from that file.
"""

from docforge.catalog.catalog import (
    CatalogError,
    add_entry,
    check_catalog,
    load_catalog,
)

__all__ = ["CatalogError", "add_entry", "check_catalog", "load_catalog"]
