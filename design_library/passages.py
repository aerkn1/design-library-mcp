"""Budget complete JSON pages and locate slices in the original Unicode source."""

import json
import re
from bisect import bisect_right
from dataclasses import dataclass
from functools import cached_property
from urllib.parse import quote, urlencode

from .paging import PositionCursor, encode_page
from .selectors import component_alias, heading_key


@dataclass(frozen=True)
class Unit:
    kind: str
    key: str
    first: int = 0
    last: int = 0


class DesignRead:
    def __init__(self, snapshot, design, path, text, sections, tables, overview):
        self.snapshot = snapshot
        self.design = design
        self.path = path
        self.text = text
        self.sections = sections
        self.tables = tables
        self.overview = overview
        self.starts = [0, *(m.end() for m in re.finditer(r"\r\n|[\r\n]", text))]
        if self.starts[-1] != len(text):
            self.starts.append(len(text))

    def line(self, number):
        return self.text[self.starts[number - 1] : self.starts[number]]

    def match_bounds(self, first, indexed, begin, finish):
        """Convert offsets in an LF-normalized FTS passage into a bounded source excerpt."""

        def locate(index):
            line = first + indexed.count("\n", 0, index)
            column = index - indexed.rfind("\n", 0, index) - 1
            return line, self.starts[line - 1] + column

        first_line, start = locate(begin)
        last_line, end = locate(finish)
        left, right = self.starts[first_line - 1], self.starts[last_line]
        if right - left <= 256:
            return left, right
        context = min(48, max(0, 256 - (end - start)))
        left = max(left, start - context)
        return left, min(right, left + 256)

    def heading_path(self, section):
        titles = []
        while section:
            title = self.sections[section]["title"]
            if title:
                titles.append(title)
            section = section.rpartition("/")[0]
        return titles[::-1]

    def heading_evidence(self, section):
        """Use the first direct paragraph, falling back to the heading itself."""
        span = self.sections[section]
        for first in range(span["body"], span["direct_last"] + 1):
            if self.line(first).strip():
                last = first
                while last < span["direct_last"] and self.line(last + 1).strip():
                    last += 1
                return first, last
        return span["first"], span["body"] - 1

    @cached_property
    def component_aliases(self):
        aliases = {}
        for section in self.sections:
            segments = section.split("/")
            if any(s.split("~")[0] == "components" for s in segments[:-1]):
                leaf = segments[-1].split("~")[0]
                aliases.setdefault(component_alias(leaf), []).append(section)
        return aliases

    def component_candidates(self, selector):
        if "/" in selector:
            if selector in self.sections and any(s.split("~")[0] == "components" for s in selector.split("/")[:-1]):
                return [selector]
            return []
        return self.component_aliases.get(component_alias(heading_key(selector)), [])

    def plan(self, selectors, full):
        if full:
            return [Unit("text", "full", 1, len(self.starts) - 1)] if self.text else []
        units = []
        for key in selectors or ["overview"]:
            if selectors is None and self.overview[0] is not None:
                units.append(Unit("text", key, *self.overview))
            elif selectors is not None and key in self.sections:
                span = self.sections[key]
                units.append(Unit("text", key, span["first"], span["last"]))
            else:
                units.append(Unit("missing", key))
        if selectors is None:
            units.extend(Unit("inventory", key) for key in self.sections)
        return units

    def excerpt(self, unit, start, end):
        first = bisect_right(self.starts, start)
        last = bisect_right(self.starts, end - 1)
        cite = self.snapshot.citation
        item = dict(
            design=self.design, section=unit.key, text=self.text[start:end], citation=cite(self.path, [first, last])
        )
        if start != self.starts[first - 1] or end != self.starts[last]:
            item["fragment"] = {"start": start, "end": end}
        if unit.key in self.sections and self.sections[unit.key]["title"]:
            item["heading"] = self.sections[unit.key]["title"]
        elif start and unit.key == "full":
            for span in reversed(self.sections.values()):
                if span["first"] < first <= span["last"] and span["title"]:
                    item["heading"] = span["title"]
                    break
        if len(item.get("heading", "").encode()) > 200:
            # The section locator still identifies a long heading without repeating it.
            del item["heading"]
        for top, bottom in self.tables:
            if top + 1 < first <= bottom:
                header = self.text[self.starts[top - 1] : self.starts[top + 1]]
                item["table_header"] = {"citation": cite(self.path, [top, top + 1])}
                if len(header.encode()) <= 256:
                    item["table_header"]["text"] = header
                break
        gaps = []
        for key, span in self.sections.items():
            if key.split("/")[-1].split("~")[0] != "known_gaps":
                continue
            lo, hi = max(first, span["body"]), min(last, span["direct_last"])
            if lo <= hi and self.text[max(start, self.starts[lo - 1]) : min(end, self.starts[hi])].strip():
                gaps.append(
                    dict(kind="source_limitation", design=self.design, section=key, citation=cite(self.path, [lo, hi]))
                )
        return item, gaps

    def validate_position(self, unit, position):
        if position and (unit.kind != "text" or not self.starts[unit.first - 1] < position < self.starts[unit.last]):
            raise ValueError("invalid_cursor: replay the original request")

    def fit_excerpt(self, unit, position, budget, render, *, fresh):
        """Fit source text and its citations against the caller's complete wire envelope."""
        start = position or self.starts[unit.first - 1]
        stop = self.starts[unit.last]

        def trial(end):
            item, gaps = self.excerpt(unit, start, end)
            next_position = 0 if end == stop else end
            candidate = render(item, gaps, next_position)
            if candidate is not None:
                return candidate, item, gaps, next_position
            return None

        cap = min(start + budget * 4, stop)
        if cap == stop:
            whole = trial(stop)
            if whole is not None:
                return whole
        lo = bisect_right(self.starts, start)
        hi = bisect_right(self.starts, cap) - 1
        lines = largest_fit(lo, hi, lambda n: trial(self.starts[n]))
        if lines is not None or not fresh:
            return lines
        return largest_fit(start + 1, cap, trial)

    def page(self, selectors, full, budget, cursor):
        units = self.plan(selectors, full)
        binding = json.dumps(
            [self.snapshot.cursor_scope, self.snapshot.file_digests[self.path], self.design, selectors, full, budget]
        )
        if full:
            route = "full"
        elif selectors is None:
            route = "overview"
        elif len(selectors) == 1:
            route = "sections/" + quote(selectors[0], safe="")
        else:
            route = None

        cursors = PositionCursor(binding)
        index, position = cursors.decode(cursor, len(units))
        if position:
            self.validate_position(units[index], position)

        items, gaps, keys = [], [], []

        def pack(i, pos, extra_items=(), extra_gaps=(), extra_keys=()):
            follow = cursors.encode(i, pos) if i < len(units) else None
            uri = None
            if follow and route:
                params = {"cursor": follow, "max_tokens": budget}
                uri = f"design://{self.design}/{route}?" + urlencode(params)
            payload = dict(
                snapshot=self.snapshot.revision,
                items=[*items, *extra_items],
                gaps=[*gaps, *extra_gaps],
                truncated=bool(follow),
                next_cursor=follow,
                next_uri=uri,
            )
            if selectors is None and not full:
                payload["available_sections"] = [*keys, *extra_keys]
            encoded = encode_page(payload)
            return encoded if payload["estimated_tokens"] <= budget else None

        accepted = None
        while index < len(units):
            unit = units[index]
            if unit.kind != "text":
                missing = (
                    [dict(kind="missing_evidence", design=self.design, section=unit.key)]
                    if unit.kind == "missing"
                    else []
                )
                inventory = [unit.key] if unit.kind == "inventory" else []
                candidate = pack(index + 1, 0, extra_gaps=missing, extra_keys=inventory)
                if candidate is None:
                    break
                gaps.extend(missing)
                keys.extend(inventory)
            else:

                def render(item, limitations, next_position):
                    return pack(index + int(next_position == 0), next_position, [item], limitations)

                result = self.fit_excerpt(unit, position, budget, render, fresh=accepted is None)
                if result is None:
                    break
                candidate, item, limitations, next_position = result
                if next_position:
                    return candidate
                items.append(item)
                gaps.extend(limitations)
            accepted = candidate
            index += 1
            position = 0
        if accepted is None and not units:
            accepted = pack(0, 0)
        if accepted is None:
            raise ValueError("budget_too_small: increase max_tokens to fit evidence and its locator")
        return accepted


def largest_fit(lo, hi, render):
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        candidate = render(mid)
        if candidate is None:
            hi = mid - 1
        else:
            best = candidate
            lo = mid + 1
    return best
