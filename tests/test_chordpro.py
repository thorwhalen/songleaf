"""ChordPro parsing, and the local folder source routing ChordPro files to it."""

import pytest

from songleaf.chordpro import parse_chordpro
from songleaf.sources import LocalFolderSource

CHART = """\
# a synthesized song
{title: Paper Boats}
{artist: The Invented Band}
{key: G}
{capo: 2}
{tempo: 96}
{c: Intro}
[G] [D] [Em]

{sov: Verse 1}
Paper [G]boats [D]drift
on the [Em]stream[C]
{eov}
{soc}
[G]Sing it [D]slow
{eoc}
{c: Outro}
"""


def chords_of(song):
    return [(a.start, a.body["symbol"]) for a in song.of_kind("chord")]


def test_directives_become_metadata():
    meta = parse_chordpro(CHART).meta
    assert meta == {
        "title": "Paper Boats",
        "artist": "The Invented Band",
        "key": "G",
        "capo": 2,
        "tempo": 96,
    }


def test_inline_chords_anchor_on_the_bracket_free_text():
    song = parse_chordpro(CHART)
    assert "[" not in song.text and "{" not in song.text
    assert song.text.startswith("\n\nPaper boats drift\non the stream\n")
    assert chords_of(song)[:5] == [
        (0, "G"),
        (0, "D"),
        (0, "Em"),
        (8, "G"),
        (14, "D"),
    ]


def test_chord_only_line_is_an_empty_line_with_its_chords_in_order():
    song = parse_chordpro("[G] [D] [Em]\nla")
    assert song.text == "\nla"
    assert chords_of(song) == [(0, "G"), (0, "D"), (0, "Em")]


def test_sections_span_their_lines_and_trailing_comment_is_a_marker():
    song = parse_chordpro(CHART)
    sections = song.of_kind("section")
    assert [a.body["label"] for a in sections] == [
        "Intro",
        "Verse 1",
        "Chorus",
        "Outro",
    ]
    verse = sections[1]
    assert song.text[verse.start : verse.end] == "Paper boats drift\non the stream"
    assert sections[-1].body.get("marker") is True
    assert "marker" not in verse.body


def test_comments_unknown_directives_and_blank_runs_are_dropped():
    song = parse_chordpro("# note\n{define: G base-fret 1}\n\n\nla\n\n\n\nli\n")
    assert song.text == "la\n\nli"


def test_empty_input():
    song = parse_chordpro("")
    assert song.text == "" and not song.annotations


@pytest.mark.parametrize("ext", [".cho", ".chopro", ".crd", ".pro"])
def test_local_folder_routes_chordpro_extensions(tmp_path, ext):
    (tmp_path / f"Nobody Real - Paper Boats{ext}").write_text(CHART)
    source = LocalFolderSource(str(tmp_path))
    (hit,) = source.search("paper boats")
    song = source.get(hit.id)
    assert "[" not in song.text and "{" not in song.text
    assert song.of_kind("chord")
    assert song.meta["capo"] == 2 and song.meta["artist"] == "The Invented Band"


def test_txt_files_still_use_chords_over_lyrics(tmp_path, chart):
    (tmp_path / "Nobody Real - Paper Boats.txt").write_text(chart)
    source = LocalFolderSource(str(tmp_path))
    (hit,) = source.search("paper boats")
    assert source.get(hit.id).of_kind("chord")


def test_only_brackets_that_read_as_chords_are_chords():
    song = parse_chordpro(
        "[---][Verse 1]\n[G]Paper boats [D]drift [x2]\n[N.C.]silver stream"
    )
    assert [a.body["symbol"] for a in song.of_kind("chord")] == ["G", "D", "N.C."]
    assert song.text == "Paper boats drift [x2]\nsilver stream"
    (verse,) = song.of_kind("section")
    assert verse.body["label"] == "Verse 1" and verse.start == 0


def test_free_form_chordpro_chords_stay_chords():
    song = parse_chordpro("[H7]Paper [Hm]boats [am]drift [N/C]on")
    assert [a.body["symbol"] for a in song.of_kind("chord")] == [
        "H7",
        "Hm",
        "am",
        "N/C",
    ]


def test_a_label_right_after_a_chorus_directive_is_one_section():
    song = parse_chordpro("{soc}\n[Chorus]\nla la [G]la\n{eoc}")
    assert song.text == "la la la"
    assert [a.body["label"] for a in song.of_kind("section")] == ["Chorus"]


def sections_of(song):
    return [
        (a.body["label"], song.text[a.start : a.end], a.body.get("marker", False))
        for a in song.of_kind("section")
    ]


@pytest.mark.parametrize(
    "start, end, label",
    [
        ("soc", "eoc", "Chorus"),
        ("start_of_verse", "end_of_verse", "Verse"),
        ("sob", "eob", "Bridge"),
    ],
)
def test_a_section_ends_at_its_end_directive(start, end, label):
    song = parse_chordpro(
        f"{{{start}}}\n[G]Sing it slow\n\nsing it low\n\n{{{end}}}\n\n[D]carry the names\nhome"
    )
    assert sections_of(song) == [(label, "Sing it slow\n\nsing it low", False)]
    assert song.text.endswith("carry the names\nhome")


def test_a_section_after_unlabelled_lines_starts_where_it_is_opened():
    song = parse_chordpro("{soc}\nla\n{eoc}\nplain\n{sov: Verse 2}\nlo\n{eov}\nend")
    assert sections_of(song) == [("Chorus", "la", False), ("Verse 2", "lo", False)]


def test_an_empty_environment_is_a_marker_and_claims_no_later_line():
    song = parse_chordpro("{soc}\n{eoc}\nplain")
    assert sections_of(song) == [("Chorus", "", True)]
    assert song.text == "\nplain"


def test_an_end_directive_with_nothing_open_changes_nothing():
    assert parse_chordpro("{eoc}\nla\n{eoc}\nlo") == parse_chordpro("la\nlo")


def test_unlabelled_lines_after_a_chorus_survive_the_export():
    from songleaf.export import to_chordpro

    song = parse_chordpro("{soc}\n[G]Sing\n{eoc}\ncarry [D]on")
    assert sections_of(song) == [("Chorus", "Sing", False)]
    again = parse_chordpro(to_chordpro(song))
    assert again.text == song.text
    assert again.annotations == song.annotations


def test_a_section_of_empty_brackets_only_is_a_marker():
    assert sections_of(parse_chordpro("la\n{soc}\n[ ]")) == [("Chorus", "", True)]


def test_a_chord_after_the_last_word_stays_on_its_line():
    song = parse_chordpro("carry it [Em]\nhome [G]")
    assert song.text == "carry it\nhome"
    assert chords_of(song) == [(8, "Em"), (13, "G")]


def test_chords_at_one_place_keep_their_order_in_exports():
    from songleaf.export import to_chordpro, to_text

    song = parse_chordpro("la la [G] [D] [Em]\n[D][C]next")
    assert to_chordpro(song) == "la la[G][D][Em]\n[D][C]next\n"
    assert to_text(song).splitlines()[0].split() == ["G", "D", "Em"]
    assert chords_of(parse_chordpro(to_chordpro(song))) == chords_of(song)


def test_lines_after_a_section_are_drawn_apart_from_it():
    from songleaf.render import _pieces

    song = parse_chordpro("{soc}\n[G]la la\n{eoc}\nplain one\nplain two")
    drawn = [(p.text, p.section, p.new_paragraph) for p in _pieces(song)]
    assert drawn == [
        ("la la", "Chorus", True),
        ("plain one", "", True),
        ("plain two", "", False),
    ]


def test_chords_only_keeps_the_lines_after_a_section_out_of_it():
    from songleaf.render import chords_only

    song = chords_only(
        parse_chordpro("{soc}\n[G]la [C]lo\n{eoc}\n\n[D]plain\n\n[E]more")
    )
    assert song.text == "G C\n\nD\n\nE"
    assert sections_of(song) == [("Chorus", "G C", False)]
