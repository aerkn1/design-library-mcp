"""Verify Q16 and Q17 through MCP stdio on the host or in the pinned image."""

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
        for case, designs, dimension in [
            ("Q16", ["linear.app", "airbnb"], {"token": ["spacing", "md"]}),
            ("Q17", ["linear.app", "stripe"], {"section": "known_gaps"}),
        ]:
            start = perf_counter()
            result = await client.call_tool("compare_designs", dict(designs=designs, dimensions=[dimension]))
            elapsed = (perf_counter() - start) * 1000
            assert not result.isError and result.structuredContent is None
            (content,) = result.content
            size = len(content.text.encode())
            page = json.loads(content.text)
            assert page["snapshot"] == revision and not page["truncated"] and page["next_cursor"] is None
            assert page["estimated_tokens"] == (size + 3) // 4 <= 1200
            (row,) = page["items"]
            assert row["row"] == 0 and row["dimension"] == dimension
            cells = row["cells"]
            assert [c["design"] for c in cells] == designs and [c["column"] for c in cells] == [0, 1]
            for cell in cells:
                if "citation" in cell:
                    path = cell["citation"]["path"]
                    assert path == f"design-md/{cell['design']}/DESIGN.md"
                    source = (snapshot / path).read_text().splitlines(keepends=True)
                    first, last = cell["citation"]["lines"]
                    excerpt = "".join(source[first - 1 : last])
                    assert cell["text"] == excerpt if "section" in dimension else cell["raw"] in excerpt
            if case == "Q16":
                assert [(c["raw"], c["unit"], c["citation"]["lines"]) for c in cells] == [
                    ("16px", "px", [125, 125]),
                    ("12px", "px", [155, 155]),
                ]
                assert not page["gaps"]
            else:
                assert "Form-field error and validation styling is not visible" in cells[0]["text"]
                caveat, missing = page["gaps"]
                assert caveat["kind"] == "source_limitation" and caveat["column"] == 0
                assert cells[1]["status"] == missing["kind"] == "missing_evidence" and missing["column"] == 1
            print(
                case,
                size,
                "bytes,",
                page["estimated_tokens"],
                "estimated tokens,",
                round(elapsed, 2),
                "ms,",
                [c.get("citation", {}).get("lines") for c in cells],
                [g["kind"] for g in page["gaps"]],
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--image")
    args = parser.parse_args()
    asyncio.run(verify(args.snapshot, args.image))
