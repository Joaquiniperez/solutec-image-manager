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
