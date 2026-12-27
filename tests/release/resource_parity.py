"""Exercise the two resource forms advertised but unused by the 20 question requests."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate import PIN, recorded_client, save


async def run(snapshot, output, image):
    output.mkdir(parents=True, exist_ok=False)
    counts = {}
    async with recorded_client(output, "resources", snapshot, image) as (client, _, _):
        for route, tool in [("overview", "get_design"), ("tokens", "get_design_tokens")]:
            uri = f"design://linear.app/{route}"
            args = {"design": "linear.app"}
            pages = 0
            seen = set()
            while True:
                resource = await client.read_resource(uri)
                equivalent = await client.call_tool(tool, args)
                assert not equivalent.isError and equivalent.content[0].text == resource.contents[0].text
                page = json.loads(resource.contents[0].text)
                assert page["snapshot"] == PIN
                pages += 1
                if not page["truncated"]:
                    assert not page["next_cursor"]
                    break
                assert page["next_cursor"] and page["next_cursor"] not in seen
                seen.add(page["next_cursor"])
                args["cursor"] = page["next_cursor"]
                uri = page["next_uri"]
            counts[route] = dict(equivalent_tool=tool, pages=pages, content_equal=True)
    save(output / "checks.json", counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("image")
    args = parser.parse_args()
    asyncio.run(run(args.snapshot, args.output, args.image))
