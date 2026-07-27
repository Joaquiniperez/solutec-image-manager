from src.search_ddg import DDGImageSearcher


def test_query_is_sanitized_and_model_drives_relevance():
    assert (
        DDGImageSearcher.sanitize_query("MONITOR / PHILIPS 221V8/55")
        == "MONITOR PHILIPS 221V8 55"
    )
    good = {
        "title": "Monitor Philips 221V8 Full HD",
        "page_url": "https://shop.example/philips-221v8",
        "source": "shop.example",
        "image_url": "https://shop.example/221v8.jpg",
    }
    unrelated = {
        "title": "Printable September calendar",
        "page_url": "https://print.example/calendar",
        "source": "print.example",
        "image_url": "https://print.example/calendar.jpg",
    }
    assert DDGImageSearcher._is_relevant(good, "Philips 221V8 monitor")
    assert not DDGImageSearcher._is_relevant(
        unrelated, "Philips 221V8 monitor"
    )


def test_adult_and_contaminated_domains_are_always_blocked():
    bad = {
        "title": "Adult unrelated result",
        "page_url": "https://xhamster.example/video",
        "source": "xhamster",
        "image_url": "https://xhamster.example/image.jpg",
    }
    assert DDGImageSearcher._is_blocked(bad)
    assert not DDGImageSearcher._is_relevant(bad, "Philips 221V8")


def test_non_adult_offtopic_words_are_penalties_not_hard_blocks():
    candidate = {
        "title": "Philips 221V8 monitor from women owned electronics shop",
        "page_url": "https://shop.example/philips-221v8",
        "source": "shop.example",
        "image_url": "https://shop.example/221v8.jpg",
    }
    assert not DDGImageSearcher._is_blocked(candidate)
    assert DDGImageSearcher._is_relevant(candidate, "Philips 221V8")


def test_search_forces_bing_and_filters_before_returning():
    searcher = DDGImageSearcher(max_results=10)
    calls = []

    class FakeDDGS:
        def images(self, **kwargs):
            calls.append(kwargs)
            return [
                {
                    "title": "Philips 221V8 Monitor",
                    "image": "https://shop.example/221v8.jpg",
                    "url": "https://shop.example/221v8",
                    "source": "shop.example",
                },
                {
                    "title": "Sexy unrelated fashion",
                    "image": "https://bad.example/image.jpg",
                    "url": "https://bad.example",
                    "source": "bad.example",
                },
            ]

    searcher.ddgs = FakeDDGS()
    results = searcher.search_product_images(
        "MONITOR PHILIPS 221V8/55", depth=1
    )
    assert [result["title"] for result in results] == ["Philips 221V8 Monitor"]
    assert calls[0]["backend"] == "bing"
    assert calls[0]["safesearch"] == "on"


def test_search_uses_page_domain_when_source_is_missing():
    searcher = DDGImageSearcher(max_results=10)

    class FakeDDGS:
        def images(self, **kwargs):
            return [
                {
                    "title": "Logitech MX Master 3",
                    "image": "https://assets.logitech.com/mx.png",
                    "url": "https://www.logitech.com/en-us/products/mice/mx-master-3.html",
                    "source": "",
                },
            ]

    searcher.ddgs = FakeDDGS()
    results = searcher.search_images("Mouse Logitech MX Master 3")

    assert results[0]["source"] == "www.logitech.com"


def test_raptor_official_source_is_prioritized_without_ddg_noise():
    searcher = DDGImageSearcher(max_results=10)

    class FakeOfficialSource:
        def search(self, query, limit=8):
            return [
                {
                    "title": "Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy",
                    "image_url": "https://www.raptor-gaming.com.ar/thumb/ram_800x800.png",
                    "page_url": "https://www.raptor-gaming.com.ar/memoria-ddr4-raptor-16gb-3200-mhz-legacy--det--0418582",
                    "source": "raptor-gaming.com.ar",
                    "score": 95.0,
                    "reasons": ["official_source"],
                }
            ]

    class FakeDDGS:
        def images(self, **kwargs):
            return []

    searcher.official_sources = [FakeOfficialSource()]
    searcher.ddgs = FakeDDGS()

    results = searcher.search_product_images(
        "Memoria Ddr4 Raptor 16Gb 3200 Mhz Legacy", depth=1
    )
    assert results
    assert results[0]["source"] == "raptor-gaming.com.ar"
    assert "official_domain" in results[0]["reasons"]


def test_dedupe_keeps_distinct_urls_with_same_title():
    searcher = DDGImageSearcher()

    results = searcher._dedupe_keep_first(
        [
            {"title": "Same product", "image_url": "https://official.test/a.jpg"},
            {"title": "Same product", "image_url": "https://official.test/b.jpg"},
            {"title": "Same product", "image_url": "https://official.test/a.jpg"},
        ]
    )

    assert [result["image_url"] for result in results] == [
        "https://official.test/a.jpg",
        "https://official.test/b.jpg",
    ]


def test_raptor_site_query_is_only_used_for_raptor_products():
    searcher = DDGImageSearcher()

    assert searcher._build_queries("DDR4 8GB RAPTOR 3200MHZ LEGACY")[0].endswith(
        "site:raptor-gaming.com.ar"
    )
    assert "raptor-gaming.com.ar" not in searcher._build_queries(
        "Monitor Philips 221V8"
    )[0]


def test_known_brands_start_with_official_site_queries():
    searcher = DDGImageSearcher()

    assert searcher._build_queries("Mouse Logitech MX Master 3")[0].endswith(
        "site:logitech.com"
    )
    assert searcher._build_queries("Teclado Redragon Kumara")[0].endswith(
        "site:redragonzone.com"
    )
    assert searcher._build_queries("SSD ADATA SU650")[0].endswith("site:adata.com")
