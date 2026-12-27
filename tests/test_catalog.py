import asyncio
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError


def build(source, target, label="catalog"):
    return subprocess.run([sys.executable, "-m", "design_library.build", str(source),
                           str(target), "--synthetic", label], capture_output=True, text=True)


def test_refresh_and_catalog(tmp_path):
    source = tmp_path / "collection"
    shutil.copytree("fixtures", source)
    first = tmp_path / "first"
    assert build(source, first).returncode == 0
    before = json.loads((first / "manifest.json").read_bytes())
    for n in range(25):
        doc = source / f"design-md/design-{n}/DESIGN.md"
        doc.parent.mkdir()
        doc.write_text("---\nname: Card\n---\n## Overview\nExample\n")
    doc.write_text("---\nname: First\nname: Second\n---\n## Overview\nExample\n")
    target = tmp_path / "second"
    assert build(source, target, "refresh").returncode == 0
    report = json.loads((target / "build-report.json").read_bytes())
    assert report["counts"] == {"discovered": 26, "complete": 25, "partial": 1, "rejected": 0}
    after = json.loads((target / "manifest.json").read_bytes())
    assert before["files"].items() <= after["files"].items()
    assert len(after["files"].keys() - before["files"].keys()) == 25
    pages = asyncio.run(read_catalog([sys.executable, "-m", "design_library.server", str(target)]))
    assert len(pages) > 1
    items = [i for page in pages for i in page["items"]]
    ids = [i["design"] for i in items]
    assert ids == sorted(p.name for p in (source / "design-md").iterdir())
    assert items[0]["display_name"] == "Card"
    assert items[0]["citation"]["lines"] == [2, 2]
    assert next(i for i in items if i["design"] == "design-24")["diagnostics"] == ["duplicate_yaml_key"]


async def read_catalog(command):
    params = StdioServerParameters(command=command[0], args=command[1:])
    pages = []
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        assert "design://catalog" in [str(res.uri) for res in (await client.list_resources()).resources]
        uri = "design://catalog"
        seen = set()
        while uri:
            assert uri not in seen
            seen.add(uri)
            result = await client.read_resource(uri)
            content, = result.contents
            page = json.loads(content.text)
            assert page["estimated_tokens"] == (len(content.text.encode()) + 3) // 4 <= 1200
            pages.append(page)
            uri = page["next_uri"]
        for invalid in ["design://catalog?cursor=bad", "design://catalog?unrecognized=1"]:
            with pytest.raises(McpError):
                await client.read_resource(invalid)
    return pages


def test_rejects_bad_candidates_and_preserves_previous_snapshot(tmp_path):
    source = tmp_path / "source"
    shutil.copytree("fixtures", source)
    accepted = tmp_path / "accepted"
    assert build(source, accepted).returncode == 0
    original = (accepted / "manifest.json").read_bytes()
    (source / "design-md/linked").symlink_to(source / "design-md/folio", target_is_directory=True)
    invalid = source / "design-md/bad/DESIGN.md"
    invalid.parent.mkdir()
    invalid.write_bytes(b"\xff")
    candidate = tmp_path / "candidate"
    result = build(source, candidate)
    assert result.returncode and not candidate.exists()
    report = json.loads(result.stderr)
    assert report["counts"] == {"discovered": 3, "complete": 1, "partial": 0, "rejected": 2}
    assert set(report["rejected"]) == {"bad", "linked"}
    assert build(source, accepted).returncode != 0
    assert (accepted / "manifest.json").read_bytes() == original
    (source / "LICENSE").unlink()
    assert build(source, candidate).returncode and not candidate.exists()


def test_damaged_source_stops_server(tmp_path):
    target = tmp_path / "snapshot"
    assert build(Path("fixtures"), target).returncode == 0
    (target / "design-md/folio/DESIGN.md").write_text("changed")
    proc = subprocess.run([sys.executable, "-m", "design_library.server", str(target)],
                          input=b"", capture_output=True)
    assert proc.returncode != 0 and proc.stdout == b""
    assert b"Cannot open snapshot" in proc.stderr


def test_partial_metadata_retains_original_and_available_overview(tmp_path):
    source = tmp_path / "source"
    shutil.copytree("fixtures", source)
    for key, frontmatter in [
        ("tag", "name: !palette red"), ("broken", "colors: ["),
        ("alias", "one: &one red\ntwo: *one"),
        ("within-depth", "styles: " + "[" * 47 + "1" + "]" * 47),
        ("over-depth", "styles: " + "[" * 48 + "1" + "]" * 48),
    ]:
        directory = source / "design-md" / key
        directory.mkdir()
        (directory / "DESIGN.md").write_text(f"---\n{frontmatter}\n---\n## Overview\nA blue banner.\n")
    target = tmp_path / "snapshot"
    assert build(source, target).returncode == 0
    report = json.loads((target / "build-report.json").read_bytes())
    assert report["partial"] == {"tag": ["unsupported_yaml_alias_or_tag"], "broken": ["malformed_yaml"],
                                 "alias": ["unsupported_yaml_alias_or_tag"], "over-depth": ["frontmatter_too_deep"]}
    assert "within-depth" in report["complete"]
    pages = asyncio.run(read_catalog([sys.executable, "-m", "design_library.server", str(target)]))
    assert all(i["sections"] == ["overview"] for p in pages for i in p["items"])
    doc = Path("design-md/tag/DESIGN.md")
    assert (source / doc).read_bytes() == (target / doc).read_bytes()


def test_empty_collection_has_no_publishable_candidate(tmp_path):
    (tmp_path / "design-md").mkdir()
    (tmp_path / "LICENSE").write_text("Fixture license")
    result = build(tmp_path, tmp_path / "candidate")
    assert result.returncode and json.loads(result.stderr)["counts"]["discovered"] == 0
    assert not (tmp_path / "candidate").exists()


def test_damaged_database_stops_server(tmp_path):
    target = tmp_path / "snapshot"
    assert build(Path("fixtures"), target).returncode == 0
    (target / "library.sqlite").write_bytes(b"incomplete candidate")
    proc = subprocess.run([sys.executable, "-m", "design_library.server", str(target)],
                          input=b"", capture_output=True)
    assert proc.returncode != 0 and proc.stdout == b"" and b"Cannot open snapshot" in proc.stderr


def test_rejects_colliding_ids(tmp_path):
    src = tmp_path / "source"
    shutil.copytree("fixtures", src)
    duplicate = src / "design-md/FOLIO"
    if duplicate.exists():
        pytest.skip("case-sensitive fixture filesystem required")
    shutil.copytree(src / "design-md/folio", duplicate)
    target = tmp_path / "candidate"
    result = build(src, target)
    assert result.returncode and not target.exists()
    assert json.loads(result.stderr)["rejected"] == {"FOLIO": "colliding design ID", "folio": "colliding design ID"}


def test_missing_license_alone_rejects_candidate(tmp_path):
    src = tmp_path / "source"
    shutil.copytree("fixtures", src)
    assert build(src, tmp_path / "licensed").returncode == 0
    (src / "LICENSE").unlink()
    candidate = tmp_path / "unlicensed"
    result = build(src, candidate)
    assert result.returncode and "expected regular file" in result.stderr and not candidate.exists()
