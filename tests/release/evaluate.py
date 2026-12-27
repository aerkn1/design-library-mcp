"""Run Q01–Q20 with a real SDK client, preserving the transport and decoded pages."""

import argparse
import asyncio
import hashlib
import json
import re
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from questions import CASES, check_case

PIN = "990a5dcc995de6690a4af28ad65c2cad0b2eb475"
TOOLS = {
    "get_design",
    "get_design_tokens",
    "search_designs",
    "search_patterns",
    "compare_designs",
    "compose_design_context",
}
TEMPLATES = {"design://{design}/" + s for s in ("tokens", "full", "overview", "sections/{section}")}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


@asynccontextmanager
async def recorded_client(directory, name, snapshot, image):
    wire = directory / (name + ".jsonl")
    cmd = (
        ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
        if image
        else [sys.executable, "-B", "-m", "design_library.server", str(snapshot)]
    )
    params = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).with_name("record_stdio.py")), str(wire), *cmd]
    )
    start = perf_counter()
    with wire.with_suffix(".stderr.txt").open("x") as err:
        async with stdio_client(params, errlog=err) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            startup_ms = round((perf_counter() - start) * 1000, 2)
            yield client, wire, startup_ms
    assert json.loads(wire.with_suffix(".exit.json").read_bytes())["exit_code"] == 0


def checked_citations(node, originals, revision, design=None):
    """Validate every locator and compare verbatim excerpts/scalars with their cited lines."""
    if isinstance(node, list):
        for value in node:
            yield from checked_citations(value, originals, revision, design)
    if not isinstance(node, dict):
        return
    design = node.get("design", design)
    for key, value in node.items():
        if (key == "citation" or key.endswith("_citation")) and value is not None:
            path, lines = value["path"], value["lines"]
            assert path in originals and value["repository"] == "VoltAgent/awesome-design-md"
            assert design and path == f"design-md/{design}/DESIGN.md"
            source = originals[path].splitlines(keepends=True)
            first, last = lines
            assert 1 <= first <= last <= len(source)
            cited = "".join(source[first - 1 : last])
            if key == "name_citation" or (key == "citation" and "display_name" in node and "text" not in node):
                assert node["display_name"] in cited
            if key == "surface_citation":
                evidence = {"marketing": "marketing", "ecommerce": "storefront"}
                assert evidence[node["surface"]] in cited.lower()
            if key == "citation":
                if "text" in node:
                    if node.get("matched_field") and "heading_path" not in node:
                        assert all(p in cited for p in node["text"].split("…") if p)
                    else:
                        assert node["text"] in cited
                    if "fragment" in node:
                        frag = node["fragment"]
                        assert originals[path][frag["start"] : frag["end"]] == node["text"]
                if "raw" in node:
                    assert node["raw"] in cited
            yield (path, first, last)
        else:
            yield from checked_citations(value, originals, revision, design)


async def run_case(client, wire, n, texts, manifest, report, originals):
    method, request, baseline_ids = CASES[n - 1]
    qid = f"Q{n:02}"
    question, expected = texts[qid]
    revision = manifest["snapshot"]
    steps, pages, seen, all_paths = [], [], set(), set()
    while True:
        before = wire.stat().st_size
        start = perf_counter()
        if method == "read":
            result = await client.read_resource(request)
            (content,) = result.contents
        else:
            result = await client.call_tool(method, request)
            assert not result.isError and result.structuredContent is None, result.content
            (content,) = result.content
        elapsed = (perf_counter() - start) * 1000
        with wire.open("rb") as stream:
            stream.seek(before)
            packets = list(stream)
            exchange = [json.loads(line) for line in packets]
        rpc_method = "resources/read" if method == "read" else "tools/call"
        (rpc,) = [m for m in exchange if m.get("method") == rpc_method]
        (reply,) = [m for m in exchange if m.get("id") == rpc["id"] and "result" in m]
        response_wire_bytes = len(packets[exchange.index(reply)])
        blocks = reply["result"].get("contents", reply["result"].get("content"))
        assert len(blocks) == 1 and blocks[0]["text"] == content.text
        size = len(content.text.encode())
        page = json.loads(content.text)
        assert page["snapshot"] == revision
        budget = 1200 if method == "read" else request.get("max_tokens", 1200)
        assert page["estimated_tokens"] == (size + 3) // 4 <= budget
        citations = sorted(set(checked_citations(page, originals, revision)))
        resources = []
        for path, first, last in citations:
            resources.append(
                dict(
                    path=path,
                    lines=[first, last],
                    source=f"https://github.com/VoltAgent/awesome-design-md/blob/{revision}/{path}#L{first}-L{last}",
                )
            )
            all_paths.add(path)
        steps.append(
            dict(
                page_number=len(steps) + 1,
                request=rpc,
                response_id=reply["id"],
                response_content=page,
                sources_cited=resources,
                content_bytes=size,
                response_wire_bytes=response_wire_bytes,
                round_trip_ms=round(elapsed, 3),
            )
        )
        pages.append(page)
        if not page["truncated"]:
            assert page["next_cursor"] is None
            break
        cursor = page["next_cursor"]
        assert cursor and cursor not in seen
        seen.add(cursor)
        request = page["next_uri"] if method == "read" else dict(request, cursor=cursor)
    observed = check_case(n, pages, manifest, report, originals)
    baselines = {f"design-md/{d}/DESIGN.md": len(originals[f"design-md/{d}/DESIGN.md"].encode()) for d in baseline_ids}
    size = sum(s["content_bytes"] for s in steps)
    return dict(
        id=qid,
        question=question,
        expected=expected,
        observed=observed,
        status="pass",
        image_snapshot=revision,
        endpoint=method if method != "read" else "resources/read",
        pages=len(steps),
        content_bytes=size,
        response_wire_bytes=sum(s["response_wire_bytes"] for s in steps),
        estimated_tokens=sum(p["estimated_tokens"] for p in pages),
        round_trip_ms=round(sum(s["round_trip_ms"] for s in steps), 3),
        baseline_sources_bytes=baselines,
        reduction_percent=round(100 * (1 - size / sum(baselines.values())), 2) if baselines else None,
        mcp_resources_read=[s["request"]["params"]["uri"] for s in steps] if method == "read" else [],
        source_paths_cited=sorted(all_paths),
        steps=steps,
    )


async def run(snapshot, image, output):
    output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((snapshot / "manifest.json").read_bytes())
    report = json.loads((snapshot / "build-report.json").read_bytes())
    assert manifest["snapshot"] == PIN
    originals = {}
    for path, digest in manifest["files"].items():
        data = (snapshot / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest
        originals[path] = data.decode()
    text = Path("docs/validation.md").read_text()
    texts = {k: (q, e) for k, q, e in re.findall(r"^\| (Q\d\d) \| (.*?) \| (.*?) \|$", text, flags=re.M)}
    started = datetime.now(timezone.utc).isoformat()
    summaries = []
    async with recorded_client(output, "session", snapshot, image) as (client, wire, startup):
        assert {t.name for t in (await client.list_tools()).tools} == TOOLS
        assert {str(r.uri) for r in (await client.list_resources()).resources} == {"design://catalog"}
        assert {t.uriTemplate for t in (await client.list_resource_templates()).resourceTemplates} == TEMPLATES
        for n in range(1, 21):
            case = await run_case(client, wire, n, texts, manifest, report, originals)
            case["image"] = image
            save(output / (case["id"] + ".json"), case)
            summaries.append(
                {k: v for k, v in case.items() if k not in ("steps", "source_paths_cited", "mcp_resources_read")}
            )
            print(case["id"], case["pages"], case["content_bytes"], case["observed"], flush=True)
    save(
        output / "summary.json",
        dict(snapshot=PIN, image=image, started_utc=started, startup_ms=startup, questions=summaries),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path, help="A fresh directory for this observed run")
    parser.add_argument("--image")
    args = parser.parse_args()
    asyncio.run(run(args.snapshot, args.image, args.output))
