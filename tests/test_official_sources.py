from src.official_sources import (
    RaptorOfficialSource,
    distinctive_numeric_tokens,
    extract_html_images,
    extract_html_links,
)


def test_extract_raptor_links_and_images_from_standard_html():
    html = """
    <a href="memoria-ddr4-raptor-16gb-3200-mhz-legacy--det--0418582">
      Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy
    </a>
    <img src="thumb/ram_800x800.png" alt="Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy">
    """
    links = extract_html_links(html)
    images = extract_html_images(html, "https://www.raptor-gaming.com.ar/product")
    assert links[0]["href"].endswith("--det--0418582")
    assert images[0]["image_url"] == "https://www.raptor-gaming.com.ar/thumb/ram_800x800.png"


def test_raptor_official_source_scrapes_matching_detail_page(monkeypatch):
    brand_html = """
    <a href="memoria-ddr4-raptor-16gb-3200-mhz-legacy--det--0418582">
      Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy
    </a>
    <a href="memoria-ddr4-raptor-8gb-3200-mhz-legacy--det--0418581">
      Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy
    </a>
    """
    detail_html = """
    <div id="img_prod"><div class="sp-wrap">
    <img src="thumb/ram_800x800.png" alt="Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy">
    <img src="thumb/ram_8gb_400x400.png" alt="Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy">
    <img src="thumb/ram_alt_800x800.png" alt="">
    <img src="b/logo.png">
    </div></div>
    """
    source = RaptorOfficialSource()

    def fake_get(url):
        if "raptor--brand--193" in url:
            return brand_html
        return detail_html

    monkeypatch.setattr(source, "_get", fake_get)
    results = source.search("Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy")
    assert len(results) == 2
    assert results[0]["source"] == "raptor-gaming.com.ar"
    assert results[0]["title"].endswith("oficial 1")
    assert results[0]["image_url"].endswith("ram_800x800.png")
    assert results[1]["image_url"].endswith("ram_alt_800x800.png")


def test_distinctive_numeric_tokens_identify_product_variants():
    assert distinctive_numeric_tokens("Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy") == {
        "ddr4",
        "16gb",
        "3200",
    }
    assert distinctive_numeric_tokens("DDR4 8GB RAPTOR 3200MHZ LEGACY") == {
        "ddr4",
        "8gb",
        "3200",
    }


def test_raptor_official_source_keeps_all_detail_images(monkeypatch):
    brand_html = """
    <a href="memoria-ddr4-raptor-8gb-3200-mhz-legacy--det--0418581">
      Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy
    </a>
    """
    detail_html = """
    <div id="img_prod"><div class="sp-wrap">
    <img src="/thumb/ram-front_800x800.png" alt="Memoria Ddr4 Raptor 8Gb 3200 Mhz Legacy">
    <img src="/thumb/ram-side_800x800.jpg">
    <img src="/thumb/ram-back_800x800.png">
    </div></div>
    """
    source = RaptorOfficialSource()

    def fake_get(url):
        if "raptor--brand--193" in url:
            return brand_html
        return detail_html

    monkeypatch.setattr(source, "_get", fake_get)
    results = source.search("DDR4 8GB RAPTOR 3200MHZ LEGACY", limit=10)

    assert [result["image_url"] for result in results] == [
        "https://www.raptor-gaming.com.ar/thumb/ram-front_800x800.png",
        "https://www.raptor-gaming.com.ar/thumb/ram-side_800x800.jpg",
        "https://www.raptor-gaming.com.ar/thumb/ram-back_800x800.png",
    ]
