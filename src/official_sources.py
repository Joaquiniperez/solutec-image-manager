"""Official brand image sources.

These sources complement the generic image search when a brand official site is
known and easy to scrape with the Python standard library.
"""

from __future__ import annotations

import html
import logging
import re
from difflib import SequenceMatcher
from html.parser import HTMLParser
from typing import Dict, List
from urllib.parse import urljoin, urlparse

import requests


logger = logging.getLogger(__name__)

RAPTOR_BASE_URL = "https://www.raptor-gaming.com.ar/"
RAPTOR_BRAND_URL = urljoin(RAPTOR_BASE_URL, "raptor--brand--193")


def normalize_text(value: object) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(value or "").lower()))


def extract_html_links(page_html: str) -> List[Dict[str, str]]:
    links: List[Dict[str, str]] = []
    for match in re.finditer(
        r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>",
        page_html,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        href = html.unescape(match.group(1))
        text = re.sub(r"<[^>]+>", " ", match.group(2))
        text = " ".join(html.unescape(text).split())
        if href and text:
            links.append({"href": href, "title": text})
    return links


class _ImageParser(HTMLParser):
    """Track actual gallery ancestors instead of matching every image on a page."""

    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr",
    }

    def __init__(self, base_url: str, gallery_only: bool):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.gallery_only = gallery_only
        self.stack = []
        self.images: List[Dict[str, str]] = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag not in self.VOID_TAGS:
            self.stack.append((tag, attributes))
        if tag != "img":
            return
        if self.gallery_only and not (
            any(item.get("id") == "img_prod" for _, item in self.stack)
            and any("sp-wrap" in (item.get("class") or "").split() for _, item in self.stack)
        ):
            return

        sources = []
        if self.gallery_only:
            # Smoothproducts links to the original; the img itself is only 800px.
            href = next((item.get("href") for name, item in reversed(self.stack) if name == "a"), None)
            if href and re.search(r"\.(?:png|jpe?g|webp|gif)$", urlparse(href).path, re.IGNORECASE):
                sources.append(href)
        sources.extend([attributes.get("data-src"), attributes.get("src")])
        for src in sources:
            if not src:
                continue
            url = urljoin(self.base_url, src.strip())
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                continue
            filename = parsed.path.rsplit("/", 1)[-1].lower()
            if any(skip in filename for skip in ("logo", "loading", "afip", "isologo")):
                continue
            label = (attributes.get("alt") or attributes.get("title") or "").strip()
            self.images.append({"image_url": url, "title": label})
            break

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID_TAGS:
            self.handle_endtag(tag)


def extract_html_images(
    page_html: str, base_url: str, *, gallery_only: bool = False
) -> List[Dict[str, str]]:
    parser = _ImageParser(base_url, gallery_only)
    parser.feed(page_html)
    parser.close()
    return parser.images


def distinctive_numeric_tokens(value: str) -> set[str]:
    """Tokens like 16gb, ddr4, 3200, m68 that disambiguate product variants."""
    tokens: set[str] = set()
    for token in normalize_text(value).split():
        if not any(char.isdigit() for char in token) or len(token) < 2:
            continue
        compact_unit = re.fullmatch(
            r"(\d+)(mhz|ghz|gb|tb|mb|w|mm|dpi|hz)", token
        )
        if compact_unit:
            unit = compact_unit.group(2)
            if unit in {"mhz", "ghz", "hz"}:
                tokens.add(compact_unit.group(1))
            else:
                tokens.add(token)
            continue
        tokens.add(token)
    return tokens


class RaptorOfficialSource:
    """Scrape Raptor's official site and return official product images."""

    source_name = "raptor-gaming.com.ar"

    def __init__(self, timeout: int = 12):
        self.timeout = timeout
        self.session = requests.Session()

    def _get(self, url: str) -> str:
        response = self.session.get(
            url,
            timeout=self.timeout,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36"
                )
            },
        )
        response.raise_for_status()
        return response.text

    @staticmethod
    def _link_score(query: str, title: str) -> float:
        query_norm = normalize_text(query)
        title_norm = normalize_text(title)
        if not query_norm or not title_norm:
            return 0.0
        query_tokens = set(query_norm.split())
        title_tokens = set(title_norm.split())
        overlap = len(query_tokens.intersection(title_tokens)) / max(1, len(query_tokens))
        ratio = SequenceMatcher(None, query_norm, title_norm).ratio()
        return max(overlap, ratio)

    def search(self, query: str, limit: int = 8) -> List[Dict[str, str]]:
        if "raptor" not in normalize_text(query):
            return []

        try:
            brand_html = self._get(RAPTOR_BRAND_URL)
            candidate_links = []
            query_required_tokens = distinctive_numeric_tokens(query)
            for link in extract_html_links(brand_html):
                href = link["href"]
                if "--det--" not in href:
                    continue
                if query_required_tokens:
                    title_tokens = set(normalize_text(link["title"]).split())
                    if not query_required_tokens.issubset(title_tokens):
                        continue
                score = self._link_score(query, link["title"])
                if score >= 0.35:
                    candidate_links.append((score, link))
            candidate_links.sort(key=lambda item: item[0], reverse=True)

            results: List[Dict[str, str]] = []
            seen = set()
            for _, link in candidate_links[:4]:
                page_url = urljoin(RAPTOR_BASE_URL, link["href"])
                try:
                    detail_html = self._get(page_url)
                except requests.RequestException as exc:
                    logger.warning("Raptor detail page failed for %s: %s", page_url, exc)
                    continue
                required_tokens = distinctive_numeric_tokens(link["title"])
                for image_index, image in enumerate(
                    extract_html_images(detail_html, page_url, gallery_only=True), start=1
                ):
                    image_url = image["image_url"]
                    if image_url in seen:
                        continue
                    seen.add(image_url)
                    title = image["title"] or link["title"]
                    if image["title"] and required_tokens:
                        image_tokens = set(normalize_text(image["title"]).split())
                        if not required_tokens.issubset(image_tokens):
                            continue
                    results.append(
                        {
                            "title": f"{title} - oficial {image_index}"[:200],
                            "image_url": image_url,
                            "page_url": page_url,
                            "source": self.source_name,
                            "score": 95.0,
                            "reasons": ["official_source"],
                        }
                    )
                    if len(results) >= limit:
                        return results
            return results
        except Exception as exc:
            logger.warning("Raptor official source failed for %r: %s", query, exc)
            return []
