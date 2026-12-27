"""Build-time readers for fixture files and immutable Git tree objects."""

import re
import subprocess
from pathlib import Path


def regular_bytes(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular file")
    return path.read_bytes()


class Fixture:
    repository = "synthetic-fixtures"

    def __init__(self, root, label):
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,63}", label):
            raise ValueError("invalid fixture label")
        self.revision = "synthetic:" + label
        self.catalog = root / "design-md"
        if root.is_symlink() or self.catalog.is_symlink() or not self.catalog.is_dir():
            raise ValueError("expected local fixture directory")
        self.license = regular_bytes(root / "LICENSE")
        self.ids = [p.name for p in self.catalog.iterdir()]

    def read(self, key):
        folder = self.catalog / key
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("expected regular directory")
        return regular_bytes(folder / "DESIGN.md")


class PinnedTree:
    repository = "VoltAgent/awesome-design-md"

    def __init__(self, root: Path, revision: str):
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("expected full commit ID")
        self.root = root
        self.revision = revision
        if self.git("cat-file", "-t", revision) != b"commit\n":
            raise ValueError("expected commit")
        top = self.tree(revision)
        self.license = self.blob(top.get("LICENSE"))
        mode, oid = top["design-md"]
        if mode != "040000":
            raise ValueError("expected design-md tree")
        entries = self.tree(oid, recursive=True)
        self.folders = {key: entry for key, entry in entries.items() if "/" not in key}
        self.documents = {key: entries.get(f"{key}/DESIGN.md") for key in self.folders}
        self.ids = self.folders.keys()

    def git(self, *args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", self.root, *args])

    def tree(self, oid, recursive=False):
        entries = {}
        for row in self.git("ls-tree", "-rtz" if recursive else "-z", oid).split(b"\0"):
            if row:
                info, name = row.split(b"\t", 1)
                if recursive and b"/" in name and name.partition(b"/")[2] != b"DESIGN.md":
                    continue
                mode, _, child = info.decode("ascii").split()
                entries[name.decode("utf-8", errors="surrogateescape")] = mode, child
        return entries

    def blob(self, entry):
        if not entry or entry[0] not in {"100644", "100755"}:
            raise ValueError("expected regular file")
        return self.git("cat-file", "blob", entry[1])

    def __enter__(self):
        self.batch = subprocess.Popen(
            ["git", "--no-replace-objects", "-C", self.root, "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        return self

    def __exit__(self, exc_type, exc, tb):
        self.batch.stdin.close()
        self.batch.stdout.close()
        status = self.batch.wait()
        if status and exc_type is None:
            raise ValueError("Git blob reader exited unsuccessfully")

    def read(self, key):
        mode, _ = self.folders[key]
        if mode != "040000":
            raise ValueError("expected regular directory")
        entry = self.documents[key]
        if not entry or entry[0] not in {"100644", "100755"}:
            raise ValueError("expected regular file")
        oid = entry[1].encode("ascii")
        self.batch.stdin.write(oid + b"\n")
        self.batch.stdin.flush()
        header = self.batch.stdout.readline().split()
        if len(header) != 3 or header[:2] != [oid, b"blob"] or not header[2].isdigit():
            raise ValueError("unexpected Git blob header")
        size = int(header[2])
        data = self.batch.stdout.read(size)
        if len(data) != size or self.batch.stdout.read(1) != b"\n":
            raise ValueError("incomplete Git blob")
        return data
