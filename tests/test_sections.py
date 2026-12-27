import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

SOURCE = Path("tests/fixtures/sections")


def test_bounded_reads(tmp_path):
    image = os.getenv("SECTIONS_IMAGE")
    if image:
        command = ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
    else:
        target = tmp_path / "snapshot"
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(SOURCE), str(target), "--synthetic", "atlas-v1"],
            check=True,
        )
        command = [sys.executable, "-m", "design_library.server", str(target)]
    asyncio.run(asyncio.wait_for(check_session(command), timeout=90))


async def check_session(command):
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()

        templates = await client.list_resource_templates()
        assert {t.uriTemplate for t in templates.resourceTemplates} >= {
            "design://{design}/overview",
            "design://{design}/sections/{section}",
            "design://{design}/full",
        }

        async def call(**args):
            result = await client.call_tool("get_design", {"design": "atlas", **args})
            assert not result.isError, result.content
            encoded = result.content[0].text
            page = json.loads(encoded)
            assert page["estimated_tokens"] == (len(encoded.encode()) + 3) // 4 <= args.get("max_tokens", 1200)
            return page

        async def read(uri):
            return json.loads((await client.read_resource(uri)).contents[0].text)

        nested = "responsive_behavior/collapsing_strategy~2"
        overview = await call()
        assert await read("design://atlas/overview") == overview
        assert nested in overview["available_sections"]
        assert "ink_paper" in overview["available_sections"]
        assert not any("inside_a_fence" in k for k in overview["available_sections"])
        selected = await call(sections=[nested])
        assert selected == await read("design://atlas/sections/" + quote(nested, safe=""))
        assert selected["items"][0]["citation"]["lines"] == [11, 12]
        assert "alternate layout" in selected["items"][0]["text"]
        page = await call(sections=["known_gaps", "absent", nested])
        assert [g["kind"] for g in page["gaps"]] == ["source_limitation", "missing_evidence"]
        assert page["gaps"][0]["citation"]["lines"] == [18, 18]
        assert [i["section"] for i in page["items"]] == ["known_gaps", nested]

        uri = "design://atlas/full?max_tokens=256"
        options = dict(full=True, max_tokens=256)
        cursor = None
        seen = set()
        pieces = []
        fragments = headers = total_bytes = peak = 0
        original = (SOURCE / "design-md/atlas/DESIGN.md").read_bytes().decode()
        lines = original.splitlines(keepends=True)
        while uri:
            page = await call(**options, cursor=cursor)
            assert page == await read(uri)
            peak = max(peak, page["estimated_tokens"])
            total_bytes += len(json.dumps(page, separators=(",", ":"), ensure_ascii=False).encode())
            for item in page["items"]:
                lo, hi = item["citation"]["lines"]
                if "fragment" in item:
                    fragment = item["fragment"]
                    assert original[fragment["start"] : fragment["end"]] == item["text"]
                else:
                    assert "".join(lines[lo - 1 : hi]) == item["text"]
                if "table_header" in item:
                    assert item["table_header"]["citation"]["lines"] == [20, 21]
                    assert item["table_header"]["text"] == "".join(lines[19:21])
                pieces.append(item["text"])
                fragments += "fragment" in item
                headers += "table_header" in item
            cursor, uri = page["next_cursor"], page["next_uri"]
            if cursor:
                assert cursor not in seen and page["truncated"]
                seen.add(cursor)
        assert seen and fragments and headers
        assert "".join(pieces).encode() == (SOURCE / "design-md/atlas/DESIGN.md").read_bytes()
        print(
            f"Full fixture: {len(seen) + 1} pages, {len(original.encode())} original bytes, "
            f"{total_bytes} page bytes, peak {peak} estimated tokens, "
            f"{fragments} fragments, {headers} repeated headers"
        )
        first = await call(**options)
        assert await call(**options) == first
        for args, code in [
            ({"sections": [nested], "cursor": first["next_cursor"]}, "invalid_cursor"),
            ({"cursor": "invalid"}, "invalid_cursor"),
            ({"sections": [nested], "full": True}, "invalid"),
            ({"sections": ["a" * 1000], "max_tokens": 256}, "budget_too_small"),
        ]:
            result = await client.call_tool("get_design", {"design": "atlas", **args})
            assert result.isError and code in result.content[0].text
        for bad in [
            "design://atlas/sections/absent",
            "design://atlas/sections/a%252Fb",
            "design://atlas/full?other=x",
            "design://atlas/sections/a/b",
        ]:
            with pytest.raises(McpError):
                await client.read_resource(bad)


def test_cursor_rejects_changed_source_with_same_revision(tmp_path):
    import shutil

    source = tmp_path / "source"
    shutil.copytree(SOURCE, source)

    async def full_page(target, cursor):
        params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(target)])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            return await client.call_tool(
                "get_design", {"design": "atlas", "full": True, "max_tokens": 256, "cursor": cursor}
            )

    cursor = None
    for version in ["before", "after"]:
        target = tmp_path / version
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(source), str(target), "--synthetic", "same-label"],
            check=True,
        )
        result = asyncio.run(full_page(target, cursor))
        if version == "before":
            cursor = json.loads(result.content[0].text)["next_cursor"]
            assert cursor
            doc = source / "design-md/atlas/DESIGN.md"
            doc.write_bytes(doc.read_bytes().replace(b"Level 0", b"Level A"))
        else:
            assert result.isError and "invalid_cursor" in result.content[0].text
