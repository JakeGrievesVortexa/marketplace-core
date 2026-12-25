"""Tests for canonical model helpers (URL building, parsing)."""

from __future__ import annotations

from marketplace_core.types import Item


def make_item(**kw) -> Item:
    base = {
        "id": 1,
        "title": "item",
        "path": "/items/1",
        "price": 10.0,
        "currency": "GBP",
        "service_fee": None,
        "total_price": None,
    }
    base.update(kw)
    return Item(**base)


def test_url_uses_marketplace_base():
    assert make_item().url() == "https://www.vinted.co.uk/items/1"
    depop = make_item(marketplace="depop", path="/products/abc/")
    assert depop.url() == "https://www.depop.com/products/abc/"


def test_url_accepts_explicit_base():
    item = make_item(marketplace="depop", path="/products/abc/")
    assert item.url("https://other.example") == "https://other.example/products/abc/"


def test_from_raw_parses_nested_product_item():
    item = Item.from_raw(
        {
            "productItem": {
                "id": 7,
                "url": "/items/7-x",
                "price": {"amount": "20.00", "currencyCode": "GBP"},
                "title": "Issey shirt",
                "sizeTitle": "M",
                "favouriteCount": 3,
                "user": {"id": 99},
            }
        }
    )
    assert item.id == 7
    assert item.price == 20.0
    assert item.currency == "GBP"
    assert item.size == "M"
    assert item.favourite_count == 3
    assert item.user is not None and item.user.id == 99
