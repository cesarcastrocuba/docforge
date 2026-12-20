from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m docforge.docsite")
    parser.add_argument("command", choices=["samples", "build", "check", "refresh-examples", "sync-hub", "fetch-project"])
    parser.add_argument("--catalog", type=Path, default=None, help="refresh-examples: a hub catalog.json")
    parser.add_argument("--hub", default=None, help="sync-hub: the hub's catalog.json, a path or URL (default: the hub's main)")
    parser.add_argument("--out", type=Path, default=None, help="Output folder (default: <repo>/_docsite)")
    parser.add_argument("--only", default=None, help="samples: only paths under examples/ that start with this")
    args = parser.parse_args(argv)
    from docforge.docsite.samples import REPO

    out = (args.out or REPO / "_docsite").resolve()
    if args.command == "samples":
        from docforge.docsite.samples import build_samples

        samples = build_samples(out, only=args.only)
        return 1 if any(s.problems for s in samples) else 0
    if args.command == "fetch-project":
        from docforge.docsite.project import fetch_project

        fetch_project(out)
        return 0
    from docforge.docsite.build import build_site, check_site, refresh_worked

    if args.command == "sync-hub":
        import json

        from docforge.catalog.catalog import HUB_CATALOG_URL, fetch_json, sync_from_hub
        from docforge.catalog.page import CATALOG
        from docforge.catalog.reference import load_reference

        source = args.hub or HUB_CATALOG_URL
        if source.startswith("https://"):
            hub = fetch_json(source)
        else:
            hub = json.loads(Path(source).read_text(encoding="utf-8"))
        known = set(load_reference()["types"])
        for line in sync_from_hub(REPO / CATALOG, hub, known_types=known):
            print(line)
        print(refresh_worked(REPO / CATALOG))
        return 0

    if args.command == "refresh-examples":
        if args.catalog is None:
            parser.error("refresh-examples needs --catalog <hub>/catalog/catalog.json")
        print(refresh_worked(args.catalog))
        return 0

    if args.command == "build":
        build_site(out)
        return 0
    problems = check_site(out)
    for line in problems:
        print(line)
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
