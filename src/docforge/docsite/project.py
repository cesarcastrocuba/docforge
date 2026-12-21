"""The Project pages of the DocForge site and Reference > Dependencies and versions (``DOC-DEC-001``).

The pages come from the common template of the forge sites: CoreForge generates them from data
(``coreforge.projectsite``, ``CF-DEC-017``) and gives the Project section its four groups
(``coreforge.quartosite.project_section``). This module only names DocForge to them: its
repository, its checkout and its package. ``python -m docforge.docsite fetch-project`` gathers the
network facts into ``<site>/project.json`` at each build; without them a page says what was not
checked and links the source instead.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from coreforge import projectsite as ps
from coreforge import quartosite as qs

from docforge.docsite.samples import REPO

PROJECT = ps.Project(repo="docforge", title="DocForge", root=REPO, package="docforge")
OWNER = PROJECT.owner
REPOSITORY = PROJECT.repository
API = f"https://api.github.com/repos/{OWNER}"
PLATFORM = PROJECT.platform
ROADMAP_JSON = PLATFORM + "roadmap.json"
REGISTRY = PROJECT.raw("coreforge", "sdlc/repos.json")
FORGES = PROJECT.forges
GISCUS_API = ps.GISCUS_API
FACTS = ps.FACTS
DEPENDENCIES = ps.DEPENDENCIES


def fetch_project(out: Path, fetch: Callable[..., Any] = ps.http_get, token: Optional[str] = None,
                  now: Optional[datetime] = None, log: Callable[[str], None] = print) -> Dict[str, Any]:
    """Gather the network facts into ``<out>/project.json``."""
    return ps.fetch_project(PROJECT, out, fetch=fetch, token=token, now=now, log=log)


def load_facts(out: Path) -> Dict[str, Any]:
    return ps.load_facts(out)


def version() -> str:
    return ps.version(PROJECT)


def whats_next() -> str:
    return ps.whats_next(PROJECT)


def dependencies() -> List[Dict[str, Any]]:
    return ps.dependencies(PROJECT.package)


def site_links(markdown: str, site: str) -> str:
    return ps.site_links(markdown, site)


def project_pages(out: Path, facts: Optional[Dict[str, Any]] = None) -> Dict[Path, str]:
    """Every generated Project page and the Dependencies page, by their path under ``out``."""
    return ps.project_pages(PROJECT, out, facts)


def giscus(facts: Dict[str, Any]) -> Dict[str, Any]:
    """Quarto's ``comments`` option (giscus), once the repository has Discussions and the app answers."""
    return ps.giscus(PROJECT, facts)


def project_section(published: Callable[[str], Optional[str]]) -> qs.Section:
    """The Project section of the top bar and the sidebar, in the template's four groups; a docs page
    that is missing (``published`` gives None) is left out."""
    return qs.project_section(published)


def project_menu() -> Dict[str, Any]:
    """The Project menu of the top bar."""
    from docforge.docsite.build import published

    return qs.menu(project_section(published))
