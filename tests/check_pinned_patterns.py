"""Replay Q13–Q15 through a host or offline Docker MCP server."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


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
        for case, query, designs, expected in [
            (
                "Q13",
                "navigation",
                ["airbnb", "linear.app"],
                [("airbnb", "Top Navigation", "Airbnb wordmark"), ("linear.app", "Navigation", "Sticky dark bar")],
            ),
            (
                "Q14",
                "search overlay",
                ["airbnb"],
                [("airbnb", "Collapsing Strategy", "full-screen search overlay on mobile")],
            ),
            ("Q15", "forms", ["notion", "airbnb"], [("notion", "Inputs & Forms", ""), ("airbnb", "Forms", "")]),
        ]:
            args = dict(query=query, designs=designs)
            hits = []
            sizes = []
            seen = set()
            start = perf_counter()
            while True:
                result = await client.call_tool("search_patterns", args)
                assert not result.isError and result.structuredContent is None
                (content,) = result.content
                size = len(content.text.encode())
                page = json.loads(content.text)
                assert page["snapshot"] == revision and page["estimated_tokens"] == (size + 3) // 4 <= 1200
                sizes.append(size)
                hits.extend(page["items"])
                if not page["truncated"]:
                    break
                cursor = page["next_cursor"]
                assert cursor and cursor not in seen
                seen.add(cursor)
                args["cursor"] = cursor
            elapsed = round((perf_counter() - start) * 1000, 2)
            for hit in hits:
                cite = hit["citation"]
                assert hit["design"] in designs and cite["path"] == f"design-md/{hit['design']}/DESIGN.md"
                lines = (snapshot / cite["path"]).read_text().splitlines(keepends=True)
                first, last = cite["lines"]
                assert hit["text"] and hit["text"] in "".join(lines[first - 1 : last])
            anchors = []
            for design, heading, phrase in expected:
                rank, hit = next(
                    (i, h)
                    for i, h in enumerate(hits, 1)
                    if h["design"] == design and h["heading_path"][-1] == heading and phrase in h["text"]
                )
                anchors.append(
                    dict(
                        rank=rank,
                        design=design,
                        heading=heading,
                        lines=hit["citation"]["lines"],
                        text=hit["text"].strip(),
                    )
                )
            print(
                json.dumps(
                    dict(
                        case=case,
                        pages=len(sizes),
                        bytes=sum(sizes),
                        estimated_tokens=sum((s + 3) // 4 for s in sizes),
                        elapsed_ms=elapsed,
                        anchors=anchors,
                    ),
                    ensure_ascii=False,
                )
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--image")
    args = parser.parse_args()
    asyncio.run(verify(args.snapshot, args.image))
