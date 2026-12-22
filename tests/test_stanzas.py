"""Stanzas kept whole: codas in fragments, score snippets, unlabelled choruses."""

from songleaf.importers import import_song
from songleaf.render import DenseStyle, _join_coda, _layout, _pieces, _Row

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
