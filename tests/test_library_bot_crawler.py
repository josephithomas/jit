from library_bot import crawler


def test_normalize_merges_duplicates():
    for url in ("http://tituslibrary.weebly.com/a.html#x", "https://www.tituslibrary.weebly.com/a.html?y=1"):
        assert crawler.normalize(url) == crawler.BASE + "a.html"
    assert crawler.normalize(crawler.BASE + "f.pdf") is None
    assert crawler.normalize("https://example.com/") is None


def test_parse_finds_links_and_resources():
    html = ('<title>T</title><nav><a href="/n.html">n</a></nav>'
            '<div id="wsite-content">Hello <a href="/u/syl.pdf">download</a></div>')
    page = crawler.parse(crawler.BASE, html)
    assert page["links"] == [crawler.BASE + "n.html"]
    assert list(page["resources"].values()) == ["syl"]
