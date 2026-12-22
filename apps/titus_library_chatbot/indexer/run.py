"""
CLI entry point for indexing.

Usage:
  python -m indexer.run --full
  python -m indexer.run --incremental
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Dict

import yaml

# Allow running as module from project root
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crawler.sitemap import fetch_sitemap_urls
from crawler.fetch import fetch_page
from crawler.extract import extract_main_text, content_hash
from indexer.chunker import chunk_text
from indexer.store import VectorStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("indexer")


def load_config(path: str = "config.yaml") -> dict:
    cfg_path = Path(path)
    if not cfg_path.exists():
        cfg_path = Path("config.example.yaml")
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_hash_cache(path: str) -> Dict[str, str]:
    p = Path(path)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def save_hash_cache(path: str, cache: Dict[str, str]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def run_index(full: bool = False, config_path: str = "config.yaml") -> None:
    cfg = load_config(config_path)
    site = cfg["site"]
    crawler_cfg = cfg["crawler"]
    idx_cfg = cfg["indexer"]

    store = VectorStore(
        persist_directory=idx_cfg["persist_directory"],
        collection_name=idx_cfg["collection_name"],
        embedding_model=idx_cfg["embedding_model"],
    )

    if full:
        logger.info("Full re-index requested — resetting collection")
        store.reset()
        hash_cache: Dict[str, str] = {}
    else:
        hash_cache = load_hash_cache(idx_cfg["hash_cache_path"])

    urls = fetch_sitemap_urls(
        site["sitemap_url"],
        user_agent=crawler_cfg["user_agent"],
        timeout=crawler_cfg["timeout_seconds"],
        allow_prefixes=site.get("allow_prefixes") or None,
        deny_fragments=site.get("deny_fragments") or [],
    )
    urls = urls[: crawler_cfg.get("max_pages", 120)]

    logger.info("Crawling %d pages…", len(urls))
    indexed = 0
    skipped = 0
    failed = 0

    for i, url in enumerate(urls, 1):
        logger.info("[%d/%d] %s", i, len(urls), url)
        page = fetch_page(
            url,
            user_agent=crawler_cfg["user_agent"],
            timeout=crawler_cfg["timeout_seconds"],
        )
        if page.error or not page.content or page.status_code >= 400:
            logger.warning("  skip (error/status=%s)", page.status_code or page.error)
            failed += 1
            time.sleep(crawler_cfg.get("sleep_between_requests", 0.4))
            continue

        title, text = extract_main_text(page.content, url=url)
        if not text:
            logger.warning("  no extractable text")
            failed += 1
            time.sleep(crawler_cfg.get("sleep_between_requests", 0.4))
            continue

        h = content_hash(text)
        if not full and hash_cache.get(url) == h:
            logger.info("  unchanged — skip")
            skipped += 1
            time.sleep(crawler_cfg.get("sleep_between_requests", 0.4))
            continue

        # Remove old chunks for this URL then insert new ones
        store.delete_by_url(url)

        chunks = chunk_text(
            text,
            chunk_size=idx_cfg.get("chunk_size", 700),
            overlap=idx_cfg.get("chunk_overlap", 120),
        )
        ids = [f"{url}::chunk-{j}" for j in range(len(chunks))]
        metadatas = [
            {
                "url": url,
                "title": title or "",
                "chunk_index": j,
                "total_chunks": len(chunks),
            }
            for j in range(len(chunks))
        ]
        store.upsert(ids=ids, documents=chunks, metadatas=metadatas)
        hash_cache[url] = h
        indexed += 1
        logger.info("  indexed %d chunks (title=%s)", len(chunks), (title or "")[:60])

        time.sleep(crawler_cfg.get("sleep_between_requests", 0.4))

    save_hash_cache(idx_cfg["hash_cache_path"], hash_cache)
    logger.info(
        "Done. indexed=%d skipped=%d failed=%d | total vectors=%d",
        indexed,
        skipped,
        failed,
        store.count(),
    )


def main():
    parser = argparse.ArgumentParser(description="Titus Library indexer")
    parser.add_argument("--full", action="store_true", help="Full re-index (reset)")
    parser.add_argument("--incremental", action="store_true", help="Only changed pages")
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()
    full = args.full or not args.incremental
    run_index(full=full, config_path=args.config)


if __name__ == "__main__":
    main()
