import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SOURCE = Path("tests/fixtures/compare")
DIMS = [
    {"token": ["spacing", "md"]},
    {"section": "components/navigation"},
    {"section": "components/navigation/known_gaps"},
]


def test_compare_session(tmp_path):
    image = os.getenv("COMPARE_IMAGE")
    if image:
        command = ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
    else:
        snapshot = tmp_path / "snapshot"
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(SOURCE), str(snapshot), "--synthetic", "compare-v1"],
            check=True,
        )
        report = json.loads((snapshot / "build-report.json").read_bytes())
        assert report["complete"] == ["alder", "fern"] and report["partial"] == {"mist": ["malformed_yaml"]}
        command = [sys.executable, "-m", "design_library.server", str(snapshot)]
    asyncio.run(check(command))


async def check(command):
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
        await client.initialize()
        request = dict(designs=["fern", "alder"], dimensions=DIMS)

        async def compare(**kwargs):
            args = request | kwargs
            result = await client.call_tool("compare_designs", args)
            assert not result.isError, result.content
            (content,) = result.content
            page = json.loads(content.text)
            assert page["estimated_tokens"] == (len(content.text.encode()) + 3) // 4 <= args.get("max_tokens", 1200)
            return page

        page = await compare()
        assert not page["truncated"]
        assert [row["dimension"] for row in page["items"]] == DIMS
        for index, row in enumerate(page["items"]):
            assert row["row"] == index
            assert [(c["column"], c["design"]) for c in row["cells"]] == [(0, "fern"), (1, "alder")]
        fern, alder = page["items"][0]["cells"]
        assert [(c["raw"], c["unit"], c["citation"]["lines"]) for c in (fern, alder)] == [
            ("'0.75rem'", "rem", [3, 3]),
            ("12px", "px", [3, 3]),
        ]
        assert page["items"][1]["cells"][0]["text"].endswith("Keyboard navigation was outside the observation.\n")
        assert {(g["kind"], g["row"], g["column"]) for g in page["gaps"]} == {
            ("source_limitation", 1, 0),
            ("source_limitation", 2, 0),
            ("missing_evidence", 2, 1),
        }
        assert page["items"][2]["cells"][1]["status"] == "missing_evidence"
        missing = next(g for g in page["gaps"] if g["kind"] == "missing_evidence")
        assert "components/navigation" in missing["available_sections"]
        for gap in page["gaps"]:
            if gap["kind"] == "source_limitation":
                assert gap["citation"]["lines"] == [11, 11]
        partial = await compare(designs=["alder", "mist"], dimensions=[{"token": ["spacing", "hero"]}])
        assert partial["items"][0]["cells"][0]["references"] == [{"path": ["spacing", "md"], "status": "present"}]
        (gap,) = partial["gaps"]
        assert (gap["kind"], gap["reason"], gap["citation"]["lines"]) == (
            "partial_frontmatter",
            "malformed_yaml",
            [2, 2],
        )

        # A tiny page must still allow exact reconstruction in caller order.
        dims = [{"section": "density"}, *DIMS]
        first = page = await compare(dimensions=dims, max_tokens=256)
        assert first["truncated"]
        coords, fragments, seen = [], [], set()
        while True:
            for row in page["items"]:
                for cell in row["cells"]:
                    coord = row["row"], cell["column"]
                    assert row["dimension"] == dims[coord[0]]
                    coords.append(coord)
                    if coord == (0, 0):
                        fragments.append(cell["text"])
            if not page["truncated"]:
                assert page["next_cursor"] is None
                break
            follow = page["next_cursor"]
            assert follow and follow not in seen
            seen.add(follow)
            page = await compare(dimensions=dims, max_tokens=256, cursor=follow)
        original = (SOURCE / "design-md/fern/DESIGN.md").read_bytes().decode().split("## Density")[1]
        assert "".join(fragments) == "## Density" + original and len(fragments) > 1
        expected = [(r, c) for r in range(4) for c in range(2)]
        assert coords == sorted(coords) and list(dict.fromkeys(coords)) == expected
        assert not any(g["kind"] == "missing_evidence" for g in first["gaps"])

        for invalid in [
            {"designs": ["alder", "alder"]},
            {"designs": ["mist"]},
            {"designs": ["alder", "absent"]},
            {"dimensions": []},
            {"dimensions": DIMS * 3},
            {"dimensions": [{"section": "a", "token": ["b"]}]},
            {"dimensions": [{"section": "../a"}]},
            {"dimensions": [{"section": "nav~1"}]},
            {"dimensions": [{"token": []}]},
            {"dimensions": [{"token": "spacing.md"}]},
            {"dimensions": [{"other": 1}]},
            {"cursor": first["next_cursor"], "dimensions": dims, "max_tokens": 257},
            {"cursor": first["next_cursor"], "dimensions": dims, "designs": ["alder", "fern"], "max_tokens": 256},
        ]:
            assert (await client.call_tool("compare_designs", request | invalid)).isError


def test_comparison_cursor_rejects_changed_original(tmp_path):
    import shutil

    source = tmp_path / "source"
    shutil.copytree(SOURCE, source)
    args = dict(designs=["fern", "alder"], dimensions=[{"section": "density"}], max_tokens=256)

    async def read(snapshot):
        params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(snapshot)])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            return await client.call_tool("compare_designs", args)

    for name in ["original", "changed"]:
        snapshot = tmp_path / name
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(source), str(snapshot), "--synthetic", "compare-v1"],
            check=True,
        )
        manifest = json.loads((snapshot / "manifest.json").read_bytes())
        result = asyncio.run(read(snapshot))
        if name == "original":
            database_digest = manifest["database_sha256"]
            assert not result.isError
            args["cursor"] = json.loads(result.content[0].text)["next_cursor"]
            assert args["cursor"]
            original = source / "design-md/fern/DESIGN.md"
            original.write_bytes(original.read_bytes().replace(b"\r\n", b"\n"))
        else:
            assert manifest["database_sha256"] == database_digest
            assert result.isError and "invalid_cursor" in result.content[0].text


def test_oversized_comparison_scalar(tmp_path):
    import shutil

    source = tmp_path / "source"
    shutil.copytree(SOURCE, source)
    document = source / "design-md/alder/DESIGN.md"
    raw = "'" + "藍" * 400 + "'"
    document.write_text(document.read_text().replace("md: 12px", "md: " + raw))
    target = tmp_path / "snapshot"
    subprocess.run(
        [sys.executable, "-m", "design_library.build", str(source), str(target), "--synthetic", "long-cell"], check=True
    )

    async def verify():
        params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(target)])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            args = dict(designs=["fern", "alder"], dimensions=[{"token": ["spacing", "md"]}], max_tokens=256)
            first = await client.call_tool("compare_designs", args)
            assert not first.isError
            page = json.loads(first.content[0].text)
            assert page["truncated"] and len(page["items"][0]["cells"]) == 1 and page["gaps"] == []
            too_small = await client.call_tool("compare_designs", args | {"cursor": page["next_cursor"]})
            assert too_small.isError and "budget_too_small" in too_small.content[0].text
            retry = await client.call_tool("compare_designs", args | {"max_tokens": 1200})
            assert not retry.isError
            page = json.loads(retry.content[0].text)
            assert not page["truncated"] and page["items"][0]["cells"][1]["raw"] == raw

    asyncio.run(verify())
