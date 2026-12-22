"""Extract clean main text from HTML using trafilatura + light cleanup."""

from __future__ import annotations

import hashlib
import re
from typing import Optional, Tuple

import trafilatura
from bs4 import BeautifulSoup


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_main_text(html: str, url: str = "") -> Tuple[Optional[str], Optional[str]]:
    """
    Returns (title, clean_text).
    Uses trafilatura for high-quality main content extraction.
    """
    if not html:
        return None, None

    # Prefer trafilatura (excellent on Weebly pages)
    extracted = trafilatura.extract(
        html,
        include_comments=False,
        include_tables=True,
        include_links=False,
        favor_precision=True,
        url=url,
    )

    # Title
    title = None
    try:
        soup = BeautifulSoup(html, "lxml")
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        # Weebly often puts the real heading in h1 / .wsite-content
        if not title:
            h1 = soup.find("h1")
            if h1:
                title = h1.get_text(strip=True)
    except Exception:
        pass

    if not extracted or len(extracted.strip()) < 40:
        # Fallback: strip scripts/styles and take body text
        try:
            soup = BeautifulSoup(html, "lxml")
            for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
                tag.decompose()
            body = soup.find("body") or soup
            text = body.get_text(separator="\n", strip=True)
            text = re.sub(r"\n{3,}", "\n\n", text)
            extracted = text if len(text) > 40 else None
        except Exception:
            extracted = None

    if extracted:
        # Final light cleanup
        extracted = re.sub(r"[ \t]+", " ", extracted)
        extracted = re.sub(r"\n{3,}", "\n\n", extracted).strip()

    return title, extracted
