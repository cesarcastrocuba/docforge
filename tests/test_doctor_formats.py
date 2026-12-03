"""Platform N: `docforge doctor` lists each format with the tools it needs."""

from __future__ import annotations

from docforge import doctor


def test_every_format_names_its_direction_and_needs():
    formats = doctor.check_environment()["formats"]
    names = {(f["format"], f["direction"]) for f in formats}

    for expected in [("md", "write"), ("qmd", "write"), ("html", "write"), ("diagram drawio", "write"),
                     ("xlsx", "read"), ("png, jpg", "read"), ("docx", "read")]:
        assert expected in names
    assert all(f["ready"] == (not f["missing"]) for f in formats)


def test_a_missing_tool_is_named(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    formats = {(f["format"], f["direction"]): f for f in doctor.check_environment()["formats"]}

    recognise = formats[("png, jpg", "read")]
    assert not recognise["ready"]
    assert "tesseract" in recognise["missing"]
    assert formats[("md", "write")]["ready"]  # needs nothing
