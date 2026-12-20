"""The Project pages of the DocForge site and Reference > Dependencies and versions.

Every fact on these pages is read from data at build time, never written by hand (``DOC-DEC-001``):

- from this checkout: the version, ``CHANGELOG.md``, ``docs/decisions.md``, ``SECURITY.md``, the
  "What's next" paragraph of ``STATUS.md``, and the installed dependencies with their licences
  and, for the forges, the commit each one is pinned at;
- from the network, gathered by ``python -m docforge.docsite fetch-project`` into
  ``<site>/project.json``: the releases, open pull requests and workflow runs on ``main`` (GitHub
  API), the platform's computed roadmap (``roadmap.json``, Forge Platform ``PLAT-DEC-011``), the
  CoreForge registry, and the decisions of the other registers that name DocForge.

Without ``project.json`` (offline, or a source that did not answer) a page says what was not
checked in this build and links the source instead; it never shows a stale copy.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
from datetime import UTC, datetime
from html import escape
from importlib import metadata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import yaml

from docforge.docsite.samples import REPO

OWNER = "cesarcastrocuba"
REPOSITORY = f"https://github.com/{OWNER}/docforge"
API = f"https://api.github.com/repos/{OWNER}"
RAW = f"https://raw.githubusercontent.com/{OWNER}"
PLATFORM = f"https://{OWNER}.github.io/forge-platform/"
ROADMAP_JSON = PLATFORM + "roadmap.json"
REGISTRY = f"{RAW}/coreforge/main/sdlc/repos.json"
FORGES = {"coreforge": "CoreForge", "designforge": "DesignForge", "diagramforge": "DiagramForge"}
# The registers whose rows may concern DocForge, with the name each repository is shown by.
REGISTERS = {
    "forge-platform": "Forge Platform",
    "coreforge": "CoreForge",
    "designforge": "DesignForge",
    "diagramforge": "DiagramForge",
    "handbookforge": "HandbookForge",
    "handbooks-hub": "Handbook Hub",
}
FACTS = "project.json"
GISCUS_API = "https://giscus.app/api/discussions/categories"
GISCUS_CATEGORY = "Announcements"
SCHEMA = "docforge.project/1"

# Site path, title and icon of each Project page, in the menu's order (forge-platform PLAT-DEC-012).
PAGES: Tuple[Tuple[str, str, str], ...] = (
    ("project/status.qmd", "Status", "activity"),
    ("project/roadmap.qmd", "Roadmap", "signpost-2"),
    ("project/releases.qmd", "Releases", "tag"),
    ("project/changelog.qmd", "Changelog", "clock-history"),
    ("project/decisions.qmd", "Decisions", "check2-square"),
    ("contributing.md", "Contributing", "people"),
    ("project/security.qmd", "Security", "shield-check"),
    ("project/licences.qmd", "Licences", "file-earmark-ruled"),
)
DEPENDENCIES = "reference/dependencies.qmd"
CONTRIBUTE: Tuple[Tuple[str, str, str], ...] = (
    ("contributing.md", "Contributing", "people"),
    ("onboarding.md", "Onboarding", "person-plus"),
    ("architecture.md", "Architecture", "diagram-2"),
    ("codebase-guide.md", "Codebase guide", "code-square"),
)
GROUPS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("Status", ("project/status.qmd", "project/roadmap.qmd")),
    ("Changes", ("project/releases.qmd", "project/changelog.qmd", "project/decisions.qmd")),
    ("Contribute", tuple(path for path, _, _ in CONTRIBUTE)),
    ("Policies", ("project/security.qmd", "project/licences.qmd")),
)
"""The Project section in four groups, the same in the top bar and the sidebar and the pattern of
every forge site (owner review, 2026-12-20): how it is and where it goes, what changed and why,
how to take part, the rules. Contribute holds Contributing and the pages for whoever changes
DocForge."""


# --------------------------------------------------------------------------- gathering


def _get(url: str, token: Optional[str] = None) -> Any:
    import urllib.request

    headers = {"User-Agent": "docforge-site", "Accept": "application/vnd.github+json"}
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 - fixed https URLs
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        body = response.read().decode("utf-8")
        kind = response.headers.get("Content-Type", "")
    return json.loads(body) if "json" in kind or url.endswith(".json") or url.startswith("https://api.") else body


def fetch_project(out: Path, fetch: Callable[..., Any] = _get, token: Optional[str] = None,
                  now: Optional[datetime] = None, log=print) -> Dict[str, Any]:
    """Gather the network facts into ``<out>/project.json``. A source that fails is left out and
    named under ``missing``, so its page says so instead of failing the build."""

    token = token if token is not None else os.environ.get("GITHUB_TOKEN")
    facts: Dict[str, Any] = {"schema": SCHEMA, "gathered": _stamp(now), "missing": []}

    def get(key: str, url: str) -> Any:
        try:
            return fetch(url, token)
        except Exception as error:  # noqa: BLE001 - any failure leaves the fact out
            facts["missing"].append(f"{key}: {type(error).__name__}")
            log(f"not gathered: {key} ({url}): {error}")
            return None

    repo = get("repository", f"{API}/docforge")
    if repo is not None:
        # Reactions and comments (giscus) need the repository's Discussions (DOC-DEC-001, D3).
        facts["discussions"] = bool(repo.get("has_discussions"))
        if facts["discussions"]:
            # The ids giscus needs; Quarto would ask for them at render time and fail the build when
            # the giscus app is not installed yet, so they are looked up here and left out on failure.
            found = get("giscus", f"{GISCUS_API}?repo={OWNER}/docforge")
            category = next((c for c in (found or {}).get("categories", []) if c.get("name") == GISCUS_CATEGORY), None)
            if found and found.get("repositoryId") and category:
                facts["giscus"] = {"repo-id": found["repositoryId"], "category-id": category["id"]}
    releases = get("releases", f"{API}/docforge/releases?per_page=100")
    if releases is not None:
        facts["releases"] = [
            {"tag": r["tag_name"], "name": r.get("name") or r["tag_name"], "date": (r.get("published_at") or "")[:10],
             "url": r["html_url"], "notes": r.get("body") or "", "prerelease": bool(r.get("prerelease"))}
            for r in releases if not r.get("draft")
        ]
        if facts["releases"]:
            latest = facts["releases"][0]["tag"]
            compare = get("compare", f"{API}/docforge/compare/{latest}...main")
            if compare is not None:
                facts["since_release"] = {"tag": latest, "commits": int(compare.get("ahead_by", 0))}
    pulls = get("pulls", f"{API}/docforge/pulls?state=open&per_page=100")
    if pulls is not None:
        facts["pulls"] = [{"number": p["number"], "title": p["title"], "url": p["html_url"],
                           "draft": bool(p.get("draft"))} for p in pulls]
    runs = get("runs", f"{API}/docforge/actions/runs?branch=main&per_page=100")
    if runs is not None:
        latest_runs: Dict[str, Dict[str, Any]] = {}
        for run in runs.get("workflow_runs", []):
            # Only the repository's own workflows (not GitHub's dynamic ones), as run on main.
            if (run.get("event") == "pull_request" or run.get("status") != "completed"
                    or not str(run.get("path", "")).startswith(".github/workflows/")):
                continue
            latest_runs.setdefault(run["name"], {"workflow": run["name"], "conclusion": run.get("conclusion") or "",
                                                 "date": (run.get("updated_at") or "")[:10], "url": run["html_url"]})
        facts["runs"] = sorted(latest_runs.values(), key=lambda r: r["workflow"].lower())
    roadmap = get("roadmap", ROADMAP_JSON)
    if roadmap is not None:
        facts["roadmap"] = roadmap
    registry = get("registry", REGISTRY)
    if registry is not None:
        facts["registry"] = {
            "forges": (registry.get("stack") or {}).get("forges") or {},
            "used_by": [{"name": r["name"], "title": r.get("title") or r["name"], "site": r.get("site") or ""}
                        for r in registry.get("repos", []) if "docforge" in (r.get("uses") or [])],
        }
    decisions: Dict[str, List[Dict[str, str]]] = {}
    for repo in REGISTERS:
        text = get(f"decisions {repo}", f"{RAW}/{repo}/main/docs/decisions.md")
        if text is not None:
            decisions[repo] = mentions(text)
    facts["decisions"] = decisions
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / FACTS).write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8")
    log(f"Wrote {out / FACTS} ({len(facts['missing'])} sources missing)")
    return facts


def load_facts(out: Path) -> Dict[str, Any]:
    path = Path(out) / FACTS
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if data.get("schema") == SCHEMA else {}


def _stamp(now: Optional[datetime] = None) -> str:
    return (now or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M UTC")


def table_rows(text: str) -> List[List[str]]:
    """The cells of each Markdown table row, header and separator rows left out."""
    rows = []
    for line in text.splitlines():
        if not line.startswith("|") or re.match(r"^\|\s*:?-{3,}", line):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        rows.append(cells)
    return rows


def mentions(register: str) -> List[Dict[str, str]]:
    """The decisions of a register whose text names DocForge: id, status and first sentence."""
    found = []
    for cells in table_rows(register):
        if len(cells) < 3 or not re.fullmatch(r"[A-Z]+-DEC-\d+", cells[0]):
            continue
        text = " ".join(cells[2:])
        if not re.search(r"\bDocForge\b|`docforge", text):
            continue
        body = re.sub(r"^(Owner (decision|request|approval)[^:]*|Rule of [^:]+): ", "", cells[2])
        found.append({"id": cells[0], "status": cells[1], "summary": _first_sentence(body)})
    return found


def _first_sentence(text: str, limit: int = 260) -> str:
    sentence = re.split(r"(?<=[.;])\s", text, maxsplit=1)[0]
    if len(sentence) > limit:
        sentence = sentence[: limit - 1].rsplit(" ", 1)[0] + "…"
    return sentence


# --------------------------------------------------------------------------- local facts


def version() -> str:
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    return match.group(1) if match else "unknown"


def _requirement_name(requirement: str) -> Optional[str]:
    if re.search(r"extra\s*==", requirement):
        return None
    match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
    return match.group(1) if match else None


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def licence_of(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression
    classifiers = [c.split(" :: ")[-1] for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    classifiers = [c for c in classifiers if c != "OSI Approved"]
    if classifiers:
        return ", ".join(sorted(set(classifiers)))
    text = (meta.get("License") or "").strip()
    if text and len(text) <= 60 and "\n" not in text:
        return text
    for name in meta.get_all("License-File") or []:
        first = next((line.strip() for line in (dist.read_text(f"licenses/{name}") or dist.read_text(name) or "")
                      .splitlines() if line.strip()), "")
        if re.fullmatch(r"(The )?[A-Z][\w .-]*Licen[sc]e( 2\.0| Version 2\.0)?", first):
            return first.removeprefix("The ")
    return "not stated in its metadata"


def pinned_commit(dist: metadata.Distribution) -> Optional[str]:
    """The commit a dependency installed from Git is pinned at (PEP 610 ``direct_url.json``)."""
    raw = dist.read_text("direct_url.json")
    if not raw:
        return None
    info = json.loads(raw).get("vcs_info") or {}
    return info.get("commit_id")


def dependencies(root: str = "docforge") -> List[Dict[str, Any]]:
    """The installed runtime dependencies of DocForge, direct ones first, each with its version,
    licence and, for the forges, the commit it is pinned at. Optional extras are left out."""

    try:
        top = metadata.distribution(root)
    except metadata.PackageNotFoundError:
        return []
    direct = [n for n in (_requirement_name(r) for r in top.requires or []) if n]
    seen: Dict[str, Dict[str, Any]] = {}
    queue = [(n, True, root) for n in direct]
    while queue:
        name, is_direct, parent = queue.pop(0)
        key = _normal(name)
        if key in seen:
            continue
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        seen[key] = {"name": dist.metadata["Name"], "version": dist.version, "licence": licence_of(dist),
                     "direct": is_direct, "commit": pinned_commit(dist), "via": parent}
        for requirement in dist.requires or []:
            child = _requirement_name(requirement)
            if child:
                queue.append((child, False, dist.metadata["Name"]))
    return sorted(seen.values(), key=lambda d: (not d["direct"], d["name"].lower()))


def _registry_fallback() -> Dict[str, Any]:
    """The registry packaged with the pinned CoreForge, when the live one was not gathered."""
    try:
        from importlib.resources import files

        data = json.loads(files("coreforge").joinpath("registry.json").read_text(encoding="utf-8"))
    except (ImportError, FileNotFoundError, ValueError):
        return {}
    return {"forges": (data.get("stack") or {}).get("forges") or {},
            "used_by": [{"name": r["name"], "title": r.get("title") or r["name"], "site": r.get("site") or ""}
                        for r in data.get("repos", []) if "docforge" in (r.get("uses") or [])],
            "packaged": True}


def whats_next() -> str:
    """The hand-written paragraph of ``STATUS.md`` (the one part of the status written by hand)."""
    path = REPO / "STATUS.md"
    if not path.is_file():
        return ""
    match = re.search(r"^## What's next\s*\n(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"), re.S | re.M)
    return match.group(1).strip() if match else ""


# --------------------------------------------------------------------------- pages


def _header(title: str, description: str) -> str:
    return "---\n" + yaml.safe_dump({"title": title, "description": description}, sort_keys=False,
                                    allow_unicode=True) + "---\n\n"


def _cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _gathered(facts: Dict[str, Any], key: str, source: str) -> str:
    """The line under a page's facts: when they were gathered, or that they were not."""
    if key in facts:
        return f"\n*Gathered from {source} on {facts['gathered']}, at the site's last build.*\n"
    return (f"\n::: {{.callout-note}}\nNot checked in this build: {source} did not answer when the site was "
            "built. The next build (every six hours) tries again.\n:::\n")


def _demote(markdown: str, top: int = 3) -> str:
    """Shift the headings of ``markdown`` so its highest one becomes ``top`` (no level skipped
    under the page's own headings; ``docforge site audit`` checks it)."""
    levels = [len(m) for m in re.findall(r"^(#{1,6}) ", markdown, flags=re.M)]
    if not levels:
        return markdown
    shift = top - min(levels)
    return re.sub(r"^(#{1,6}) ", lambda m: "#" * max(1, min(6, len(m.group(1)) + shift)) + " ", markdown, flags=re.M)


def _belongs(row: Dict[str, Any]) -> bool:
    return bool(re.search(r"\bDocForge\b|\bevery forge\b|\bevery repository\b", str(row.get("repositories", ""))))


def roadmap_page(facts: Dict[str, Any]) -> str:
    page = _header("Roadmap", "The work planned for DocForge: its rows of the platform's roadmap, with the state "
                   "computed from releases and pull requests, and what comes next.")
    page += ("DocForge's work is planned on the [platform's roadmap](" + PLATFORM + "roadmap.html), which "
             "spans every repository. Each row's state is computed from releases, pull requests and pins "
             "at every build (forge-platform `PLAT-DEC-011`); the rows that touch DocForge are below.\n")
    roadmap = facts.get("roadmap") or {}
    rows = [r for r in roadmap.get("rows", []) if _belongs(r)]
    if rows:
        for column in ("In progress", "Blocked", "Planned", "Done"):
            mine = [r for r in rows if r.get("column") == column]
            if not mine:
                continue
            page += f"\n## {column}\n\n| Work | Repositories | State |\n|---|---|---|\n"
            page += "".join(f"| {_cell(site_links(r['work'], PLATFORM))} | {_cell(r['repositories'])} | {_cell(r['state'])} |\n" for r in mine)
    elif "roadmap" in facts:
        page += "\nNo row of the platform's roadmap names DocForge today.\n"
    page += _gathered(facts, "roadmap", "the platform's roadmap.json")
    nxt = whats_next()
    if nxt:
        page += "\n## What's next\n\n" + nxt + "\n"
    return page


def releases_page(facts: Dict[str, Any]) -> str:
    page = _header("Releases", "Every DocForge release: version, date and notes, read from GitHub at each build.")
    page += ("Each release is a Git tag with its notes on GitHub; callers pin DocForge by the tag's commit. "
             f"[All releases on GitHub]({REPOSITORY}/releases).\n")
    releases = facts.get("releases") or []
    if releases:
        page += "\n| Version | Date | Notes |\n|---|---|---|\n"
        for release in releases:
            first = _first_sentence(" ".join(release["notes"].split()), 160) if release["notes"] else ""
            page += f"| [{_cell(release['tag'])}]({release['url']}) | {release['date']} | {_cell(first)} |\n"
    page += _gathered(facts, "releases", "GitHub's releases")
    return page


def _conclusion(text: str) -> str:
    return {"success": "passing", "failure": "failing", "cancelled": "cancelled",
            "skipped": "skipped", "timed_out": "timed out"}.get(text, text or "unknown")


def status_page(facts: Dict[str, Any], deps: Optional[List[Dict[str, Any]]] = None) -> str:
    page = _header("Status", "Where DocForge stands now: version, latest release, the checks on main, open pull "
                   "requests and the forges it pins, gathered at each build.")
    releases = facts.get("releases") or []
    since = facts.get("since_release")
    page += "## At a glance\n\n| Fact | Value |\n|---|---|\n"
    page += f"| Version in `main` | {version()} |\n"
    if releases:
        latest = releases[0]
        page += f"| Latest release | [{latest['tag']}]({latest['url']}), {latest['date']} |\n"
    if since:
        page += f"| Commits on `main` since {since['tag']} | {since['commits']} |\n"
    if "pulls" in facts:
        page += f"| Open pull requests | {len(facts['pulls'])} |\n"
    page += _gathered(facts, "releases", "GitHub")
    page += "\n## Checks on main\n\n"
    if facts.get("runs"):
        page += "The latest finished run of each workflow on `main`.\n\n| Workflow | Result | Date |\n|------|--|--|\n"
        page += "".join(f"| {_cell(r['workflow'])} | [{_conclusion(r['conclusion'])}]({r['url']}) | {r['date']} |\n"
                        for r in facts["runs"])
    page += _gathered(facts, "runs", "GitHub Actions")
    page += "\n## Open pull requests\n\n"
    if facts.get("pulls"):
        page += "".join(f"- [#{p['number']}]({p['url']}) {escape(p['title'])}{' (draft)' if p['draft'] else ''}\n"
                        for p in facts["pulls"])
    elif "pulls" in facts:
        page += "None.\n"
    page += _gathered(facts, "pulls", "GitHub")
    page += "\n## Forges it pins\n\n" + forges_table(facts, deps)
    nxt = whats_next()
    if nxt:
        page += "\n## What's next\n\n" + nxt + "\n"
    return page


def forges_table(facts: Dict[str, Any], deps: Optional[List[Dict[str, Any]]] = None) -> str:
    """Each forge DocForge pins: the commit installed, the release it is, and the registry's latest."""
    deps = dependencies() if deps is None else deps
    registry = facts.get("registry") or _registry_fallback()
    forges = registry.get("forges") or {}
    rows = ""
    for dep in deps:
        key = _normal(dep["name"])
        if key not in FORGES:
            continue
        commit = dep.get("commit") or ""
        latest = {} if registry.get("packaged") else (forges.get(key) or {})
        state = f"v{dep['version']}"
        if commit and commit == latest.get("sha"):
            state += ", the latest release"
        elif _release(latest.get("version", "")) > _release(dep["version"]):
            state += f"; newer release: {latest['version']}"
        link = f"[`{commit[:7]}`](https://github.com/{OWNER}/{key}/commit/{commit})" if commit else "not from Git"
        rows += f"| [{FORGES[key]}](https://github.com/{OWNER}/{key}) | {link} | {state} |\n"
    if not rows:
        return "No forge is installed in this build.\n"
    source = ("the latest releases were not checked in this build" if registry.get("packaged")
              else "latest releases from the CoreForge registry")
    return ("| Forge | Pinned commit | Release |\n|---|---|---|\n" + rows
            + f"\n*Pins read from the installed packages; {source}. "
            "CoreForge's `stack-sync` opens the pull request that moves a pin (`CF-DEC-016`).*\n")


def _release(text: str) -> Tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3]) or (0,)


def changelog_page(facts: Dict[str, Any]) -> str:
    page = _header("Changelog", "What changed in DocForge: the changes not released yet, then the notes of each "
                   "release.")
    path = REPO / "CHANGELOG.md"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        unreleased = re.search(r"^## Unreleased\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
        if unreleased and unreleased.group(1).strip():
            page += "## Not released yet\n\n" + _demote(unreleased.group(1).strip(), 3) + "\n"
    releases = facts.get("releases") or []
    for release in releases:
        page += f"\n## {release['name']}\n\n*{release['date']}*, [{release['tag']}]({release['url']})\n\n"
        notes = absolute_links(release["notes"].strip(), "docforge", ".") or "No notes."
        page += _demote(notes, 3) + "\n"
    page += _gathered(facts, "releases", "GitHub's release notes")
    return page


def decisions_page(facts: Dict[str, Any]) -> str:
    page = _header("Decisions", "The decisions that shape DocForge: its own register, then the decisions of the "
                   "other forges and the platform that name DocForge.")
    path = REPO / "docs" / "decisions.md"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"\A#\s+.+?\n+", "", text)
        page += "## DocForge's register\n\n" + _demote(text.strip(), 3) + "\n"
    page += "\n## Decisions elsewhere that name DocForge\n\n"
    page += ("A decision that spans repositories lives in the register of the repository that owns it "
             "(forge-platform `PLAT-DEC-001`). These rows name DocForge; each id links its register.\n")
    found = facts.get("decisions") or {}
    for repo, title in REGISTERS.items():
        register = f"https://github.com/{OWNER}/{repo}/blob/main/docs/decisions.md"
        rows = found.get(repo)
        if rows is None:
            page += f"\n### {title}\n\nNot checked in this build: [its register]({register}).\n"
            continue
        if not rows:
            continue
        page += f"\n### {title}\n\n| Decision | Status | What it says |\n|---|---|---|\n"
        page += "".join(f"| [{r['id']}]({register}) | {_cell(r['status'])} | {_cell(absolute_links(r['summary'], repo))} |\n"
                        for r in rows)
    if "decisions" in facts:
        page += f"\n*Gathered from each register on {facts['gathered']}.*\n"
    return page


def absolute_links(markdown: str, repo: str, folder: str = "docs") -> str:
    """Relative links of text read from a repository (a register in ``docs/``, release notes at
    the root) point into that repository on GitHub, so the site has no broken link."""

    def fix(match: re.Match) -> str:
        label, href = match.group(1), match.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
            return match.group(0)
        path = posixpath.normpath(posixpath.join(folder, href))
        return f"[{label}](https://github.com/{OWNER}/{repo}/blob/main/{path})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, markdown)


def site_links(markdown: str, site: str) -> str:
    """Relative links of text published by another site (a row of the platform's roadmap names
    ``testing.md``) point to that site's page, so this site has no broken link."""

    def fix(match: re.Match) -> str:
        label, href = match.group(1), match.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
            return match.group(0)
        path, _, anchor = href.partition("#")
        path = re.sub(r"\.(md|qmd)$", ".html", posixpath.normpath(path))
        return f"[{label}]({site}{path}{'#' + anchor if anchor else ''})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, markdown)


def security_page() -> str:
    text = (REPO / "SECURITY.md").read_text(encoding="utf-8")
    text = re.sub(r"\A#\s+.+?\n+", "", text)
    page = _header("Security", "How to report a vulnerability in DocForge and which versions get fixes.")
    return page + _demote(text.strip(), 2).replace("this repository's **Security** tab",
                                                   f"[this repository's **Security** tab]({REPOSITORY}/security)") + "\n"


def licences_page(deps: Optional[List[Dict[str, Any]]] = None) -> str:
    deps = dependencies() if deps is None else deps
    page = _header("Licences", "DocForge's licence, the licences of what it bundles and of every package it installs.")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    match = re.search(r"^## Licence\s*\n(.*?)(?=^## |\Z)", readme, re.S | re.M)
    page += "## DocForge\n\n"
    page += (match.group(1).strip() if match else "DocForge is MIT.") .replace("`LICENSE`", f"[`LICENSE`]({REPOSITORY}/blob/main/LICENSE)") + "\n"
    if deps:
        page += ("\n## Packages it installs\n\nRead from each installed package's metadata when the site was built "
                 "(the runtime dependencies and theirs; optional extras left out).\n\n"
                 "| Package | Version | Licence | Needed by |\n|---|---|---|---|\n")
        page += "".join(f"| {_cell(d['name'])} | {_cell(d['version'])} | {_cell(d['licence'])} | "
                        f"{'DocForge' if d['direct'] else _cell(d['via'])} |\n" for d in deps)
    return page


def dependencies_page(facts: Dict[str, Any], deps: Optional[List[Dict[str, Any]]] = None) -> str:
    deps = dependencies() if deps is None else deps
    page = _header("Dependencies and versions", "What DocForge is built on and who builds on it: the forges it pins, "
                   "the packages it installs and the repositories that use it, read at each build.")
    page += ("Everything on this page is read when the site is built: the pins from the installed packages, "
             "the latest releases and the users from CoreForge's registry. The tools and services around "
             "DocForge are described in [Tech stack](../concepts/stack.md).\n")
    page += "\n## Forges\n\n" + forges_table(facts, deps)
    direct = [d for d in deps if d["direct"] and _normal(d["name"]) not in FORGES]
    if direct:
        page += "\n## Python packages\n\nThe packages DocForge asks for directly, at the version installed in this build.\n\n"
        page += "| Package | Version | Licence |\n|---|---|---|\n"
        page += "".join(f"| {_cell(d['name'])} | {_cell(d['version'])} | {_cell(d['licence'])} |\n" for d in direct)
        indirect = len([d for d in deps if not d["direct"]])
        page += f"\nThey bring {indirect} more packages; [Licences](../project/licences.qmd) lists every one.\n"
    registry = facts.get("registry") or _registry_fallback()
    users = registry.get("used_by") or []
    if users:
        page += "\n## Used by\n\nThe repositories whose entry in CoreForge's registry uses DocForge.\n\n"
        page += "".join(f"- [{escape(u['title'])}]({u['site'] or 'https://github.com/' + OWNER + '/' + u['name']})\n"
                        for u in users)
    return page


def project_pages(out: Path, facts: Optional[Dict[str, Any]] = None) -> Dict[Path, str]:
    """Every generated Project page and the Dependencies page, by their path under ``out``."""
    out = Path(out)
    facts = load_facts(out) if facts is None else facts
    deps = dependencies()
    return {
        out / "project" / "roadmap.qmd": roadmap_page(facts),
        out / "project" / "releases.qmd": releases_page(facts),
        out / "project" / "status.qmd": status_page(facts, deps),
        out / "project" / "changelog.qmd": changelog_page(facts),
        out / "project" / "decisions.qmd": decisions_page(facts),
        out / "project" / "security.qmd": security_page(),
        out / "project" / "licences.qmd": licences_page(deps),
        out / DEPENDENCIES: dependencies_page(facts, deps),
    }




def giscus(facts: Dict[str, Any]) -> Dict[str, Any]:
    """Quarto's ``comments`` option: giscus reactions and comments on every page, mapped by path,
    once the repository has Discussions and the giscus app answers; nothing before."""
    if not facts.get("discussions") or not facts.get("giscus"):
        return {}
    return {"comments": {"giscus": {"repo": f"{OWNER}/docforge", "category": GISCUS_CATEGORY, **facts["giscus"],
                                    "mapping": "pathname", "reactions-enabled": True,
                                    "input-position": "top", "loading": "lazy",
                                    "theme": {"light": "light", "dark": "dark"}}}}


def project_menu() -> Dict[str, Any]:
    """The Project menu of the top bar, as the sidebar's Project section: Contribute first, then
    the other common Project pages."""
    from docforge.docsite.build import (
        published,  # the site path of a docs page (.md or .qmd)
    )

    menu: List[Dict[str, Any]] = []
    for title, items in project_groups(published):
        menu += ([{"text": "---"}] if menu else []) + [{"text": title}] + items
    return {"text": "Project", "icon": "journal-text", "menu": menu}


def project_groups(published: Callable[[str], Optional[str]]) -> List[Tuple[str, List[Dict[str, Any]]]]:
    """The Project groups with their pages (text, site path, icon); a docs page that is missing
    (``published`` gives None) is left out. A generated page (.qmd) is always there."""
    known = {path: (title, icon) for path, title, icon in (*PAGES, *CONTRIBUTE)}
    groups = []
    for title, paths in GROUPS:
        items = []
        for path in paths:
            site = path if path.endswith(".qmd") else published(path)
            if site:
                items.append({"text": known[path][0], "href": site, "icon": known[path][1]})
        if items:
            groups.append((title, items))
    return groups
