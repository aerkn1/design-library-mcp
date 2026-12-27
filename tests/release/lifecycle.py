"""Record the parent → candidate → parent launch sequence and review partial documents."""

import argparse
import asyncio
import json
import sqlite3
from pathlib import Path

from evaluate import PIN, checked_citations, recorded_client, save


async def switch_images(args):
    transitions = []
    parent_cursor = None
    previous_continuation = None
    for name, folder, image in [
        ("before", args.parent, args.parent_image),
        ("candidate", args.snapshot, args.image),
        ("rollback", args.parent, args.parent_image),
    ]:
        revision = json.loads((folder / "manifest.json").read_bytes())["snapshot"]
        async with recorded_client(args.output, name, folder, image) as (client, _, startup):
            first = await client.read_resource("design://catalog")
            catalog = json.loads(first.contents[0].text)
            assert catalog["snapshot"] == revision and catalog["truncated"]
            # A tool call exposes a stale-cursor failure directly in the MCP result.
            request = dict(design="linear.app", full=True, max_tokens=256)
            result = await client.call_tool("get_design", request)
            page = json.loads(result.content[0].text)
            assert not result.isError and page["snapshot"] == revision and page["next_cursor"]
            if name == "before":
                parent_cursor = page["next_cursor"]
            resumed = await client.call_tool("get_design", dict(request, cursor=parent_cursor))
            if name == "candidate":
                assert resumed.isError and "invalid_cursor" in resumed.content[0].text
                outcome = "parent cursor rejected on candidate"
            else:
                assert not resumed.isError
                if name == "before":
                    previous_continuation = resumed.content[0].text
                    outcome = "parent continuation recorded"
                else:
                    assert previous_continuation == resumed.content[0].text
                    outcome = "original continuation reproduced byte for byte"
            transitions.append(
                dict(
                    phase=name,
                    image=image,
                    snapshot=revision,
                    startup_ms=startup,
                    parent_cursor_outcome=outcome,
                    trace=name + ".jsonl",
                )
            )
    return transitions


async def review_partials(args, report, originals):
    reviewed = []
    async with recorded_client(args.output, "partials", args.snapshot, args.image) as (client, _, _):
        for design, reasons in report["partial"].items():
            path = f"design-md/{design}/DESIGN.md"
            lines = originals[path].splitlines()
            source_mark = next((i, s) for i, s in enumerate(lines, 1) if s.startswith("## "))
            if reasons == ["malformed_yaml"]:
                problem = await client.call_tool("get_design_tokens", dict(design=design, paths=[["spacing", "md"]]))
                gap = json.loads(problem.content[0].text)["gaps"][0]
                assert gap["kind"] == "partial_frontmatter" and gap["reason"] == "malformed_yaml"
                assert gap["citation"]["lines"] == [4, 4]
                selector = "overview"
            else:
                assert reasons == ["no_overview"] and source_mark == (3, "## 1. Visual Theme & Atmosphere")
                assert not any(s.strip().lower() == "## overview" for s in lines)
                missing = await client.call_tool("get_design", dict(design=design, sections=["overview"]))
                gap = json.loads(missing.content[0].text)["gaps"][0]
                assert gap["kind"] == "missing_evidence"
                selector = "visual_theme_atmosphere"
            sample = await client.call_tool("get_design", dict(design=design, sections=[selector]))
            assert not sample.isError
            page = json.loads(sample.content[0].text)
            assert page["snapshot"] == PIN and page["items"]
            list(checked_citations(page, originals, PIN))
            reviewed.append(
                dict(
                    design=design,
                    path=path,
                    reason=reasons[0],
                    diagnostic=gap,
                    first_heading=dict(line=source_mark[0], text=source_mark[1]),
                    retained_section=selector,
                    sample_citation=page["items"][0]["citation"],
                    disposition="retain original with explicit diagnostic",
                )
            )
    return reviewed


async def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    old, new = [json.loads((p / "manifest.json").read_bytes()) for p in (args.parent, args.snapshot)]
    assert old["snapshot"] != new["snapshot"] == PIN
    a, b = old["files"], new["files"]
    originals = {k: (args.snapshot / k).read_bytes().decode() for k in b}
    changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])

    def surfaces(folder):
        with sqlite3.connect((folder / "library.sqlite").resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
            return dict(db.execute("SELECT id,value FROM surfaces"))

    left, right = surfaces(args.parent), surfaces(args.snapshot)
    record = dict(
        transitions=await switch_images(args),
        added=sorted(b.keys() - a.keys()),
        removed=sorted(a.keys() - b.keys()),
        changed_originals=changed,
        same_license=old["license_sha256"] == new["license_sha256"],
        changed_surfaces={k: [left[k], right[k]] for k in sorted(left.keys() & right) if left[k] != right[k]},
        reviewed_partials=await review_partials(
            args, json.loads((args.snapshot / "build-report.json").read_bytes()), originals
        ),
    )
    save(args.output / "review.json", record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("parent", "snapshot", "output"):
        parser.add_argument(field, type=Path)
    parser.add_argument("parent_image")
    parser.add_argument("image")
    asyncio.run(run(parser.parse_args()))
