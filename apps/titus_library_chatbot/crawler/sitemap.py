"""Fetch and parse the site sitemap."""

from __future__ import annotations

import logging
from typing import List
from urllib.parse import urlparse

import httpx
from lxml import etree

logger = logging.getLogger(__name__)


def fetch_sitemap_urls(
    sitemap_url: str,
    *,
    user_agent: str = "TitusLibraryBot/1.0",
    timeout: float = 25.0,
    allow_prefixes: List[str] | None = None,
    deny_fragments: List[str] | None = None,
) -> List[str]:
    """Return a clean list of page URLs from the sitemap."""
    headers = {"User-Agent": user_agent}
    with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
        resp = client.get(sitemap_url)
        resp.raise_for_status()

    # Weebly uses a simple urlset
    root = etree.fromstring(resp.content)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = root.xpath("//sm:loc/text()", namespaces=ns)
    if not locs:
        # fallback without namespace
        locs = root.xpath("//loc/text()")

    urls: List[str] = []
    deny = deny_fragments or []
    allow = allow_prefixes or []

    for loc in locs:
        loc = loc.strip()
        if not loc.startswith("http"):
            continue
        if any(d in loc for d in deny):
            continue
        if allow and not any(loc.startswith(p) or urlparse(loc).path.startswith(p) for p in allow):
            continue
        urls.append(loc)

    # Always include the homepage even if missing from sitemap
    base = sitemap_url.rsplit("/sitemap.xml", 1)[0]
    if base and base not in urls:
        urls.insert(0, base)

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            unique.append(u)

    logger.info("Sitemap yielded %d URLs", len(unique))
    return unique
