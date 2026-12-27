"""Extract catalog metadata and original line ranges from inert source text."""

import re

from markdown_it import MarkdownIt

from .frontmatter import Frontmatter, compile_frontmatter
from .selectors import heading_key


def inspect_document(raw):
    text = raw.decode("utf-8")
    lines = re.findall(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+$", text)
    offset = 0
    diagnostics = []
    frontmatter = Frontmatter()
    if lines and lines[0].rstrip("\r\n") == "---":
        offset = next((i + 1 for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), 0)
        if offset:
            frontmatter = compile_frontmatter("".join(lines[1 : offset - 1]))
        else:
            frontmatter.diagnostic = {"reason": "unclosed_frontmatter", "lines": [1, 1]}
            offset = len(lines)
    if frontmatter.diagnostic:
        diagnostics.append(frontmatter.diagnostic["reason"])
    for status in ("cycle", "unresolved"):
        if any(ref["status"] == status for t in frontmatter.tokens for ref in t.get("references", ())):
            diagnostics.append(f"token_reference_{status}")
    name = frontmatter.name
    tokens = MarkdownIt().enable("table").parse("".join(lines[offset:]))
    headings = [(t, tokens[i + 1].content) for i, t in enumerate(tokens) if t.type == "heading_open"]
    overview = None
    for i, (heading, title) in enumerate(headings):
        if not name and heading.tag == "h1" and 0 < len(title) <= 256:
            name = title, [offset + heading.map[0] + 1, offset + heading.map[1]]
        if not overview and re.fullmatch(r"(?:\d+[.)]\s*)?overview", title, re.I):
            start = offset + heading.map[1]
            end = offset + headings[i + 1][0].map[0] if i + 1 < len(headings) else len(lines)
            while start < end and not lines[start].strip():
                start += 1
            while start < end and not lines[end - 1].strip():
                end -= 1
            if start < end:
                overview = start + 1, end, "".join(lines[start:end])
    if not overview:
        diagnostics.append("no_overview")
    sections = section_index(headings, offset, lines)
    tables = [[offset + t.map[0] + 1, offset + t.map[1]] for t in tokens if t.type == "table_open"]
    return name, overview, diagnostics, sections, tables, frontmatter


def section_index(headings, offset, lines):
    """Store inclusive heading, direct-body and subtree boundaries in source order."""
    line_count = len(lines)
    prefix_start = offset
    if len(headings) > 1 and headings[0][0].tag == "h1" and all(h.tag != "h1" for h, _ in headings[1:]):
        if headings[0][0].map[0] == 0:
            prefix_start += headings[0][0].map[1]
        headings = headings[1:]
    sections = {}
    stack = []
    occurrences = {}
    for heading, title in headings:
        level = int(heading.tag[1:])
        first = offset + heading.map[0] + 1
        while stack and stack[-1][0] >= level:
            _, previous = stack.pop()
            sections[previous]["last"] = first - 1
        slug = heading_key(title)
        base = stack[-1][1] + "/" + slug if stack else slug
        occurrences[base] = occurrences.get(base, 0) + 1
        key = base if occurrences[base] == 1 else f"{base}~{occurrences[base]}"
        sections[key] = dict(title=title, first=first, body=offset + heading.map[1] + 1, last=line_count)
        stack.append((level, key))
    # Retain introductory prose outside the heading hierarchy.
    prefix_end = next(iter(sections.values()))["first"] - 1 if sections else line_count
    if any(line.strip() for line in lines[prefix_start:prefix_end]):
        key = "preamble" if "preamble" not in sections else f"preamble~{occurrences['preamble'] + 1}"
        sections = {key: dict(title="", first=prefix_start + 1, body=prefix_start + 1, last=prefix_end), **sections}
    entries = list(sections.values())
    for i, entry in enumerate(entries):
        entry["direct_last"] = entries[i + 1]["first"] - 1 if i + 1 < len(entries) else line_count
    return sections
