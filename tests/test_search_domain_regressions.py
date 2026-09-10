import pytest

from src.search_ddg import DDGImageSearcher


@pytest.mark.parametrize("page_url", [
    "https://shop.example/products/philips.com/221v8",
    "https://philips.com.shop.example/221v8",
    "https://fakephilips.com/221v8",
    "https://philips.com@shop.example/221v8",
    "https://shop.example/221v8?source=philips.com",
])
def test_official_bonus_requires_a_real_official_hostname(page_url):
    scored = DDGImageSearcher()._score_candidate(
        {"title": "Philips 221V8 monitor", "page_url": page_url}, ["philips", "221v8"]
    )
    assert "official_domain" not in scored["reasons"]


@pytest.mark.parametrize("page_url", [
    "https://philips.com/221v8",
    "https://www.philips.com/221v8",
    "https://www.philips.com:443/221v8",
    "https://www.philips.com./221v8",
])
def test_official_bonus_preserves_real_domain_and_subdomains(page_url):
    scored = DDGImageSearcher()._score_candidate(
        {"title": "Philips 221V8 monitor", "page_url": page_url}, ["philips", "221v8"]
    )
    assert "official_domain" in scored["reasons"]
