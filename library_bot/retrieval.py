"""Small BM25 search over knowledge.json (no model downloads)."""
import math
import re
from collections import Counter

STOP = set("a an and are about at be can do does for from how i in is it library me my of on or "
           "please tell the there this to titus what when where which who with you".split())


SAME = {"timing": "hour", "time": "hour"}


def tokens(text):
    words = re.findall(r"[\w\u0D00-\u0D7F]+", text.lower())
    stems = (w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in STOP)
    return [SAME.get(w, w) for w in stems]


class Index:
    def __init__(self, items):
        self.items = items
        self.docs = [Counter(tokens(i["title"]) * 3 + tokens(i["content"])) for i in items]
        self.avg = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        self.df = Counter(w for d in self.docs for w in d)

    def search(self, query, limit=4):
        words = set(tokens(query))
        scored = []
        for item, doc in zip(self.items, self.docs):
            hit = [w for w in words if w in doc]
            if len(hit) * 2 < len(words) or not hit:  # at least half the words must match
                continue
            norm = 1.2 * (0.25 + 0.75 * sum(doc.values()) / self.avg)
            score = sum(math.log(1 + (len(self.docs) - self.df[w] + 0.5) / (self.df[w] + 0.5))
                        * doc[w] * 2.2 / (doc[w] + norm) for w in hit)
            scored.append((score, item))
        return [i for _, i in sorted(scored, key=lambda x: -x[0])[:limit]]


def snippet(item, query, size=700):
    text = item["content"]
    spots = [p for w in tokens(query) if (p := text.lower().find(w)) >= 0]
    start = max(min(spots, default=0) - 150, 0)
    return text[start:start + size]
