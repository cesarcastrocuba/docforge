"""Tests for the DocForge MCP server."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import anyio
import pytest
from typer.testing import CliRunner

# Skip entire test module if mcp package is not installed.
pytest.importorskip("mcp")

from mcp.client.client import Client

from docforge.cli import app
from docforge.mcp import create_mcp_server
from docforge.publish.manager import ReleaseManager

runner = CliRunner()


def test_mcp_cli_help():
    runner = CliRunner()
    # CI forces colour, and Rich then splits option names with ANSI codes.
    result = runner.invoke(app, ["mcp", "--help"], env={"NO_COLOR": "1", "COLUMNS": "200"})
    assert result.exit_code == 0
    text = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
    assert "--root" in text
    assert "--allow-publish" in text


def test_mcp_cli_missing_extra_exits_2():
    from unittest.mock import patch

    runner = CliRunner()
    with patch.dict("sys.modules", {"mcp": None}):
        result = runner.invoke(app, ["mcp"])
        assert result.exit_code == 2
        assert "docforge[mcp]" in (result.stderr or result.output)



def test_mcp_tools_list_publish_guard(tmp_path: Path):
    async def check_guard():
        # Server without --allow-publish
        server_safe = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server_safe) as client:
            tools = await client.list_tools()
            tool_names = [t.name for t in tools.tools]
            assert "publish" not in tool_names
            assert "release" not in tool_names
            assert "validate" in tool_names
            assert "build" in tool_names
            assert "write_draft" in tool_names
            assert "verify" in tool_names
            assert len(tool_names) == 14

        # Server with --allow-publish
        server_pub = create_mcp_server(root=tmp_path, allow_publish=True)
        async with Client(server_pub) as client:
            tools = await client.list_tools()
            tool_names = [t.name for t in tools.tools]
            assert "publish" in tool_names
            assert "release" in tool_names
            assert "verify" in tool_names
            assert len(tool_names) == 16

    anyio.run(check_guard)


def test_mcp_validate_envelope_on_fixture(tmp_path: Path):
    # Set up fictitious fixture inside tmp_path
    ws = tmp_path / "workspace" / "curriculum" / "fictitious-job"
    ws.mkdir(parents=True)
    fixture_draft = Path("tests/fixtures/applications/curriculum/draft.md").resolve()
    shutil.copy(fixture_draft, ws / "draft.md")

    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res = await client.call_tool(
                "validate",
                {
                    "target": "workspace/curriculum/fictitious-job",
                    "generate_previews": False,
                },
            )
            assert res.structured_content is not None
            payload = res.structured_content
            assert payload["command"] == "validate"
            assert "ok" in payload
            assert "problems" in payload
            assert "data" in payload
            assert "artifacts" in payload
            assert len(res.content) > 0
            assert "validate" in res.content[0].text.lower()

    anyio.run(run)


def test_mcp_path_outside_root(tmp_path: Path):
    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res = await client.call_tool(
                "validate",
                {"target": "../../etc/passwd"},
            )
            assert res.is_error is True
            assert res.structured_content["ok"] is False
            problem_codes = [p["code"] for p in res.structured_content["problems"]]
            assert "path_outside_root" in problem_codes

    anyio.run(run)


def test_mcp_write_draft_refuses_non_draft_paths(tmp_path: Path):
    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            # 1. Target outside workspace/
            res1 = await client.call_tool(
                "write_draft",
                {"target": "resources/profile.md", "content": "data"},
            )
            assert res1.is_error is True
            assert res1.structured_content["problems"][0]["code"] == "invalid_draft_path"

            # 2. Target inside workspace/ but not named draft.md
            res2 = await client.call_tool(
                "write_draft",
                {"target": "workspace/curriculum/job/offer.md", "content": "data"},
            )
            assert res2.is_error is True
            assert res2.structured_content["problems"][0]["code"] == "invalid_draft_path"

            # 3. Target valid workspace draft.md
            draft_target = "workspace/curriculum/acme-job/draft.md"
            content = "# Fictitious Draft Content\nHello world"
            res3 = await client.call_tool(
                "write_draft",
                {"target": draft_target, "content": content},
            )
            assert res3.is_error is False
            assert res3.structured_content["ok"] is True
            assert res3.structured_content["data"]["bytes_written"] == len(content.encode("utf-8"))
            written_file = tmp_path / draft_target
            assert written_file.is_file()
            assert written_file.read_text(encoding="utf-8") == content

    anyio.run(run)


def test_mcp_read_draft(tmp_path: Path):
    draft_target = tmp_path / "workspace" / "curriculum" / "read-job" / "draft.md"
    draft_target.parent.mkdir(parents=True)
    content = "---\ntitle: 'Jane Doe'\n---\n## Resumen"
    draft_target.write_text(content, encoding="utf-8")

    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res = await client.call_tool(
                "read_draft",
                {"target": "workspace/curriculum/read-job"},
            )
            assert res.is_error is False
            assert res.structured_content["data"]["content"] == content

            # Missing draft
            missing_res = await client.call_tool(
                "read_draft",
                {"target": "workspace/curriculum/missing-job"},
            )
            assert missing_res.is_error is True
            assert missing_res.structured_content["problems"][0]["code"] == "draft_not_found"

    anyio.run(run)


def test_mcp_resources(tmp_path: Path):
    agents_file = tmp_path / "AGENTS.md"
    agents_file.write_text(
        "# Heading\n\n## Writing Rules\n\n1. Facts before adjectives.\n\n## Next Section\n",
        encoding="utf-8",
    )

    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res_list = await client.list_resources()
            uris = [r.uri for r in res_list.resources]
            assert "docforge://profiles" in uris
            assert "docforge://writing-rules" in uris
            assert "docforge://diagram-types" in uris

            # Check profiles content
            profiles_content = await client.read_resource("docforge://profiles")
            assert "DocForge Document Profiles" in profiles_content.contents[0].text

            # Check writing rules content
            writing_content = await client.read_resource("docforge://writing-rules")
            assert "Facts before adjectives" in writing_content.contents[0].text

            # Check diagram types content
            diagrams_content = await client.read_resource("docforge://diagram-types")
            assert "c4-context" in diagrams_content.contents[0].text

    anyio.run(run)


def test_mcp_list_documents(tmp_path: Path):
    d1 = tmp_path / "workspace" / "curriculum" / "job-one" / "draft.md"
    d1.parent.mkdir(parents=True)
    d1.write_text("---\ntitle: 'Jane Doe'\ndoc_type: 'curriculum'\n---\nBody", encoding="utf-8")

    d2 = tmp_path / "workspace" / "cover_letter" / "job-two" / "draft.md"
    d2.parent.mkdir(parents=True)
    d2.write_text("---\ntitle: 'Cover Letter'\ndoc_type: 'cover_letter'\n---\nBody", encoding="utf-8")

    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res = await client.call_tool("list_documents", {})
            assert res.is_error is False
            docs = res.structured_content["data"]["documents"]
            assert len(docs) == 2
            slugs = [d["slug"] for d in docs]
            assert "job-one" in slugs
            assert "job-two" in slugs
            one = next(d for d in docs if d["slug"] == "job-one")
            assert one["title"] == "Jane Doe" and one["doc_type"] == "curriculum"
            assert one["latest_version"] is None

    anyio.run(run)


def test_mcp_build_tool(tmp_path: Path):
    ws = tmp_path / "workspace" / "curriculum" / "build-job"
    ws.mkdir(parents=True)
    fixture_draft = Path("tests/fixtures/applications/curriculum/draft.md").resolve()
    shutil.copy(fixture_draft, ws / "draft.md")
    from support import copy_builtin_templates

    copy_builtin_templates(tmp_path / "templates")

    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res = await client.call_tool(
                "build",
                {"target": "workspace/curriculum/build-job", "formats": "docx"},
            )
            assert res.is_error is False
            payload = res.structured_content
            assert payload["ok"] is True
            assert any(a.endswith("draft.docx") for a in payload["artifacts"])
            assert "Built docx" in res.content[0].text

    anyio.run(run)



def test_mcp_verify_tool(tmp_path: Path):
    ws = tmp_path / "workspace" / "curriculum" / "verify-job"
    ws.mkdir(parents=True)
    fixture_draft = Path("tests/fixtures/applications/curriculum/draft.md").resolve()
    shutil.copy(fixture_draft, ws / "draft.md")
    from support import copy_builtin_templates

    copy_builtin_templates(tmp_path / "templates")
    (tmp_path / "resources" / "curriculum").mkdir(parents=True)
    (tmp_path / "resources" / "curriculum" / "profile.md").write_text(
        "# Profile\n\n## Experience\n\nCloud architecture.\n", encoding="utf-8"
    )
    assert runner.invoke(app, ["build", str(ws)]).exit_code == 0
    release_dir = ReleaseManager(base_dir=tmp_path).publish_release(ws / "draft.md", force=True)

    async def run():
        server = create_mcp_server(root=tmp_path, allow_publish=False)
        async with Client(server) as client:
            res = await client.call_tool("verify", {"target": "verify-job"})
            assert res.is_error is False
            payload = res.structured_content
            assert payload["command"] == "verify"
            assert payload["ok"] is True
            assert payload["data"]["has_manifest"] is True
            assert payload["data"]["release"] == release_dir.relative_to(tmp_path).as_posix()
            assert all(item["status"] == "identical" for item in payload["data"]["artifacts"])

            artifact = next(release_dir.glob("*.docx"))
            artifact.write_bytes(artifact.read_bytes() + b"TAMPERED")
            failed = await client.call_tool("verify", {"target": "verify-job"})
            assert failed.is_error is True
            codes = [problem["code"] for problem in failed.structured_content["problems"]]
            assert "artifact_different" in codes

    anyio.run(run)


def test_run_mcp_server_serves_from_its_root(tmp_path: Path, monkeypatch):
    """status, match and diff find the project from the working directory."""
    import docforge.mcp.server as server_module

    seen = {}

    class FakeServer:
        def run(self, transport):
            seen["cwd"] = Path.cwd()
            seen["transport"] = transport

    monkeypatch.chdir(tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setattr(server_module, "create_mcp_server", lambda **kwargs: FakeServer())
    server_module.run_mcp_server(root=project)
    assert seen == {"cwd": project.resolve(), "transport": "stdio"}
