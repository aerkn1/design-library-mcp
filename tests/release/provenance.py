"""Reconcile the release to local Git blobs and record the exact compiler, locks and runtime."""

import argparse
import hashlib
import json
import platform
import sqlite3
import subprocess
from importlib.metadata import version
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def record(tree, snapshot, root):
    manifest = json.loads((snapshot / "manifest.json").read_bytes())
    pin = manifest["snapshot"]
    git = ["git", "--no-replace-objects", "-C", str(tree)]
    listed = subprocess.check_output([*git, "ls-tree", "-rz", "--name-only", pin, "design-md"])
    paths = sorted(p.decode() for p in listed.split(b"\0") if p.endswith(b"/DESIGN.md"))
    assert paths == sorted(manifest["files"])
    for path in [*paths, "LICENSE"]:
        original = subprocess.check_output([*git, "show", f"{pin}:{path}"])
        assert original == (snapshot / path).read_bytes()
        expected = manifest["license_sha256"] if path == "LICENSE" else manifest["files"][path]
        assert digest(original) == expected
    database = snapshot / "library.sqlite"
    assert digest(database.read_bytes()) == manifest["database_sha256"]
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("designs", "tokens", "search")}
    runtime = json.loads((root / "runtime.json").read_bytes())["dependencies"]
    installed = {k.lower().replace("_", "-"): v for k, v in runtime.items()}
    for line in Path("requirements.txt").read_text().splitlines():
        if "==" in line and not line.startswith("#"):
            name, want = line.split("==")
            assert installed[name] == want
    files = [
        Path("Dockerfile"),
        *sorted(Path(".").glob("requirements*.txt")),
        *sorted(Path("design_library").glob("*.py")),
    ]
    data = dict(
        revision=pin,
        matched_originals=len(paths),
        matched_license=True,
        database_integrity="ok",
        manifest_sha256=digest((snapshot / "manifest.json").read_bytes()),
        db_counts=counts,
        build_inputs_sha256={str(f): digest(f.read_bytes()) for f in files},
        compiler_host=dict(
            os=platform.system(),
            architecture=platform.machine(),
            python=platform.python_version(),
            sqlite=sqlite3.sqlite_version,
            packages={p: version(p) for p in ("markdown-it-py", "mdurl", "PyYAML", "mcp", "pytest")},
        ),
        runtime_lock_verified=True,
    )
    (root / "provenance.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("tree", "snapshot", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    record(args.tree, args.snapshot, args.output)
