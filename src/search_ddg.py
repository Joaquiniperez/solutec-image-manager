"""DuckDuckGo image search module with ecommerce-oriented queries and scoring."""

from typing import List, Dict, Optional
from urllib.parse import urlparse
from ddgs import DDGS
import re
import time
import logging

logger = logging.getLogger(__name__)


class DDGImageSearcher:
    """Handles image search using DuckDuckGo (DDGS) with ecommerce-focused queries and scoring.

    Features:
    - Generates query variations for product searches
    - Supports search depths: quick(1), wide(3), deep(5)
    - Scores candidates based on token matches, domain signals and keyword heuristics
    """

    NEGATIVE_TERMS = [
        'review', 'unboxing', 'video', 'setup', 'wallpaper', 'manual', 'driver',
        'logo', 'icon', 'persona', 'people', 'hands'
    ]

    POSITIVE_TERMS = [
        'product', 'producto', 'white background', 'fondo blanco', 'official'
    ]

    def __init__(self, max_results: int = 20, timeout: int = 10):
        self.max_results = max_results
        self.timeout = timeout
        self.ddgs = DDGS()

    def _build_queries(self, base: str) -> List[str]:
        """Return the ordered list of ecommerce-oriented queries for a base term."""
        q = base.strip()
        queries = [
            f'"{q}" product image',
            f'"{q}" white background',
            f'"{q}" producto fondo blanco',
            f'"{q}" mercadolibre',
            f'"{q}" official'
        ]
        return queries

    def _dedupe_keep_first(self, items: List[Dict[str, str]]) -> List[Dict[str, str]]:
        seen = set()
        out = []
        for it in items:
            key = it.get('image_url') or it.get('page_url') or it.get('title')
            if not key:
                continue
            if key in seen:
                continue
            seen.add(key)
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
            domain = urlparse(page).netloc.lower()
        except Exception:
            domain = ''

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
            search_results = self.ddgs.images(query=query, max_results=max_results, safesearch='on')
            for result in search_results:
                try:
                    image_data = {
                        'title': result.get('title', '')[:200],
                        'image_url': result.get('image', ''),
                        'page_url': result.get('url', result.get('source', '')),
                        'source': result.get('source', '')[:200]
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
        base = search_term.strip() if search_term else product_name.strip()
        queries = self._build_queries(base)

        # Determine how many queries to run based on depth
        if depth <= 1:
            use_queries = [queries[0]]
        elif depth <= 3:
            use_queries = queries[:3]
        else:
            use_queries = queries[:5]

        all_results = []
        for q in use_queries:
            res = self.search_images(q, max_results=self.max_results)
            all_results.extend(res)

        # Dedupe by URL
        candidates = self._dedupe_keep_first(all_results)

        # Prepare tokens for scoring
        tokens = [t.lower() for t in re.split(r"\W+", base) if t]

        # Score each candidate
        scored = []
        for c in candidates:
            scored.append(self._score_candidate(c, tokens))

        # Sort by score desc
        scored.sort(key=lambda x: x.get('score', 0), reverse=True)
        return scored
