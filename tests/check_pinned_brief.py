"""Verify Q18 and Q19 through MCP and reconstruct selected evidence from every page."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TYPOGRAPHY = {"design": "notion", "sections": ["typography"]}
SEARCH = {"design": "airbnb", "components": ["Search Surface"]}
LINEAR = {"design": "linear.app", "paths": [["spacing", "md"]]}
AIRBNB = {"design": "airbnb", "paths": [["spacing", "md"]]}


async def verify(snapshot, image):
    revision = json.loads((snapshot / "manifest.json").read_bytes())["snapshot"]
    assert revision == "990a5dcc995de6690a4af28ad65c2cad0b2eb475"
    command = (
        ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
        if image
        else [sys.executable, "-m", "design_library.server", str(snapshot)]
    )
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        for case, refs, budget in [
            ("Q18", [TYPOGRAPHY, LINEAR, SEARCH], 400),
            ("Q19", [SEARCH, {"design": "airbnb", "sections": ["components/search_surface"]}, LINEAR, AIRBNB], 1200),
        ]:
            args = dict(references=refs, max_tokens=budget)
            items, sizes, seen = [], [], set()
            start = perf_counter()
            while True:
                result = await client.call_tool("compose_design_context", args)
                assert not result.isError and result.structuredContent is None, result.content
                (content,) = result.content
                size = len(content.text.encode())
                page = json.loads(content.text)
                assert page["snapshot"] == revision and not page["gaps"]
                assert page["estimated_tokens"] == (size + 3) // 4 <= budget
                sizes.append(size)
                items.extend(page["items"])
                if not page["truncated"]:
                    assert page["omitted"] is None and page["next_cursor"] is None
                    break
                assert page["omitted"]["reason"] == "budget"
                cursor = page["next_cursor"]
                assert cursor and cursor not in seen
                seen.add(cursor)
                args["cursor"] = cursor
            elapsed = (perf_counter() - start) * 1000
            refs_seen = [i["reference"] for i in items]
            assert refs_seen == sorted(refs_seen)
            assert sorted(set(refs_seen)) == ([0, 1, 2] if case == "Q18" else [0, 2, 3])
            if case == "Q18":
                assert len(sizes) > 1
            for hit in items:
                design = hit["design"]
                cite = hit["citation"]
                assert cite["path"] == f"design-md/{design}/DESIGN.md" and design == refs[hit["reference"]]["design"]
                source = (snapshot / cite["path"]).read_bytes().decode()
                first, last = cite["lines"]
                cited = "".join(source.splitlines(keepends=True)[first - 1 : last])
                if "text" in hit:
                    assert hit["text"] in cited
                else:
                    assert hit["raw"] in cited
            for design, first, last in [("airbnb", 464, 469)] + ([("notion", 527, 556)] if case == "Q18" else []):
                lines = (snapshot / f"design-md/{design}/DESIGN.md").read_bytes().decode().splitlines(keepends=True)
                assert "".join(h["text"] for h in items if h["design"] == design and "text" in h) == "".join(
                    lines[first - 1 : last]
                )
            tokens = [(i["design"], i["raw"], i["citation"]["lines"]) for i in items if "raw" in i]
            expected = [("linear.app", "16px", [125, 125])]
            assert tokens == (expected if case == "Q18" else expected + [("airbnb", "12px", [155, 155])])
            print(
                case,
                len(sizes),
                "pages,",
                sum(sizes),
                "bytes,",
                sum((s + 3) // 4 for s in sizes),
                "estimated tokens,",
                round(elapsed, 2),
                "ms",
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--image")
    args = parser.parse_args()
    asyncio.run(verify(args.snapshot, args.image))
