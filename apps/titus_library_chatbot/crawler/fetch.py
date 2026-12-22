"""Fetch a single page and return status + body."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


@dataclass
class PageResult:
    url: str
    status_code: int
    content: Optional[str]
    content_type: str
    error: Optional[str] = None


def fetch_page(
    url: str,
    *,
    user_agent: str = "TitusLibraryBot/1.0",
    timeout: float = 25.0,
) -> PageResult:
    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
    }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            ctype = resp.headers.get("content-type", "")
            text = resp.text if "html" in ctype.lower() or "xml" in ctype.lower() else None
            return PageResult(
                url=str(resp.url),
                status_code=resp.status_code,
                content=text,
                content_type=ctype,
            )
    except Exception as exc:
        logger.warning("Failed to fetch %s: %s", url, exc)
        return PageResult(
            url=url,
            status_code=0,
            content=None,
            content_type="",
            error=str(exc),
        )
