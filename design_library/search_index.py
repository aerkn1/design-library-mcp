"""Build source-located discovery records for one reference."""

import re

# Reviewed against the descriptions in this exact commit. New revisions require review.
REVIEWED_REVISION = "990a5dcc995de6690a4af28ad65c2cad0b2eb475"
REVIEWED_SURFACES = {
    "basecamp": ("marketing", "document-like marketing system"),
    "cursor": ("marketing", "whose marketing site reads"),
    "ferrari": ("marketing", "whose marketing surfaces read"),
    "figma": ("marketing", "The marketing canvas"),
    "framer": ("marketing", "builder marketing site"),
    "github": ("marketing", "graph-paper marketing site"),
    "hashicorp": ("marketing", "enterprise-infrastructure marketing canvas"),
    "linear.app": ("marketing", "product-focused marketing canvas"),
    "vite": ("marketing", "dark, ruled marketing page"),
    "ysl": ("ecommerce", "luxury storefront"),
}


def surface_evidence(revision, key, metadata):
    if metadata.surface is not None:
        value, lines = metadata.surface
        if value in {"marketing", "application", "documentation", "ecommerce", "dashboard"}:
            return value, *lines
        return "unknown", None, None
    if revision == REVIEWED_REVISION and key in REVIEWED_SURFACES and metadata.description:
        surface, phrase = REVIEWED_SURFACES[key]
        description, lines = metadata.description
        if phrase in description:
            return surface, *lines
    return "unknown", None, None


def search_rows(key, raw, name, metadata, sections):
    lines = re.split(r"\r\n|\r|\n", raw.decode("utf-8"))
    if name:
        _, (first, last) = name
        yield key, None, first, last, "name", "\n".join(lines[first - 1 : last]), "", "", ""
    if metadata.description:
        description, (first, last) = metadata.description
        yield key, None, first, last, "description", "", "", description, ""
    for section, span in sections.items():
        first, start, end = span["first"], span["body"], span["direct_last"]
        if span["title"]:
            title = "\n".join(lines[first - 1 : start - 1])
            alias = section.rsplit("/", 1)[-1].split("~")[0].replace("_", " ")
            yield key, section, first, start - 1, "heading", title, alias, "", ""
        # Index direct body paragraphs once, including contiguous table rows.
        paragraph = start
        for line in range(start, end + 2):
            if line <= end and lines[line - 1].strip():
                continue
            if paragraph < line:
                body = "\n".join(lines[paragraph - 1 : line - 1])
                yield key, section, paragraph, line - 1, "body", "", "", "", body
            paragraph = line + 1
