"""The page's "Search the web" control (songleaf#62): ``/web`` and ``/search?web=always``.

The web is a fake LRCLIB answering with an invented song: no test reaches the network.
"""

import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from songleaf.online import StoredWebSource  # noqa: E402
from songleaf.web import mk_app  # noqa: E402

LYRICS = "\n".join(
    [
        "Lanterns drift where the willows lean",
        "past the mill and the meadow green",
        "sing it slow, sing it low",
        "let the river know",
    ]
)
RECORDS = [{"id": 31, "trackName": "Willow Lanterns", "artistName": "The Invented Band",
            "instrumental": False, "plainLyrics": LYRICS}]


@pytest.fixture
def lrclib_only(monkeypatch):
    """These tests serve LRCLIB's answers only: ask no other site."""
    monkeypatch.setenv("SONGLEAF_WEB_SITES", "lrclib")


@pytest.fixture
def asked():
    return []


@pytest.fixture
def fetch(asked):
    def fetch(url):
        asked.append(url)
        assert url.startswith("https://lrclib.net/api/search")
        return json.dumps(RECORDS)

    return fetch


def test_the_default_app_never_searches_the_web(memory_source, lrclib_only):
    client = TestClient(mk_app(sources=[memory_source], store={}))
    assert client.get("/web").json() == {
        "available": False, "sites": ["LRCLIB"], "reason": "off in this app"}
    response = client.get("/search", params={"q": "willow lanterns", "web": "always"})
    assert response.status_code == 403


def test_a_search_on_request_keeps_the_song_and_says_where_it_came_from(
    memory_source, fetch, asked, lrclib_only
):
    store = {}
    sources = [StoredWebSource(store), memory_source]
    client = TestClient(
        mk_app(sources=sources, store=store, web_on_request=True, fetch=fetch)
    )
    assert client.get("/web").json() == {"available": True, "sites": ["LRCLIB"], "reason": ""}
    assert client.get("/search", params={"q": "willow lanterns"}).json() == []
    assert asked == []  # typing never goes online, even in an app that may
    rows = client.get("/search", params={"q": "willow lanterns", "web": "always"}).json()
    web = [row for row in rows if row["match"] == "web"]
    assert [row["key"] for row in web] == ["web:lrclib:31"]
    assert web[0]["meta"]["site"] == "lrclib" and web[0]["meta"]["url"]
    assert len(asked) == 1 and "web:lrclib:31" in store
    again = client.get("/search", params={"q": "willow lanterns"}).json()
    assert [(row["key"], row["meta"].get("site")) for row in again] == [
        ("web:lrclib:31", "lrclib")]  # found locally from then on, with its origin
    assert len(asked) == 1


def test_only_always_is_a_web_mode_a_request_may_ask_for(memory_source, fetch):
    client = TestClient(mk_app(sources=[memory_source], store={}, web_on_request=True, fetch=fetch))
    for mode in ("fallback", "off", "sometimes"):
        assert client.get("/search", params={"q": "x", "web": mode}).status_code == 422


def test_a_misspelt_site_list_is_a_503_that_names_it(memory_source, fetch, monkeypatch):
    monkeypatch.setenv("SONGLEAF_WEB_SITES", "lrclibb")
    client = TestClient(mk_app(sources=[memory_source], store={}, web_on_request=True, fetch=fetch))
    response = client.get("/search", params={"q": "willow lanterns", "web": "always"})
    assert response.status_code == 503 and "lrclibb" in response.json()["detail"]
    assert client.get("/web").json()["available"] is False


def test_a_repeated_press_waits_out_the_cooldown_per_viewer(memory_source, fetch, asked, lrclib_only):
    app = mk_app(sources=[memory_source], store={}, web_on_request=True, fetch=fetch, web_cooldown=60)

    @app.middleware("http")
    async def as_viewer(request, call_next):  # what the host's login does: say who is asking
        request.state.user_id = request.headers.get("x-test-viewer")
        return await call_next(request)

    client = TestClient(app)
    press = {"q": "willow lanterns", "web": "always"}
    assert client.get("/search", params=press, headers={"x-test-viewer": "ann"}).status_code == 200
    again = client.get("/search", params=press, headers={"x-test-viewer": "ann"})
    assert again.status_code == 429 and int(again.headers["Retry-After"]) >= 1
    assert len(asked) == 1  # the refused press asked no site
    assert client.get("/search", params=press, headers={"x-test-viewer": "bob"}).status_code == 200
    assert client.get("/search", params={"q": "willow lanterns"}, headers={"x-test-viewer": "ann"}).status_code == 200  # typing is never limited


def test_a_zero_cooldown_turns_the_limit_off(memory_source, fetch, lrclib_only):
    client = TestClient(mk_app(sources=[memory_source], store={}, web_on_request=True, fetch=fetch, web_cooldown=0))
    press = {"q": "willow lanterns", "web": "always"}
    assert [client.get("/search", params=press).status_code for _ in range(3)] == [200, 200, 200]
