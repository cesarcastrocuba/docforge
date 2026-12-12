"""Combine member PDFs into one file with a bookmark per member."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional


def _pdf_date(moment: Optional[datetime]) -> Optional[str]:
    if moment is None:
        return None
    return moment.strftime("D:%Y%m%d%H%M%S")


def combine_pdfs(
    entries: Iterable[tuple[str, Path]],
    output: Path,
    *,
    title: Optional[str] = None,
    author: Optional[str] = None,
    date: Optional[datetime] = None,
) -> Path:
    """Append each PDF in order, add one bookmark at its first page and set metadata."""
    from pypdf import PdfWriter

    output = Path(output)
    writer = PdfWriter()
    for bookmark, path in entries:
        start = len(writer.pages)
        writer.append(str(path), import_outline=False)
        writer.add_outline_item(title=bookmark, page_number=start)
    if title is not None or author is not None or date is not None:
        metadata: dict[str, str] = {}
        if title is not None:
            metadata["/Title"] = title
        if author is not None:
            metadata["/Author"] = author
        stamp = _pdf_date(date)
        if stamp is not None:
            metadata["/CreationDate"] = stamp
            metadata["/ModDate"] = stamp
        writer.add_metadata(metadata)
    # pypdf seeds /Producer on every new writer. A combined package must not name
    # the tool that stitched it, following the clean-delivery rule for PDFs.
    # ``writer.metadata`` returns a fresh view in pypdf 7, so edit the info dictionary.
    info = writer._info
    if info is not None:
        info.pop("/Producer", None)
        info.pop("/Creator", None)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as handle:
        writer.write(handle)
    return output
