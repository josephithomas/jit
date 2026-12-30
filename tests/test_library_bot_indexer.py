import pytest

from library_bot import indexer
from library_bot.crawler import BASE


def site(pages):
    def fetch(url, etag=None, modified=None):
        value = pages.get(url, 404)
        if isinstance(value, int):
            return value, "", None, None
        return 200, value, None, None
    return fetch


HOME = '<a href="/a.html">a</a><a href="/b.html">b</a><a href="/c.html">c</a> home'
PAGES = {BASE: HOME, BASE + "a.html": "alpha", BASE + "b.html": "beta", BASE + "c.html": "gamma"}


def test_detects_new_changed_deleted():
    state, report = indexer.update({}, site(PAGES))
    assert len(report["new"]) == 4
    later = dict(PAGES, **{BASE + "a.html": "alpha two", BASE + "b.html": 404})
    state, report = indexer.update(state, site(later))
    assert report["changed"] == [BASE + "a.html"]
    assert report["deleted"] == [BASE + "b.html"]
    assert report["unchanged"] == 2


def test_temporary_error_keeps_old_text():
    state, _ = indexer.update({}, site(PAGES))
    state, _ = indexer.update(state, site(dict(PAGES, **{BASE + "a.html": 500})))
    assert state[BASE + "a.html"]["content"] == "alpha"


def test_outage_is_rejected():
    state, _ = indexer.update({}, site(PAGES))
    with pytest.raises(indexer.UnsafeCrawl):
        indexer.update(state, site({url: 0 for url in PAGES}))
