"""Align source evidence by caller-supplied dimensions and design order."""

import json

from .paging import PositionCursor, encode_page, selector_preview
from .selectors import SECTION_KEY
from .token_reads import exact_token, token_problem


def compare_page(snapshot, db, load_document, designs, dimensions, budget, cursor):
    if not 2 <= len(designs) <= 5 or len(set(designs)) != len(designs):
        raise ValueError("invalid_designs: request two to five distinct catalog IDs")
    if any(f"design-md/{design}/DESIGN.md" not in snapshot.file_digests for design in designs):
        raise ValueError("unknown_design: use an exact catalog ID")
    if not 1 <= len(dimensions) <= 8:
        raise ValueError("invalid_dimensions: request one to eight section or token dimensions")
    for dimension in dimensions:
        if "section" in dimension and not SECTION_KEY.fullmatch(dimension["section"]):
            raise ValueError("invalid_selector: use a catalog section key")
        if "token" in dimension and not dimension["token"]:
            raise ValueError("invalid_selector: supply a nonempty token path")
    if not 256 <= budget <= 8000:
        raise ValueError("invalid_budget: request 256 to 8000 estimated tokens")
    if snapshot.schema < 3 or (snapshot.schema < 4 and any("token" in d for d in dimensions)):
        raise ValueError("index_unavailable: rebuild the snapshot for the requested comparison")

    total = len(designs) * len(dimensions)
    sources = [(key, snapshot.file_digests[f"design-md/{key}/DESIGN.md"]) for key in designs]
    scope = json.dumps(["compare_designs", snapshot.cursor_scope, sources, dimensions, budget])
    cursors = PositionCursor(scope)
    index, position = cursors.decode(cursor, total)
    rows, gaps = [], []
    accepted = None
    while index < total:
        row, column = divmod(index, len(designs))
        design, dimension = designs[column], dimensions[row]

        def render(cell, limitations, next_position):
            cell = dict(column=column, **cell)
            if rows and rows[-1]["row"] == row:
                new_rows = [*rows[:-1], dict(row=row, dimension=dimension, cells=[*rows[-1]["cells"], cell])]
            else:
                new_rows = [*rows, dict(row=row, dimension=dimension, cells=[cell])]
            new_gaps = [*gaps, *(dict(row=row, column=column, **g) for g in limitations)]
            next_index = index if next_position else index + 1
            token = cursors.encode(next_index, next_position) if next_index < total else None
            payload = dict(
                snapshot=snapshot.revision, items=new_rows, gaps=new_gaps, truncated=bool(token), next_cursor=token
            )
            encoded = encode_page(payload)
            if payload["estimated_tokens"] <= budget:
                return encoded, new_rows, new_gaps

        section = dimension.get("section")
        if section is not None:
            document = load_document(design)
            (unit,) = document.plan([section], full=False)
            document.validate_position(unit, position)
            if unit.kind == "text":
                result = document.fit_excerpt(unit, position, budget, render, fresh=accepted is None)
                if result is None:
                    break
                (accepted, rows, gaps), _, _, position = result
                if position:
                    return accepted
                index += 1
                continue
            record = dict(kind="missing_evidence", design=design, section=section)
            bucket = "gaps"
        else:
            if position:
                raise ValueError("invalid_cursor: replay the original request")
            path = f"design-md/{design}/DESIGN.md"
            record = token_problem(snapshot, db, design, path)
            if record:
                bucket = "gaps"
            else:
                bucket, record = exact_token(snapshot, db, design, path, dimension["token"])
        if bucket == "gaps":
            candidate = render(dict(design=design, status=record["kind"]), [record], 0)
        else:
            candidate = render(record, [], 0)
        if candidate is not None and section is not None:
            # Suggestions are optional. The missing cell must fit on its own.
            preview = selector_preview(document.sections, 200, limit=4)
            hint = dict(record, available_sections=preview)
            if len(preview) < len(document.sections):
                hint["sections_uri"] = f"design://{design}/overview"
            candidate = render(dict(design=design, status=record["kind"]), [hint], 0) or candidate
        if candidate is None:
            break
        accepted, rows, gaps = candidate
        index += 1
    if accepted is None:
        raise ValueError("budget_too_small: restart with a larger max_tokens or read the full source")
    return accepted
