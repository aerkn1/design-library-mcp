"""Read complete source-located scalars from an immutable token index."""

import json
from urllib.parse import urlencode

from .paging import OffsetCursor, whole_entries


def token_problem(snapshot, db, design, source_path):
    row = db.execute("SELECT data FROM token_diagnostics WHERE design=?", (design,)).fetchone()
    if row:
        detail = json.loads(row[0])
        return dict(
            kind="partial_frontmatter",
            design=design,
            reason=detail["reason"],
            citation=snapshot.citation(source_path, detail["lines"]),
        )


def token_value(snapshot, design, source_path, data):
    token = json.loads(data)
    citation = snapshot.citation(source_path, token.pop("lines"))
    return dict(design=design, **token, citation=citation)


def exact_token(snapshot, db, design, source_path, path):
    row = db.execute("SELECT data FROM tokens WHERE design=? AND path=?", (design, json.dumps(path))).fetchone()
    if row:
        return "items", token_value(snapshot, design, source_path, row[0])
    return "gaps", dict(kind="missing_evidence", design=design, path=path)


def token_page(snapshot, db, design, source_path, groups, paths, budget, cursor):
    inventory = groups is None and paths is None

    def entries(skip):
        problem = token_problem(snapshot, db, design, source_path)
        if problem:
            if not skip:
                yield "gaps", problem
            return

        def entry(data):
            token = token_value(snapshot, design, source_path, data)
            if inventory:
                return dict(group=token["path"][0], path=token["path"], citation=token["citation"])
            return token

        if paths is not None:
            for path in paths[skip:]:
                yield exact_token(snapshot, db, design, source_path, path)
            return

        layout = snapshot.token_groups(design)
        if inventory and not layout and not skip:
            yield "gaps", dict(kind="missing_evidence", design=design, detail="no token groups indexed")
        for group in layout if inventory else groups:
            line, count, first, last = layout.get(group, (None, 0, None, None))
            length = max(count, 1)  # An empty or unknown group contributes one record.
            if skip >= length:
                skip -= length
                continue
            if line is None:
                yield "gaps", dict(kind="missing_evidence", design=design, group=group)
                continue
            if count:
                # The compiler writes each group together. Older/noncontiguous groups
                # still have deterministic rowid order and can resume via SQL OFFSET.
                if last - first + 1 == count:
                    rows = db.execute(
                        "SELECT data FROM tokens WHERE design=? AND group_name=? AND rowid>=? ORDER BY rowid",
                        (design, group, first + skip),
                    )
                else:
                    rows = db.execute(
                        "SELECT data FROM tokens WHERE design=? AND group_name=? ORDER BY rowid LIMIT -1 OFFSET ?",
                        (design, group, skip),
                    )
                skip = 0
                for (data,) in rows:
                    yield "items", entry(data)
            else:
                citation = snapshot.citation(source_path, [line, line])
                if inventory:
                    yield "items", dict(group=group, paths=[], citation=citation)
                else:
                    yield (
                        "gaps",
                        dict(
                            kind="missing_evidence",
                            design=design,
                            group=group,
                            detail="group has no scalar values",
                            citation=citation,
                        ),
                    )

    scope = json.dumps(["tokens", snapshot.cursor_scope, design, groups, paths, budget])

    cursors = OffsetCursor(scope)
    offset = cursors.offset(cursor)

    def continuation(follow):
        return f"design://{design}/tokens?" + urlencode({"cursor": follow, "max_tokens": budget})

    return whole_entries(
        snapshot.revision,
        entries(offset),
        budget,
        cursors,
        offset,
        next_uri=continuation if inventory else None,
        include_uri=True,
    )


def group_layout(db, design):
    rows = db.execute(
        """
        SELECT g.name, g.line, count(t.rowid), min(t.rowid), max(t.rowid)
        FROM token_groups g LEFT JOIN tokens t ON t.design=g.design AND t.group_name=g.name
        WHERE g.design=? GROUP BY g.rowid ORDER BY g.rowid
    """,
        (design,),
    )
    return {name: (line, count, first, last) for name, line, count, first, last in rows}
