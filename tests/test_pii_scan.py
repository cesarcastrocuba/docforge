"""The pre-commit scanner blocks national identifiers and leaves ordinary text alone."""

import io
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pii_scan  # noqa: E402

# Synthetic values with valid control characters; none belongs to a real person.
DNI = "12345678Z"
NIE = "X1234567L"
NUSS = "28 12345678 40"
IBAN = "ES91 2100 0418 4502 0005 1332"
CARD = "4539 1488 0343 6467"


def kinds(text):
    return {kind for kind, _ in pii_scan.find(text)}


@pytest.mark.parametrize(
    "text,kind",
    [
        (f"DNI {DNI}", "Spanish DNI"),
        (f"Mi número es {NIE}.", "Spanish NIE"),
        (f"Afiliación: {NUSS}", "Spanish social security number"),
        ("SSN 123-45-6789", "US social security number"),
        (f"Cuenta {IBAN}", "IBAN"),
        (f"Tarjeta {CARD}", "payment card number"),
        ("Date of birth: 01/02/1980", "labelled date of birth"),
        ("Pasaporte: PAB123456", "labelled pasaporte"),
    ],
)
def test_sensitive_values_are_found(text, kind):
    assert kind in kinds(text)


@pytest.mark.parametrize(
    "text",
    [
        "12345678A is not a valid DNI because the letter is wrong",
        "Phone +34 600 000 000 and email alex@example.com are expected in a CV",
        "Reduced processing to 1,000,000 transactions per day in 2019",
        "https://support.example.com/articles/43418495049499-FAQ",
        'hash = "sha256:0123456789012345678901234567890123456789abcdef"',
        "Born in Madrid; graduated in 2006",
    ],
)
def test_ordinary_text_is_left_alone(text):
    assert not kinds(text)


def test_office_and_pdf_text_is_scanned(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as package:
        package.writestr("word/document.xml", f"<w:t>DNI</w:t><w:t>{DNI}</w:t>")
    assert "Spanish DNI" in {k for k, _ in pii_scan.find(pii_scan.text_of("cv.docx", buffer.getvalue()))}


def test_allowlist_holds_only_hashes(tmp_path, monkeypatch):
    allow = tmp_path / ".pii-allowlist"
    allow.write_text(f"{pii_scan.value_hash(DNI)}  # accepted\n", encoding="utf-8")
    monkeypatch.setattr(pii_scan, "ALLOWLIST", allow)
    assert pii_scan.scan([("a.md", f"DNI {DNI}".encode())], pii_scan.load_allowlist()) == []
    assert DNI not in allow.read_text(encoding="utf-8")


def test_staged_hook_blocks_a_commit(tmp_path):
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    script = Path(pii_scan.__file__)
    (repo / "scripts" / "pii_scan.py").write_text(script.read_text(encoding="utf-8"), encoding="utf-8")
    run = lambda *a: subprocess.run(a, cwd=repo, capture_output=True, text=True, timeout=60)  # noqa: E731
    run("git", "init", "-q")
    (repo / "notes.md").write_text(f"NIE {NIE}\n", encoding="utf-8")
    run("git", "add", "notes.md")
    result = run(sys.executable, "scripts/pii_scan.py", "--staged")
    assert result.returncode == 1 and "Spanish NIE" in result.stdout
    assert NIE not in result.stdout
