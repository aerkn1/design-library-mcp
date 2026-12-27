import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SOURCE = Path("tests/fixtures/discovery")


def test_discovery_session(tmp_path):
    image = os.getenv("DISCOVERY_IMAGE")
    if image:
        command = ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
    else:
        target = tmp_path / "snapshot"
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(SOURCE), str(target), "--synthetic", "discovery-v1"],
            check=True,
        )
        command = [sys.executable, "-m", "design_library.server", str(target)]
    asyncio.run(asyncio.wait_for(verify(command), timeout=60))


async def verify(command):
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        assert "search_designs" in [tool.name for tool in (await client.list_tools()).tools]

        async def search(query, **args):
            result = await client.call_tool("search_designs", dict(query=query, **args))
            assert not result.isError and result.structuredContent is None
            (content,) = result.content
            page = json.loads(content.text)
            assert page["estimated_tokens"] == (len(content.text.encode()) + 3) // 4 <= args.get("max_tokens", 1200)
            return page

        exact = await search("folio.app")
        ids = [hit["design"] for hit in exact["items"]]
        assert ids[0] == "folio.app" and len(ids) == len(set(ids)) and "incidental" in ids
        assert exact["items"][0]["matched_field"] == "design_id"
        # The exact match has a different surface: a lower-ranked eligible hit must survive limit=1.
        eligible = await search("folio.app", surface="dashboard", limit=1)
        assert [hit["design"] for hit in eligible["items"]] == ["incidental"]
        filtered = await search("midnight canvas", surface="marketing", limit=1)
        (hit,) = filtered["items"]
        assert hit["design"] == "folio.app" and hit["surface_citation"]["lines"] == [4, 4]
        assert "navigation" in hit["sections"]
        assert (await search("nav"))["items"][0]["section"] == "navigation"
        ties = await search("lantern")
        assert [i["design"] for i in ties["items"]] == ["birch", "cedar"]
        assert all(i["surface"] == "unknown" for i in ties["items"])
        assert ties == await search("lantern")
        for hit in ties["items"]:
            cite = hit["citation"]
            source = (SOURCE / cite["path"]).read_text().splitlines()
            assert hit["text"] in "\n".join(source[cite["lines"][0] - 1 : cite["lines"][1]])
        for query in ["quasar", '()!:"*', "canvas OR quasar", "canvas NOT quasar"]:
            assert (await search(query))["items"] == []
        assert (await search('"navy-sticky"*'))["items"][0]["design"] == "folio.app"
        args = dict(max_tokens=256)
        first = page = await search("canvas", **args)
        assert first["truncated"]
        hits = list(page["items"])
        seen = set()
        while page["truncated"]:
            cursor = page["next_cursor"]
            assert cursor not in seen
            seen.add(cursor)
            page = await search("canvas", cursor=cursor, **args)
            hits.extend(page["items"])
        assert hits == (await search("canvas", max_tokens=8000))["items"]
        for request in [
            {"query": "   "},
            {"query": "x" * 257},
            {"query": "canvas", "limit": 0},
            {"query": "canvas", "limit": 21},
            {"query": "canvas", "surface": "other"},
            {"query": "canvas", "max_tokens": 255},
            {"query": "lantern", "cursor": first["next_cursor"], **args},
        ]:
            result = await client.call_tool("search_designs", request)
            assert result.isError and "fts5:" not in result.content[0].text.lower()
        catalog = json.loads((await client.read_resource("design://catalog")).contents[0].text)
        folio = next(i for i in catalog["items"] if i["design"] == "folio.app")
        assert folio["surface"] == "marketing" and folio["surface_citation"]["lines"] == [4, 4]
        print(f"{len(hits)} distinct canvas hits across {len(seen) + 1} pages; exact ID ranking {ids}")


def test_search_cursor_is_scoped_to_snapshot(tmp_path):
    async def request(target, cursor):
        params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(target)])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            return await client.call_tool("search_designs", {"query": "canvas", "max_tokens": 256, "cursor": cursor})

    cursor = None
    for revision in ["one", "two"]:
        target = tmp_path / revision
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(SOURCE), str(target), "--synthetic", revision],
            check=True,
        )
        result = asyncio.run(request(target, cursor))
        if cursor is None:
            assert not result.isError
            cursor = json.loads(result.content[0].text)["next_cursor"]
            assert cursor
        else:
            assert result.isError and "invalid_cursor" in result.content[0].text
