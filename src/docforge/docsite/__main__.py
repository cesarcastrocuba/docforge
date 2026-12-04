from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m docforge.docsite")
    parser.add_argument("command", choices=["samples", "build", "check", "refresh-examples"])
    parser.add_argument("--catalog", type=Path, default=None, help="refresh-examples: a hub catalog.json")
    parser.add_argument("--out", type=Path, default=None, help="Output folder (default: <repo>/_docsite)")
    parser.add_argument("--only", default=None, help="samples: only paths under examples/ that start with this")
    args = parser.parse_args(argv)
    from docforge.docsite.samples import REPO

    out = (args.out or REPO / "_docsite").resolve()
    if args.command == "samples":
        from docforge.docsite.samples import build_samples

        samples = build_samples(out, only=args.only)
        return 1 if any(s.problems for s in samples) else 0
    from docforge.docsite.build import build_site, check_site, refresh_worked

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
