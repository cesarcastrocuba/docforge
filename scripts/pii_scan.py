#!/usr/bin/env python3
"""Find national identifiers and other sensitive numbers before they reach Git.

Checks Spanish DNI/NIE (with control letter), Spanish social security numbers
(NUSS, with control digits), US social security numbers, IBANs (mod 97),
payment card numbers (Luhn), and labelled passport numbers or birth dates.
Contact details such as phone and email are expected in a CV, so they are not
blocked. Text inside .docx, .pptx and .pdf files is scanned too.

Usage:
  python scripts/pii_scan.py --staged        # files staged for commit (pre-commit hook)
  python scripts/pii_scan.py --all           # every tracked file
  python scripts/pii_scan.py --history       # every version of every file in history
  python scripts/pii_scan.py --since REF     # files changed since REF (CI on a pull request)
  python scripts/pii_scan.py FILE ...        # given files

A known, accepted value can be allowed by adding the SHA-256 of its normalized
form (uppercase, without spaces, dots or dashes) to .pii-allowlist, so the
allowlist never stores the value itself: python scripts/pii_scan.py --hash VALUE
"""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / ".pii-allowlist"
DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"
TIMEOUT = 60

_DNI = re.compile(r"(?<![A-Za-z0-9])(\d{8})[\s.-]?([A-Za-z])(?![A-Za-z0-9])")
_NIE = re.compile(r"(?<![A-Za-z0-9])([XYZxyz])[\s.-]?(\d{7})[\s.-]?([A-Za-z])(?![A-Za-z0-9])")
_NUSS = re.compile(r"(?<![\d/])(\d{2})[\s/-]?(\d{7,8})[\s/-]?(\d{2})(?![\d/])")
_SSN = re.compile(r"(?<!\d)(\d{3})-(\d{2})-(\d{4})(?!\d)")
_IBAN = re.compile(r"(?<![A-Z0-9])([A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,4})?)(?![A-Z0-9])")
# Not inside hashes, URLs or identifiers: no letter, slash or dash right before or after.
_CARD = re.compile(r"(?<![\w/.-])(\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7})(?![\w/-])")
_LABELLED = re.compile(
    r"\b(passport|pasaporte|date of birth|birth date|fecha de nacimiento|born on|nacido el|NIE|DNI|NUSS|"
    r"social security|seguridad social)\b\W{0,3}[:#]?\s*([A-Z0-9][A-Z0-9 ./-]{4,20})",
    re.IGNORECASE,
)


def normalize(value: str) -> str:
    return re.sub(r"[\s./-]", "", value).upper()


def value_hash(value: str) -> str:
    return hashlib.sha256(normalize(value).encode("utf-8")).hexdigest()


def load_allowlist() -> set[str]:
    if not ALLOWLIST.is_file():
        return set()
    return {
        line.split("#", 1)[0].strip()
        for line in ALLOWLIST.read_text(encoding="utf-8").splitlines()
        if line.split("#", 1)[0].strip()
    }


def _luhn(digits: str) -> bool:
    total = 0
    for position, char in enumerate(reversed(digits)):
        number = int(char)
        if position % 2:
            number = number * 2 - 9 if number > 4 else number * 2
        total += number
    return total % 10 == 0


def _iban_ok(value: str) -> bool:
    compact = normalize(value)
    if not 15 <= len(compact) <= 34:
        return False
    rotated = compact[4:] + compact[:4]
    return int("".join(str(int(char, 36)) for char in rotated)) % 97 == 1


def find(text: str) -> Iterator[Tuple[str, str]]:
    """Yield (kind, value) for each sensitive value in the text."""
    for match in _DNI.finditer(text):
        if DNI_LETTERS[int(match.group(1)) % 23] == match.group(2).upper():
            yield "Spanish DNI", match.group(0)
    for match in _NIE.finditer(text):
        prefix = "XYZ".index(match.group(1).upper())
        if DNI_LETTERS[int(f"{prefix}{match.group(2)}") % 23] == match.group(3).upper():
            yield "Spanish NIE", match.group(0)
    for match in _NUSS.finditer(text):
        province, body, control = match.groups()
        base = int(province + body) if body[0] != "0" or len(body) == 7 else int(province + body.lstrip("0"))
        if 1 <= int(province) <= 53 and base % 97 == int(control):
            yield "Spanish social security number", match.group(0)
    for match in _SSN.finditer(text):
        area, group, serial = match.groups()
        if area not in ("000", "666") and area[0] != "9" and group != "00" and serial != "0000":
            yield "US social security number", match.group(0)
    for match in _IBAN.finditer(text):
        if _iban_ok(match.group(1)):
            yield "IBAN", match.group(1)
    for match in _CARD.finditer(text):
        digits = re.sub(r"\D", "", match.group(1))
        if 13 <= len(digits) <= 19 and _luhn(digits) and len(set(digits)) > 2:
            yield "payment card number", match.group(1)
    for match in _LABELLED.finditer(text):
        if re.search(r"\d", match.group(2)):
            yield f"labelled {match.group(1).lower()}", match.group(2).strip()


def text_of(name: str, data: bytes) -> str:
    """Readable text of a file: XML parts of Office files, pdftotext for PDF."""
    suffix = Path(name).suffix.lower()
    if suffix in (".docx", ".pptx", ".xlsx", ".dotx", ".potx"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                parts = [package.read(n).decode("utf-8", "replace") for n in package.namelist() if n.endswith(".xml")]
        except zipfile.BadZipFile:
            return ""
        return re.sub(r"<[^>]+>", " ", " ".join(parts))
    if suffix == ".pdf":
        tool = shutil.which("pdftotext")
        if tool is None:
            return ""
        result = subprocess.run([tool, "-", "-"], input=data, capture_output=True, timeout=TIMEOUT)
        return result.stdout.decode("utf-8", "replace")
    if b"\0" in data[:8000]:
        return ""
    return data.decode("utf-8", "replace")


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True, timeout=TIMEOUT * 5).stdout


def staged() -> Iterator[Tuple[str, bytes]]:
    names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(b"\0")
    for name in filter(None, names):
        yield name.decode(), _git("show", f":{name.decode()}")


def changed_since(ref: str) -> Iterator[Tuple[str, bytes]]:
    names = _git("diff", "--name-only", "--diff-filter=ACMR", "-z", f"{ref}...HEAD").split(b"\0")
    for name in filter(None, names):
        path = ROOT / name.decode()
        if path.is_file():
            yield name.decode(), path.read_bytes()


def tracked() -> Iterator[Tuple[str, bytes]]:
    for name in filter(None, _git("ls-files", "-z").split(b"\0")):
        path = ROOT / name.decode()
        if path.is_file():
            yield name.decode(), path.read_bytes()


def history() -> Iterator[Tuple[str, bytes]]:
    seen: set[str] = set()
    for line in _git("rev-list", "--objects", "--all").decode().splitlines():
        sha, _, name = line.partition(" ")
        if not name or sha in seen:
            continue
        seen.add(sha)
        if _git("cat-file", "-t", sha).strip() == b"blob":
            yield f"{name} ({sha[:8]})", _git("cat-file", "blob", sha)


def scan(files: Iterable[Tuple[str, bytes]], allowed: set[str]) -> List[str]:
    findings: List[str] = []
    for name, data in files:
        if name.startswith("tests/") and "pii" in name:
            continue  # the scanner's own test values
        for kind, value in find(text_of(name.split(" (")[0], data)):
            if value_hash(value) not in allowed:
                findings.append(f"{name}: {kind} ({value[:2]}…{value[-2:]}, sha256 {value_hash(value)[:16]})")
    return list(dict.fromkeys(findings))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true")
    group.add_argument("--all", action="store_true")
    group.add_argument("--history", action="store_true")
    group.add_argument("--since", metavar="REF")
    group.add_argument("--hash", metavar="VALUE")
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args(argv)

    if args.hash:
        print(value_hash(args.hash))
        return 0
    if args.staged:
        files: Iterable[Tuple[str, bytes]] = staged()
    elif args.all:
        files = tracked()
    elif args.since:
        files = changed_since(args.since)
    elif args.history:
        files = history()
    else:
        files = ((str(path), path.read_bytes()) for path in args.files)

    findings = scan(files, load_allowlist())
    for finding in findings:
        print(finding)
    if findings:
        print(
            f"\n{len(findings)} sensitive value(s) found. Remove them, or add the sha256 of an accepted value "
            "to .pii-allowlist (python scripts/pii_scan.py --hash VALUE).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
