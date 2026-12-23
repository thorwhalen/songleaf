"""Transposition: chords move, words and the stored song do not."""

import pytest

from songleaf import tools
from songleaf.harmony import transpose, transposition_table
from songleaf.model import Song, chord
from songleaf.parse import parse_chords_over_lyrics
from songleaf.store import song_store


def test_transposing_moves_chords_and_nothing_else():
    song = Song("la la", [chord(0, "G"), chord(3, "D/F#")], meta={"title": "T"})
    moved = transpose(song, 2)
    assert [a.body["symbol"] for a in moved.of_kind("chord")] == ["A", "E/G#"]
    assert moved.text == song.text and moved.meta["transposed"] == 2
    assert [a.body["symbol"] for a in song.of_kind("chord")] == ["G", "D/F#"]
    assert transpose(song, 12) is song


def test_a_full_turn_comes_back_and_flat_keys_spell_flats():
    symbols = ["F", "C", "Dm", "Bb"]
    there = transposition_table(symbols, 5)["chords"]
    back = transposition_table(list(there.values()), -5)["chords"]
    assert list(back.values()) == symbols
    assert transposition_table(symbols, 5)["key"] == "Bb" and there["F"] == "Bb"


def test_sheet_transposes_without_touching_the_store(memory_source, tmp_path):
    store = song_store(str(tmp_path / "songs"))
    result = tools.sheet(
        "memory:1",
        output=str(tmp_path / "s.pdf"),
        transpose=-2,
        sources=[memory_source],
        store=store,
    )
    assert result["pages"] == 1
    assert store["memory:1"].of_kind("chord")[0].body["symbol"] == "G"


def _song_in(key):
    return parse_chords_over_lyrics(
        "G     D\npaper boats\nEm    G\ndrift on", meta={"title": "Boats", "key": key}
    )


@pytest.mark.parametrize(
    "written, semitones, moved",
    [
        ("G", 2, "A"),
        ("G", 1, "Ab"),
        ("G", -1, "Gb"),
        ("Em", 2, "F#m"),
        ("Bb", -1, "A"),
        ("G major", 3, "Bb major"),
        ("A minor", -2, "G minor"),
        ("B♭", 2, "C"),
        ("A m", 2, "B m"),
        ("A-minor", 2, "B-minor"),
    ],
)
def test_the_written_key_moves_with_the_chords(written, semitones, moved):
    assert transpose(_song_in(written), semitones).meta["key"] == moved


def test_the_written_key_is_spelled_as_the_chords_are():
    song = parse_chords_over_lyrics(
        "E  D  E  D\nla la la la", meta={"key": "E mixolydian"}
    )
    up = transpose(song, 2)
    assert [a.body["symbol"] for a in up.of_kind("chord")] == ["F#", "E", "F#", "E"]
    assert up.meta["key"] == "F# mixolydian"


def test_an_unreadable_written_key_is_left_out_of_a_transposed_song():
    song = _song_in("Sol maior")
    assert "key" not in transpose(song, 2).meta
    assert song.meta["key"] == transpose(song, 12).meta["key"] == "Sol maior"


def test_a_song_without_a_written_key_gains_none():
    assert "key" not in transpose(parse_chords_over_lyrics("G D\nla la"), 2).meta


def test_sheet_heading_and_export_name_the_transposed_key():
    from songleaf.export import to_chordpro
    from songleaf.render import _heading

    song = _song_in("G")
    assert _heading(transpose(song, 2)).endswith("key A")
    assert "{key: A}" in to_chordpro(song, transpose=2)
    assert "{key: G}" in to_chordpro(song)
