"""Parsing of Next.js React Server Component (RSC) "flight" data.

Vinted's marketplace web app is a Next.js App Router application. Catalog and
item pages are server-rendered and the data is streamed into the document inside
``self.__next_f.push([1, "..."])`` calls. The concatenation of those string
chunks is a valid JSON string whose decoded value contains the serialised React
tree, including the JSON payloads the server fetched (items, pagination, ...).

We only parse the JSON payloads we care about out of that blob.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .constants import LD_JSON_RE, PUSH_RE


def flight_blob(html: str) -> str:
    """Decode the concatenated ``self.__next_f.push`` chunks into one string."""
    raw = "".join(PUSH_RE.findall(html))
    if not raw:
        return ""
    # The captured chunks are the *contents* of a JSON string literal, so wrapping
    # them back in quotes and json-decoding reverses the escaping.
    return json.loads('"' + raw + '"')


def _balanced(s: str, start: int) -> str | None:
    """Return the balanced ``{...}``/``[...]`` substring starting at ``s[start]``."""
    open_ch = s[start]
    close_ch = "}" if open_ch == "{" else "]"
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(s)):
        c = s[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return s[start : i + 1]
    return None


def _json_after(blob: str, pattern: str, *, array: bool) -> Any | None:
    m = re.search(pattern, blob)
    if not m:
        return None
    start = m.end() - 1
    raw = _balanced(blob, start)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def find_catalog_items(blob: str) -> list[dict]:
    """Find the catalog ``items`` array (list of ``{id, productItem, ...}``).

    There can be several ``"items":[`` in a page; we pick the largest array whose
    entries look like catalog items.
    """
    best: list[dict] = []
    for m in re.finditer(r'"items":\[', blob):
        raw = _balanced(blob, m.end() - 1)
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(parsed, list)
            and parsed
            and isinstance(parsed[0], dict)
            and "productItem" in parsed[0]
            and len(parsed) > len(best)
        ):
            best = parsed
    return best


def find_pagination(blob: str) -> dict | None:
    """Find the ``pagination`` object (current_page, total_entries, ...)."""
    return _json_after(blob, r'"pagination":\{', array=False)


def find_json_ld(html: str) -> list[Any]:
    """Parse all JSON-LD ``<script type="application/ld+json">`` blocks."""
    out = []
    for raw in LD_JSON_RE.findall(html):
        try:
            out.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return out


def find_item_photo_urls(blob: str) -> list[str]:
    """Find the full photo gallery for an item page.

    Item pages embed every photo in a ``"photos":[...]`` array whose entries
    carry ``url`` + ``thumbnails`` (and ``is_main`` for the cover). There can be
    several such arrays (e.g. seller's other items); we take the largest one
    that looks like a gallery.
    """
    best: list[dict] = []
    for m in re.finditer(r'"photos":\[', blob):
        raw = _balanced(blob, m.end() - 1)
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(parsed, list)
            and parsed
            and isinstance(parsed[0], dict)
            and parsed[0].get("url")
            and ("thumbnails" in parsed[0] or "is_main" in parsed[0])
            and len(parsed) > len(best)
        ):
            best = parsed
    return [p["url"] for p in best if isinstance(p, dict) and p.get("url")]


def find_item_detail(blob: str) -> dict | None:
    """Find the full item-detail ``data`` object on an item page."""
    m = re.search(r'\\?"item_id\\?":\\?"?\d+', blob)
    if not m:
        return None
    # The detail payload is nested; walk back to the nearest '{"data":{' wrapper.
    idx = blob.rfind('"data":{', 0, m.start())
    if idx == -1:
        return None
    raw = _balanced(blob, idx + len('"data":'))
    if raw is None:
        return None
    # Item pages double-escape the JSON; try both.
    for candidate in (raw, raw.replace('\\"', '"').replace("\\n", "\n")):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None
