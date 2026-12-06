"""Sparse word anchors aligned to LRC lines (songleaf#72), on synthetic charts."""

import pytest

from songleaf.model import Song
from songleaf.timing import align_anchors, parse_lrc, with_anchor_times

LRC = parse_lrc(
    "[00:10.00]Paper boats on the stream\n"
    "[00:15.00]Carry the names of a dream\n"
    "[00:20.00]Mary had a little lamb\n"
    "[00:25.00]Its fleece was white as snow\n"
)


def _by_index(result):
    return {r["index"]: r for r in result}


def test_matched_anchors_get_the_time_of_their_word():
    result = _by_index(align_anchors(["Paper", "stream", "Carry", "dream"], LRC))
    assert [result[i]["confidence"] for i in range(4)] == ["high"] * 4
    assert result[0]["t_s"] == 10.0 and result[2]["t_s"] == 15.0
    assert 10.0 < result[1]["t_s"] < 15.0 < result[3]["t_s"] < 20.0


def test_a_syllable_matches_its_word_by_prefix():
    (hit,) = align_anchors(["Mar-"], LRC)
    assert hit["confidence"] == "high" and hit["t_s"] == 20.0


def test_none_anchors_are_timed_between_neighbours_and_flagged():
    result = _by_index(align_anchors(["Paper", None, "Carry"], LRC))
    assert result[1]["confidence"] == "no_lyric"
    assert result[0]["t_s"] < result[1]["t_s"] < result[2]["t_s"]


def test_an_anchor_that_matches_nothing_is_interpolated_or_unmatched():
    result = _by_index(align_anchors(["zzzz", "Paper", "qqqq", "Carry", "yyyy"], LRC))
    assert result[0]["confidence"] == "unmatched" and result[0]["t_s"] is None
    assert result[2]["confidence"] == "interpolated"
    assert result[0 + 1]["t_s"] < result[2]["t_s"] < result[3]["t_s"]
    assert result[4]["confidence"] == "unmatched" and result[4]["t_s"] is None


def test_a_missing_lrc_line_does_not_shift_later_anchors():
    anchors = ["Paper", "stream", "Carry", "dream", "Mary", "lamb", "fleece", "snow"]
    full = _by_index(align_anchors(anchors, LRC))
    without = [line for line in LRC if "Carry" not in line[1]]  # an ad lib the LRC lacks
    gap = _by_index(align_anchors(anchors, without))
    for i in (0, 4, 5, 6, 7):  # what the LRC still has keeps its time (a line before the gap stretches)
        assert gap[i]["confidence"] == "high" and gap[i]["t_s"] == full[i]["t_s"]
    assert gap[1]["confidence"] == "high"
    assert gap[2]["confidence"] != "high" and gap[3]["confidence"] != "high"
    assert gap[1]["t_s"] < gap[2]["t_s"] < gap[3]["t_s"] < gap[4]["t_s"]  # still in order, between neighbours


def test_a_repeated_word_does_not_desynchronise_the_rest():
    # "the" is in two lines; the chart's anchors skip the first line entirely
    result = _by_index(align_anchors(["Carry", "the", "dream", "Mary"], LRC))
    times = [result[i]["t_s"] for i in range(4)]
    assert times == sorted(times) and result[3]["t_s"] == 20.0


def test_short_words_count_for_less_than_long_ones():
    # one long match beats two short ones that would pull the alignment elsewhere
    lrc = parse_lrc("[00:01.00]a of a of\n[00:05.00]Lantern glow")
    (hit,) = align_anchors(["Lantern"], lrc)
    assert hit["t_s"] == 5.0
    (short,) = align_anchors(["of"], lrc)
    assert short["confidence"] == "high" and short["t_s"] < 5.0


def test_empty_inputs():
    assert align_anchors([], LRC) == []
    assert [r["confidence"] for r in align_anchors(["a", None], [])] == [
        "unmatched",
        "no_lyric",
    ]
    assert align_anchors(["x"], parse_lrc("[00:01.00]")) [0]["t_s"] is None


def test_an_instrumental_gap_does_not_stretch_the_last_words_of_a_line():
    lrc = parse_lrc("[00:10.00]one two three four\n[01:30.00]five")
    (hit,) = align_anchors(["four"], lrc)
    assert hit["t_s"] < 20.0  # not 10 + 80 * 3/4


def test_with_anchor_times_makes_time_annotations_with_confidence():
    song = Song("Paper boats on the stream")
    anchors = [(0, "Paper"), (6, "boats"), (12, None), (13, "qqqq")]
    timed = with_anchor_times(song, anchors, "[00:10.00]Paper boats on the stream")
    notes = timed.of_kind("time")
    assert [(a.start, a.body["confidence"]) for a in notes] == [
        (0, "high"),
        (6, "high"),
    ]  # the trailing ones have no neighbour after them: no time
    assert notes[0].body["ms"] == 10000 and notes[0].body["source"] == "lrc"
    again = with_anchor_times(timed, anchors, "[00:10.00]Paper boats on the stream")
    assert len(again.of_kind("time")) == 2  # earlier times are replaced, not stacked


def test_a_repeated_chorus_takes_its_earliest_occurrence():
    lrc = parse_lrc("[00:10.00]hello world\n[00:20.00]verse words here\n[00:30.00]hello world")
    result = align_anchors(["hello", "world"], lrc)
    assert [r["t_s"] for r in result] == [10.0, 14.0]


def test_an_empty_line_ends_the_previous_line():
    lrc = parse_lrc("[00:10.00]one two three four\n[00:12.00]\n[00:40.00]five")
    (four,) = align_anchors(["four"], lrc)
    assert four["t_s"] == 11.5


def test_apostrophes_accents_and_case_are_ignored():
    lrc = parse_lrc("[00:10.00]It\u2019s a caf\u00e9, I'm told")
    result = align_anchors(["IT'S", "cafe\u0301", "Im"], lrc)
    assert [r["confidence"] for r in result] == ["high"] * 3


def test_an_equal_word_beats_a_prefix_of_a_longer_one():
    lrc = parse_lrc("[00:10.00]these\n[00:20.00]the")
    (hit,) = align_anchors(["the"], lrc)
    assert hit["t_s"] == 20.0


def test_an_unsorted_lrc_is_sorted():
    shuffled = list(reversed(LRC))
    assert align_anchors(["Mary"], shuffled) == align_anchors(["Mary"], LRC)


def test_anchors_out_of_song_order_are_refused():
    with pytest.raises(ValueError, match="song order"):
        with_anchor_times(Song("a b"), [(2, "b"), (0, "a")], "[00:01.00]a b")
