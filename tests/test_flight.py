"""Tests for the React Server Components "flight" parser."""

from __future__ import annotations

from marketplace_core.flight import find_json_ld, find_pagination, flight_blob


def test_flight_blob_decodes_consecutive_chunks():
    html = 'self.__next_f.push([1,"hel"]);self.__next_f.push([1,"lo"]);'
    assert flight_blob(html) == "hello"


def test_flight_blob_empty_when_absent():
    assert flight_blob("<html></html>") == ""


def test_find_pagination():
    blob = 'x{"pagination":{"current_page":2,"total_entries":10,"total_pages":1}}y'
    assert find_pagination(blob) == {
        "current_page": 2,
        "total_entries": 10,
        "total_pages": 1,
    }


def test_find_json_ld():
    html = '<script type="application/ld+json">{"@type": "Product", "name": "x"}</script>'
    assert find_json_ld(html) == [{"@type": "Product", "name": "x"}]
