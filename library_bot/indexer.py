import json
import os
import re
import urllib.request
from urllib.parse import urljoin, urlparse, unquote
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

BASE_URL = "https://tituslibrary.weebly.com/"
SITEMAP_URL = "https://tituslibrary.weebly.com/sitemap.xml"
OUTPUT_FILE = "library_bot/knowledge.json"
DOMAIN = urlparse(BASE_URL).netloc

FILE_EXTENSIONS = (
    '.pdf', '.doc', '.docx', '.ppt', '.pptx',
    '.xls', '.xlsx', '.exe', '.zip', '.rar', '.py'
)

IGNORE_EXTERNAL_DOMAINS = (
    'weebly.com', 'editmysite.com', 'facebook.com',
    'twitter.com', 'instagram.com', 'whatsapp.net', 'telegram.org',
    'google.com', 'youtube.com', 'youtu.be'
)

def get_html(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; TitusLibraryBot/1.0)'})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode('utf-8', errors='ignore')

def fetch_sitemap_urls(sitemap_url):
    urls = set()
    try:
        req = urllib.request.Request(sitemap_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode('utf-8', errors='ignore')

        # Try proper XML first
        try:
            root = ET.fromstring(content)
            # Handle both with and without namespace
            for loc in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc'):
                if loc.text:
                    urls.add(loc.text.strip().split('#')[0])
            for loc in root.findall('.//loc'):
                if loc.text:
                    urls.add(loc.text.strip().split('#')[0])
        except ET.ParseError:
            # Fallback: extract any URLs that look like pages on the domain
            found = re.findall(r'https?://tituslibrary\.weebly\.com/[^\s<>"\']+', content)
            for u in found:
                urls.add(u.split('#')[0].rstrip('/'))

        print(f"Sitemap yielded {len(urls)} URLs")
    except Exception as e:
        print(f"Sitemap fetch note: {e}")
    return urls

def crawl_site_and_extract(start_urls):
    visited = set()
    seen_items = set()
    queue = list(start_urls)
    knowledge = []

    while queue:
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)

        try:
            html = get_html(url)
            soup = BeautifulSoup(html, 'html.parser')

            page_title = soup.title.string.strip() if soup.title else url
            page_title = page_title.replace(
                " - TITUS II TEACHERS COLLEGE LIBRARY, THIRUVALLA", ""
            ).strip()

            # Discover more internal pages
            for a in soup.find_all('a', href=True):
                raw_href = a['href'].strip()
                if not raw_href or raw_href.startswith(('mailto:', 'tel:', 'javascript:')):
                    continue
                full_url = urljoin(url, raw_href).split('#')[0]
                clean_path = full_url.split('?')[0].lower()
                parsed = urlparse(full_url)

                if (
                    parsed.netloc == DOMAIN
                    and full_url not in visited
                    and not clean_path.endswith(
                        FILE_EXTENSIONS + ('.jpg', '.jpeg', '.png', '.gif', '.mp3', '.mp4', '.css', '.js')
                    )
                ):
                    queue.append(full_url)

            # Remove noise
            for tag in soup(['nav', 'header', 'footer', 'script', 'style', 'noscript']):
                tag.decompose()

            main_area = soup.find('div', id='wsite-content') or soup.body
            if not main_area:
                continue

            # Extract downloadable resources and external useful links
            for a in main_area.find_all('a', href=True):
                raw_href = a['href'].strip()
                if not raw_href or raw_href.startswith(('mailto:', 'tel:', 'javascript:')):
                    continue
                full_url = urljoin(url, raw_href).split('#')[0]
                clean_path = full_url.split('?')[0].lower()
                parsed = urlparse(full_url)

                is_file = clean_path.endswith(FILE_EXTENSIONS)
                is_external_resource = (
                    parsed.netloc
                    and parsed.netloc != DOMAIN
                    and not any(bad in parsed.netloc for bad in IGNORE_EXTERNAL_DOMAINS)
                )

                if (is_file or is_external_resource) and full_url not in seen_items:
                    seen_items.add(full_url)
                    link_text = re.sub(r'\s+', ' ', a.get_text()).strip()
                    if not link_text or link_text.lower() in (
                        "download", "download file", "click here", "view", "open", "visit"
                    ):
                        filename = unquote(os.path.basename(parsed.path))
                        link_text = re.sub(r'[-_]+', ' ', os.path.splitext(filename)[0]).strip()

                    if len(link_text) > 2:
                        icon = "📄" if is_file else "🔗"
                        knowledge.append({
                            "type": "resource",
                            "title": f"{icon} {link_text}",
                            "url": full_url,
                            "content": f"{link_text} available under {page_title} ({url})."
                        })
                        print(f"Indexed Resource: {link_text}")

            # Extract readable page content
            blocks = []
            for el in main_area.find_all(['h1', 'h2', 'h3', 'h4', 'p', 'li', 'td', 'th', 'figcaption']):
                text = re.sub(r'\s+', ' ', el.get_text()).strip()
                if len(text) > 10 and "Powered by" not in text and text not in blocks:
                    blocks.append(text)

            content = " ".join(blocks)
            if content:
                knowledge.append({
                    "type": "page",
                    "title": page_title,
                    "url": url,
                    "content": content
                })
                print(f"Indexed Page: {page_title}")

        except Exception as e:
            print(f"Skipped {url}: {e}")

    return knowledge

def main():
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    seed_urls = fetch_sitemap_urls(SITEMAP_URL)
    seed_urls.add(BASE_URL)
    # Also add a few known important pages in case sitemap is incomplete
    for extra in [
        "https://tituslibrary.weebly.com/faq.html",
        "https://tituslibrary.weebly.com/staff.html",
        "https://tituslibrary.weebly.com/toolsmadebyme.html",
        "https://tituslibrary.weebly.com/question-papers.html",
        "https://tituslibrary.weebly.com/syllabi.html",
        "https://tituslibrary.weebly.com/library.html",
    ]:
        seed_urls.add(extra)

    knowledge = crawl_site_and_extract(seed_urls)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(knowledge, f, ensure_ascii=False, indent=2)
    print(f"Total items indexed across entire website: {len(knowledge)}")

if __name__ == "__main__":
    main()
