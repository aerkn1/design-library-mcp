import asyncio
import json
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SOURCE = Path("tests/fixtures/patterns")


def test_pattern_passages(tmp_path):
    snapshot = tmp_path / "patterns"
    subprocess.run(
        [sys.executable, "-m", "design_library.build", str(SOURCE), str(snapshot), "--synthetic", "patterns-v1"],
        check=True,
    )
    report = json.loads((snapshot / "build-report.json").read_bytes())
    assert report["complete"] == ["map", "rail"]
    asyncio.run(check(snapshot))


async def check(snapshot):
    params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(snapshot)])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()

        async def search(query, **options):
            result = await client.call_tool("search_patterns", {"query": query, **options})
            assert not result.isError, result.content
            (content,) = result.content
            page = json.loads(content.text)
            assert page["estimated_tokens"] == (len(content.text.encode()) + 3) // 4 <= options.get("max_tokens", 1200)
            return page

        nav = await search("nav", designs=["map"])
        assert [hit["heading_path"] for hit in nav["items"]] == [["Components", "Top Navigation"]] * 2
        assert {hit["text"].strip() for hit in nav["items"]} == {
            "Navigation labels stay beside the map.",
            "Navigation collapses into a drawer after scrolling.",
        }
        assert next(h for h in nav["items"] if h["matched_field"] == "heading")["match_lines"] == [7, 7]
        assert {tuple(hit["citation"]["lines"]) for hit in nav["items"]} == {(8, 8), (10, 10)}

        forms = await search("form", designs=["map", "rail"])
        assert {tuple(hit["heading_path"]) for hit in forms["items"]} == {("Components", "Inputs & Forms"), ("Forms",)}
        for surface, expected in [("marketing", "map"), ("dashboard", "rail")]:
            (hit,) = (await search("nav", designs=["map", "rail"], surface=surface, limit=1))["items"]
            assert hit["design"] == expected and hit["surface"] == surface
            assert hit["surface_citation"]["lines"] == [2, 2]
        assert not (await search("nav", designs=["map"], surface="dashboard"))["items"]

        behaviors = await search("search overlay", designs=["map"])
        assert len(behaviors["items"]) == 2
        assert behaviors == await search("search overlay", designs=["map"])
        for hit in behaviors["items"]:
            assert hit["matched_field"] == "body" and hit["heading_path"] == ["Responsive Behavior"]
            assert "search overlay" in hit["text"] and hit["citation"]["lines"] in ([14, 14], [18, 18])
            if hit["citation"]["lines"] == [18, 18]:
                assert hit["match_lines"] == [16, 18]
                assert hit["table_header"]["citation"]["lines"] == [16, 17]
        empty = await search("quasar")
        assert empty["items"] == empty["gaps"] == [] and not empty["truncated"]

        first = page = await search("nav", max_tokens=256)
        assert page["truncated"]
        hits = list(page["items"])
        seen = set()
        while page["truncated"]:
            cursor = page["next_cursor"]
            assert cursor and cursor not in seen
            seen.add(cursor)
            page = await search("nav", max_tokens=256, cursor=cursor)
            hits.extend(page["items"])
        assert hits == (await search("nav", max_tokens=8000))["items"]
        for options in [
            {"designs": ["missing"]},
            {"designs": []},
            {"surface": "bad"},
            {"limit": 21},
            {"max_tokens": 256, "cursor": first["next_cursor"], "designs": ["map"]},
        ]:
            result = await client.call_tool("search_patterns", dict(query="nav", **options))
            assert result.isError

        (accent,) = (await search("cafe resume"))["items"]
        assert "café" in accent["text"] and "résumé" in accent["text"]
        assert accent["citation"]["lines"] == [20, 21]

        caveat = await search("validation", designs=["rail"], max_tokens=256)
        (gap,) = caveat["gaps"]
        (hit,) = caveat["items"]
        assert gap["kind"] == "source_limitation" and gap["citation"] == hit["citation"]
