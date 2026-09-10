"""Gallery isolation and partial failures, with sanitized official-page markup."""

from pathlib import Path

import requests

from src.official_sources import RaptorOfficialSource, extract_html_images


QUERY = "DDR4 8GB RAPTOR 3200MHZ LEGACY"
BRAND = '<a href="ram--det--1">Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy</a>'


def test_official_gallery_uses_all_originals_and_excludes_related_products(monkeypatch):
    detail = (Path(__file__).parent / "fixtures" / "raptor_product_gallery.html").read_text(encoding="utf-8")
    source = RaptorOfficialSource()
    monkeypatch.setattr(source, "_get", lambda url: BRAND if "--brand--" in url else detail)

    results = source.search(QUERY, limit=10)

    assert [result["image_url"] for result in results] == [
        "https://www.raptor-gaming.com.ar/images/ram-front.png",
        "https://www.raptor-gaming.com.ar/images/ram-side.jpg",
        "https://www.raptor-gaming.com.ar/images/ram-back.png",
    ]
    assert all(result["page_url"].endswith("ram--det--1") for result in results)


def test_unknown_page_layout_does_not_label_related_products_as_official(monkeypatch):
    source = RaptorOfficialSource()
    detail = '<aside><img src="mouse.jpg" alt=""></aside>'
    monkeypatch.setattr(source, "_get", lambda url: BRAND if "--brand--" in url else detail)

    assert source.search(QUERY) == []


def test_lazy_load_uses_real_image_before_loading_placeholder():
    images = extract_html_images(
        '<img src="/loading.gif" data-src="/ram-front.jpg" alt="RAM">',
        "https://official.example/product",
    )
    assert images == [{"image_url": "https://official.example/ram-front.jpg", "title": "RAM"}]


def test_one_failed_detail_page_preserves_successful_gallery(monkeypatch):
    source = RaptorOfficialSource()
    brand = BRAND + '<a href="ram--det--2">Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy</a>'
    calls = []

    def fake_get(url):
        calls.append(url)
        if "--brand--" in url:
            return brand
        if url.endswith("--det--2"):
            raise requests.Timeout("fixture timeout")
        return '<div id="img_prod"><div class="sp-wrap"><img src="/ram.jpg"></div></div>'

    monkeypatch.setattr(source, "_get", fake_get)

    assert [item["image_url"] for item in source.search(QUERY)] == [
        "https://www.raptor-gaming.com.ar/ram.jpg",
    ]
    assert len(calls) == 3


def test_failure_before_success_does_not_skip_remaining_pages(monkeypatch):
    source = RaptorOfficialSource()
    brand = BRAND + '<a href="ram--det--2">Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy</a>'

    def fake_get(url):
        if "--brand--" in url:
            return brand
        if url.endswith("--det--1"):
            raise requests.Timeout("fixture timeout")
        return '<div id="img_prod"><div class="sp-wrap"><img src="/ram.jpg"></div></div>'

    monkeypatch.setattr(source, "_get", fake_get)
    assert len(source.search(QUERY)) == 1
