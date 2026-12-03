"""Scaffold new drafts from the project's contact details and each pack's templates."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import ValidationError

from docforge.packs import (
    PackError,
    application_doc_types,
    frontmatter_model,
    pack_for,
    render_scaffold,
    scaffold_path,
    scaffolded_doc_types,
)
from docforge.profiles import get_profile

CONTACT_RELATIVE_PATH = Path("resources") / "contact.yaml"
CONTACT_EXAMPLE_RELATIVE_PATH = Path("resources") / "contact.example.yaml"
REQUIRED_CONTACT_FIELDS = ("name", "email", "phone")
OPTIONAL_CONTACT_FIELDS = ("location", "linkedin", "github")

_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class ScaffoldError(RuntimeError):
    """A new application cannot be created; the message is meant for the end user."""


def is_spanish(language: str) -> bool:
    return language.lower().startswith("es")


def load_contact(root: Path) -> Dict[str, Any]:
    """Read resources/contact.yaml and require the fields a valid draft needs."""
    contact_path = root / CONTACT_RELATIVE_PATH
    if not contact_path.is_file():
        example = root / CONTACT_EXAMPLE_RELATIVE_PATH
        raise ScaffoldError(
            f"Missing contact details: {contact_path} does not exist. Create it with "
            f"these fields: {', '.join(REQUIRED_CONTACT_FIELDS)} "
            f"(optional: {', '.join(OPTIONAL_CONTACT_FIELDS)}). "
            f"See {example} for an example."
        )

    try:
        data = yaml.safe_load(contact_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise ScaffoldError(f"Cannot read {contact_path}: {error}") from error

    if not isinstance(data, dict):
        raise ScaffoldError(
            f"{contact_path} must be a YAML mapping with these fields: "
            f"{', '.join(REQUIRED_CONTACT_FIELDS)}."
        )

    missing = [
        field
        for field in REQUIRED_CONTACT_FIELDS
        if not str(data.get(field) or "").strip()
    ]
    if missing:
        raise ScaffoldError(
            f"{contact_path} is missing required field(s): {', '.join(missing)}. "
            f"Add them as plain keys: name, email, phone "
            f"(optional: {', '.join(OPTIONAL_CONTACT_FIELDS)})."
        )
    return data


def validate_slug(slug: str) -> str:
    """Reject slugs that could escape workspace/<domain>/."""
    if not _SLUG_PATTERN.fullmatch(slug or ""):
        raise ScaffoldError(
            f"Invalid offer slug '{slug}'. Use letters, digits, dots, hyphens or "
            "underscores, starting with a letter or digit."
        )
    return slug


def contact_fields(contact: Dict[str, Any]) -> Dict[str, Any]:
    """Contact details without the person's name, which is the document title."""
    return {
        key: value
        for key, value in contact.items()
        if key != "name" and value not in (None, "")
    }


def _values(
    contact: Dict[str, Any], company: str, role: str, language: str
) -> Dict[str, Any]:
    return {
        "contact": contact,
        "contact_fields": contact_fields(contact),
        "company": company,
        "role": role,
        "language": language,
        "spanish": is_spanish(language),
    }


def create_application(
    root: Path,
    slug: str,
    company: str,
    role: str,
    language: str = "en",
) -> List[Path]:
    """Create every scaffolded draft for one offer, without overwriting any file."""
    validate_slug(slug)
    contact = load_contact(root)

    try:
        documents = [
            (doc_type, root / "workspace" / doc_type / slug / "draft.md")
            for _, doc_type in scaffolded_doc_types(root)
        ]
    except PackError as error:
        raise ScaffoldError(str(error)) from error
    if not documents:
        raise ScaffoldError(
            "No pack provides a scaffold, so there is nothing to create. "
            "Add a pack with a scaffolds/<doc_type>.md file."
        )

    existing = [path for _, path in documents if path.exists()]
    if existing:
        listing = ", ".join(str(path) for path in existing)
        raise ScaffoldError(
            f"Refusing to overwrite existing draft(s): {listing}. "
            "Remove them or choose another slug."
        )

    # Build and validate every draft before writing anything.
    payloads = []
    for doc_type, path in documents:
        try:
            template = scaffold_path(doc_type, root)
            content = render_scaffold(template, **_values(contact, company, role, language))
            model = frontmatter_model(doc_type, root)
        except (PackError, OSError, ValueError) as error:
            raise ScaffoldError(f"Cannot create '{doc_type}' draft: {error}") from error
        frontmatter = _frontmatter_of(content)
        try:
            model.model_validate(frontmatter)
        except ValidationError as error:
            raise ScaffoldError(f"Generated frontmatter is invalid: {error}") from error
        payloads.append((path, content))

    created: List[Path] = []
    for path, content in payloads:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        created.append(path)
    return created


def _frontmatter_of(content: str) -> Dict[str, Any]:
    """The YAML mapping at the top of a scaffolded draft, for validation."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        raise ScaffoldError("The pack scaffold does not start with YAML frontmatter")
    data = yaml.safe_load(match.group(1)) or {}
    if not isinstance(data, dict):
        raise ScaffoldError("The pack scaffold frontmatter must be a YAML mapping")
    return data


def _dump_frontmatter(data: Dict[str, Any]) -> str:
    return f"---\n{yaml.safe_dump(data, sort_keys=False, allow_unicode=True)}---\n\n"


def next_document_number(root: Path, doc_type: str, id_field: str) -> int:
    """The next free number in ``workspace/<doc_type>/``, from folder prefixes and ids."""
    base = root / "workspace" / doc_type
    if not base.is_dir():
        return 1
    found_ids: List[int] = []
    for item in base.iterdir():
        if not item.is_dir():
            continue
        prefix = re.match(r"^(\d+)", item.name)
        if prefix:
            found_ids.append(int(prefix.group(1)))
        draft = item / "draft.md"
        if draft.is_file():
            try:
                match = re.match(r"^---\s*\n(.*?)\n---\s*\n", draft.read_text(encoding="utf-8"), re.DOTALL)
                data = yaml.safe_load(match.group(1)) if match else None
                if isinstance(data, dict) and id_field in data:
                    found_ids.append(int(data[id_field]))
            except (OSError, ValueError, TypeError, yaml.YAMLError):
                continue
    return max(found_ids, default=0) + 1


def next_adr_id(root: Path) -> int:
    """Find the next available ADR integer ID by inspecting workspace/adr/."""
    return next_document_number(root, "adr", "adr_id")


def create_document_scaffold(
    root: Path,
    slug: str,
    doc_type: str,
    company: Optional[str] = None,
    role: Optional[str] = None,
    language: str = "en",
    kind: Optional[str] = None,
) -> List[Path]:
    """Create one draft of a given doc type, with the pack scaffold or profile sections.

    ``kind`` picks a variant for a type that has one, such as the architecture
    contract's ``contract`` beside its default ``statement-of-work``.
    """
    validate_slug(slug)
    profile = get_profile(doc_type, root)
    if kind and "kind" not in frontmatter_model(doc_type, root).model_fields:
        raise ScaffoldError(f"'{doc_type}' has no kinds; drop --kind")

    target_slug = slug
    numbering: Dict[str, Any] = {}
    try:
        id_field = pack_for(doc_type, root).id_field(doc_type)
    except PackError:
        id_field = None
    if id_field:
        number = next_document_number(root, doc_type, id_field)
        target_slug = f"{number:04d}-{slug}"
        # ``number`` and ``number_padded`` for any numbered type; ``adr_num`` for older scaffolds.
        numbering = {
            id_field: number,
            "number": number,
            "number_padded": f"{number:04d}",
            f"{doc_type.replace('-', '_')}_num": f"{number:04d}",
        }

    target_path = root / "workspace" / doc_type / target_slug / "draft.md"
    if target_path.exists():
        raise ScaffoldError(f"Refusing to overwrite existing draft: {target_path}")

    try:
        contact = load_contact(root)
    except ScaffoldError:
        contact = {}

    # A pack scaffold is the domain's own draft: use it when provided.
    template = scaffold_path(doc_type, root)
    if template is not None:
        try:
            extra_vals: Dict[str, Any] = {
                "slug": slug,
                "target_slug": target_slug,
                "today": date.today().isoformat(),
                "kind": kind or "",
                **numbering,
            }
            content = render_scaffold(
                template,
                **_values(contact, company or "", role or "", language),
                **extra_vals,
            )
            frontmatter_model(doc_type, root).model_validate(_frontmatter_of(content))
        except (PackError, OSError, ValueError, ValidationError) as error:
            raise ScaffoldError(f"Cannot create '{doc_type}' draft: {error}") from error
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(content, encoding="utf-8")
        return [target_path]

    title = f"{company or slug.title()}"
    if doc_type == "proposal":
        title = (
            f"Propuesta Técnica y Económica: {company or 'Cliente'}"
            if is_spanish(language)
            else f"Technical and Commercial Proposal: {company or 'Client'}"
        )

    model = frontmatter_model(doc_type, root)
    accepted = set(model.model_fields)
    frontmatter: Dict[str, Any] = {
        "title": title,
        "doc_type": doc_type,
        "language": language,
        "template": profile.default_template,
    }
    if company:
        if "client" in accepted:
            frontmatter["client"] = company
        if "target_company" in accepted:
            frontmatter["target_company"] = company
    if role:
        if "target_role" in accepted:
            frontmatter["target_role"] = role
        frontmatter["subtitle"] = role
    if doc_type == "proposal":
        from datetime import date as dt_date, timedelta

        today = dt_date.today().isoformat()
        valid = (dt_date.today() + timedelta(days=30)).isoformat()
        frontmatter.setdefault("client", company or "Cliente")
        frontmatter.setdefault("reference", f"PROP-{slug.upper()}-001")
        frontmatter.setdefault("date", today)
        frontmatter.setdefault("valid_until", valid)

    if contact:
        frontmatter["contact"] = contact_fields(contact)

    # Generate body
    body_lines: List[str] = []
    if profile.sections:
        for sec in profile.sections:
            if sec.id in ("cover", "toc"):
                continue
            sec_title = sec.title.get(language, sec.title.get("en", sec.id.title()))
            sec_hint = sec.hint.get(language, sec.hint.get("en", ""))
            body_lines.append(f"# {sec_title} {{#sec-{sec.id}}}\n")
            if sec_hint:
                body_lines.append(f"<!-- {sec_hint} -->\n")
            else:
                body_lines.append("[TODO]\n")
            body_lines.append("\n")
    else:
        body_lines.append("# Introducción\n\n[TODO]\n")

    try:
        model.model_validate(frontmatter)
    except ValidationError as error:
        raise ScaffoldError(f"Generated frontmatter is invalid: {error}") from error
    content = _dump_frontmatter(frontmatter) + "".join(body_lines)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(content, encoding="utf-8")
    return [target_path]
