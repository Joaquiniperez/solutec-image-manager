"""DuckDuckGo image search module with ecommerce-oriented queries and scoring."""

from typing import List, Dict, Optional
from urllib.parse import urlparse
from ddgs import DDGS
import re
import time
import logging

from src.official_sources import RaptorOfficialSource

logger = logging.getLogger(__name__)

SEARCH_CACHE_VERSION = "safe-v7-official-gallery-host"


class DDGImageSearcher:
    """Handles image search using DuckDuckGo (DDGS) with ecommerce-focused queries and scoring.

    Features:
    - Generates query variations for product searches
    - Supports search depths: quick(1), wide(3), deep(5)
    - Scores candidates based on token matches, domain signals and keyword heuristics
    """

    NEGATIVE_TERMS = [
        'review', 'unboxing', 'video', 'setup', 'wallpaper', 'manual', 'driver',
        'logo', 'icon', 'persona', 'people', 'hands',
        'fashion', 'outfit', 'dress', 'woman', 'women', 'girl', 'girls',
        'calendar', 'printable',
    ]
    BLOCKED_TERMS = {
        "porn", "porno", "xxx", "sex", "sexy", "nude", "naked", "hentai",
        "lesbian", "escort", "lingerie", "tits", "pussy", "fuck", "adult",
    }
    BLOCKED_DOMAINS = {
        "xhamster", "pornhub", "redtube", "xnxx", "xvideos", "pictoa",
        "coedcherry", "pinterest", "pinimg",
    }
    BRAND_OFFICIAL_DOMAINS = {
        "adata": ["adata.com"],
        "asus": ["asus.com", "rog.asus.com"],
        "genius": ["geniusnet.com"],
        "kingston": ["kingston.com"],
        "logitech": ["logitech.com", "logitechg.com"],
        "philips": ["philips.com"],
        "raptor": ["raptor-gaming.com.ar"],
        "razer": ["razer.com"],
        "redragon": ["redragonzone.com", "redragonshop.com"],
        "samsung": ["samsung.com"],
        "sandisk": ["sandisk.com", "westerndigital.com"],
        "seagate": ["seagate.com"],
        "trust": ["trust.com"],
        "western": ["westerndigital.com"],
        "wd": ["westerndigital.com"],
        "xpg": ["xpg.com", "adata.com"],
    }
    OFFICIAL_DOMAINS = {
        domain
        for domains in BRAND_OFFICIAL_DOMAINS.values()
        for domain in domains
    }
    GENERIC_TERMS = {
        "monitor", "teclado", "mouse", "producto", "product", "imagen", "image",
        "hdmi", "vga", "usb", "led", "full", "fhd", "gab", "perf", "slim",
        "tec", "mou", "black", "white",
    }

    POSITIVE_TERMS = [
        'product', 'producto', 'white background', 'fondo blanco', 'official'
    ]

    def __init__(self, max_results: int = 20, timeout: int = 10):
        self.max_results = max_results
        self.timeout = timeout
        self.ddgs = DDGS()
        self.official_sources = [RaptorOfficialSource(timeout=timeout)]

    def _build_queries(self, base: str) -> List[str]:
        """Return the ordered list of ecommerce-oriented queries for a base term."""
        q = self.sanitize_query(base)
        query_tokens = set(q.lower().split())
        official_domains = [
            domain
            for brand, domains in self.BRAND_OFFICIAL_DOMAINS.items()
            if brand in query_tokens
            for domain in domains
        ]
        queries = [
            f"{q} official",
            f"{q} official product image",
            f"{q} producto oficial",
            f"{q} product",
            f"{q} ecommerce",
            f"{q} ficha técnica",
            f"{q} comprar",
        ]
        for domain in reversed(official_domains):
            queries.insert(0, f"{q} site:{domain}")
        return queries

    @staticmethod
    def sanitize_query(value: str) -> str:
        """Remove operators/punctuation that can corrupt image-engine queries."""
        return " ".join(re.findall(r"[A-Za-zÀ-ÿ0-9]+", str(value or ""))).strip()

    @classmethod
    def _normalized_tokens(cls, value: str) -> List[str]:
        value = re.sub(
            r"(\d)[\s_-]+(mhz|ghz|gb|tb|mb|hz)\b", r"\1\2",
            str(value or "").lower(),
        )
        return re.findall(r"[a-z0-9]+", value)

    @staticmethod
    def _is_specification(token: str) -> bool:
        return bool(re.fullmatch(
            r"(?:g?ddr\d+|\d+(?:mhz|ghz|hz|gb|tb|mb|w|mm|dpi|p))", token
        ))

    @classmethod
    def _model_tokens(cls, value: str) -> List[str]:
        return [
            token
            for token in cls._normalized_tokens(value)
            if len(token) >= 4
            and any(char.isalpha() for char in token)
            and any(char.isdigit() for char in token)
            and not cls._is_specification(token)
        ]

    @classmethod
    def _distinctive_tokens(cls, value: str) -> List[str]:
        model_tokens = cls._model_tokens(value)
        if model_tokens:
            return model_tokens
        return [
            token
            for token in cls._normalized_tokens(value)
            if len(token) >= 4 and token not in cls.GENERIC_TERMS
            and not cls._is_specification(token)
        ][:4]

    @classmethod
    def _brands(cls, value: str) -> set[str]:
        return {
            "western" if token == "wd" else token
            for token in cls._normalized_tokens(value)
            if token in cls.BRAND_OFFICIAL_DOMAINS
        }

    @classmethod
    def _variant_specs(cls, value: str) -> Dict[str, set]:
        """Extract explicit variant claims; missing claims are not conflicts."""
        normalized = " ".join(cls._normalized_tokens(value))
        capacity_units = {"mb": 1, "gb": 1024, "tb": 1024 ** 2}
        frequencies = {"hz": 1, "mhz": 10 ** 6, "ghz": 10 ** 9}
        capacities = {
            int(number) * capacity_units[unit]
            for number, unit in re.findall(r"\b(\d+)(mb|gb|tb)\b", normalized)
        }
        # A 2x8GB kit is also a valid 16GB product, not an 8GB contradiction.
        capacities.update(
            int(count) * int(number) * capacity_units[unit]
            for count, number, unit in re.findall(
                r"\b(\d+)\s*x\s*(\d+)(mb|gb|tb)\b", normalized
            )
        )
        return {
            "capacity": capacities,
            "frequency": {
                int(number) * frequencies[unit]
                for number, unit in re.findall(r"\b(\d+)(mhz|ghz|hz)\b", normalized)
            },
            "memory_generation": set(re.findall(r"\bg?ddr\d+\b", normalized)),
        }

    @classmethod
    def _is_blocked(cls, candidate: Dict[str, str]) -> bool:
        haystack = " ".join(
            str(candidate.get(key, "")).lower()
            for key in ("title", "page_url", "source", "image_url")
        )
        words = set(re.findall(r"[a-z]+", haystack))
        return bool(words.intersection(cls.BLOCKED_TERMS)) or any(
            domain in haystack for domain in cls.BLOCKED_DOMAINS
        )

    @classmethod
    def _is_relevant(cls, candidate: Dict[str, str], query: str) -> bool:
        if cls._is_blocked(candidate):
            return False
        haystack = " ".join(
            str(candidate.get(key, "")).lower()
            for key in ("title", "page_url", "source", "image_url")
        )
        query_brands = cls._brands(query)
        title_brands = cls._brands(candidate.get("title", ""))
        if query_brands and title_brands and query_brands.isdisjoint(title_brands):
            return False
        models = cls._model_tokens(query)
        if (
            query_brands
            and query_brands.isdisjoint(cls._brands(haystack))
            and not any(model in haystack for model in models)
        ):
            return False

        requested_specs = cls._variant_specs(query)
        title_specs = cls._variant_specs(candidate.get("title", ""))
        metadata_specs = cls._variant_specs(haystack)
        for kind, requested in requested_specs.items():
            claimed = title_specs[kind] or metadata_specs[kind]
            if requested and claimed and requested.isdisjoint(claimed):
                return False

        haystack = " ".join(cls._normalized_tokens(haystack))
        distinctive = cls._distinctive_tokens(query)
        if distinctive:
            return any(token in haystack for token in distinctive)
        query_tokens = {
            token.lower()
            for token in re.findall(r"[A-Za-z0-9]+", query)
            if len(token) >= 3 and token.lower() not in cls.GENERIC_TERMS
        }
        return len({token for token in query_tokens if token in haystack}) >= 2

    def _dedupe_keep_first(self, items: List[Dict[str, str]]) -> List[Dict[str, str]]:
        seen_urls = set()
        seen_titles = set()
        out = []
        for it in items:
            url_key = it.get('image_url') or it.get('page_url')
            title_key = re.sub(r"\W+", " ", it.get("title", "").lower()).strip()
            if not url_key and not title_key:
                continue
            if url_key and url_key in seen_urls:
                continue
            if not url_key and title_key and title_key in seen_titles:
                continue
            if url_key:
                seen_urls.add(url_key)
            if title_key:
                seen_titles.add(title_key)
            out.append(it)
        return out

    def _score_candidate(self, candidate: Dict[str, str], search_tokens: List[str]) -> Dict[str, any]:
        """Compute a heuristic score (0-100) for a candidate and reasons list."""
        score = 0.0
        reasons = []

        title = (candidate.get('title') or '').lower()
        page = (candidate.get('page_url') or '').lower()
        source = (candidate.get('source') or '').lower()
        image_url = (candidate.get('image_url') or '').lower()

        # Token match score (up to 40)
        token_matches = 0
        for t in search_tokens:
            if t and (t in title or t in page or t in image_url or t in source):
                token_matches += 1
        token_score = (token_matches / max(1, len(search_tokens))) * 40
        score += token_score
        if token_score > 0:
            reasons.append(f"tokens:{token_matches}")

        # Domain signals
        domain = ''
        try:
            domain = (urlparse(page).hostname or "").lower().rstrip(".")
        except Exception:
            domain = ''

        if any(
            domain == official or domain.endswith("." + official)
            for official in self.OFFICIAL_DOMAINS
        ):
            score += 35
            reasons.append("official_domain")

        if 'mercadolibre' in domain or 'mercadolibre' in source or 'mercadolibre' in page:
            score += 15
            reasons.append('mercadolibre')

        # Official domain or official word in title/page
        if 'official' in title or 'official' in page or domain.startswith('www.') and 'official' in domain:
            score += 20
            reasons.append('official')

        # Positive keywords
        pos_count = 0
        for p in ['product', 'producto', 'white background', 'fondo blanco']:
            if p in title or p in page or p in source:
                pos_count += 1
        if pos_count:
            add = min(15, pos_count * 6)
            score += add
            reasons.append(f'pos_kw:{pos_count}')

        # Negative keywords reduce score
        neg_count = 0
        for n in self.NEGATIVE_TERMS:
            if n in title or n in page or n in source:
                neg_count += 1
        if neg_count:
            penalty = min(30, neg_count * 10)
            score -= penalty
            reasons.append(f'neg_kw:{neg_count}')

        # Normalize
        score = max(0.0, min(100.0, score))

        candidate['score'] = round(score, 1)
        candidate['reasons'] = reasons
        return candidate

    def search_images(self, query: str, max_results: Optional[int] = None) -> List[Dict[str, str]]:
        """Search for images using DDG directly for a single query."""
        if max_results is None:
            max_results = self.max_results
        for attempt in range(3):
          try:
            results = []
            # ddgs >= 9 renamed the first argument from ``keywords`` to ``query``.
            search_results = self.ddgs.images(
                query=query,
                max_results=max_results,
                safesearch="on",
                backend="bing",
            )
            for result in search_results:
                try:
                    image_data = {
                        'title': result.get('title', '')[:200],
                        'image_url': result.get('image', ''),
                        'page_url': result.get('url', result.get('source', '')),
                        'source': (
                            result.get('source')
                            or urlparse(result.get('url', '')).netloc
                        )[:200]
                    }
                    if image_data['image_url']:
                        results.append(image_data)
                except Exception:
                    continue
            return results
          except Exception as exc:
            if attempt == 2:
                logger.warning("DuckDuckGo image search failed after retries: %s", exc)
                return []
            time.sleep(0.75 * (2 ** attempt))
        return []

    def search_product_images(self, product_name: str, search_term: Optional[str] = None, depth: int = 1) -> List[Dict[str, any]]:
        """
        Search for product images using a set of ecommerce-focused queries.

        Args:
            product_name: Product name from CSV
            search_term: optional custom term to use instead
            depth: number of query variants to run (1,3,5)
        Returns:
            List of candidate dicts with 'image_url', 'page_url', 'title', 'source', 'score', 'reasons'
        """
        base = self.sanitize_query(search_term if search_term else product_name)
        if not base:
            return []
        queries = self._build_queries(base)

        # Determine how many queries to run based on depth
        if depth <= 1:
            use_queries = [queries[0]]
        elif depth <= 3:
            use_queries = queries[:3]
        else:
            use_queries = queries[:5]

        all_results = []
        for source in self.official_sources:
            all_results.extend(source.search(base, limit=self.max_results))
        for q in use_queries:
            res = self.search_images(q, max_results=self.max_results)
            all_results.extend(res)

        # Dedupe by URL
        candidates = [
            candidate
            for candidate in self._dedupe_keep_first(all_results)
            if self._is_relevant(candidate, base)
        ]

        # Prepare tokens for scoring
        tokens = [t.lower() for t in re.split(r"\W+", base) if t]

        # Score each candidate
        scored = []
        for c in candidates:
            scored.append(self._score_candidate(c, tokens))

        # Sort by score desc
        scored.sort(key=lambda x: x.get('score', 0), reverse=True)
        return [
            candidate for candidate in scored if candidate.get("score", 0) >= 15
        ][: self.max_results]
