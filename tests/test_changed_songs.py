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


def test_the_version_of_a_sheet_changes_with_its_song_only(client, chart):
    def version(**asked):
        return client.get("/sheet", params={"key": key, **asked}).json()["version"]

    key = _paste(client, chart, "Papre Boats")
    first = version()
    assert first == version(transpose=2)
    _paste(client, chart, "Paper Boats")
    assert version() != first
    _paste(client, chart, "Papre Boats")
    assert version() == first and client.get("/sheet", params={"key": key}).json()["title"] == "Papre Boats"


@pytest.mark.parametrize("route", ["/sheet.pdf", "/sheet.png"])
def test_a_browser_is_told_by_any_process_and_before_drawing_that_it_has_the_sheet(
    store, chart, monkeypatch, route
):
    pytest.importorskip("pypdfium2")
    one, two = (TestClient(mk_app(sources=[], store=store)) for _ in range(2))
    key = _paste(one, chart, "Paper Boats")
    tag = one.get(route, params={"key": key}).headers["etag"]
    monkeypatch.setattr(render, "render_sheet", None)  # drawing would fail
    known = two.get(route, params={"key": key}, headers={"If-None-Match": tag})
    assert (known.status_code, known.headers["etag"]) == (304, tag)


def test_two_sheets_of_a_song_have_their_own_tags(client, chart):
    pytest.importorskip("pypdfium2")
    key = _paste(client, chart, "Paper Boats")
    asked = [("/sheet.pdf", {}), ("/sheet.png", {}), ("/sheet.pdf", {"transpose": 1})]
    tags = [client.get(r, params={"key": key, **kw}).headers["etag"] for r, kw in asked]
    assert len(set(tags)) == 3


def test_a_download_of_a_song_is_asked_for_again(client, chart):
    key = _paste(client, chart, "Paper Boats")
    for route in ("/song.cho", "/song.txt", "/sheet.pdf"):
        assert "no-cache" in client.get(route, params={"key": key}).headers["cache-control"]


def test_a_song_with_a_date_in_its_meta_has_a_sheet(chart):
    import datetime

    from songleaf.parse import parse_chords_over_lyrics

    song = parse_chords_over_lyrics(chart, meta={"title": "Paper Boats", "on": datetime.date(2031, 4, 1)})
    client = TestClient(mk_app(sources=[], store={"paste:1": song}))
    assert client.get("/sheet", params={"key": "paste:1"}).status_code == 200


def test_a_song_that_goes_while_the_search_runs_is_passed_over(chart):
    class Going(dict):
        def __iter__(self):
            return iter([*super().__iter__(), "paste:gone"])

    store = Going()
    tools.import_text(chart, title="Paper Boats", store=store)
    assert [hit.title for hit in StoredWebSource(store).search("paper boats")] == ["Paper Boats"]


def test_a_sheet_that_other_code_drew_is_sent_again(store, chart, monkeypatch):
    from songleaf import web

    before = TestClient(mk_app(sources=[], store=store))
    key = _paste(before, chart, "Paper Boats")
    tag = before.get("/sheet.pdf", params={"key": key}).headers["etag"]
    monkeypatch.setattr(web, "_code_digest", lambda: "another")
    after = TestClient(mk_app(sources=[], store=store))
    sent = after.get("/sheet.pdf", params={"key": key}, headers={"If-None-Match": tag})
    assert sent.status_code == 200 and sent.headers["etag"] != tag


def test_the_digest_of_the_code_follows_the_code_and_the_fonts(tmp_path, monkeypatch):
    from songleaf import web

    (fonts := tmp_path / "fonts").mkdir()
    (tmp_path / "web.py").write_text("size = 1")
    (fonts / "Some.ttf").write_bytes(b"1")
    monkeypatch.setattr(web, "__file__", str(tmp_path / "web.py"))
    monkeypatch.setattr(web, "FONTS_DIR", fonts)
    said = [web._code_digest()]
    (tmp_path / ".#web.py").symlink_to(tmp_path / "nothing")  # an editor's lock
    assert web._code_digest() == said[0]
    for path in (tmp_path / "web.py", fonts / "Some.ttf"):
        path.write_text("size = 2")
        said.append(web._code_digest())
    assert len(set(said)) == 3
