"""Tests for the SQLite JSON cache."""

from __future__ import annotations

from marketplace_core.cache import Cache


def test_set_get_delete(tmp_path):
    cache = Cache(tmp_path / "cache.sqlite3")
    assert cache.get("ns", "missing") is None
    cache.set("ns", "a", {"x": 1})
    assert cache.get("ns", "a") == {"x": 1}
    cache.delete("ns", "a")
    assert cache.get("ns", "a") is None


def test_ttl_expiry(tmp_path):
    cache = Cache(tmp_path / "cache.sqlite3")
    cache.set("ns", "a", 1, ttl=-1)
    assert cache.get("ns", "a") is None


def test_get_or_set_and_keys(tmp_path):
    cache = Cache(tmp_path / "cache.sqlite3")
    calls = []

    def factory():
        calls.append(1)
        return 42

    assert cache.get_or_set("ns", "a", factory) == 42
    assert cache.get_or_set("ns", "a", factory) == 42
    assert len(calls) == 1
    assert cache.keys("ns") == ["a"]
