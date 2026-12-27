import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SOURCE = Path("tests/fixtures/tokens")


def test_token_session(tmp_path):
    image = os.getenv("TOKENS_IMAGE")
    if image:
        cmd = ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
    else:
        target = tmp_path / "snapshot"
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(SOURCE), str(target), "--synthetic", "palette-v1"],
            check=True,
        )
        cmd = [sys.executable, "-m", "design_library.server", str(target)]
    asyncio.run(asyncio.wait_for(check(cmd), timeout=60))


async def check(cmd):
    params = StdioServerParameters(command=cmd[0], args=cmd[1:])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        assert "get_design_tokens" in [t.name for t in (await client.list_tools()).tools]
        assert "design://{design}/tokens" in [
            t.uriTemplate for t in (await client.list_resource_templates()).resourceTemplates
        ]

        async def pages(design="palette", **options):
            cursor = None
            results = []
            seen = set()
            uri = f"design://{design}/tokens?max_tokens={options.get('max_tokens', 1200)}"
            inventory = "paths" not in options and "groups" not in options
            while True:
                response = await client.call_tool("get_design_tokens", dict(design=design, cursor=cursor, **options))
                assert not response.isError, response.content
                text = response.content[0].text
                page = json.loads(text)
                assert page["estimated_tokens"] == (len(text.encode()) + 3) // 4 <= options.get("max_tokens", 1200)
                if inventory:
                    assert (await client.read_resource(uri)).contents[0].text == text
                results.append(page)
                cursor, uri = page["next_cursor"], page["next_uri"]
                if not cursor:
                    assert not page["truncated"]
                    return results
                assert page["truncated"] and cursor not in seen
                seen.add(cursor)

        inventory = await pages(max_tokens=256)
        assert len(inventory) > 1
        paths = [tuple(i["path"]) for p in inventory for i in p["items"]]
        assert ("spacing", "key.with.dot") in paths and len(set(paths)) == len(paths) == 38
        result = await pages(paths=[["spacing", "md"], ["spacing", "leading"], ["missing", "md"]])
        first, second = result[0]["items"]
        assert first["raw"] == "'016.0px'" and first["unit"] == "px" and first["citation"]["lines"] == [4, 4]
        assert second["raw"] == "1.10"
        assert result[0]["gaps"][0]["kind"] == "missing_evidence"
        grouped = await pages(groups=["colors", "spacing", "absent"])
        items = [i for p in grouped for i in p["items"]]
        assert [i["path"][0] for i in items] == ["colors"] * 5 + ["spacing"] * 3
        assert items[1]["references"] == [{"path": ["colors", "base"], "status": "present"}]
        assert [i["references"][0]["status"] for i in items[2:5]] == ["cycle", "cycle", "unresolved"]
        assert any(g.get("group") == "absent" for p in grouped for g in p["gaps"])
        (compound,) = await pages(groups=["inset"])
        pair, chained = compound["items"]
        assert pair["raw"] == '"{spacing.md} 0 {colors.none}"'
        assert [r["status"] for r in pair["references"]] == ["present", "unresolved"]
        assert chained["references"][0]["status"] == "unresolved"
        scale = await pages(groups=["scale"], max_tokens=256)
        assert len(scale) > 1 and not any(p["gaps"] for p in scale)
        assert [i["raw"] for p in scale for i in p["items"]] == [f"{n}.00rem" for n in range(28)]
        repeated = await pages(groups=["scale", "absent", "scale"], max_tokens=256)
        assert [i for p in repeated for i in p["items"]] == [i for p in scale for i in p["items"]] * 2
        assert [g for p in repeated for g in p["gaps"]] == [
            {"kind": "missing_evidence", "design": "palette", "group": "absent"}
        ]
        for key, code, line in [
            ("tagged", "unsupported_yaml_alias_or_tag", 3),
            ("duplicate", "duplicate_yaml_key", 4),
            ("malformed", "malformed_yaml", 2),
        ]:
            (page,) = await pages(design=key)
            (gap,) = page["gaps"]
            assert gap["kind"] == "partial_frontmatter" and gap["reason"] == code
            assert gap["citation"]["lines"] == [line, line]
            read = await client.call_tool("get_design", {"design": key})
            assert json.loads(read.content[0].text)["items"][0]["text"] == "An example with compact spacing.\n"
        for args in [
            {"groups": ["scale"], "paths": [["spacing", "md"]]},
            {"groups": ["scale"], "cursor": inventory[0]["next_cursor"]},
        ]:
            assert (await client.call_tool("get_design_tokens", dict(design="palette", **args))).isError
        print(
            f"inventory {len(inventory)} pages; scale {len(scale)} pages; "
            f"peak {max(p['estimated_tokens'] for p in inventory + scale)} estimated tokens"
        )


def test_oversized_multiline_scalar(tmp_path):
    source = tmp_path / "tree"
    directory = source / "design-md/long"
    directory.mkdir(parents=True)
    (source / "LICENSE").write_bytes((SOURCE / "LICENSE").read_bytes())
    value = "|-\r\n    " + "藍" * 430 + "\r\n    second line\r\n"
    (directory / "DESIGN.md").write_bytes(
        ("---\r\nstyles:\r\n  sample: " + value + "---\r\n## Overview\r\nLabel\r\n").encode()
    )
    target = tmp_path / "snapshot"
    subprocess.run(
        [sys.executable, "-m", "design_library.build", str(source), str(target), "--synthetic", "long-v1"], check=True
    )

    async def verify():
        params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(target)])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            args = {"design": "long", "paths": [["styles", "sample"]]}
            small = await client.call_tool("get_design_tokens", dict(**args, max_tokens=256))
            assert small.isError and "budget_too_small" in small.content[0].text
            enough = await client.call_tool("get_design_tokens", args)
            (item,) = json.loads(enough.content[0].text)["items"]
            assert item["raw"] == value and item["citation"]["lines"] == [3, 5]

    asyncio.run(verify())
