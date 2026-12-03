"""Checks from the Azure Well-Architected diagram guidance and the Azure icon terms.

Each is info or a warning, so none fails a build:

- ``diagram_context_vendor_icon``: a context diagram should use generic shapes
  for external systems, not product logos.
- ``diagram_icon_product_unnamed``: an element drawn with a vendor icon should
  name that product near it, in its label, technology or description.
- ``diagram_bidirectional_arrow``: a double-headed arrow is clear only for a
  symmetric relationship; a caller and a dependency read better as one arrow
  from the caller, or two arrows.
- ``diagram_public_address`` (warning): an IP address or range outside the
  private and documentation ranges may be a real address; examples should use
  RFC 1918 space or the documentation ranges (AWS networking conventions).
- ``diagram_text_small`` (info): on a slide the smallest text prints under
  9 pt, the 12 px minimum the AWS conventions ask for.

Sources: https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams
https://learn.microsoft.com/azure/architecture/icons/ and
https://aws.github.io/aws-networking-best-practices/community/conventions/
"""

from __future__ import annotations

import re
from typing import List, Optional

# Packs whose artwork is a vendor's product icon; ``generic`` is DocForge's own.
VENDOR_PACKS = ("aws", "azure", "gcp", "k8s")
# Words that make a two-way relation symmetric: neither side is the caller.
SYMMETRIC = re.compile(
    r"\b(replicat\w*|sync\w*|synchronis\w*|synchroniz\w*|mirror\w*|peer\w*|exchang\w*|"
    r"federat\w*|gossip\w*|pair\w*)\b",
    re.IGNORECASE,
)
# Vendor words that a product name may drop: "Azure Kubernetes Service" is
# named by "Kubernetes" alone.
VENDOR_WORDS = {"azure", "amazon", "aws", "google", "cloud", "gcp", "microsoft", "service", "services"}


def _words(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip() + " "


def _names(icon_id: str) -> List[str]:
    """The names that identify an icon's product: title, aliases, id name."""
    from docforge.diagrams.icons.catalog import index_entry

    entry = index_entry(icon_id)
    names = [icon_id.split("/", 1)[1].replace("-", " ")]
    if entry is not None:
        names += [entry.title, *entry.aliases]
        core = [w for w in _words(entry.title).split() if w not in VENDOR_WORDS]
        if core:
            names.append(" ".join(core))
    return [name for name in names if name.strip()]


def _vendor(icon_id: Optional[str]) -> bool:
    return bool(icon_id) and icon_id != "none" and icon_id.split("/", 1)[0] in VENDOR_PACKS


def guidance_problems(diagram) -> list:
    from docforge.diagrams.validate import DiagramProblem

    problems = []
    context = getattr(diagram, "type", "") == "c4-context"
    for element in getattr(diagram, "elements", ()) or ():
        icon_id = getattr(element, "icon", None)
        if not _vendor(icon_id):
            continue
        if context:
            problems.append(
                DiagramProblem(
                    "diagram_context_vendor_icon",
                    f"element '{element.id}' uses the product icon '{icon_id}' in a context "
                    "diagram; a context diagram shows scope with generic shapes, so keep "
                    "product icons for the container or deployment view",
                    "info",
                    (element.id,),
                )
            )
            continue
        text = _words(
            " ".join(
                filter(
                    None,
                    (
                        element.label,
                        getattr(element, "technology", None),
                        getattr(element, "description", None),
                    ),
                )
            )
        )
        if not any(_words(name) in text for name in _names(icon_id)):
            problems.append(
                DiagramProblem(
                    "diagram_icon_product_unnamed",
                    f"element '{element.id}' uses the icon '{icon_id}' but its label, "
                    "technology and description do not name that product; name it near "
                    "the icon, for example in `technology:`",
                    "info",
                    (element.id,),
                )
            )
    for relation in getattr(diagram, "relations", ()) or ():
        if not getattr(relation, "bidirectional", False):
            continue
        if SYMMETRIC.search(relation.label or ""):
            continue
        problems.append(
            DiagramProblem(
                "diagram_bidirectional_arrow",
                f"relation '{relation.from_}' -> '{relation.to}' has an arrowhead at each "
                f"end, but '{relation.label}' does not read as symmetric; draw one arrow "
                "from the side that starts it, or two arrows",
                "info",
                (relation.from_, relation.to),
            )
        )
    return problems


# An IPv4 or IPv6 address, with an optional prefix length.
ADDRESS = re.compile(
    r"(?<![\w.:])("
    r"(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?"
    r"|(?:[0-9a-fA-F]{1,4}:){1,7}(?::|[0-9a-fA-F]{1,4})(?::[0-9a-fA-F]{0,4})*(?:/\d{1,3})?"
    r")(?![\w.:])"
)
DOCUMENTATION = (
    "192.0.2.0/24",
    "198.51.100.0/24",
    "203.0.113.0/24",
    "2001:db8::/32",
)
# Text printed under this size on a slide is reported (12 px is 9 pt).
SMALL_TEXT = 9.0


def _public(text: str) -> Optional[str]:
    import ipaddress

    try:
        network = ipaddress.ip_network(text, strict=False)
    except ValueError:
        return None
    for documented in DOCUMENTATION:
        candidate = ipaddress.ip_network(documented)
        if network.version == candidate.version and network.subnet_of(candidate):
            return None
    return text if network.is_global else None


def _texts(diagram):
    for element in getattr(diagram, "elements", ()) or ():
        for value in (element.label, getattr(element, "technology", None), getattr(element, "description", None)):
            if value:
                yield element.id, value
    frames = list(getattr(diagram, "boundaries", None) or ()) + list(getattr(diagram, "nodes", None) or ())
    for frame in frames:
        for value in (frame.label, getattr(frame, "technology", None)):
            if value:
                yield frame.id, value
    for relation in getattr(diagram, "relations", ()) or ():
        for value in (relation.label, getattr(relation, "technology", None)):
            if value:
                yield f"{relation.from_} -> {relation.to}", value


def public_address_problems(diagram) -> list:
    from docforge.diagrams.validate import DiagramProblem

    problems = []
    for owner, text in _texts(diagram):
        for match in ADDRESS.finditer(str(text)):
            address = _public(match.group(1))
            if address is None:
                continue
            problems.append(
                DiagramProblem(
                    "diagram_public_address",
                    f"'{owner}' shows the public address {address}; use a private range "
                    "(10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) or a documentation range "
                    "(192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 2001:db8::/32) unless "
                    "the real address is meant to be published",
                    "warning",
                    (owner.split(" -> ")[0],),
                )
            )
    return problems


def small_text_problems(diagram, region) -> list:
    """Info when the smallest text prints under 9 pt on its slide region."""
    from docforge.diagrams.layout import build_scene, scene_slide_font_size
    from docforge.diagrams.validate import DiagramProblem

    if getattr(diagram, "min_text", None) or getattr(diagram, "type", "") == "infra-model":
        return []  # min_text has its own warning; a model draws nothing
    try:
        printed = scene_slide_font_size(build_scene(diagram, region=region), region)
    except Exception:  # noqa: BLE001 - the block's own checks report a broken figure
        return []
    if not printed or printed >= SMALL_TEXT - 1e-6:
        return []
    return [
        DiagramProblem(
            "diagram_text_small",
            f"the smallest text prints at {printed:.1f} pt on the slide, under the "
            f"{SMALL_TEXT:g} pt (12 px) that keeps a diagram readable; set "
            f"`min_text: {SMALL_TEXT:g}` to let the tool make room, or split the figure",
            "info",
        )
    ]
