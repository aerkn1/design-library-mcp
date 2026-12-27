"""Replay Q10–Q12 against a local candidate or its offline image."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def verify(snapshot, image):
    cmd = (
        ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
        if image
        else [sys.executable, "-m", "design_library.server", str(snapshot)]
    )
    params = StdioServerParameters(command=cmd[0], args=cmd[1:])
    cases = [
        ("linear.app", None, "linear.app"),
        ("navy sticky", None, "notion"),
        ("near-black canvas", "marketing", "linear.app"),
    ]
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        for query, surface, target in cases:
            args = dict(query=query, surface=surface)
            hits, pages, tokens, size = [], 0, 0, 0
            while True:
                result = await client.call_tool("search_designs", args)
                assert not result.isError, result.content
                text = result.content[0].text
                page = json.loads(text)
                assert page["snapshot"] == "990a5dcc995de6690a4af28ad65c2cad0b2eb475"
                assert page["estimated_tokens"] == (len(text.encode()) + 3) // 4 <= 1200
                hits.extend(page["items"])
                pages += 1
                size += len(text.encode())
                tokens += page["estimated_tokens"]
                if not page["truncated"]:
                    break
                args["cursor"] = page["next_cursor"]
            ids = [h["design"] for h in hits]
            print(query, ids, flush=True)
            assert len(set(ids)) == len(ids) <= 5 and target in ids
            hit = hits[ids.index(target)]
            if query == "linear.app":
                assert ids[0] == target and hit["matched_field"] == "design_id"
            if query == "navy sticky":
                assert hit["matched_field"] == "description"
            for h in hits:
                # Check snippet text against the cited original range, including FTS elisions.
                cite = h["citation"]
                lo, hi = cite["lines"]
                source = "\n".join((snapshot / cite["path"]).read_text().splitlines()[lo - 1 : hi])
                assert all(piece in source for piece in h["text"].split("…") if piece)
                if surface:
                    assert h["surface"] == surface
                    cite = h["surface_citation"]
                    lines = (snapshot / cite["path"]).read_text().splitlines()
                    lo, hi = cite["lines"]
                    assert "marketing" in " ".join(lines[lo - 1 : hi]).lower()
            print(
                json.dumps(
                    dict(
                        target=target,
                        field=hit["matched_field"],
                        text=hit["text"],
                        citation=hit["citation"],
                        pages=pages,
                        bytes=size,
                        estimated_tokens=tokens,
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
