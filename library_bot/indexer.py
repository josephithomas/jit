"""Incremental indexer. Run: python -m library_bot.indexer [--dry-run]"""
import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from library_bot import crawler

HERE = Path(__file__).parent
STATE = HERE / "state.json"
KNOWLEDGE = HERE / "knowledge.json"
MAX_PAGES = 400


class UnsafeCrawl(RuntimeError):
    """The crawl looks broken, so nothing should be overwritten."""


def seeds(fetch):
    status, body, _, _ = fetch(crawler.BASE + "sitemap.xml")
    found = re.findall(r"<loc>\s*(.*?)\s*</loc>", body) if status == 200 else []
    return [crawler.BASE] + [n for u in found if (n := crawler.normalize(u))]


def update(old, fetch=crawler.fetch, delay=0.0):
    """Return (new_state, report) without modifying old."""
    new, seen, failed = {}, set(), 0
    report = {"new": [], "changed": [], "unchanged": 0, "deleted": []}
    queue = seeds(fetch) + list(old)
    linked = set(queue[:len(queue) - len(old)])
    while queue and len(seen) < MAX_PAGES:
        url = queue.pop(0)
        if url in seen or not crawler.normalize(url):
            continue
        seen.add(url)
        prev = old.get(url)
        status, html, etag, modified = fetch(url, prev and prev.get("etag"), prev and prev.get("modified"))
        if status in (404, 410):
            if prev:
                report["deleted"].append(url)
            continue
        if status == 200:
            page = crawler.parse(url, html)
            key = json.dumps([page["title"], page["content"], page["resources"]], sort_keys=True)
            digest = hashlib.sha256(key.encode()).hexdigest()
            if prev and prev["hash"] == digest:
                report["unchanged"] += 1
            else:
                report["changed" if prev else "new"].append(url)
            entry = dict(page, hash=digest, etag=etag, modified=modified, missing=0)
        elif prev:  # 304 or a temporary error: keep what we had
            failed += status != 304
            report["unchanged"] += 1
            entry = dict(prev)
        else:
            failed += 1
            continue
        new[url] = entry
        linked.update(entry["links"])
        queue.extend(entry["links"])
        time.sleep(delay)
    # Pages nothing links to any more are dropped after two clean runs.
    for url in list(new):
        if url in linked:
            new[url]["missing"] = 0
        elif not failed:
            new[url]["missing"] += 1
            if new[url]["missing"] >= 2:
                del new[url]
                report["deleted"].append(url)
    if not new or failed > len(seen) * 0.3 or len(report["deleted"]) > len(old) * 0.3 and old:
        raise UnsafeCrawl(f"pages={len(new)} failed={failed} deleted={len(report['deleted'])}")
    return new, report


def to_knowledge(state):
    items, texts, links = [], set(), set()
    for url, p in sorted(state.items()):
        if p["content"] and p["content"] not in texts:
            texts.add(p["content"])
            items.append({"type": "page", "title": p["title"], "url": url, "content": p["content"]})
        for link, text in p["resources"].items():
            if link not in links:
                links.add(link)
                items.append({"type": "resource", "title": text, "url": link,
                              "content": f"{text} available under {p['title']} ({url})."})
    return items


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="accept a much smaller index")
    args = ap.parse_args()
    old = load(STATE, {})
    try:
        state, report = update(old, delay=0.3)
        items = to_knowledge(state)
        before = {i["content"] for i in load(KNOWLEDGE, []) if i["type"] == "page"}
        if not args.force and sum(i["type"] == "page" for i in items) < 0.7 * len(before):
            raise UnsafeCrawl("index shrank by more than 30% (use --force if intended)")
    except UnsafeCrawl as e:
        sys.exit(f"Aborted, files untouched: {e}")
    print({k: v if isinstance(v, int) else len(v) for k, v in report.items()})
    if not args.dry_run and state != old:
        save(STATE, state)
        save(KNOWLEDGE, items)


if __name__ == "__main__":
    main()
