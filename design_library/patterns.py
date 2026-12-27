"""Find distinct source passages in the packaged heading and direct-body index."""

import json

from .discovery import match_expression, ranked_rows, validate_search
from .paging import OffsetCursor, whole_entries
from .passages import Unit


def body_excerpt(db, document, rowid, expression, first, last):
    """Map the FTS match window back to exact offsets, including original CRLFs."""
    indexed = "\n".join(document.line(i).rstrip("\r\n") for i in range(first, last + 1))
    marker = "\x01\x02"
    while marker in indexed:
        marker = "\x01" + marker
    (marked,) = db.execute(
        """
        SELECT snippet(search, 8, ?, ?, '', 32) FROM search WHERE rowid=? AND search MATCH ?
    """,
        (marker, marker, rowid, expression),
    ).fetchone()
    pieces = marked.split(marker)
    quote = "".join(pieces)
    pos = indexed.index(quote)
    # SQLite picks a dense cluster of hits. Include the original lines enclosing
    # its marked terms when they fit, so a short multi-line match stays intact.
    begin = pos + len(pieces[0])
    finish = pos + len(quote) - len(pieces[-1])
    if len(pieces) < 3:
        begin, finish = pos, pos + len(quote)

    return document.match_bounds(first, indexed, begin, finish)


def ranked_patterns(db, load_document, query, designs, surface, limit):
    expression = match_expression(query)
    if not expression:
        return
    accepted = set()
    rows = ranked_rows(db, expression, surface, passages=True, designs=designs)
    for rowid, design, section, field, first, last, label, surface_start, surface_end in rows:
        match_lines = [first, last]
        document = load_document(design)
        if field == "heading":
            first, last = document.heading_evidence(section)
        # Body rows cover disjoint paragraphs. A heading can resolve to its first body row.
        locator = design, first, last
        if locator in accepted:
            continue
        accepted.add(locator)
        if field == "body":
            start, end = body_excerpt(db, document, rowid, expression, first, last)
        else:
            start = document.starts[first - 1]
            end = min(start + 256, document.starts[first])
        item, gaps = document.excerpt(Unit("text", section), start, end)
        item.pop("heading", None)
        item["heading_path"] = document.heading_path(section)
        item["matched_field"] = field
        item["match_lines"] = match_lines
        item["surface"] = label
        if surface_start is not None:
            item["surface_citation"] = document.snapshot.citation(document.path, [surface_start, surface_end])
        yield "items", item, gaps
        if len(accepted) == limit:
            return


def pattern_page(snapshot, query, designs, surface, limit, budget, cursor):
    query = validate_search(snapshot, query, surface, limit, budget)
    if designs is not None:
        if not designs:
            raise ValueError("invalid_selection: supply at least one catalog ID")
        if any(f"design-md/{key}/DESIGN.md" not in snapshot.file_digests for key in designs):
            raise ValueError("unknown_design: use an exact catalog ID")
        designs = tuple(sorted(set(designs)))
    scope = json.dumps(["search_patterns", snapshot.cursor_scope, query, designs, surface, limit, budget])
    cursors = OffsetCursor(scope)
    offset = cursors.offset(cursor)
    matches = snapshot.ranked_patterns(query, designs, surface, limit)
    return whole_entries(snapshot.revision, matches[offset:], budget, cursors, offset)
