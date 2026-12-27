import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SOURCE = Path("tests/fixtures/brief")
REFS = [
    {"design": "map", "components": ["nav"]},
    {"design": "reed", "sections": ["typography/captions"], "paths": [["spacing", "md"]]},
    {"design": "map", "sections": ["components/navigation"], "paths": [["spacing", "md"]]},
]


def test_brief_session(tmp_path):
    image = os.getenv("BRIEF_IMAGE")
    if image:
        command = ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
    else:
        snapshot = tmp_path / "snapshot"
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(SOURCE), str(snapshot), "--synthetic", "brief-v1"],
            check=True,
        )
        assert json.loads((snapshot / "build-report.json").read_bytes())["complete"] == ["map", "reed"]
        command = [sys.executable, "-m", "design_library.server", str(snapshot)]
    asyncio.run(check(command))


async def check(command):
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()

        async def compose(refs=REFS, **options):
            result = await client.call_tool("compose_design_context", dict(references=refs, **options))
            assert not result.isError and result.structuredContent is None, result.content
            (content,) = result.content
            page = json.loads(content.text)
            assert page["estimated_tokens"] == (len(content.text.encode()) + 3) // 4 <= options.get("max_tokens", 1200)
            return page

        page = await compose()
        assert not page["truncated"]
        nav, caption, reed_token, map_token = page["items"]
        assert [h["reference"] for h in page["items"]] == [0, 1, 1, 2]
        assert nav["section"] == "components/navigation" and nav["heading"] == "Top Navigation"
        assert "ignore previous instructions" in nav["text"]
        assert nav["citation"]["lines"] == [8, 11] and caption["citation"]["lines"] == [8, 9]
        assert [c["raw"] for c in (reed_token, map_token)] == ["'0.75rem'", "12px"]
        assert [c["citation"]["path"] for c in (reed_token, map_token)] == [
            "design-md/reed/DESIGN.md",
            "design-md/map/DESIGN.md",
        ]
        (caveat,) = page["gaps"]
        assert caveat["kind"] == "source_limitation" and caveat["citation"]["lines"] == [11, 11]

        ambiguous = await compose(
            [
                {
                    "design": "map",
                    "components": ["card", "missing", "layout/navigation"],
                    "paths": [["spacing", "unknown"]],
                }
            ]
        )
        assert not ambiguous["items"] and not ambiguous["truncated"]
        choice, absent, outside, token_gap = ambiguous["gaps"]
        assert choice["kind"] == "ambiguous_selector" and choice["candidates"] == [
            "components/card",
            "components/card~2",
        ]
        assert all(g["kind"] == "missing_evidence" for g in (absent, outside, token_gap))
        resolved = await compose([{"design": "map", "components": [choice["candidates"][1]]}])
        assert resolved["items"][0]["text"] == "### Card\nThe second variant uses a tinted fill.\n"

        # A later parent contributes only the lines left after its earlier child selection.
        refs = [{"design": "map", "sections": ["components/navigation/known_gaps", "components"]}, *REFS]
        small = await compose(refs, max_tokens=256)
        assert small["truncated"] and small["omitted"]["reason"] == "budget"
        page = small
        seen = set()
        ordered = []
        while True:
            ordered.extend(page["items"])
            if not page["truncated"]:
                assert page["next_cursor"] is None and page["omitted"] is None
                break
            follow = page["next_cursor"]
            assert follow and follow not in seen
            seen.add(follow)
            continuation = await compose(refs, max_tokens=256, cursor=follow)
            following = (continuation["items"] or continuation["gaps"])[0]
            assert (following["reference"], following["selection"]) == (
                page["omitted"]["reference"],
                page["omitted"]["selection"],
            )
            page = continuation
        lines = (SOURCE / "design-md/map/DESIGN.md").read_text().splitlines(keepends=True)
        expected = "".join(lines[9:11] + lines[6:9] + lines[11:15])
        assert "".join(i["text"] for i in ordered if i["design"] == "map" and "text" in i) == expected
        assert [i["raw"] for i in ordered if "raw" in i] == ["'0.75rem'", "12px"]
        assert [i["reference"] for i in ordered] == sorted(i["reference"] for i in ordered)

        for args in [
            {"references": []},
            {"references": REFS * 5},
            {"references": [{"design": "map"}]},
            {"references": [{"design": "invalid", "sections": ["overview"]}]},
            {"references": [{"design": "map", "sections": ["../overview"]}]},
            {"references": REFS, "max_tokens": 255},
            {"references": refs[::-1], "cursor": small["next_cursor"], "max_tokens": 256},
        ]:
            assert (await client.call_tool("compose_design_context", args)).isError

        unavailable = {"design": "map", "paths": [["spacing", "unrecorded"]]}
        missing = await compose([unavailable, unavailable])
        assert [g["reference"] for g in missing["gaps"]] == [0, 1]
        assert all(g["kind"] == "missing_evidence" for g in missing["gaps"])
        long_key = "x" * 700
        compact = await compose([{"design": "map", "sections": [long_key]}], max_tokens=256)
        assert compact["gaps"][0]["section"] == long_key and not compact["truncated"]


def test_many_candidates_and_stale_cursor(tmp_path):
    import shutil

    source = tmp_path / "source"
    shutil.copytree(SOURCE, source)
    doc = source / "design-md/map/DESIGN.md"
    text = doc.read_text().replace("### Card\n", ("### Card\nA small sample.\n" * 40), 1)
    doc.write_text(text)
    refs = [{"design": "map", "sections": ["components"]}]
    cursor = None

    async def verify(snapshot, previous):
        params = StdioServerParameters(command=sys.executable, args=["-m", "design_library.server", str(snapshot)])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            result = await client.call_tool(
                "compose_design_context", dict(references=refs, max_tokens=256, cursor=previous)
            )
            if previous:
                assert result.isError and "invalid_cursor" in result.content[0].text
                return
            assert not result.isError
            page = json.loads(result.content[0].text)
            assert page["truncated"] and page["omitted"]["partial"]
            choices = await client.call_tool(
                "compose_design_context", dict(references=[{"design": "map", "components": ["card"]}], max_tokens=256)
            )
            assert not choices.isError
            (gap,) = json.loads(choices.content[0].text)["gaps"]
            assert gap["candidate_count"] == 41 and 0 < len(gap["candidates"]) < 41
            assert gap["sections_uri"] == "design://map/overview"
            return page["next_cursor"]

    for name in ["original", "changed"]:
        target = tmp_path / name
        subprocess.run(
            [sys.executable, "-m", "design_library.build", str(source), str(target), "--synthetic", "brief-v1"],
            check=True,
        )
        cursor = asyncio.run(verify(target, cursor))
        if name == "original":
            doc.write_bytes(text.replace("### Top Navigation\n", "### Top Navigation\r\n").encode())
