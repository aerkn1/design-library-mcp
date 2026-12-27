"""Read one immutable index and format bounded, source-backed evidence."""

import hashlib
import json
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from .brief import brief_page
from .comparison import compare_page
from .discovery import ranked_matches, search_page
from .paging import encode_page, selector_preview
from .passages import DesignRead
from .patterns import pattern_page, ranked_patterns
from .token_reads import group_layout, token_page


class Snapshot:
    def __init__(self, directory: Path):
        database = directory / "library.sqlite"
        manifest = json.loads((directory / "manifest.json").read_bytes())
        self.revision = manifest["snapshot"]
        self.schema = manifest["schema"]
        if self.schema not in (1, 2, 3, 4, 5):
            raise ValueError("unsupported snapshot")
        self.repository = manifest.get("repository", "synthetic-fixtures")
        with database.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != manifest["database_sha256"]:
            raise ValueError("damaged index")
        self.cursor_scope = f"catalog:{self.revision}:{digest}"
        self.uri = database.resolve().as_uri() + "?mode=ro&immutable=1"
        with closing(self.connect()) as db:
            if db.execute("PRAGMA user_version").fetchone() != (self.schema,):
                raise ValueError("unsupported index")
            db.execute("SELECT id, path, first_line, last_line, overview FROM designs LIMIT 0")
            self.count = db.execute("SELECT count(*) FROM designs").fetchone()[0]
            if not self.count or self.count != len(manifest["files"]):
                raise ValueError("inconsistent inventory")
        self.file_digests = manifest["files"]
        self.originals = {}
        root = directory.resolve()
        for name, expected in manifest["files"].items():
            if not re.fullmatch(r"design-md/[a-z0-9][a-z0-9.-]{0,127}/DESIGN\.md", name):
                raise ValueError("invalid source locator")
            path = directory / name
            if path.resolve() != root / name:
                raise ValueError("invalid source locator")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("damaged original")
            self.originals[name] = raw.decode("utf-8")
        if self.schema >= 2:
            license_file = directory / "LICENSE"
            if (
                license_file.is_symlink()
                or hashlib.sha256(license_file.read_bytes()).hexdigest() != manifest["license_sha256"]
            ):
                raise ValueError("damaged license")

        # Caches are private to this immutable snapshot. Cursors also work on a cache miss.
        self.ranked_designs = lru_cache(maxsize=16)(self._ranked_designs)
        self.ranked_patterns = lru_cache(maxsize=16)(self._ranked_patterns)
        self.token_groups = lru_cache(maxsize=16)(self._token_groups)
        self._document = lru_cache(maxsize=4)(self._load_document)

    def _token_groups(self, design):
        with closing(self.connect()) as db:
            return group_layout(db, design)

    def _ranked_designs(self, query, surface, limit):
        with closing(self.connect()) as db:
            return tuple(ranked_matches(db, query, surface, limit))

    def _ranked_patterns(self, query, designs, surface, limit):
        with closing(self.connect()) as db:
            return tuple(ranked_patterns(db, self._document, query, designs, surface, limit))

    def search_patterns(self, query, designs=None, surface=None, limit=5, max_tokens=1200, cursor=None):
        return pattern_page(self, query, designs, surface, limit, max_tokens, cursor)

    def connect(self):
        db = sqlite3.connect(self.uri, uri=True)
        db.execute("PRAGMA temp_store=MEMORY")
        return db

    def citation(self, path, lines):
        return {"repository": self.repository, "path": path, "lines": lines}

    def read_design(self, design, sections=None, full=False, max_tokens=1200, cursor=None, resource=False):
        if not 256 <= max_tokens <= 8000:
            raise ValueError("invalid_budget: request 256 to 8000 estimated tokens")
        if sections is not None and (full or not sections):
            raise ValueError("invalid_selection: request sections or a full read")
        if sections and any(not re.fullmatch(r"[\w~]+(?:/[\w~]+)*", k) for k in sections):
            raise ValueError("invalid_selector: use a catalog section key")
        document = self._document(design)
        if resource and sections and sections[0] not in document.sections:
            raise ValueError("unknown section resource: use the section inventory")
        return document.page(sections, full, max_tokens, cursor)

    def _load_document(self, design):
        with closing(self.connect()) as db:
            row = db.execute("SELECT path, first_line, last_line FROM designs WHERE id = ?", (design,)).fetchone()
            if row is None:
                raise ValueError("unknown_design: use an exact catalog ID")
            path, first, last = row
            if self.schema >= 3:
                locators, ranges = db.execute(
                    "SELECT sections, tables_json FROM documents WHERE id = ?", (design,)
                ).fetchone()
                index, tables = json.loads(locators), json.loads(ranges)
            else:
                index = (
                    {"overview": dict(title="Overview", first=first, last=last, body=first, direct_last=last)}
                    if first
                    else {}
                )
                tables = []
        return DesignRead(self, design, path, self.originals[path], index, tables, (first, last))

    def overview(self, design: str, max_tokens: int = 1200) -> str:
        return self.read_design(design, max_tokens=max_tokens)

    def read_tokens(self, design, groups=None, paths=None, max_tokens=1200, cursor=None):
        if not 256 <= max_tokens <= 8000:
            raise ValueError("invalid_budget: request 256 to 8000 estimated tokens")
        if groups is not None and paths is not None:
            raise ValueError("invalid_selection: request groups or paths")
        if groups == [] or paths == [] or (paths and not all(paths)):
            raise ValueError("invalid_selection: supply at least one group or nonempty path")
        with closing(self.connect()) as db:
            row = db.execute("SELECT path FROM designs WHERE id=?", (design,)).fetchone()
            if row is None:
                raise ValueError("unknown_design: use an exact catalog ID")
            if self.schema < 4:
                raise ValueError("index_unavailable: rebuild the snapshot to read structured tokens")
            return token_page(self, db, design, row[0], groups, paths, max_tokens, cursor)

    def compose_design_context(self, references, max_tokens=1200, cursor=None):
        with closing(self.connect()) as db:
            return brief_page(self, db, self._document, references, max_tokens, cursor)

    def compare_designs(self, designs, dimensions, max_tokens=1200, cursor=None):
        with closing(self.connect()) as db:
            return compare_page(self, db, self._document, designs, dimensions, max_tokens, cursor)

    def search_designs(self, query, surface=None, limit=5, max_tokens=1200, cursor=None):
        with closing(self.connect()) as db:
            return search_page(self, db, query, surface, limit, max_tokens, cursor)

    def cursor(self, offset):
        tag = hashlib.sha256(f"{self.cursor_scope}:{offset}".encode()).hexdigest()[:24]
        return f"{offset}.{tag}"

    def catalog(self, cursor=None):
        offset = 0
        if cursor is not None:
            match = re.fullmatch(r"([1-9][0-9]{0,9})\.[a-f0-9]{24}", cursor)
            if not match:
                raise ValueError("invalid_cursor: restart at design://catalog")
            offset = int(match[1])
            if offset >= self.count or cursor != self.cursor(offset):
                raise ValueError("invalid_cursor: restart at design://catalog")
        fields = "d.display_name, d.name_lines, d.diagnostics" if self.schema >= 2 else "d.id, 'null', '[]'"
        surface = "s.value, s.first_line, s.last_line" if self.schema >= 5 else "'unknown', NULL, NULL"
        sections = "doc.sections" if self.schema >= 3 else "NULL"
        query = f"SELECT d.id, d.path, d.first_line, {fields}, {surface}, {sections} FROM designs d"
        if self.schema >= 5:
            query += " JOIN surfaces s ON s.id=d.id"
        if self.schema >= 3:
            query += " JOIN documents doc ON doc.id=d.id"
        query += " ORDER BY d.id LIMIT 32 OFFSET ?"
        items = []
        page = None
        with closing(self.connect()) as db:
            for row in db.execute(query, (offset,)):
                key, path, first, display, lines, diagnostics, surface, start, end_line, locators = row
                issues = json.loads(diagnostics)
                locator = json.loads(lines)
                item = dict(
                    design=key,
                    display_name=display,
                    surface=surface,
                    sections=["overview"] if first is not None else [],
                    status="partial" if issues else "complete",
                    diagnostics=issues,
                    path=path,
                    citation=self.citation(path, locator) if locator else None,
                )
                if start is not None:
                    item["surface_citation"] = self.citation(path, [start, end_line])
                if locators is not None:
                    paths = json.loads(locators)
                    preview = selector_preview(paths, 1400)
                    item["sections"] = preview
                    if len(preview) != len(paths):
                        item["sections_uri"] = f"design://{key}/overview"
                items.append(item)
                end = offset + len(items)
                token = self.cursor(end) if end < self.count else None
                payload = dict(
                    snapshot=self.revision,
                    items=items,
                    gaps=[],
                    truncated=bool(token),
                    next_cursor=token,
                    next_uri=f"design://catalog?cursor={token}" if token else None,
                )
                candidate = encode_page(payload)
                if payload["estimated_tokens"] > 1200:
                    break
                page = candidate
        if page is None:
            raise ValueError("budget_too_small: catalog entry exceeds default budget")
        return page
