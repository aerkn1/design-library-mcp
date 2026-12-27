"""Plan ordered evidence once per request and replay it against an immutable snapshot."""

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass

from .paging import PositionCursor, encode_page, selector_preview
from .passages import Unit, largest_fit
from .selectors import SECTION_KEY
from .token_reads import exact_token, token_problem


@dataclass
class Part:
    reference: int
    selection: int
    design: str
    passage: Unit | None = None
    path: list | None = None
    gap: dict | None = None


def uncovered(first, last, covered):
    """Subtract earlier claims before pagination so page boundaries cannot duplicate evidence."""
    start = first
    for low, high in sorted(covered):
        if low > last:
            break
        if start < low:
            yield start, low - 1
        start = max(start, high + 1)
        if start > last:
            return
    yield start, last


def plan_brief(snapshot, db, load_document, references):
    covered = defaultdict(set)
    repeated_paths = {}
    parts = []
    for index, ref in enumerate(references):
        design = ref["design"]
        if f"design-md/{design}/DESIGN.md" not in snapshot.file_digests:
            raise ValueError("unknown_design: use an exact catalog ID")
        selectors = [(kind, value) for kind in ("sections", "components", "paths") for value in ref.get(kind, ())]
        if not selectors:
            raise ValueError("invalid_selection: select a section, component or token path for each design")
        for n, (kind, value) in enumerate(selectors):
            if kind == "paths":
                if not value:
                    raise ValueError("invalid_selector: supply a nonempty token path")
                if snapshot.schema < 4:
                    raise ValueError("index_unavailable: rebuild the snapshot for token evidence")
                key = design, tuple(value)
                if key in repeated_paths:
                    if repeated_paths[key] is None:
                        # An unresolved request has no source evidence to deduplicate.
                        repeated_paths[key] = (
                            db.execute(
                                """
                            SELECT 1 FROM tokens WHERE design=? AND path=? AND NOT EXISTS
                            (SELECT 1 FROM token_diagnostics WHERE design=?)
                        """,
                                (design, json.dumps(value), design),
                            ).fetchone()
                            is not None
                        )
                    if repeated_paths[key]:
                        continue
                else:
                    repeated_paths[key] = None
                parts.append(Part(index, n, design, path=value))
                continue
            if not value.strip() or ((kind == "sections" or "/" in value) and not SECTION_KEY.fullmatch(value)):
                raise ValueError("invalid_selector: use a section key or a component heading")
            document = load_document(design)
            if kind == "components":
                candidates = document.component_candidates(value)
            else:
                candidates = [value] if value in document.sections else []
            if len(candidates) != 1:
                name = "section" if kind == "sections" else "component"
                gap = {name: value, "kind": "ambiguous_selector" if candidates else "missing_evidence"}
                if candidates:
                    gap["candidates"] = candidates
                elif kind == "sections":
                    gap["available_sections"] = selector_preview(document.sections, 200, limit=4)
                gap["sections_uri"] = f"design://{design}/overview"
                parts.append(Part(index, n, design, gap=gap))
                continue
            (section,) = candidates
            span = document.sections[section]
            first, last = span["first"], span["last"]
            for low, high in uncovered(first, last, covered[design]):
                parts.append(Part(index, n, design, passage=Unit("text", section, low, high)))
            covered[design].add((first, last))
    return parts


def fit_selector_gap(gap, render):
    candidate = render(None, [gap], 0)
    if candidate is not None:
        return candidate
    compact = gap.copy()
    choices = compact.pop("candidates", None)
    compact.pop("available_sections", None)
    if choices:
        compact["candidate_count"] = len(choices)
        preview = largest_fit(1, len(choices) - 1, lambda n: render(None, [dict(compact, candidates=choices[:n])], 0))
        if preview is not None:
            return preview
    candidate = render(None, [compact], 0)
    if candidate is None:
        compact.pop("sections_uri", None)
        candidate = render(None, [compact], 0)
    return candidate


def brief_page(snapshot, db, load_document, references, budget, cursor):
    if not 1 <= len(references) <= 12:
        raise ValueError("invalid_references: supply one to twelve ordered references")
    if not 256 <= budget <= 8000:
        raise ValueError("invalid_budget: request 256 to 8000 estimated tokens")
    if snapshot.schema < 3:
        raise ValueError("index_unavailable: rebuild the snapshot for design briefs")
    parts = plan_brief(snapshot, db, load_document, references)
    digests = [snapshot.file_digests[f"design-md/{r['design']}/DESIGN.md"] for r in references]
    binding = json.dumps(["compose_design_context", snapshot.cursor_scope, references, digests, budget])
    cursors = PositionCursor(hashlib.sha256(binding.encode()).hexdigest())
    index, position = cursors.decode(cursor, len(parts))
    items, gaps = [], []
    accepted = None
    while index < len(parts):
        part = parts[index]
        origin = dict(reference=part.reference, selection=part.selection)

        def render(item, limitations, next_position):
            next_index = index if next_position else index + 1
            token = None
            omitted = None
            if next_index < len(parts):
                following = parts[next_index]
                token = cursors.encode(next_index, next_position)
                omitted = dict(
                    reason="budget",
                    reference=following.reference,
                    selection=following.selection,
                    partial=(following.reference, following.selection) == (part.reference, part.selection),
                )
            new_items = [*items, dict(**origin, **item)] if item is not None else items
            new_gaps = [*gaps, *(dict(**origin, **g) for g in limitations)]
            payload = dict(
                snapshot=snapshot.revision,
                items=new_items,
                gaps=new_gaps,
                omitted=omitted,
                truncated=bool(token),
                next_cursor=token,
            )
            encoded = encode_page(payload)
            if payload["estimated_tokens"] <= budget:
                return encoded, new_items, new_gaps

        if part.passage:
            document = load_document(part.design)
            document.validate_position(part.passage, position)
            result = document.fit_excerpt(part.passage, position, budget, render, fresh=accepted is None)
            if result is None:
                break
            candidate, _, _, position = result
            if position:
                return candidate[0]
        else:
            if position:
                raise ValueError("invalid_cursor: replay the original request")
            if part.gap:
                candidate = fit_selector_gap(dict(design=part.design, **part.gap), render)
            else:
                source = f"design-md/{part.design}/DESIGN.md"
                problem = token_problem(snapshot, db, part.design, source)
                if problem:
                    bucket, value = "gaps", dict(problem, path=part.path)
                else:
                    bucket, value = exact_token(snapshot, db, part.design, source, part.path)
                candidate = render(value, [], 0) if bucket == "items" else render(None, [value], 0)
            if candidate is None:
                break
        accepted, items, gaps = candidate
        index += 1
    if accepted is None:
        raise ValueError("budget_too_small: restart with a larger max_tokens or inspect the source resource")
    return accepted
