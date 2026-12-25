"""Exceptions shared by the marketplace clients."""

from __future__ import annotations


class MarketplaceError(Exception):
    """Base error for every marketplace client."""


#: Backwards-compatible alias (Vinted was the original client).
VintedError = MarketplaceError


class AuthError(MarketplaceError):
    """Authentication / authorisation failure (HTTP 401/403)."""


class NotFound(MarketplaceError):
    """HTTP 404 from a marketplace API host."""


class RateLimited(MarketplaceError):
    """HTTP 429 - slow down / anti-bot."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class AntiBotError(MarketplaceError):
    """Blocked by Cloudflare / DataDome / fingerprinting challenge."""
