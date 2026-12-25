"""Tests for the client registry (runtime registration + entry-point discovery)."""

from __future__ import annotations

import pytest

from marketplace_core import marketplace as registry


class FakeClient:
    name = "fake"
    supports_seller_profiles = True
    base_url = "https://fake.example"
    cache = None
    default_size_catalog = "men"


@pytest.fixture(autouse=True)
def _clean_registry(monkeypatch):
    """Isolate each test from the process-wide registry state."""
    monkeypatch.setattr(registry, "_FACTORIES", {})
    monkeypatch.setattr(registry, "_DISCOVERED", True)  # skip real entry points by default
    yield


def test_register_and_build():
    registry.register_marketplace("fake", lambda **kw: FakeClient())
    assert "fake" in registry.available_marketplaces()
    assert registry.client_for("fake").name == "fake"


def test_unknown_marketplace_raises():
    with pytest.raises(ValueError, match="unknown marketplace"):
        registry.client_for("ebay")


def test_entry_point_discovery(monkeypatch):
    class FakeEntryPoint:
        name = "fake"
        group = registry.ENTRY_POINT_GROUP

        def load(self):
            return lambda **kw: FakeClient()

    monkeypatch.setattr(registry, "_DISCOVERED", False)
    monkeypatch.setattr(registry, "entry_points", lambda group=None: [FakeEntryPoint()])

    assert registry.client_for("fake").name == "fake"


def test_broken_entry_point_is_ignored(monkeypatch):
    class BrokenEntryPoint:
        name = "broken"
        group = registry.ENTRY_POINT_GROUP

        def load(self):
            raise ImportError("optional dependency missing")

    monkeypatch.setattr(registry, "_DISCOVERED", False)
    monkeypatch.setattr(registry, "entry_points", lambda group=None: [BrokenEntryPoint()])

    # Discovery must not blow up just because one optional client is unavailable.
    assert registry.available_marketplaces() == []
