"""Stanzas kept whole: codas in fragments, score snippets, unlabelled choruses."""

from dataclasses import replace

import pytest

from songleaf.importers import import_song
from songleaf.render import (
    DenseStyle,
    _as_layout,
    _cuts,
    _flow,
    _flow_rows,
    _join_coda,
    _layout,
    _paint,
    _pieces,
    _Row,
    _rows_height,
)

STYLE = DenseStyle()


def _song(text):
    return import_song(text, title="t", format="chords-over-lyrics").song


def _rows(*starts, n):
    return [_Row([], 1.0, 0.0, stanza_start=i in starts) for i in range(n)]


def _starts(rows):
    return [i for i, row in enumerate(rows) if row.stanza_start]


def test_a_coda_in_fragments_is_one_block():
    rows = _rows(0, 4, 5, 7, n=8)
    _join_coda(rows)
    assert _starts(rows) == [0, 4]


def test_short_stanzas_all_through_are_left_alone():
    rows = _rows(0, 2, 4, 6, 8, n=10)
    _join_coda(rows)
    assert _starts(rows) == [0, 2, 4, 6, 8]


def test_a_stanza_start_is_marked_on_its_first_row():
    rows = _layout(_pieces(_song("one\ntwo\nthree\n\nfour\nfive\nsix")), 10, 500, STYLE)
    assert [row.stanza_start for row in rows] == [bool(r.gap_before) or k == 0 for k, r in enumerate(rows)]


def test_an_unlabelled_chorus_is_marked_the_first_time_too():
    pieces = _pieces(_song("v one\nv two\n\nsing la\nsing lo\n\nv three\nv four\n\nsing la\nsing lo"))
    assert [p.refrain for p in pieces] == [False, False, True, True, False, False, True, True]


def test_a_labelled_song_keeps_its_labels():
    pieces = _pieces(_song("[Verse]\nsing la\nsing lo\n\nsing la\nsing lo"))
    assert not any(p.refrain for p in pieces)


def test_a_song_that_is_all_repeats_has_no_chorus_to_set_apart():
    pieces = _pieces(_song("a one\na two\n\nb one\nb two\n\na one\na two\n\nb one\nb two"))
    assert not any(p.refrain for p in pieces)


@pytest.mark.parametrize("sizes", [(3, 2, 1, 2), (4, 2, 2, 1), (5, 1, 2, 2)])
def test_balancing_columns_does_not_cut_a_stanza_that_fitted(sizes):
    song = _song("\n\n".join("\n".join(f"w{i} x{j}" for j in range(n)) for i, n in enumerate(sizes)))
    layout = _as_layout("handout", None)
    pieces, paint = _pieces(song), _paint(song, layout.style, layout.shading)
    for size in (14, 18, 40):
        flows = [
            _flow(pieces, "t", size, width=500, height=750, layout=each, paint=paint)
            for each in (replace(layout, balance=False), layout)
        ]
        plain, balanced = (_cuts(flow.frames) for flow in flows)
        assert balanced <= plain, size


def test_a_one_line_tag_does_not_make_an_all_repeating_song_a_chorus():
    body = "a one\na two\n\nb one\nb two\n\na one\na two\n\nb one\nb two"
    pieces = _pieces(_song(body + "\n\nthe end"))
    assert not any(p.refrain for p in pieces)


def _handout_flows(song, size, *, columns=2):
    layout = _as_layout("handout", None)
    layout = replace(layout, columns=columns)
    pieces, paint = _pieces(song), _paint(song, layout.style, layout.shading)
    return [
        _flow(pieces, "t", size, width=500, height=750, layout=each, paint=paint)
        for each in (replace(layout, balance=False), layout)
    ]


@pytest.mark.parametrize("n", [2, 4, 6, 12, 20])
def test_a_one_stanza_song_is_split_evenly_over_the_columns(n):
    song = _song("\n".join(f"word {i}" for i in range(n)))
    _, balanced = _handout_flows(song, 14)
    assert [len(f) for f in balanced.frames if f] == [n // 2, n // 2]


def test_short_verses_do_not_hide_a_repeated_chorus():
    text = "v one\n\nsing la\nsing lo\n\nv two\n\nsing la\nsing lo"
    assert [p.refrain for p in _pieces(_song(text))] == [False, True, True, False, True, True]


@pytest.mark.parametrize(
    "sizes", [(6, 2, 2, 5, 3), (3, 5, 2, 4, 6, 1), (2, 7, 3, 3, 4), (8, 2, 3, 2, 5, 2)]
)
def test_three_columns_are_as_short_as_any_height_allows(sizes):
    song = _song("\n\n".join("\n".join(f"w{i} x{j}" for j in range(n)) for i, n in enumerate(sizes)))
    for size in (14, 18, 24):
        plain, balanced = _handout_flows(song, size, columns=3)
        if plain.overflow or len(plain.frames) > 3:
            continue
        rows = [row for frame in plain.frames for row in frame]
        style = _as_layout("handout", None).style
        tallest = max(_rows_height(f, size, style) for f in balanced.frames if f)
        shorter = [
            h for h in _fitting_heights(rows, size, style, _cuts(plain.frames))
            if h < tallest - 1e-6
        ]
        assert not shorter, (size, tallest, shorter[0])


def _fitting_heights(rows, size, style, cuts):
    """Heights, on a fine grid, at which the rows flow into three columns."""
    total = _rows_height(rows, size, style)
    for step in range(int(total * 4)):
        height = total / 6 + step / 4
        if height >= total:
            return
        tried, over = _flow_rows(
            rows, size, style, iter(lambda: height, None), keep_stanzas=True
        )
        if len(tried) <= 3 and not over and _cuts(tried) <= cuts:
            yield max(_rows_height(f, size, style) for f in tried)


@pytest.mark.parametrize("intro", ["C  G  Am  F", "Am   F"])
def test_a_wordless_intro_does_not_make_one_repeated_stanza_a_chorus(intro):
    pieces = _pieces(_song(intro + "\n\nla one\nla two\n\nla one\nla two"))
    assert not any(p.refrain for p in pieces)
