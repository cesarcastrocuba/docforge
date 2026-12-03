"""Publishing an initiative: package layout, combined PDF and clean copies."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from pypdf import PdfReader

from docforge.initiative import InitiativeError, publish_initiative
from docforge.ingest.extractors import compute_file_sha256
from initiative_support import (
    SLUG,
    ensure_built_members,
    initiative_from_members,
)


@pytest.fixture(scope="session")
def built_members(tmp_path_factory):
    return ensure_built_members(tmp_path_factory)


@pytest.fixture
def project(tmp_path: Path, monkeypatch, built_members: Path) -> Path:
    shutil.copytree(built_members, tmp_path, dirs_exist_ok=True)
    monkeypatch.chdir(tmp_path)
    initiative_from_members(tmp_path)
    return tmp_path


def test_publish_writes_the_package_and_a_bookmarked_combined_pdf(project: Path):
    report = publish_initiative(project, SLUG)
    release = project / "published" / "initiative" / SLUG / "v1"
    assert report.directory == release
    assert report.release == "v1"
    for name in (
        "initiative.json",
        "initiative.yaml",
        "assumptions.yaml",
        "assumptions.docx",
        "assumptions.pdf",
        "CHANGELOG.md",
        "order-move.pdf",
        "SHA256SUMS.txt",
    ):
        assert (release / name).is_file(), name

    payload = json.loads((release / "initiative.json").read_text(encoding="utf-8"))
    assert payload["version"] == "0.1.0"
    assert [member["path"] for member in payload["members"]] == [
        "workspace/presentation/order-move",
        "workspace/sad/order-move",
        "workspace/adr/0001-keep-the-broker",
        "workspace/adr/0002-runtime-choice",
    ]
    for member in payload["members"]:
        assert (project / member["release"]).is_dir()
        assert (project / member["pdf"]).is_file()
        for record in member["files"]:
            path = project / record["file"]
            assert compute_file_sha256(path) == record["sha256"]

    combined = PdfReader(str(release / "order-move.pdf"))
    expected_pages = sum(
        len(PdfReader(str(project / member["pdf"])).pages)
        for member in payload["members"]
    )
    assert len(combined.pages) == expected_pages
    titles = []
    for item in combined.outline:
        titles.append(item.title if not isinstance(item, list) else item[0].title)
    assert titles == [
        "Order service platform move - Presentation",
        "Order service architecture - Software Architecture Document",
        "ADR-0001: Keep the broker",
        "ADR-0002: Runtime choice",
    ]
    metadata = combined.metadata
    assert metadata.title == "Order service platform move v0.1.0"
    assert metadata.author == "A. Architect"
    assert metadata.creation_date.date().isoformat() == "2026-11-26"
    assert metadata.modification_date.date().isoformat() == "2026-11-26"
    assert metadata.get("/Producer") is None
    assert metadata.get("/Creator") is None

    sums = (release / "SHA256SUMS.txt").read_text(encoding="utf-8")
    assert "initiative.json" in sums
    assert "order-move.pdf" in sums
    assert "share/" not in sums

    annex = PdfReader(str(release / "assumptions.pdf"))
    annex_text = " ".join((annex.pages[0].extract_text() or "").split())
    assert annex_text.count("Assumptions register") == 1
    assert "3 assumptions: 1 assumed, 1 confirmed, 1 corrected" in annex_text

    from docx import Document
    from docx.oxml.ns import qn

    document = Document(str(release / "assumptions.docx"))
    table = document.tables[0]
    widths = [column.width for column in table.columns]
    assert widths[1] > widths[0]  # Statement is wide
    assert widths[5] > widths[0]  # Correction is wide
    assert widths[4] > widths[0]  # Date still has room for one line
    assert table.autofit is False
    layout = table._tbl.tblPr.find(qn("w:tblLayout"))
    assert layout is not None and layout.get(qn("w:type")) == "fixed"


def test_publish_share_uses_the_delivery_adapter(project: Path, monkeypatch):
    import docforge.initiative.delivery as delivery

    calls: list[tuple[Path, Path, dict]] = []

    def fake_share(source, output, **options):
        calls.append((Path(source), Path(output), options))
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(Path(source).read_bytes())
        return SimpleNamespace(
            source=Path(source),
            output=Path(output),
            format=Path(output).suffix.lstrip("."),
            removed=["speaker notes (1 slide)"],
            metadata={"Title": options["title"]},
        )

    monkeypatch.setattr(delivery, "is_available", lambda: True)
    monkeypatch.setattr(delivery, "share_copy", fake_share)
    report = publish_initiative(project, SLUG, share=True)
    share_dir = report.directory / "share"
    assert share_dir.is_dir()
    assert (share_dir / "order-move.pdf").is_file()
    assert len(calls) == 9  # deck (2), SAD (2), two ADR pairs (4), combined (1)
    assert all(call[2]["keep_notes"] is False for call in calls)
    assert all(call[2]["author"] == "A. Architect" for call in calls)

    payload = json.loads(
        (report.directory / "initiative.json").read_text(encoding="utf-8")
    )
    assert len(payload["share"]) == 9
    assert all(entry["removed"] == ["speaker notes (1 slide)"] for entry in payload["share"])
    assert any(entry["file"].endswith("order-move.pdf") for entry in payload["share"])


def test_publish_share_fails_clearly_without_the_delivery_api(project: Path, monkeypatch):
    import docforge.initiative.delivery as delivery

    monkeypatch.setattr(delivery, "is_available", lambda: False)
    with pytest.raises(InitiativeError) as error:
        publish_initiative(project, SLUG, share=True)
    assert error.value.code == "share_unavailable"
    assert not (project / "published" / "initiative" / SLUG / "v1").exists()


def test_publish_reuses_unchanged_member_releases(project: Path, monkeypatch):
    import docforge.initiative.publish as publish_module

    monkeypatch.setattr(
        publish_module,
        "validate_initiative",
        lambda *args, **kwargs: SimpleNamespace(ok=True, issues=[]),
    )
    first = publish_initiative(project, SLUG)
    second = publish_initiative(project, SLUG)
    assert first.release == "v1"
    assert second.release == "v2"
    assert [member["release"] for member in second.members] == [
        member["release"] for member in first.members
    ]
    assert (project / "published" / "initiative" / SLUG / "v2" / "order-move.pdf").is_file()
