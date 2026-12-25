"""Shared core for the marketplace clients and the deal pipeline.

This package holds everything the client libraries (``vinted_client``,
``depop_client``) and the pipeline (``deals``) have in common:

* the canonical listing models (:mod:`marketplace_core.types`),
* the :class:`~marketplace_core.types.Marketplace` protocol and the
  ``client_for`` registry,
* the SQLite :class:`~marketplace_core.cache.Cache`,
* shared exceptions,
* the React Server Components "flight" parser used by both clients.

Keeping these here means the client libraries never depend on the pipeline, and
the pipeline never depends on a specific marketplace.
"""

from .cache import Cache, default_cache_dir
from .exceptions import (
    AntiBotError,
    AuthError,
    MarketplaceError,
    NotFound,
    RateLimited,
    VintedError,
)
from .marketplace import available_marketplaces, client_for, register_marketplace
from .types import (
    Brand,
    Item,
    ItemDetail,
    Marketplace,
    MarketplaceFactory,
    Pagination,
    SearchResult,
    SizeOption,
    User,
    UserProfile,
    Verification,
)

__all__ = [
    "AntiBotError",
    "AuthError",
    "Brand",
    "Cache",
    "Item",
    "ItemDetail",
    "Marketplace",
    "MarketplaceError",
    "MarketplaceFactory",
    "NotFound",
    "Pagination",
    "RateLimited",
    "SearchResult",
    "SizeOption",
    "User",
    "UserProfile",
    "Verification",
    "VintedError",
    "available_marketplaces",
    "client_for",
    "default_cache_dir",
    "register_marketplace",
]
