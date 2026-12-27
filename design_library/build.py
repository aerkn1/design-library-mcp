"""Compile a fixture directory or a pinned local Git tree into a new snapshot."""

import argparse
import hashlib
import json
import platform
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from .metadata import inspect_document
from .search_index import search_rows, surface_evidence
from .sources import Fixture, PinnedTree


def compile_snapshot(source, destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError("snapshot destination must be new")
    if not source.license.strip():
        raise ValueError("empty license")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir()
        files = {}
        complete = []
        partial = {}
        rejected = {}
        ids = sorted(source.ids)
        identities = Counter(key.casefold() for key in ids)
        database = stage / "library.sqlite"
        with closing(sqlite3.connect(database)) as db, db:
            db.executescript("""
                PRAGMA user_version=5;
                CREATE TABLE designs(id TEXT PRIMARY KEY, path TEXT, first_line INTEGER,
                                     last_line INTEGER, overview TEXT, display_name TEXT,
                                     name_lines TEXT, diagnostics TEXT);
                CREATE TABLE documents(id TEXT PRIMARY KEY, sections TEXT, tables_json TEXT);
                CREATE TABLE token_groups(design TEXT, name TEXT, line INTEGER, PRIMARY KEY(design, name));
                CREATE TABLE tokens(design TEXT, group_name TEXT, path TEXT, data TEXT,
                                    PRIMARY KEY(design, path));
                CREATE INDEX tokens_by_group ON tokens(design, group_name);
                CREATE TABLE token_diagnostics(design TEXT PRIMARY KEY, data TEXT);
                CREATE TABLE surfaces(id TEXT PRIMARY KEY, value TEXT, first_line INTEGER, last_line INTEGER);
                CREATE VIRTUAL TABLE search USING fts5(design UNINDEXED, section UNINDEXED,
                    first_line UNINDEXED, last_line UNINDEXED, field UNINDEXED, title, alias, description, body);
            """)
            for key in ids:
                path = f"design-md/{key}/DESIGN.md"
                try:
                    if identities[key.casefold()] != 1:
                        raise ValueError("colliding design ID")
                    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,127}", key):
                        raise ValueError("invalid design ID")
                    raw = source.read(key)
                    name, overview, diagnostics, sections, tables, frontmatter = inspect_document(raw)
                except UnicodeDecodeError:
                    rejected[key] = "invalid UTF-8"
                    continue
                except ValueError as exc:
                    rejected[key] = str(exc)
                    continue
                first, last, body = overview or (None, None, None)
                display, locator = name or (key, None)
                (stage / path).parent.mkdir(parents=True)
                (stage / path).write_bytes(raw)
                db.execute(
                    "INSERT INTO designs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (key, path, first, last, body, display, json.dumps(locator), json.dumps(diagnostics)),
                )
                db.execute(
                    "INSERT INTO documents VALUES (?, ?, ?)",
                    (key, json.dumps(sections, ensure_ascii=False), json.dumps(tables)),
                )
                db.executemany(
                    "INSERT INTO token_groups VALUES (?, ?, ?)",
                    ((key, group, line) for group, line in frontmatter.groups),
                )
                db.executemany(
                    "INSERT INTO tokens VALUES (?, ?, ?, ?)",
                    (
                        (key, token["path"][0], json.dumps(token["path"]), json.dumps(token))
                        for token in frontmatter.tokens
                    ),
                )
                if frontmatter.diagnostic:
                    db.execute("INSERT INTO token_diagnostics VALUES (?, ?)", (key, json.dumps(frontmatter.diagnostic)))
                db.execute(
                    "INSERT INTO surfaces VALUES (?, ?, ?, ?)",
                    (key, *surface_evidence(source.revision, key, frontmatter)),
                )
                db.executemany(
                    "INSERT INTO search VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    search_rows(key, raw, name, frontmatter, sections),
                )
                files[path] = hashlib.sha256(raw).hexdigest()
                if diagnostics:
                    partial[key] = diagnostics
                else:
                    complete.append(key)
            counts = dict(discovered=len(ids), complete=len(complete), partial=len(partial), rejected=len(rejected))
            report = dict(
                snapshot=source.revision,
                counts=counts,
                complete=complete,
                partial=partial,
                rejected=rejected,
                fts5=True,
                python=platform.python_version(),
                sqlite=sqlite3.sqlite_version,
            )
            if rejected or not files:
                raise ValueError(json.dumps(report))
            if len(files) != len(ids) or db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("inconsistent candidate index")
        manifest = {
            "snapshot": source.revision,
            "schema": 5,
            "repository": source.repository,
            "files": files,
            "license_sha256": hashlib.sha256(source.license).hexdigest(),
            "database_sha256": hashlib.sha256(database.read_bytes()).hexdigest(),
        }
        (stage / "LICENSE").write_bytes(source.license)
        for name, record in [("manifest", manifest), ("build-report", report)]:
            (stage / (name + ".json")).write_text(json.dumps(record, indent=2) + "\n")
        stage.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--synthetic", metavar="LABEL")
    group.add_argument("--revision", metavar="COMMIT")
    args = parser.parse_args()
    try:
        reader = (
            nullcontext(Fixture(args.source, args.synthetic))
            if args.synthetic
            else PinnedTree(args.source, args.revision)
        )
        with reader as source:
            compile_snapshot(source, args.destination)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
