"""Heading keys shared by compilation and exact section and component selection."""
import re


SEGMENT = r"\w+(?:~(?:[2-9]|[1-9][0-9]+))?"
SECTION_KEY = re.compile(rf"{SEGMENT}(?:/{SEGMENT})*")


def heading_key(title):
    words = re.sub(r"^\d+[.)]\s*", "", title).casefold()
    slug = re.sub(r"[^\w]+", "_", words).strip("_") or "section"
    return {"elevation_depth": "elevation", "top_navigation": "navigation"}.get(slug, slug)


def component_alias(key):
    return {"nav": "navigation", "form": "forms", "inputs_forms": "forms"}.get(key, key)
