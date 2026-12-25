"""Marketplace client registry.

The deal pipeline (search -> seller filter -> tag OCR -> price score -> notify)
is deliberately source-agnostic. It only ever talks to a **marketplace client**
that implements the :class:`~marketplace_core.types.Marketplace` protocol and
returns the canonical models in :mod:`marketplace_core.types`, so adding a new
source means implementing that protocol rather than touching the pipeline.

Clients self-register through the ``marketplace.clients`` **entry-point group**,
which keeps this package free of any marketplace-specific import (importing a
client here would be circular, and would force every consumer to install every
client)::

    # in vinted_client's pyproject.toml
    [project.entry-points."marketplace.clients"]
    vinted = "vinted_client.client:VintedClient"

    # in depop_client's pyproject.toml
    [project.entry-points."marketplace.clients"]
    depop = "depop_client.client:DepopClient"

Anything can also register at runtime with :func:`register_marketplace`.
"""

from __future__ import annotations

import logging
from importlib.metadata import entry_points

from .types import Marketplace, MarketplaceFactory

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "marketplace.clients"

_FACTORIES: dict[str, MarketplaceFactory] = {}
_DISCOVERED = False


def register_marketplace(name: str, factory: MarketplaceFactory) -> None:
    """Register a client factory under ``name`` (last registration wins)."""
    _FACTORIES[name.lower()] = factory


def available_marketplaces() -> list[str]:
    _discover()
    return sorted(_FACTORIES)


def client_for(name: str, **kwargs) -> Marketplace:
    """Build a marketplace client by name.

    Installed clients are discovered lazily from the ``marketplace.clients``
    entry-point group the first time this is called, so importing
    :mod:`marketplace_core` never pulls in Playwright (needed only by Depop) or
    any other optional dependency.
    """
    key = (name or "vinted").lower()
    _discover()
    try:
        factory = _FACTORIES[key]
    except KeyError:
        raise ValueError(
            f"unknown marketplace {name!r}; available: {available_marketplaces()}"
        ) from None
    return factory(**kwargs)


def _discover() -> None:
    """Load any installed clients that advertise the entry point (once)."""
    global _DISCOVERED
    if _DISCOVERED:
        return
    _DISCOVERED = True
    try:
        eps = entry_points(group=ENTRY_POINT_GROUP)
    except TypeError:  # pragma: no cover - Python < 3.10 fallback
        eps = entry_points().get(ENTRY_POINT_GROUP, [])  # type: ignore[attr-defined]
    for ep in eps:
        if ep.name in _FACTORIES:
            continue
        try:
            register_marketplace(ep.name, ep.load())
        except Exception:  # noqa: BLE001 - a broken/optional client must not
            logger.debug("failed to load marketplace client %r", ep.name, exc_info=True)
