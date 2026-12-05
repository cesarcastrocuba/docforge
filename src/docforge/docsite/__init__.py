"""The DocForge site: docs, packages, document types, diagrams and samples.

Repository tooling, not a ``docforge`` command::

    uv run python -m docforge.docsite samples   # build the samples (slow, LibreOffice)
    uv run python -m docforge.docsite build     # write _docsite/
    uv run python -m docforge.docsite check     # every link and page resolves
    uv run quarto render _docsite   # its post-render step runs `docforge site chrome`
"""
