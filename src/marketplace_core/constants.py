"""Shared constants for the marketplace core."""

from __future__ import annotations

import re

#: Default public web base per marketplace (used by ``Item.url``).
MARKETPLACE_BASE_URLS: dict[str, str] = {
    "vinted": "https://www.vinted.co.uk",
    "depop": "https://www.depop.com",
}

# --- Next.js React Server Component (RSC) "flight" stream patterns -----------
#: ``self.__next_f.push([1, "..."])`` chunks carrying the serialised React tree.
PUSH_RE = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', re.DOTALL)
#: ``<script type="application/ld+json">...</script>`` JSON-LD blocks.
LD_JSON_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
