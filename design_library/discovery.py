"""Rank literal search terms against the packaged FTS5 passage index."""

import json
import re

from .paging import OffsetCursor, selector_preview, whole_entries

SURFACES = {"marketing", "application", "documentation", "ecommerce", "dashboard", "unknown"}
TERM_ALIASES = {
    "nav": ("nav", "navigation"),
    "navigation": ("navigation", "nav"),
    "form": ("form", "forms"),
    "forms": ("forms", "form"),
}


def match_expression(query):
    terms = dict.fromkeys(re.findall(r"[^\W_]+", query.lower(), flags=re.UNICODE))
    clauses = []
    for term in terms:
        alternatives = TERM_ALIASES.get(term, (term,))
        clauses.append("(" + " OR ".join(f'"{word}"' for word in alternatives) + ")")
    return " AND ".join(clauses)


def ranked_rows(db, expression, surface, *, passages=False, designs=None):
    surface_fields = ", s.value, s.first_line, s.last_line" if passages else ""
    sql = f"""
        SELECT search.rowid, design, section, field, search.first_line, search.last_line{surface_fields}
        FROM search JOIN surfaces s ON s.id=search.design
        WHERE search MATCH ? AND (? IS NULL OR s.value=?)
    """
    args = [expression, surface, surface]
    if passages:
        sql += " AND search.section IS NOT NULL"
    if designs is not None:
        sql += " AND design IN (SELECT value FROM json_each(?))"
        args.append(json.dumps(designs))
    sql += """
        ORDER BY bm25(search,0,0,0,0,0,8,5,6,1), design, search.first_line, search.rowid
    """
    return db.execute(sql, args)


def ranked_matches(db, query, surface, limit):
    exact = db.execute(
        """
        SELECT d.id, d.name_lines, d.first_line FROM designs d JOIN surfaces s ON s.id=d.id
        WHERE d.id=? AND (? IS NULL OR s.value=?)
    """,
        (query, surface, surface),
    ).fetchone()
    seen = set()
    if exact:
        design, name_lines, first = exact
        lines = json.loads(name_lines) or ([first, first] if first is not None else None)
        seen.add(design)
        yield design, None, "design_id", lines, None
    expression = match_expression(query)
    if not expression or len(seen) == limit:
        return
    rows = ranked_rows(db, expression, surface)
    for rowid, design, section, field, first, last in rows:
        if design in seen:
            continue
        seen.add(design)
        # Generate excerpts only for winning designs, after ranking and deduplication.
        (excerpt,) = db.execute(
            """
            SELECT snippet(search, CASE field WHEN 'body' THEN 8 WHEN 'description' THEN 7 ELSE 5 END,
                           '', '', '…', 28)
            FROM search WHERE rowid=? AND search MATCH ?
        """,
            (rowid, expression),
        ).fetchone()
        yield design, section, field, [first, last], excerpt
        if len(seen) == limit:
            return


def search_hit(snapshot, db, match):
    design, section, field, lines, excerpt = match
    path, display, name_lines, surface, first, last, selectors = db.execute(
        """
        SELECT d.path,d.display_name,d.name_lines,s.value,s.first_line,s.last_line,doc.sections
        FROM designs d JOIN surfaces s ON s.id=d.id JOIN documents doc ON doc.id=d.id WHERE d.id=?
    """,
        (design,),
    ).fetchone()
    if field == "design_id":
        # The directory supplies the identity. Add a cited source line for inspection.
        source_lines = re.split(r"\r\n|\r|\n", snapshot.originals[path])
        if not lines and snapshot.originals[path]:
            lines = [1, 1]
        excerpt = source_lines[lines[0] - 1] if lines else ""
    if len(excerpt) > 256:
        excerpt = excerpt[:255] + "…"
    keys = list(json.loads(selectors))
    preview = selector_preview(dict.fromkeys(([section] if section else []) + keys), 200, limit=4)
    locator = json.loads(name_lines)
    hit = dict(
        design=design,
        display_name=display,
        surface=surface,
        matched_field=field,
        section=section,
        text=excerpt,
        citation=snapshot.citation(path, lines),
        sections=preview,
    )
    if locator:
        hit["name_citation"] = snapshot.citation(path, locator)
    if first is not None:
        hit["surface_citation"] = snapshot.citation(path, [first, last])
    if len(keys) > len(preview):
        hit["sections_uri"] = f"design://{design}/overview"
    return hit


def validate_search(snapshot, query, surface, limit, budget):
    if not query.strip() or len(query) > 256:
        raise ValueError("invalid_query: supply 1 to 256 characters including a nonblank term")
    if surface is not None and surface not in SURFACES:
        raise ValueError("invalid_surface: use a catalog surface")
    if not 1 <= limit <= 20:
        raise ValueError("invalid_limit: request 1 to 20 results")
    if not 256 <= budget <= 8000:
        raise ValueError("invalid_budget: request 256 to 8000 estimated tokens")
    if snapshot.schema < 5:
        raise ValueError("index_unavailable: rebuild the snapshot for search")
    return query.strip()


def search_page(snapshot, db, query, surface, limit, budget, cursor):
    query = validate_search(snapshot, query, surface, limit, budget)
    scope = json.dumps(["search_designs", snapshot.cursor_scope, query, surface, limit, budget])

    cursors = OffsetCursor(scope)
    offset = cursors.offset(cursor)
    matches = snapshot.ranked_designs(query, surface, limit)
    entries = (("items", search_hit(snapshot, db, match)) for match in matches[offset:])
    return whole_entries(snapshot.revision, entries, budget, cursors, offset)
