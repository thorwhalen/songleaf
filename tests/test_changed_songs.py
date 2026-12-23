"""A stored song that is written again: sheets, images and search show it as it is now."""

import io
import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from songleaf import render, tools  # noqa: E402
from songleaf.online import StoredWebSource  # noqa: E402
from songleaf.store import song_store  # noqa: E402
from songleaf.web import mk_app  # noqa: E402


@pytest.fixture(params=["files", "dict"])
def store(request, tmp_path):
    return {} if request.param == "dict" else song_store(str(tmp_path / "songs"))


@pytest.fixture
def client(store):
    return TestClient(mk_app(sources=[StoredWebSource(store)], store=store))


def _paste(client, chart, title):
    return client.post("/import", json={"text": chart, "title": title}).json()["key"]


def _text(response):
    return PdfReader(io.BytesIO(response.content)).pages[0].extract_text()


def test_a_sheet_shows_the_song_as_it_was_last_stored(client, chart):
    key = _paste(client, chart, "Papre Boats")
    assert client.get("/sheet", params={"key": key}).json()["title"] == "Papre Boats"
    assert "Papre Boats" in _text(client.get("/sheet.pdf", params={"key": key}))
    assert _paste(client, chart, "Paper Boats") == key  # the same text, the same key
    assert client.get("/sheet", params={"key": key}).json()["title"] == "Paper Boats"
    again = client.get("/sheet.pdf", params={"key": key})
    assert "Paper Boats" in _text(again) and "Papre" not in _text(again)


def test_a_page_image_shows_the_song_as_it_was_last_stored(client, chart):
    pytest.importorskip("pypdfium2")
    key = _paste(client, chart, "Papre Boats")
    first = client.get("/sheet.png", params={"key": key}).content
    _paste(client, chart, "Paper Boats")
    assert client.get("/sheet.png", params={"key": key}).content != first


def test_a_song_that_was_forgotten_has_no_sheet(client, chart):
    key = _paste(client, chart, "Paper Boats")
    assert client.get("/sheet", params={"key": key}).status_code == 200
    client.delete("/songs", params={"key": key})
    assert client.get("/sheet", params={"key": key}).status_code == 404


def test_a_sheet_that_did_not_change_is_drawn_once_and_sent_once(client, chart, monkeypatch):
    drawn = []
    draw = render.render_sheet

    def counted(*args, **kwargs):
        drawn.append(1)
        return draw(*args, **kwargs)

    monkeypatch.setattr(render, "render_sheet", counted)
    key = _paste(client, chart, "Paper Boats")
    response = client.get("/sheet.pdf", params={"key": key})
    client.get("/sheet", params={"key": key})
    tag = response.headers["etag"]
    known = client.get("/sheet.pdf", params={"key": key}, headers={"If-None-Match": tag})
    assert (known.status_code, known.content) == (304, b"") and len(drawn) == 1
    _paste(client, chart, "Paper Boats II")
    changed = client.get("/sheet.pdf", params={"key": key}, headers={"If-None-Match": tag})
    assert changed.status_code == 200 and "Paper Boats II" in _text(changed)


def test_search_finds_a_kept_song_by_what_it_holds_now(client, chart):
    def found(q):
        return [row["title"] for row in client.get("/search", params={"q": q}).json()]

    _paste(client, chart, "Quiet Mill")
    assert found("quiet mill") == ["Quiet Mill"]
    _paste(client, chart, "Paper Boats")
    assert found("paper boats") == ["Paper Boats"] and found("quiet mill") == []


def test_a_song_written_by_another_process_is_seen(tmp_path, chart):
    here, there = (song_store(str(tmp_path / "songs")) for _ in range(2))
    source = StoredWebSource(here)
    key = tools.import_text(chart, title="Papre Boats", store=there)["key"]
    assert [hit.title for hit in source.search("papre boats")] == ["Papre Boats"]
    tools.import_text(chart, title="Paper Boats", store=there)
    assert [(hit.key, hit.title) for hit in source.search("paper boats")] == [(key, "Paper Boats")]


def test_a_kept_song_that_did_not_change_is_read_once(tmp_path, chart, monkeypatch):
    from songleaf.model import Song

    store = song_store(str(tmp_path / "songs"))
    tools.import_text(chart, title="Paper Boats", store=store)
    read = []
    from_dict = Song.from_dict
    monkeypatch.setattr(Song, "from_dict", lambda d: read.append(1) or from_dict(d))
    source = StoredWebSource(store)
    for _ in range(3):
        assert source.search("paper boats")
    assert len(read) == 1
    [name] = os.listdir(tmp_path / "songs")
    os.utime(tmp_path / "songs" / name, ns=(1, 1))
    assert source.search("paper boats") and len(read) == 2
