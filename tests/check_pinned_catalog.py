"""Replay ticket 02 against a compiled snapshot or its offline image."""

import argparse
import asyncio
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from test_catalog import read_catalog


def verify(tree, snapshot, image):
    manifest = json.loads((snapshot / "manifest.json").read_bytes())
    revision = manifest["snapshot"]
    git = ["git", "--no-replace-objects", "-C", str(tree)]
    paths = subprocess.check_output([*git, "ls-tree", "-rz", "--name-only", revision, "design-md"])
    paths = [p.decode() for p in paths.split(b"\0") if p.endswith(b"/DESIGN.md")]
    assert set(paths) == set(manifest["files"])
    for path in paths + ["LICENSE"]:
        raw = subprocess.check_output([*git, "show", revision + ":" + path])
        assert raw == (snapshot / path).read_bytes()
        if path != "LICENSE":
            assert manifest["files"][path] == hashlib.sha256(raw).hexdigest()
    command = (
        ["docker", "run", "--rm", "-i", "--network=none", "--read-only", image]
        if image
        else [sys.executable, "-m", "design_library.server", str(snapshot)]
    )
    pages = asyncio.run(read_catalog(command))
    items = [item for page in pages for item in page["items"]]
    assert all(page["snapshot"] == revision for page in pages)
    assert [i["design"] for i in items] == sorted(Path(p).parent.name for p in paths)
    report = json.loads((snapshot / "build-report.json").read_bytes())
    for item in items:
        key = item["design"]
        assert item["path"] == f"design-md/{key}/DESIGN.md"
        assert item["diagnostics"] == report["partial"].get(key, [])
        assert item["status"] == ("partial" if key in report["partial"] else "complete")
    stripe = next(i for i in items if i["design"] == "stripe")
    assert stripe["display_name"] == "Stripi-Inspired-design-analysis"
    assert stripe["citation"]["lines"] == [3, 3]
    print(
        json.dumps(
            dict(
                pages=len(pages),
                counts=report["counts"],
                stripe=stripe,
                max_estimated_tokens=max(p["estimated_tokens"] for p in pages),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--image")
    args = parser.parse_args()
    verify(args.tree, args.snapshot, args.image)
