"""Measure existing MCP reads on the pinned catalog. Compare page hashes on the same index."""

import argparse
import asyncio
import hashlib
import json
import statistics
import sys
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Each workload includes all continuation pages.
CASES = {
    "catalog": ("resource", "design://catalog"),
    "overview": ("get_design", {"design": "linear.app"}),
    "section": ("get_design", {"design": "linear.app", "sections": ["responsive_behavior/collapsing_strategy"]}),
    "full": ("get_design", {"design": "linear.app", "full": True}),
    "token_exact": ("get_design_tokens", {"design": "linear.app", "paths": [["spacing", "md"]]}),
    "token_inventory": ("resource", "design://linear.app/tokens?max_tokens=256"),
    "token_group": ("get_design_tokens", {"design": "linear.app", "groups": ["components"], "max_tokens": 256}),
    "search_narrow": ("search_designs", {"query": "navy sticky"}),
    "search_broad": ("search_designs", {"query": "the", "limit": 20}),
    "search_filtered": ("search_designs", {"query": "near-black canvas", "surface": "marketing"}),
}


async def traverse(client, method, request):
    uri = request if method == "resource" else None
    arguments = dict(request) if uri is None else {}
    digest = hashlib.sha256()
    seen = set()
    size = 0
    while True:
        if method == "resource":
            response = await client.read_resource(uri)
            (content,) = response.contents
        else:
            response = await client.call_tool(method, arguments)
            if response.isError:
                raise ValueError(response.content)
            (content,) = response.content
        data = content.text.encode()
        digest.update(data + b"\n")
        size += len(data)
        page = json.loads(data)
        assert page["estimated_tokens"] == (len(data) + 3) // 4
        if not page["truncated"]:
            return dict(pages=len(seen) + 1, bytes=size, sha256=digest.hexdigest())
        cursor = page["next_cursor"]
        assert cursor and cursor not in seen
        seen.add(cursor)
        uri = page.get("next_uri")
        arguments["cursor"] = cursor


async def run(args):
    command = (
        ["docker", "run", "--rm", "-i", "--network=none", "--read-only", args.image]
        if args.image
        else [sys.executable, "-B", "-m", "design_library.server", args.snapshot]
    )
    params = StdioServerParameters(command=command[0], args=command[1:])
    samples = {case: [] for case in ["initialize", *CASES]}
    evidence = {}
    for _ in range(args.runs):
        start = perf_counter()
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            samples["initialize"].append((perf_counter() - start) * 1000)
            for case, (method, request) in CASES.items():
                start = perf_counter()
                result = await traverse(client, method, request)
                samples[case].append((perf_counter() - start) * 1000)
                assert evidence.setdefault(case, result) == result
    print(
        json.dumps(
            {
                case: dict(
                    median_ms=round(statistics.median(values), 2),
                    samples_ms=[round(v, 2) for v in values],
                    **evidence.get(case, {}),
                )
                for case, values in samples.items()
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--image")
    asyncio.run(run(parser.parse_args()))
