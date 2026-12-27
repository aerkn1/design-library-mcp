"""Compile source-located design values without constructing YAML objects."""

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter

import yaml

METADATA_KEYS = {"name", "version", "description", "source", "surface", "license", "analyzedBy"}
DIMENSION = re.compile(
    r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(%|px|rem|em|ch|ex|lh|rlh|vw|vh|vmin|vmax|dvw|dvh|svw|svh|lvw|lvh|cm|mm|in|pt|pc|ms|s|deg|rad|grad|turn|fr)",
    re.I,
)
REFERENCE = re.compile(r"\{([^\s{}.]+(?:\.[^\s{}.]+)*)\}")


@dataclass
class Frontmatter:
    name: tuple | None = None
    description: tuple | None = None
    surface: tuple | None = None
    groups: list = field(default_factory=list)
    tokens: list = field(default_factory=list)
    diagnostic: dict | None = None


class InvalidYaml(ValueError):
    def __init__(self, reason, index):
        super().__init__(reason)
        self.index = index


def mapping_entries(node):
    seen = set()
    for key, value in node.value:
        if not isinstance(key, yaml.ScalarNode):
            raise InvalidYaml("unsupported_yaml_key", key.start_mark.index)
        if key.value in seen:
            raise InvalidYaml("duplicate_yaml_key", key.start_mark.index)
        seen.add(key.value)
        yield key, value


class FrontmatterLoader(yaml.SafeLoader):
    """Check each node before descending. Composition never constructs Python values."""

    depth = 0

    def compose_node(self, parent, index):
        event = self.peek_event()
        if isinstance(event, yaml.AliasEvent) or getattr(event, "tag", None):
            raise InvalidYaml("unsupported_yaml_alias_or_tag", event.start_mark.index)
        if self.depth >= 48 and isinstance(event, yaml.CollectionStartEvent):
            raise InvalidYaml("frontmatter_too_deep", event.start_mark.index)
        self.depth += 1
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1


def compile_frontmatter(block):
    if len(block) > 262144:
        return Frontmatter(diagnostic={"reason": "frontmatter_too_large", "lines": [1, 1]})
    # Map character offsets to original file lines (opening delimiter is line one).
    breaks = [m.end() for m in re.finditer(r"\r\n|[\r\n]", block)]

    def line(index):
        return 2 + bisect_right(breaks, index)

    def span(start, value):
        return [line(start), line(max(start, value.end_mark.index - 1))]

    result = Frontmatter()
    nodes = set()

    def walk(node, path, start, included):
        if included:
            nodes.add(path)
        if isinstance(node, yaml.MappingNode):
            for key, child in mapping_entries(node):
                walk(child, (*path, key.value), key.start_mark.index, included)
        elif isinstance(node, yaml.SequenceNode):
            for i, child in enumerate(node.value):
                walk(child, (*path, str(i)), child.start_mark.index, included)
        elif included:
            raw = block[node.start_mark.index : node.end_mark.index]
            token = {"path": path, "raw": raw, "lines": span(start, node)}
            dimension = DIMENSION.fullmatch(node.value)
            if dimension:
                token["unit"] = dimension[1]
            targets = REFERENCE.findall(node.value)
            if targets:
                token["references"] = [{"path": tuple(target.split("."))} for target in targets]
            result.tokens.append(token)

    try:
        root = yaml.compose(block, Loader=FrontmatterLoader)
        if not isinstance(root, yaml.MappingNode):
            raise InvalidYaml("expected_yaml_mapping", 0)
        for key, value in mapping_entries(root):
            start = key.start_mark.index
            included = key.value not in METADATA_KEYS
            if key.value == "name":
                if value.tag != "tag:yaml.org,2002:str" or not 0 < len(value.value) <= 256:
                    raise InvalidYaml("invalid_display_name", start)
                result.name = value.value, span(start, value)
            if key.value == "description" and isinstance(value, yaml.ScalarNode):
                result.description = block[value.start_mark.index : value.end_mark.index], span(start, value)
            if key.value == "surface" and isinstance(value, yaml.ScalarNode):
                result.surface = value.value, span(start, value)
            if included:
                result.groups.append((key.value, line(start)))
            walk(value, (key.value,), start, included)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        n = line(mark.index if mark else 0)
        return Frontmatter(diagnostic={"reason": "malformed_yaml", "lines": [n, n]})
    except InvalidYaml as exc:
        n = line(exc.index)
        return Frontmatter(diagnostic={"reason": str(exc), "lines": [n, n]})

    classify_references(result.tokens, nodes)
    return result


def classify_references(tokens, nodes):
    """Classify scalar dependencies, including multiple targets in CSS shorthands."""
    edges = {t["path"]: [ref["path"] for ref in t["references"]] for t in tokens if "references" in t}
    order = TopologicalSorter(edges)
    try:
        order.prepare()
    except CycleError:
        # Independent acyclic branches remain available through get_ready().
        pass
    statuses = {}
    while ready := order.get_ready():
        for path in ready:
            if path not in nodes or any(statuses[target] == "unresolved" for target in edges.get(path, ())):
                statuses[path] = "unresolved"
            else:
                statuses[path] = "present"
        order.done(*ready)
    for token in tokens:
        for reference in token.get("references", ()):
            reference["status"] = statuses.get(reference["path"], "cycle")
