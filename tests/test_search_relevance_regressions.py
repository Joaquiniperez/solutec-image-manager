"""Product identity regressions: broad specifications cannot identify a SKU."""

import pytest

from src.search_ddg import DDGImageSearcher


QUERY = "DDR4 8GB RAPTOR 3200MHZ LEGACY"


def search_with_candidate(monkeypatch, title, query=QUERY):
    searcher = DDGImageSearcher()
    searcher.official_sources = []
    candidate = {
        "title": title,
        "image_url": "https://shop.example/product.jpg",
        "page_url": "https://shop.example/product",
        "source": "shop.example",
    }
    monkeypatch.setattr(searcher, "search_images", lambda *args, **kwargs: [candidate])
    return searcher.search_product_images(query)


@pytest.mark.parametrize("title", [
    "Kingston DDR4 8GB 3200MHZ desktop memory",
    "Raptor DDR4 16GB 3200MHZ Legacy memory",
    "Raptor DDR4 8GB 2666MHZ Legacy memory",
    "Raptor DDR5 8GB 3200MHZ Legacy memory",
    "DDR4 8GB 3200MHZ generic memory",
])
def test_search_rejects_wrong_brand_or_explicit_variant(monkeypatch, title):
    assert search_with_candidate(monkeypatch, title) == []


@pytest.mark.parametrize("title", [
    "Memoria DDR4 Raptor 8GB 3200MHz Legacy",
    "Raptor DDR4 8 GB 3200 MHz Legacy",
    "Raptor Legacy DDR4 memory product image",
])
def test_search_preserves_matching_and_abbreviated_product_titles(monkeypatch, title):
    assert len(search_with_candidate(monkeypatch, title)) == 1


def test_exact_model_can_identify_product_when_brand_is_omitted(monkeypatch):
    assert search_with_candidate(monkeypatch, "221V8 Full HD monitor", "Philips 221V8 monitor")


def test_different_brand_with_exact_model_is_still_rejected(monkeypatch):
    assert not search_with_candidate(monkeypatch, "Samsung 221V8 monitor", "Philips 221V8 monitor")


def test_memory_kit_capacity_is_not_a_false_conflict(monkeypatch):
    assert search_with_candidate(
        monkeypatch, "Kingston Fury DDR4 2x8GB 3200MHz kit",
        "Kingston Fury DDR4 16GB 3200MHz",
    )
