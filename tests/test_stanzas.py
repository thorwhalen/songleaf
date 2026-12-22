"""Stanzas kept whole: codas in fragments, score snippets, unlabelled choruses."""

from dataclasses import replace

import pytest

from songleaf.importers import import_song
from songleaf.render import (
    DenseStyle,
    _as_layout,
    _cuts,
    _flow,
    _join_coda,
    _layout,
    _paint,
    _pieces,
    _Row,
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
