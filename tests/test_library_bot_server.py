import json

from fastapi.testclient import TestClient

from library_bot.server import NOT_FOUND, create_app

KB = json.dumps([{"type": "page", "title": "Timings", "url": "https://x.test/t", "content": "Open 9 to 4."}])


class Router:
    def __init__(self, ok=True):
        self.ok = ok

    def chat_complete(self, messages, **kwargs):
        return {"success": self.ok, "content": "9 to 4" if self.ok else ""}


def client(ok=True, **kwargs):
    return TestClient(create_app(router=Router(ok), source=lambda: KB, **kwargs))


def ask(c, text):
    return c.post("/chat", json={"message": text})


def test_answer_cites_source():
    body = ask(client(), "library timings").json()
    assert body["answer"] == "9 to 4"
    assert body["sources"][0]["url"] == "https://x.test/t"


def test_unknown_question_and_provider_failure():
    assert ask(client(), "quantum physics").json() == {"answer": NOT_FOUND, "sources": []}
    assert "Open 9 to 4" in ask(client(ok=False), "timings").json()["answer"]


def test_rate_limit_and_recrawl_protection():
    c = client(per_minute=1)
    ask(c, "timings")
    assert ask(c, "timings").status_code == 429
    assert c.post("/recrawl").status_code == 403
