"""Shared wire encoding and continuation for ordered, indivisible evidence records."""

import hashlib
import json
import re


def selector_preview(keys, byte_limit, limit=None):
    """Bound the default JSON array representation used for catalog and hit previews."""
    result = []
    size = 2  # brackets
    for key in keys:
        size += len(json.dumps(key)) + (2 if result else 0)
        if size > byte_limit or len(result) == limit:
            break
        result.append(key)
    return result


def encode_page(payload):
    # The estimate is always the final field. Serialize the evidence exactly once.
    payload.pop("estimated_tokens", None)
    prefix = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)[:-1] + ',"estimated_tokens":'
    size = len(prefix.encode()) + 1  # closing brace
    estimate = (size + 1 + 3) // 4
    while (adjusted := (size + len(str(estimate)) + 3) // 4) != estimate:
        estimate = adjusted
    payload["estimated_tokens"] = estimate
    return prefix + str(estimate) + "}"


class PositionCursor:
    """Resume a unit in an ordered selection, optionally inside its source text."""

    def __init__(self, scope):
        self.scope = scope

    def encode(self, index, position):
        checksum = hashlib.sha256(f"{self.scope}:{index}:{position}".encode()).hexdigest()[:24]
        return f"{index}.{position}.{checksum}"

    def decode(self, cursor, count):
        if cursor is None:
            return 0, 0
        match = re.fullmatch(r"(\d{1,10})\.(\d{1,12})\.[a-f0-9]{24}", cursor)
        if match:
            index, position = map(int, match.groups())
            if index < count and cursor == self.encode(index, position):
                return index, position
        raise ValueError("invalid_cursor: replay the original request")


class OffsetCursor:
    def __init__(self, scope):
        self.scope = scope

    def encode(self, offset):
        digest = hashlib.sha256(f"{self.scope}:{offset}".encode()).hexdigest()[:24]
        return f"{offset}.{digest}"

    def offset(self, cursor):
        if cursor is None:
            return 0
        match = re.fullmatch(r"([1-9][0-9]{0,9})\.[a-f0-9]{24}", cursor)
        if not match or cursor != self.encode(int(match[1])):
            raise ValueError("invalid_cursor: replay the original request")
        return int(match[1])


def whole_entries(revision, entries, budget, cursors, offset, *, next_uri=None, include_uri=False):
    """Entries start at offset. Pack complete items or gaps and account for lookahead."""
    stream = iter(entries)
    current = next(stream, None)
    if offset and current is None:
        raise ValueError("invalid_cursor: restart the request")
    payload = dict(snapshot=revision, items=[], gaps=[], truncated=False, next_cursor=None)
    if include_uri:
        payload["next_uri"] = None
    if current is None:
        return encode_page(payload)
    accepted = None
    while current is not None:
        bucket, item = current[:2]
        payload[bucket].append(item)
        # A cited limitation travels on the same page as the evidence it qualifies.
        if len(current) == 3:
            payload["gaps"].extend(current[2])
        following = next(stream, None)
        offset += 1
        follow = cursors.encode(offset) if following is not None else None
        payload.update(truncated=bool(follow), next_cursor=follow)
        if next_uri and follow:
            payload["next_uri"] = next_uri(follow)
        elif include_uri:
            payload["next_uri"] = None
        encoded = encode_page(payload)
        if payload["estimated_tokens"] > budget:
            break
        accepted = encoded
        current = following
    if accepted is None:
        raise ValueError("budget_too_small: increase max_tokens for a complete evidence record")
    return accepted
