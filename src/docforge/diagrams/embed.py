"""The diagram source carried inside exported images (platform N R13).

Every SVG ``docforge diagram`` writes holds its diagram YAML in a
``<metadata>`` element, and every PNG holds it in an ``iTXt`` chunk, so
``docforge diagram import`` gives the YAML back unchanged. ``--no-source``
leaves it out.

The reader also finds the ``mxfile`` draw.io embeds in its own SVG
(``content=`` on the root element) and PNG (a ``tEXt`` chunk named
``mxfile``) exports, which then goes through the draw.io import (R9).
"""

from __future__ import annotations

import re
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional, Tuple
from urllib.parse import unquote
from xml.sax.saxutils import escape, unescape

NAMESPACE = "urn:docforge:diagram-source"
PNG_KEYWORD = b"docforge:diagram"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_METADATA = re.compile(
    r"<metadata><docforge:source xmlns:docforge=\"" + re.escape(NAMESPACE) + r"\">"
    r"(?P<text>.*?)</docforge:source></metadata>",
    re.S,
)
_SVG_OPEN = re.compile(r"<svg\b[^>]*>")


@dataclass(frozen=True)
class EmbeddedSource:
    """What an image carries: ``docforge`` YAML or a ``drawio`` mxfile."""

    kind: str
    text: str


def embed_svg(svg: str, source: str) -> str:
    """Put the diagram YAML right after the opening ``<svg>`` tag."""
    opening = _SVG_OPEN.search(svg)
    if opening is None:
        return svg
    block = (
        f'<metadata><docforge:source xmlns:docforge="{NAMESPACE}">'
        f"{escape(source)}</docforge:source></metadata>"
    )
    return svg[: opening.end()] + block + svg[opening.end():]


def strip_svg_source(svg: str) -> str:
    """The SVG without its embedded source, as written with ``--no-source``."""
    return _METADATA.sub("", svg, count=1)


def _chunks(data: bytes) -> Iterator[Tuple[bytes, bytes, int]]:
    """``(type, body, offset)`` of each PNG chunk."""
    offset = len(PNG_SIGNATURE)
    while offset + 8 <= len(data):
        (length,) = struct.unpack(">I", data[offset: offset + 4])
        kind = data[offset + 4: offset + 8]
        yield kind, data[offset + 8: offset + 8 + length], offset
        offset += 12 + length


def _chunk(kind: bytes, body: bytes) -> bytes:
    crc = zlib.crc32(kind + body) & 0xFFFFFFFF
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)


def embed_png(data: bytes, source: str) -> bytes:
    """Add an uncompressed UTF-8 ``iTXt`` chunk with the YAML before ``IEND``."""
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    body = PNG_KEYWORD + b"\x00" + b"\x00\x00" + b"\x00" + b"\x00" + source.encode("utf-8")
    for kind, _, offset in _chunks(data):
        if kind == b"IEND":
            return data[:offset] + _chunk(b"iTXt", body) + data[offset:]
    raise ValueError("the PNG file has no IEND chunk")


def _png_text(data: bytes) -> Iterator[Tuple[bytes, str]]:
    """Keyword and text of each ``tEXt``, ``zTXt`` and ``iTXt`` chunk."""
    for kind, body, _ in _chunks(data):
        try:
            if kind == b"tEXt":
                keyword, _, text = body.partition(b"\x00")
                yield keyword, text.decode("latin-1")
            elif kind == b"zTXt":
                keyword, _, rest = body.partition(b"\x00")
                yield keyword, zlib.decompress(rest[1:]).decode("latin-1")
            elif kind == b"iTXt":
                keyword, _, rest = body.partition(b"\x00")
                compressed, rest = rest[0], rest[2:]
                _, _, rest = rest.partition(b"\x00")  # language tag
                _, _, text = rest.partition(b"\x00")  # translated keyword
                yield keyword, (zlib.decompress(text) if compressed else text).decode("utf-8")
        except (zlib.error, UnicodeDecodeError, IndexError):
            continue


def _drawio_from_svg(svg: str) -> Optional[str]:
    opening = _SVG_OPEN.search(svg)
    if opening is None:
        return None
    match = re.search(r'\bcontent="([^"]*)"', opening.group(0))
    if match is None:
        return None
    from html import unescape

    content = unescape(match.group(1))
    return content if "<mxfile" in content or "<mxGraphModel" in content else None


def read_source(path: Path) -> Optional[EmbeddedSource]:
    """The source an SVG or PNG carries, or ``None``."""
    suffix = path.suffix.lower()
    if suffix == ".svg":
        svg = path.read_text(encoding="utf-8")
        found = _METADATA.search(svg)
        if found is not None:
            return EmbeddedSource("docforge", unescape(found.group("text")))
        drawio = _drawio_from_svg(svg)
        return EmbeddedSource("drawio", drawio) if drawio else None
    if suffix == ".png":
        data = path.read_bytes()
        if not data.startswith(PNG_SIGNATURE):
            return None
        for keyword, text in _png_text(data):
            if keyword == PNG_KEYWORD:
                return EmbeddedSource("docforge", text)
            if keyword == b"mxfile":
                text = unquote(text) if text.lstrip().startswith("%3C") else text
                return EmbeddedSource("drawio", text)
    return None
