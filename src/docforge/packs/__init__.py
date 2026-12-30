"""Domain packs: the unit of domain knowledge.

A pack declares its document types, frontmatter fields, profiles, templates,
scaffolds and optional commands and validation checks. The core only knows the
registry, so a new domain plugs in without touching it.

Discovery order, highest first: a project's ``packs/<name>/`` folder, an installed
``docforge.packs`` entry point, then the built-in packs beside this module. Within
one source a document type may be declared only once; across sources the higher
one wins, like project profiles over the built-in profile.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Type, Union

import yaml
from jinja2 import Environment, StrictUndefined
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    create_model,
    field_validator,
)

from docforge.configuration import parse_configuration
from docforge.models.document import DocumentFrontmatter

BUILTIN_PACK_DIR = Path(__file__).resolve().parent
PACK_MANIFEST = "pack.yaml"
PROJECT_PACK_DIR = "packs"
ENTRY_POINT_GROUP = "docforge.packs"
# Versions of the pack API (docs/packs/pack-api.md) this DocForge reads.
SUPPORTED_PACK_API = (1,)
HOOKS_MODULE = "hooks"

SOURCE_PROJECT = "project"
SOURCE_ENTRY_POINT = "entry-point"
SOURCE_BUILTIN = "built-in"
# Highest precedence first.
SOURCE_ORDER = (SOURCE_PROJECT, SOURCE_ENTRY_POINT, SOURCE_BUILTIN)

_MODULE_CACHE: Dict[Tuple[str, str], Any] = {}
_MODEL_CACHE: Dict[Tuple[str, str, int], Type[BaseModel]] = {}


class PackError(ValueError):
    """A pack cannot be loaded or used; the message is meant for the end user."""


@dataclass(frozen=True)
class PackCommand:
    """A Typer command a pack adds to the CLI.

    ``after`` names the core command it follows, so the help order stays stable.
    """

    name: str
    callback: Callable[..., Any]
    after: Optional[str] = None
    order: int = 0


class NumberedSpec(BaseModel):
    """The long form of a ``numbered`` entry: the id field and a reference prefix."""

    model_config = ConfigDict(extra="forbid")

    field: str = Field(..., min_length=1, description="Frontmatter field that holds the number")
    prefix: Optional[str] = Field(
        None, pattern=r"^[A-Z][A-Z0-9]*$", description="Reference prefix, such as ADR in ADR-0003"
    )


class FamilySpec(BaseModel):
    """Where a pack's types sit on the hub and in example repositories."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=r"^[a-z][a-z0-9-]*$")
    title: str = Field(..., min_length=1)
    repositories: bool = Field(False, description="Example repositories may use this family")
    new_command: bool = Field(False, description="The hub suggests `docforge new` for its types")
    diagram_packs: List[str] = Field(
        default_factory=list,
        description="DiagramForge packs its documents draw besides generic; empty means the one named like the family",
    )


class PhaseSpec(BaseModel):
    """One group of document types on the DocForge site (an architecture lifecycle phase)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1)
    summary: str = ""
    types: List[str] = Field(..., min_length=1)


class SiteSpec(BaseModel):
    """How the sites show this pack: its name, colour, type groups and reading order."""

    model_config = ConfigDict(extra="forbid")

    order: List[str] = Field(default_factory=list, description="Example site reading order")
    title: Optional[str] = Field(None, description="Display name on the DocForge site")
    colour: Optional[str] = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$", description="Package colour")
    icon: Optional[str] = Field(None, pattern=r"^[a-z0-9-]+$", description="Bootstrap Icons name in the site menus")
    phases: List[PhaseSpec] = Field(default_factory=list, description="Types grouped on the site")
    diagrams: bool = Field(False, description="The package overview shows the diagram types its documents draw")
    roles: Dict[str, str] = Field(
        default_factory=dict, description="The role that usually writes each type, as a guide (any role may write any type)"
    )


class PackSpec(BaseModel):
    """The validated shape of ``pack.yaml``."""

    model_config = ConfigDict(extra="forbid")

    pack_api: int = Field(1, description="Version of the pack API the pack is written for")
    name: str = Field(..., description="Stable pack name")
    version: str = Field("1.0.0", description="Pack version")
    description: str = Field("", description="One line about the domain")
    doc_types: List[str] = Field(..., min_length=1, description="Document types this pack owns")
    default_doc_type: Optional[str] = Field(None, description="Doc type used when none is named")
    application: bool = Field(
        False, description="True when the doc types form one application (CV plus letter)"
    )
    resources: Optional[str] = Field(None, description="Resources folder, relative to the project")
    numbered: Dict[str, Union[str, NumberedSpec]] = Field(
        default_factory=dict,
        description="Doc types whose drafts live in NNNN-<slug> folders, mapped to their id field",
    )
    family: Optional[FamilySpec] = Field(None, description="Hub and example repository family")
    site: Optional[SiteSpec] = Field(None, description="Example site reading order")
    purposes: Dict[str, str] = Field(
        default_factory=dict, description="One sentence per type without a reference page"
    )

    @field_validator("pack_api")
    @classmethod
    def _supported_api(cls, value: int) -> int:
        if value not in SUPPORTED_PACK_API:
            supported = ", ".join(str(item) for item in SUPPORTED_PACK_API)
            raise ValueError(
                f"the pack needs pack API {value}; this DocForge reads pack API {supported}"
            )
        return value

    @field_validator("doc_types")
    @classmethod
    def _unique_doc_types(cls, value: List[str]) -> List[str]:
        cleaned = [str(item).strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("doc_types cannot contain an empty name")
        duplicates = sorted({item for item in cleaned if cleaned.count(item) > 1})
        if duplicates:
            raise ValueError(f"doc_types repeats {', '.join(duplicates)}")
        return cleaned

    @field_validator("default_doc_type")
    @classmethod
    def _default_is_owned(cls, value: Optional[str], info):
        doc_types = info.data.get("doc_types") or []
        if value is not None and value not in doc_types:
            raise ValueError(f"default_doc_type '{value}' is not in doc_types")
        return value

    @field_validator("numbered", "purposes")
    @classmethod
    def _numbered_are_owned(cls, value: Dict[str, Any], info):
        doc_types = info.data.get("doc_types") or []
        unknown = sorted(set(value) - set(doc_types))
        if unknown:
            raise ValueError(f"{info.field_name} names doc types not in doc_types: {', '.join(unknown)}")
        return value

    @field_validator("site")
    @classmethod
    def _site_types_are_owned(cls, value: Optional[SiteSpec], info):
        doc_types = info.data.get("doc_types") or []
        if value is not None:
            unknown = sorted(set(value.order) - set(doc_types))
            if unknown:
                raise ValueError(f"site.order names doc types not in doc_types: {', '.join(unknown)}")
            grouped = [name for phase in value.phases for name in phase.types]
            unknown = sorted(set(grouped) - set(doc_types))
            if unknown:
                raise ValueError(f"site.phases names doc types not in doc_types: {', '.join(unknown)}")
            if len(grouped) != len(set(grouped)):
                raise ValueError("site.phases lists a doc type twice")
            unknown = sorted(set(value.roles) - set(doc_types))
            if unknown:
                raise ValueError(f"site.roles names doc types not in doc_types: {', '.join(unknown)}")
        return value


@dataclass(frozen=True)
class Pack:
    """A loaded pack and where it came from."""

    name: str
    version: str
    description: str
    doc_types: Tuple[str, ...]
    default_doc_type: Optional[str]
    application: bool
    resources: Optional[str]
    root: Path
    source: str
    detail: str = ""
    numbered: Tuple[Tuple[str, str], ...] = ()
    pack_api: int = 1
    record_prefixes: Tuple[Tuple[str, str], ...] = ()
    family: Optional[FamilySpec] = None
    site_order: Tuple[str, ...] = ()
    purposes: Tuple[Tuple[str, str], ...] = ()
    site: Optional[SiteSpec] = None

    @property
    def display_title(self) -> str:
        """The name the sites print: ``site.title``, else the family's, else the pack name."""
        if self.site and self.site.title:
            return self.site.title
        if self.family:
            return self.family.title
        return self.name.title()

    def id_field(self, doc_type: str) -> Optional[str]:
        """The frontmatter id of a numbered doc type (``adr_id``), or None."""
        return dict(self.numbered).get(doc_type)

    def record_prefix(self, doc_type: str) -> Optional[str]:
        """The reference prefix of a numbered doc type (``ADR``), or None."""
        return dict(self.record_prefixes).get(doc_type)

    def profile_path(self, doc_type: str) -> Path:
        return self.root / "profiles" / f"{doc_type}.yaml"

    def template_dir(self, doc_type: str) -> Optional[Path]:
        directory = self.root / "templates" / doc_type
        return directory if directory.is_dir() else None

    def scaffold_path(self, doc_type: str) -> Optional[Path]:
        path = self.root / "scaffolds" / f"{doc_type}.md"
        return path if path.is_file() else None

    def files(self) -> List[str]:
        """Every file in the pack, relative to its root and sorted."""
        return sorted(
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        )


def _read_manifest(path: Path) -> Dict[str, Any]:
    try:
        data = parse_configuration(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise PackError(f"Cannot read pack manifest {path}: {error}") from error
    except yaml.YAMLError as error:
        raise PackError(f"Invalid YAML in pack manifest {path}: {error}") from error
    if not isinstance(data, dict):
        raise PackError(f"Invalid pack manifest {path}: the file must contain a YAML mapping")
    return data


def _load_pack_directory(path: Path, source: str, detail: str = "") -> Pack:
    manifest = path / PACK_MANIFEST
    if not manifest.is_file():
        raise PackError(f"Invalid pack {path}: missing {PACK_MANIFEST}")
    data = _read_manifest(manifest)
    try:
        spec = PackSpec.model_validate(data)
    except ValidationError as error:
        problems = []
        for item in error.errors():
            field = ".".join(str(part) for part in item["loc"]) or "<root>"
            if item["type"] == "extra_forbidden":
                problems.append(f"unknown field '{field}'")
            else:
                problems.append(f"{field}: {item['msg']}")
        raise PackError(f"Invalid pack {manifest}: " + "; ".join(problems)) from error
    return Pack(
        name=spec.name,
        version=spec.version,
        description=spec.description,
        doc_types=tuple(spec.doc_types),
        default_doc_type=spec.default_doc_type,
        application=spec.application,
        resources=spec.resources,
        root=path.resolve(),
        source=source,
        detail=detail,
        numbered=tuple(
            sorted(
                (doc_type, entry if isinstance(entry, str) else entry.field)
                for doc_type, entry in spec.numbered.items()
            )
        ),
        pack_api=spec.pack_api,
        record_prefixes=tuple(
            sorted(
                (doc_type, entry.prefix)
                for doc_type, entry in spec.numbered.items()
                if isinstance(entry, NumberedSpec) and entry.prefix
            )
        ),
        family=spec.family,
        site_order=tuple(spec.site.order) if spec.site else (),
        purposes=tuple(spec.purposes.items()),
        site=spec.site,
    )


def _builtin_packs() -> List[Pack]:
    if not BUILTIN_PACK_DIR.is_dir():
        return []
    return [
        _load_pack_directory(path, SOURCE_BUILTIN)
        for path in sorted(BUILTIN_PACK_DIR.iterdir())
        if path.is_dir() and (path / PACK_MANIFEST).is_file()
    ]


def _project_packs(root: Optional[Path]) -> List[Pack]:
    if root is None:
        return []
    directory = Path(root) / PROJECT_PACK_DIR
    if not directory.is_dir():
        return []
    return [
        _load_pack_directory(path, SOURCE_PROJECT)
        for path in sorted(directory.iterdir())
        if path.is_dir() and (path / PACK_MANIFEST).is_file()
    ]


def _entry_point_packs() -> List[Pack]:
    from docforge.plugins import entry_points_for

    loaded = []
    for entry_point in entry_points_for(ENTRY_POINT_GROUP):
        name = getattr(entry_point, "name", repr(entry_point))
        detail = getattr(entry_point, "value", "")
        try:
            target = entry_point.load()
            if isinstance(target, Pack):
                loaded.append(target)
                continue
            if callable(target) and not isinstance(target, (str, Path)):
                target = target()
            if isinstance(target, Pack):
                loaded.append(target)
                continue
            if not isinstance(target, (str, Path)):
                raise TypeError("the entry point must return a Pack or a pack directory")
            loaded.append(_load_pack_directory(Path(target), SOURCE_ENTRY_POINT, str(detail)))
        except PackError:
            raise
        except Exception as error:  # noqa: BLE001 - report which pack failed
            raise PackError(f"Pack entry point '{name}' failed to load: {error}") from error
    return loaded


def load_packs(root: Optional[Path] = None) -> List[Pack]:
    """Return every discovered pack, grouped by source and name."""
    groups = (
        (SOURCE_PROJECT, _project_packs(root)),
        (SOURCE_ENTRY_POINT, _entry_point_packs()),
        (SOURCE_BUILTIN, _builtin_packs()),
    )
    found: List[Pack] = []
    for source, packs in groups:
        names: Dict[str, Pack] = {}
        owners: Dict[str, Pack] = {}
        for pack in sorted(packs, key=lambda item: item.name):
            if pack.name in names:
                raise PackError(
                    f"Duplicate pack name '{pack.name}': {names[pack.name].root} and {pack.root}"
                )
            names[pack.name] = pack
            for doc_type in pack.doc_types:
                if doc_type in owners:
                    raise PackError(
                        f"Duplicate doc_type '{doc_type}': packs '{owners[doc_type].name}' "
                        f"and '{pack.name}' ({source}) both declare it"
                    )
                owners[doc_type] = pack
            found.append(pack)
    return found


def _packs_by_source(root: Optional[Path] = None) -> List[Pack]:
    return load_packs(root)


def pack_for(doc_type: str, root: Optional[Path] = None) -> Pack:
    """Return the pack that owns a doc type, honouring the discovery order."""
    key = str(doc_type or "").strip()
    packs = _packs_by_source(root)
    for source in SOURCE_ORDER:
        for pack in packs:
            if pack.source == source and key in pack.doc_types:
                return pack
    available = ", ".join(doc_types(root))
    raise PackError(
        f"Unknown doc_type '{key}'. Available doc types: {available}. "
        f"Add {PROJECT_PACK_DIR}/<name>/{PACK_MANIFEST} with that doc type."
    )


def doc_types(root: Optional[Path] = None) -> List[str]:
    """Every doc type declared by the discovered packs, sorted."""
    return sorted({item for pack in _packs_by_source(root) for item in pack.doc_types})


def application_doc_types(root: Optional[Path] = None) -> List[str]:
    """Doc types of the pack that groups one application, in declaration order."""
    packs = _packs_by_source(root)
    for source in SOURCE_ORDER:
        for pack in packs:
            if pack.source == source and pack.application:
                return list(pack.doc_types)
    return []


def application_pack(root: Optional[Path] = None) -> Optional[Pack]:
    """The pack that groups one application (``application: true``), or None."""
    packs = _packs_by_source(root)
    for source in SOURCE_ORDER:
        for pack in packs:
            if pack.source == source and pack.application:
                return pack
    return None


def application_layout(root: Optional[Path] = None) -> Tuple[str, Path]:
    """The application's main doc type and its resources folder, relative to the project.

    The main type is the pack's default doc type (the CV), whose drafts live in
    ``workspace/<type>/``; the evidence profile is ``<resources>/profile.md``.
    """
    pack = application_pack(root)
    if pack is None:
        raise PackError("No pack declares 'application: true', so there is no application to work on.")
    main = pack.default_doc_type or pack.doc_types[0]
    return main, Path(pack.resources or f"resources/{main}")


def _load_module(pack: Pack, module_name: str) -> Optional[Any]:
    path = pack.root / f"{module_name}.py"
    if not path.is_file():
        return None
    key = (str(pack.root), module_name)
    cached = _MODULE_CACHE.get(key)
    if cached is not None:
        return cached
    unique = f"_docforge_pack_{pack.name}_{module_name}_{abs(hash(key))}"
    spec = importlib.util.spec_from_file_location(unique, path)
    if spec is None or spec.loader is None:
        raise PackError(f"Pack '{pack.name}': cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[unique] = module
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # noqa: BLE001 - name the pack and module
        sys.modules.pop(unique, None)
        raise PackError(f"Pack '{pack.name}': {module_name}.py failed to load: {error}") from error
    _MODULE_CACHE[key] = module
    return module


def pack_fields(doc_type: str, root: Optional[Path] = None) -> Optional[Type[BaseModel]]:
    """The pack's frontmatter model for a doc type, or None."""
    pack = pack_for(doc_type, root)
    module = _load_module(pack, "fields")
    if module is None:
        return None
    fields = getattr(module, "FIELDS", None)
    if fields is None:
        return None
    if isinstance(fields, dict):
        fields = fields.get(doc_type)
        if fields is None:
            return None
    if not (isinstance(fields, type) and issubclass(fields, BaseModel)):
        raise PackError(f"Pack '{pack.name}': fields.FIELDS must be a pydantic model")
    return fields


def frontmatter_model(doc_type: str, root: Optional[Path] = None) -> Type[BaseModel]:
    """The generic model merged with the doc type's pack fields.

    A doc type declared only by a project ``profiles/<type>.yaml`` has no pack, so
    it accepts the generic fields and nothing more.
    """
    try:
        fields = pack_fields(doc_type, root)
    except PackError:
        return DocumentFrontmatter
    if fields is None:
        return DocumentFrontmatter
    key = (str(doc_type), str(getattr(fields, "__module__", fields)), id(fields))
    cached = _MODEL_CACHE.get(key)
    if cached is not None:
        return cached
    collisions = sorted(set(fields.model_fields) & set(DocumentFrontmatter.model_fields))
    if collisions:
        raise PackError(
            f"Pack field(s) {', '.join(collisions)} for doc_type '{doc_type}' collide "
            "with a generic frontmatter field"
        )
    model = create_model(
        f"{str(doc_type).title().replace('_', '')}Frontmatter",
        __base__=(DocumentFrontmatter, fields),
    )
    _MODEL_CACHE[key] = model
    return model


def frontmatter_field_names(doc_type: str, root: Optional[Path] = None) -> List[str]:
    """Every field name accepted for a doc type, for unknown-field hints."""
    return list(frontmatter_model(doc_type, root).model_fields)


def template_dir_for(doc_type: str, root: Optional[Path] = None) -> Optional[Path]:
    pack = pack_for(doc_type, root)
    return pack.template_dir(doc_type)


def scaffold_path(doc_type: str, root: Optional[Path] = None) -> Optional[Path]:
    pack = pack_for(doc_type, root)
    return pack.scaffold_path(doc_type)


def scaffolded_doc_types(root: Optional[Path] = None) -> List[Tuple[Pack, str]]:
    """The (pack, doc type) pairs ``docforge new`` creates: the application pack's."""
    packs = _packs_by_source(root)
    for source in SOURCE_ORDER:
        for pack in packs:
            if pack.source == source and pack.application:
                return [
                    (pack, doc_type)
                    for doc_type in pack.doc_types
                    if pack.scaffold_path(doc_type) is not None
                ]
    return []


def _yaml_dump(value: Any) -> str:
    return yaml.safe_dump(
        value, sort_keys=False, allow_unicode=True, default_flow_style=False
    )


def render_scaffold(path: Path, **values: Any) -> str:
    """Render a pack scaffold, with YAML and JSON filters for frontmatter."""
    environment = Environment(undefined=StrictUndefined, keep_trailing_newline=True)
    environment.filters["yaml_dump"] = _yaml_dump
    environment.filters["json"] = lambda value: json.dumps(value, ensure_ascii=False)
    return environment.from_string(path.read_text(encoding="utf-8")).render(**values)


def pack_commands(root: Optional[Path] = None) -> List[PackCommand]:
    """Commands contributed by every pack, in a stable order."""
    commands: List[PackCommand] = []
    seen: Dict[str, Pack] = {}
    for pack in _packs_by_source(root):
        module = _load_module(pack, "commands")
        if module is None:
            continue
        provided = getattr(module, "COMMANDS", None)
        if provided is None:
            factory = getattr(module, "commands", None)
            provided = factory() if callable(factory) else []
        for item in provided or []:
            if not isinstance(item, PackCommand):
                raise PackError(
                    f"Pack '{pack.name}': commands must be PackCommand instances, "
                    f"not {type(item).__name__}"
                )
            if item.name in seen:
                raise PackError(
                    f"Duplicate command '{item.name}': packs '{seen[item.name].name}' "
                    f"and '{pack.name}' both register it"
                )
            seen[item.name] = pack
            commands.append(item)
    return commands


def pack_checks(doc_type: str, root: Optional[Path] = None) -> List[Callable[..., Any]]:
    """Extra validation checks the doc type's pack registers (none for a project-only type)."""
    try:
        pack = pack_for(doc_type, root)
    except PackError:
        return []
    module = _load_module(pack, "checks")
    if module is None:
        return []
    provided = getattr(module, "CHECKS", None)
    if provided is None:
        single = getattr(module, "check", None)
        provided = [single] if callable(single) else []
    return list(provided or [])


def pack_preprocessors(doc_type: str, root: Optional[Path] = None) -> List[Callable[..., str]]:
    """Markdown transforms the doc type's pack registers in ``preprocess.py``."""
    try:
        pack = pack_for(doc_type, root)
    except PackError:
        return []
    module = _load_module(pack, "preprocess")
    if module is None:
        return []
    provided = getattr(module, "PREPROCESSORS", None)
    if provided is None:
        single = getattr(module, "preprocess", None)
        provided = [single] if callable(single) else []
    return list(provided or [])


def apply_preprocessors(
    markdown: str, *, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Run the pack's preprocessors in order over the body, after data binding."""
    doc_type = str(getattr(frontmatter, "doc_type", "") or "generic")
    for preprocess in pack_preprocessors(doc_type, root):
        result = preprocess(
            markdown=markdown, frontmatter=frontmatter, draft_path=Path(draft_path), root=root
        )
        if not isinstance(result, str):
            raise PackError(
                f"Pack preprocessor {getattr(preprocess, '__name__', preprocess)!r} for "
                f"'{doc_type}' returned {type(result).__name__}, not the Markdown text"
            )
        markdown = result
    return markdown


def pack_hook(doc_type: str, name: str, root: Optional[Path] = None) -> Optional[Callable[..., Any]]:
    """The ``hooks.py`` function ``name`` of the pack that owns ``doc_type``, or None."""
    try:
        pack = pack_for(doc_type, root)
    except PackError:
        return None
    module = _load_module(pack, HOOKS_MODULE)
    hook = getattr(module, name, None) if module is not None else None
    return hook if callable(hook) else None


def _winning_packs(root: Optional[Path] = None) -> List[Pack]:
    """Every pack in load order, keeping for each name the highest source."""
    chosen: Dict[str, Pack] = {}
    for source in SOURCE_ORDER:
        for pack in _packs_by_source(root):
            if pack.source == source and pack.name not in chosen:
                chosen[pack.name] = pack
    return sorted(chosen.values(), key=lambda pack: (SOURCE_ORDER.index(pack.source), pack.name))


def record_prefixes(root: Optional[Path] = None) -> Dict[str, str]:
    """Reference prefix (``ADR``) to the numbered doc type it names."""
    found: Dict[str, str] = {}
    for doc_type in doc_types(root):
        prefix = pack_for(doc_type, root).record_prefix(doc_type)
        if prefix and prefix not in found:
            found[prefix] = doc_type
    return found


def families(root: Optional[Path] = None) -> Dict[str, FamilySpec]:
    """The declared families by id, built-in packs in name order."""
    found: Dict[str, FamilySpec] = {}
    for pack in sorted(_winning_packs(root), key=lambda pack: pack.name):
        if pack.family is not None and pack.family.id not in found:
            found[pack.family.id] = pack.family
    return found


def family_of(doc_type: str, root: Optional[Path] = None) -> Optional[FamilySpec]:
    """The family of the pack that owns ``doc_type``, or None."""
    try:
        return pack_for(doc_type, root).family
    except PackError:
        return None


def site_order(root: Optional[Path] = None) -> List[str]:
    """The reading order every pack declares for an example site, packs in name order."""
    order: List[str] = []
    for pack in sorted(_winning_packs(root), key=lambda pack: pack.name):
        order.extend(item for item in pack.site_order if item not in order)
    return order


def type_purpose(doc_type: str, root: Optional[Path] = None) -> Optional[str]:
    """The one-sentence purpose a pack declares for ``doc_type``, or None."""
    try:
        return dict(pack_for(doc_type, root).purposes).get(doc_type)
    except PackError:
        return None


def clear_cache() -> None:
    """Forget cached pack modules and merged models (used by tests)."""
    _MODULE_CACHE.clear()
    _MODEL_CACHE.clear()
