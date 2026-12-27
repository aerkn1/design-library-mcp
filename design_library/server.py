"""Serve a single precompiled snapshot over stdio."""

import argparse
import re
import sqlite3
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from mcp.server.fastmcp import FastMCP
from mcp.server.lowlevel.helper_types import ReadResourceContents
from pydantic import BaseModel, StrictInt

from .library import Snapshot


class SectionDimension(BaseModel, extra="forbid"):
    section: str


class TokenDimension(BaseModel, extra="forbid"):
    token: list[str]


class BriefReference(BaseModel, extra="forbid"):
    design: str
    sections: list[str] | None = None
    components: list[str] | None = None
    paths: list[list[str]] | None = None


def resource_read(library, address):
    parts = urlsplit(address)
    if parts.scheme != "design" or "#" in address or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", parts.netloc):
        raise ValueError("invalid design resource")
    params = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True)
    options = dict(params)
    if len(params) != len(options) or options.keys() - {"cursor", "max_tokens"}:
        raise ValueError("invalid resource options")
    if parts.netloc == "catalog" and not parts.path:
        if "max_tokens" in options:
            raise ValueError("invalid catalog option")
        return library.catalog(options.get("cursor"))
    if "max_tokens" in options:
        if not re.fullmatch(r"[0-9]{1,4}", options["max_tokens"]):
            raise ValueError("invalid_budget")
        options["max_tokens"] = int(options["max_tokens"])
    if parts.path == "/tokens":
        return library.read_tokens(parts.netloc, **options)
    if parts.path == "/full":
        options["full"] = True
    elif parts.path != "/overview":
        match = re.fullmatch(r"/sections/([^/]+)", parts.path)
        if not match:
            raise ValueError("invalid section resource")
        options["sections"] = [unquote(match[1], errors="strict")]
    return library.read_design(parts.netloc, resource=True, **options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        library = Snapshot(args.snapshot)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, sqlite3.Error):
        parser.exit(1, "Cannot open snapshot. Rebuild the index.\n")

    class DesignServer(FastMCP):
        async def read_resource(self, uri):
            content = resource_read(library, str(uri))
            return [ReadResourceContents(content=content, mime_type="application/json")]

    server = DesignServer("design-library", log_level="WARNING")

    @server.tool(structured_output=False)
    def get_design(
        design: str,
        max_tokens: int = 1200,
        sections: list[str] | None = None,
        full: bool = False,
        cursor: str | None = None,
    ) -> str:
        """Read an overview, ordered section paths, or the explicit full source within budget."""
        return library.read_design(design, sections, full, max_tokens, cursor)

    @server.tool(structured_output=False)
    def get_design_tokens(
        design: str,
        groups: list[str] | None = None,
        paths: list[list[str]] | None = None,
        max_tokens: int = 1200,
        cursor: str | None = None,
    ) -> str:
        """Browse token paths, or read complete YAML scalars by source group or exact path."""
        return library.read_tokens(design, groups, paths, max_tokens, cursor)

    @server.tool(structured_output=False)
    def search_designs(
        query: str,
        surface: str | None = None,
        limit: StrictInt = 5,
        max_tokens: StrictInt = 1200,
        cursor: str | None = None,
    ) -> str:
        """Find designs by literal terms or exact ID, optionally scoped to a documented surface."""
        return library.search_designs(query, surface, limit, max_tokens, cursor)

    @server.tool(structured_output=False)
    def search_patterns(
        query: str,
        designs: list[str] | None = None,
        surface: str | None = None,
        limit: StrictInt = 5,
        max_tokens: StrictInt = 1200,
        cursor: str | None = None,
    ) -> str:
        """Find cited component and behavior passages, optionally within exact designs and a surface."""
        return library.search_patterns(query, designs, surface, limit, max_tokens, cursor)

    @server.tool(structured_output=False)
    def compare_designs(
        designs: list[str],
        dimensions: list[SectionDimension | TokenDimension],
        max_tokens: StrictInt = 1200,
        cursor: str | None = None,
    ) -> str:
        """Compare exact section and token dimensions as ordered, independently cited cells."""
        return library.compare_designs(designs, [d.model_dump() for d in dimensions], max_tokens, cursor)

    @server.tool(structured_output=False)
    def compose_design_context(
        references: list[BriefReference], max_tokens: StrictInt = 1200, cursor: str | None = None
    ) -> str:
        """Collect selected sections, component passages and exact tokens in reference order."""
        return library.compose_design_context([r.model_dump(exclude_none=True) for r in references], max_tokens, cursor)

    @server.resource("design://{design}/tokens", mime_type="application/json")
    def tokens(design: str) -> str:
        """Browse source token groups and available paths."""
        return library.read_tokens(design)

    @server.resource("design://catalog", mime_type="application/json")
    def catalog() -> str:
        """Browse references in directory ID order."""
        return library.catalog()

    @server.resource("design://{design}/overview", mime_type="application/json")
    def overview(design: str) -> str:
        return library.read_design(design)

    @server.resource("design://{design}/sections/{section}", mime_type="application/json")
    def section(design: str, section: str) -> str:
        return library.read_design(design, sections=[section], resource=True)

    @server.resource("design://{design}/full", mime_type="application/json")
    def full(design: str) -> str:
        return library.read_design(design, full=True)

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
