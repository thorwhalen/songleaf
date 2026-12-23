"""The songbook: a group of songs as one PDF with a table of contents and bookmarks."""

import io

import pytest
from pypdf import PdfReader

from songleaf import tools
from songleaf.library import save_groups
from songleaf.store import song_store

pytest.importorskip("reportlab")


def _group(root, *keys):
    edges = [
        {"id": f"e{i}", "parent": "Setlist", "child": k, "kind": "contains"}
        for i, k in enumerate(keys)
    ]
    save_groups({"nodes": [{"id": "Setlist"}], "edges": edges}, revision=0, root=str(root))


@pytest.fixture
def book(memory_source, tmp_path):
    _group(tmp_path / "lib", "memory:2", "memory:1")
    out = tmp_path / "book.pdf"
    result = tools.songbook(
        "setlist",  # a name, not the id's spelling
        output=str(out),
        library_root=str(tmp_path / "lib"),
        sources=[memory_source],
        store=song_store(str(tmp_path / "songs")),
    )
    return result, PdfReader(str(out))


def test_songs_follow_the_list_order_after_a_table_of_contents(book):
    result, reader = book
    assert [s["key"] for s in result["songs"]] == ["memory:2", "memory:1"]
    assert result["songs"][0]["page"] == 2  # page 1 is the contents
    assert len(reader.pages) == result["pages"]
    assert result["songs"][1]["page"] > result["songs"][0]["page"]
    toc_text = reader.pages[0].extract_text()
    assert "Quiet Road" in toc_text and "Paper Boats" in toc_text


def test_every_song_is_a_bookmark_and_every_page_is_numbered(book):
    result, reader = book
    titles = [item.title for item in reader.outline]
    assert titles[0] == "Setlist" and len(titles) == 3
    n = result["pages"]
    assert f"{n} / {n}" in reader.pages[-1].extract_text()


def test_an_unknown_or_empty_list_is_an_error(memory_source, tmp_path):
    kwargs = dict(library_root=str(tmp_path / "lib"), sources=[memory_source])
    with pytest.raises(LookupError):
        tools.songbook("nothing", output=str(tmp_path / "x.pdf"), **kwargs)


def test_the_web_route_serves_the_book(memory_source, tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from songleaf.web import mk_app

    _group(tmp_path / "lib", "memory:1")
    client = TestClient(
        mk_app(
            sources=[memory_source],
            store=song_store(str(tmp_path / "songs")),
            library_root=str(tmp_path / "lib"),
        )
    )
    response = client.get("/songbook.pdf", params={"group": "Setlist"})
    assert response.status_code == 200
    assert len(PdfReader(io.BytesIO(response.content)).pages) == 2
    assert client.get("/songbook.pdf", params={"group": "Nope"}).status_code == 404
    assert (
        client.get("/songbook.pdf", params={"group": "Setlist", "layout": "zz"}).status_code
        == 400
    )


@pytest.mark.parametrize("title", ["Kağıt Gemiler", "Χάρτινες Βάρκες", "Бумажные лодки"])
def test_the_contents_are_drawn_in_the_script_of_the_titles(title, chart):
    from songleaf.parse import parse_chords_over_lyrics
    from songleaf.songbook import render_songbook

    song = parse_chords_over_lyrics(chart, meta={"title": title, "artist": "Şirin Ğ"})
    out = io.BytesIO()
    render_songbook([("memory:1", song)], out, title=f"{title} ♪")
    contents = PdfReader(out).pages[0].extract_text()
    assert f"{title} - Şirin Ğ" in contents and f"{title} ♪" in contents


def test_a_title_too_long_for_its_line_is_cut_before_the_page_number(chart):
    from songleaf.parse import parse_chords_over_lyrics
    from songleaf.songbook import render_songbook

    song = parse_chords_over_lyrics(chart, meta={"title": "Бумага " * 40})
    out = io.BytesIO()
    render_songbook([("memory:1", song)], out)
    placed = []
    PdfReader(out).pages[0].extract_text(
        visitor_text=lambda text, cm, tm, font, size: placed.append((text.strip(), tm[4]))
    )
    from songleaf.render import usable_font
    from reportlab.pdfbase.pdfmetrics import stringWidth

    [(label, left)] = [p for p in placed if p[0].startswith("Бумага")]
    [(_, number_at)] = [p for p in placed if p[0] == "2"]
    assert label.endswith("…")
    assert left + stringWidth(label, usable_font("DejaVuSans"), 12) < number_at


@pytest.mark.parametrize("title", ["Songbook", "Songs for the summer festival, second evening"])
def test_the_heading_of_the_contents_fits_the_page(chart, title):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    from songleaf.parse import parse_chords_over_lyrics
    from songleaf.render import usable_font
    from songleaf.songbook import DFLT_TOC_MARGIN, render_songbook

    out = io.BytesIO()
    render_songbook([("memory:1", parse_chords_over_lyrics(chart))], out, title=title)
    page, drawn = PdfReader(out).pages[0], []
    page.extract_text(visitor_text=lambda text, cm, tm, font, size: drawn.append((text.strip(), size)))
    [size] = [size for text, size in drawn if text == title]
    width = stringWidth(title, usable_font("DejaVuSans-Bold"), size)
    assert width <= float(page.mediabox.width) - 2 * DFLT_TOC_MARGIN + 0.1
    assert size == pytest.approx(21.6) or title != "Songbook"


def test_a_heading_too_long_for_a_line_is_cut_at_the_size_of_the_rows(chart):
    from songleaf.parse import parse_chords_over_lyrics
    from songleaf.songbook import DFLT_TOC_SIZE, render_songbook

    out, drawn = io.BytesIO(), []
    render_songbook([("memory:1", parse_chords_over_lyrics(chart))], out, title="Summer songs " * 20)
    PdfReader(out).pages[0].extract_text(
        visitor_text=lambda text, cm, tm, font, size: drawn.append((text.strip(), size))
    )
    [(heading, size)] = [d for d in drawn if d[0].startswith("Summer")]
    assert heading.endswith("…") and size == pytest.approx(DFLT_TOC_SIZE)


def test_a_page_too_narrow_for_a_title_ends_all_the_same(chart):
    from songleaf.songbook import _toc_pdf

    rows = [{"key": "memory:1", "title": "Paper Boats", "artist": "", "page": 2}]
    assert len(_toc_pdf("Songbook", rows, page_size=(120, 300), size=12).pages) == 1
