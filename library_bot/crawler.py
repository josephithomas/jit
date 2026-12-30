"""Fetch and parse Titus Library pages."""
import re
import urllib.error
import urllib.request
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

BASE = "https://tituslibrary.weebly.com/"
HOST = urlsplit(BASE).netloc
FILES = (".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".exe", ".zip", ".rar", ".py", ".csv")
ASSETS = FILES + (".jpg", ".jpeg", ".png", ".gif", ".mp3", ".mp4", ".css", ".js", ".xml")
SKIP_HOSTS = ("weebly.com", "editmysite.com", "facebook.com", "twitter.com", "instagram.com",
              "whatsapp.net", "telegram.org", "google.com", "youtube.com", "youtu.be")
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; TitusLibraryBot/2.0)"}


def normalize(url):
    """Canonical form of an internal page URL, or None if it is not a page."""
    p = urlsplit(url.strip())
    if p.scheme not in ("http", "https") or p.netloc.lower().replace("www.", "") != HOST:
        return None
    path = p.path.rstrip("/")
    if path.lower().endswith(ASSETS) or path.startswith("/apps"):
        return None
    return BASE + ("" if path == "/index.html" else path.lstrip("/"))


def fetch(url, etag=None, modified=None):
    """Return (status, body, etag, last_modified). Status 0 means unreachable."""
    headers = dict(AGENT)
    if etag:
        headers["If-None-Match"] = etag
    if modified:
        headers["If-Modified-Since"] = modified
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
            return (r.status, r.read().decode("utf-8", "ignore"),
                    r.headers.get("ETag"), r.headers.get("Last-Modified"))
    except urllib.error.HTTPError as e:
        return (e.code, "", etag, modified)
    except OSError:
        return (0, "", etag, modified)


def parse(url, html):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text().strip() if soup.title else url
    title = title.split(" - TITUS II")[0].strip()
    links = sorted({n for a in soup.find_all("a", href=True)
                    if (n := normalize(urljoin(url, a["href"])))})
    for tag in soup(["nav", "header", "footer", "script", "style", "noscript"]):
        tag.decompose()
    main = soup.find(id="wsite-content") or soup.body or soup
    resources = {}
    for a in main.find_all("a", href=True):
        full = urljoin(url, a["href"].strip()).split("#")[0]
        p = urlsplit(full)
        if p.scheme not in ("http", "https"):
            continue
        is_file = p.path.lower().endswith(FILES)
        external = p.netloc != HOST and not any(h in p.netloc for h in SKIP_HOSTS)
        if not (is_file or external):
            continue
        text = " ".join(a.get_text().split())
        if text.lower() in ("", "download", "download file", "click here", "view", "open", "visit"):
            text = re.sub(r"[-_]+", " ", unquote(p.path.rsplit("/", 1)[-1]).rsplit(".", 1)[0]).strip()
        if len(text) > 2:
            resources.setdefault(full, text)
    content = " ".join(main.get_text(" ").split()).replace("Powered by Create your own unique website", "")
    return {"title": title, "content": content.strip(), "links": links, "resources": resources}
