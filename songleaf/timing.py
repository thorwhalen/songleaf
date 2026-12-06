"""Play-along: a song's media links and line timings (songleaf#30).

- **Media** (:func:`with_media`): the song's recording on YouTube or Spotify, as ids
  in ``meta["media"]`` (``{"youtube": "dQw4w9WgXcQ"}``), checked against each
  service's id format so the page can embed a player without trusting free text.
- **Timings** (:func:`with_lrc`): an ``.lrc`` file (or LRCLIB's synced lyrics) gives
  a time per lyric line; :func:`align_lrc` matches its lines to the song's lines by
  word overlap (token F1, in order, skipping what does not match), and each matched
  line gets a ``"time"`` annotation: a point at the line's start,
  ``body={"ms": 61230, "source": "lrc"}``. **Only the times are kept, never the
  LRC's text**, so a song's lyrics stay the ones it was imported with.

- **Sparse anchors** (:func:`align_anchors`, :func:`with_anchor_times`): a chart that
  prints only a word or syllable under each chord cannot be aligned line by line. The
  anchors are aligned to the LRC's word stream as a whole (a weighted longest common
  subsequence), so one bad spot does not desynchronise the rest; each time carries a
  ``confidence``.

The page then follows the recording: the line whose time has come scrolls into
view.

>>> from songleaf.model import Song
>>> song = Song("Paper boats on a stream\\ncarry the names of a dream")
>>> lrc = "[ar:Someone]\\n[00:12.50]Paper boats on the stream\\n[00:17.00]Carry the names of my dream"
>>> timed = with_lrc(song, lrc)
>>> [(a.start, a.body["ms"]) for a in timed.of_kind("time")]
[(0, 12500), (24, 17000)]
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import replace
from functools import partial

from songleaf.model import Annotation, Song

#: ``[mm:ss]``, ``[mm:ss.xx]`` or ``[mm:ss:xx]`` (minutes may exceed 59).
_TIME_TAG = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_OFFSET_TAG = re.compile(r"^\[offset:\s*([+-]?\d+)\s*\]\s*$", re.IGNORECASE)
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
MEDIA_IDS: dict[str, re.Pattern] = {
    "youtube": re.compile(r"[A-Za-z0-9_-]{11}"),
    "spotify": re.compile(r"[A-Za-z0-9]{22}"),  # a track id
}
#: Where each service's id sits in a link to it (a watch, share, embed or track URL).
MEDIA_LINKS: dict[str, re.Pattern] = {
    "youtube": re.compile(
        r"(?:youtu\.be/|[?&]v=|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])"
    ),
    "spotify": re.compile(
        r"(?:/track/|spotify:track:)([A-Za-z0-9]{22})(?![A-Za-z0-9])"
    ),
}
DFLT_MIN_F1 = 0.5
#: Anchor alignment: words shorter than this match only exactly and count for less.
DFLT_MIN_WORD_LEN = 3
DFLT_SHORT_WORD_WEIGHT = 0.3
#: A prefix match (a syllable of a word, a word inside a longer one) counts for a bit
#: less than an equal word, so exact words win a tie.
DFLT_PREFIX_WEIGHT = 0.8
#: How long the last LRC line is taken to last, and the longest a line is stretched
#: over (an instrumental gap after a line must not spread its words across the gap).
DFLT_LAST_LINE_MS = 3000
DFLT_MAX_LINE_MS = 8000


def media_id(service: str, text: str) -> str:
    """The *service* id in *text*: an id, or a link to it (watch, share, embed or track URL).

    >>> media_id("youtube", "https://youtu.be/dQw4w9WgXcQ?t=3")
    'dQw4w9WgXcQ'
    >>> media_id("spotify", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC?si=x")
    '4uLU6hMCjMI75M1A2tKUQC'
    """
    if service not in MEDIA_IDS:
        raise ValueError(
            f"unknown media service {service!r}; known: {sorted(MEDIA_IDS)}"
        )
    text = text.strip()
    if MEDIA_IDS[service].fullmatch(text):
        return text
    found = MEDIA_LINKS[service].search(text)
    if not found:
        raise ValueError(f"{text[:80]!r} is not a {service} id or link")
    return found.group(1)


def parse_lrc(text: str) -> list[tuple[int, str]]:
    """``(milliseconds, line text)`` per timed line of an LRC, sorted by time.

    A line with several time tags (a repeated chorus) appears once per tag; an
    ``[offset:+/-ms]`` tag shifts every time (positive: earlier, as the format says);
    metadata tags (``[ar:...]``) and untimed lines are skipped.
    """
    offset, timed = 0, []
    for raw in text.splitlines():
        line = raw.strip()
        m = _OFFSET_TAG.match(line)
        if m:
            offset = int(m.group(1))
            continue
        tags, pos = [], 0
        while (t := _TIME_TAG.match(line, pos)) is not None:
            minutes, seconds, frac = t.groups()
            ms = int(frac.ljust(3, "0")[:3]) if frac else 0
            tags.append((int(minutes) * 60 + int(seconds)) * 1000 + ms)
            pos = t.end()
        lyric = line[pos:].strip()
        timed += [(max(0, ms - offset), lyric) for ms in tags]
    return sorted(timed, key=lambda t: t[0])


def _tokens(text: str) -> Counter:
    return Counter(w.casefold() for w in _WORD.findall(text))


def token_f1(a: str, b: str) -> float:
    """Word-overlap F1 of two lines (case and punctuation ignored).

    >>> token_f1("Carry the names", "carry the NAMES of my dream")
    0.6667
    """
    ta, tb = _tokens(a), _tokens(b)
    common = sum((ta & tb).values())
    if not common:
        return 0.0
    precision, recall = common / sum(tb.values()), common / sum(ta.values())
    return round(2 * precision * recall / (precision + recall), 4)


def align_lrc(
    song: Song,
    lrc: list[tuple[int, str]],
    *,
    min_f1: float = DFLT_MIN_F1,
    lookahead: int = 4,
) -> list[tuple[int, int]]:
    """``(line start offset, ms)`` pairs: LRC lines matched in order to the song's lines.

    Each LRC line is matched to the best of the next ``lookahead`` unmatched song
    lines with lyrics, if its token F1 is at least ``min_f1``; an LRC line that
    matches none is skipped (an ad lib, a line the song does not have).
    """
    lines = [ln for ln in song.lines() if _tokens(ln.text)]
    pairs, cursor = [], 0
    for ms, text in lrc:
        if not _tokens(text):
            continue
        window = lines[cursor : cursor + lookahead]
        scored = [(token_f1(ln.text, text), k) for k, ln in enumerate(window)]
        best = max(scored, default=(0.0, 0), key=lambda s: (s[0], -s[1]))
        if best[0] >= min_f1:
            pairs.append((window[best[1]].start, ms))
            cursor += best[1] + 1
    return pairs


def _norm_words(text) -> list[str]:
    """The words of a text for matching: accents, case and apostrophes removed.

    >>> _norm_words("It's the café, I'm told")
    ['its', 'the', 'cafe', 'im', 'told']
    """
    folded = unicodedata.normalize("NFKD", text or "")
    folded = "".join(c for c in folded if not unicodedata.combining(c)).casefold()
    return _WORD.findall(re.sub(r"(?<=\w)['\u2019\u02bc](?=\w)", "", folded))


def _anchor_word(word) -> str:
    """The comparable form of an anchor: its normalised words joined, ``""`` for none."""
    return "".join(_norm_words(word))


def _word_score(
    a: str, b: str, *, min_len: int, short_weight: float, prefix_weight: float
) -> float:
    """How well two normalised words match: 0, ``short_weight``, ``prefix_weight`` or 1.

    Words of ``min_len`` letters or more match when one is a prefix of the other (an
    equal word scores 1, a prefix ``prefix_weight``), so a syllable (``mar-``) matches
    its word (``mary``); shorter ones must be equal and score ``short_weight``.

    >>> _word_score("mary", "mary", min_len=3, short_weight=0.3, prefix_weight=0.8)
    1.0
    >>> _word_score("mar", "mary", min_len=3, short_weight=0.3, prefix_weight=0.8)
    0.8
    >>> _word_score("a", "a", min_len=3, short_weight=0.3, prefix_weight=0.8)
    0.3
    >>> _word_score("mar", "stream", min_len=3, short_weight=0.3, prefix_weight=0.8)
    0.0
    """
    if not a or not b:
        return 0.0
    if len(a) >= min_len and len(b) >= min_len:
        if a == b:
            return 1.0
        return prefix_weight if a.startswith(b) or b.startswith(a) else 0.0
    return short_weight if a == b else 0.0


def _lrc_word_times(lrc, *, last_line_ms, max_line_ms) -> list[tuple[str, float]]:
    """``(word, seconds)`` for every word of the LRC, in order.

    A word's time is its line's start, moved on by the word's share of the line. A line
    lasts until the next line starts (an empty line, which marks where the singing stops,
    counts), but at most ``max_line_ms``.
    """
    lines = sorted(((ms, _norm_words(text)) for ms, text in lrc), key=lambda ln: ln[0])
    stream = []
    for k, (ms, words) in enumerate(lines):
        nxt = lines[k + 1][0] if k + 1 < len(lines) else ms + last_line_ms
        span = min(max(nxt - ms, 0), max_line_ms)
        stream += [
            (w, (ms + span * i / len(words)) / 1000) for i, w in enumerate(words)
        ]
    return stream


def align_anchors(
    anchors,
    lrc,
    *,
    min_word_len: int = DFLT_MIN_WORD_LEN,
    short_word_weight: float = DFLT_SHORT_WORD_WEIGHT,
    prefix_weight: float = DFLT_PREFIX_WEIGHT,
    last_line_ms: int = DFLT_LAST_LINE_MS,
    max_line_ms: int = DFLT_MAX_LINE_MS,
) -> list[dict]:
    """Times for sparse word anchors: ``[{"index", "t_s", "confidence"}]``, one per anchor.

    ``anchors`` is the ordered words or syllables printed under chords (or any other
    annotation), ``None`` for an anchor over a rest or a held note; ``lrc`` is
    :func:`parse_lrc`'s output. The alignment is global and in order (a weighted longest
    common subsequence of the anchors' words against the LRC's word stream), so one bad
    spot, an ad lib missing from the LRC or a section the chart repeats, cannot
    desynchronise what follows. ``confidence`` says where each time came from:

    - ``"high"``: the anchor matched a word of the LRC;
    - ``"interpolated"``: no match, timed between its matched neighbours;
    - ``"no_lyric"``: the anchor is ``None`` (or has no letters), timed likewise;
    - ``"unmatched"``: no match and no neighbour on one side; ``t_s`` is ``None``
      (as it is for a ``"no_lyric"`` anchor before the first match or after the last).

    Matching ignores case, accents and apostrophes. When a word repeats in the LRC, an
    anchor takes its earliest occurrence that keeps the order, so a chart that prints
    only the first chorus is not pulled to the last.

    There is no repeat handling: a long run of ``"interpolated"`` or ``"unmatched"``
    signals that the chart and the recording differ in structure. Memory is
    O(anchors x words), fine for a song.

    >>> lrc = [(10000, "Mary had a little lamb"), (14000, "its fleece was white")]
    >>> [(r["index"], r["t_s"], r["confidence"]) for r in
    ...  align_anchors(["Mar-", None, "lit-", "lamb", "fleece"], lrc)]
    [(0, 10.0, 'high'), (1, 11.2, 'no_lyric'), (2, 12.4, 'high'), (3, 13.2, 'high'), (4, 14.75, 'high')]
    """
    words = [_anchor_word(a) for a in anchors]
    stream = _lrc_word_times(lrc, last_line_ms=last_line_ms, max_line_ms=max_line_ms)
    pairs = [i for i, w in enumerate(words) if w]
    n, m = len(pairs), len(stream)
    score = partial(
        _word_score,
        min_len=min_word_len,
        short_weight=short_word_weight,
        prefix_weight=prefix_weight,
    )
    table = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        a = words[pairs[i - 1]]
        row, prev = table[i], table[i - 1]
        for j in range(1, m + 1):
            row[j] = max(prev[j], row[j - 1], prev[j - 1] + score(a, stream[j - 1][0]))
    times: dict[int, float] = {}
    i, j = n, m
    while i > 0 and j > 0:
        gain = score(words[pairs[i - 1]], stream[j - 1][0])
        if table[i][j] == table[i][j - 1]:  # skip the LRC word: the earliest match wins
            j -= 1
        elif gain and table[i][j] == table[i - 1][j - 1] + gain:
            times[pairs[i - 1]] = stream[j - 1][1]
            i, j = i - 1, j - 1
        else:
            i -= 1
    matched = sorted(times)
    result = []
    for index, anchor in enumerate(anchors):
        if index in times:
            result.append(
                {"index": index, "t_s": round(times[index], 3), "confidence": "high"}
            )
            continue
        before = max((k for k in matched if k < index), default=None)
        after = min((k for k in matched if k > index), default=None)
        kind = "interpolated" if words[index] else "no_lyric"
        if before is None or after is None:
            result.append(
                {
                    "index": index,
                    "t_s": None,
                    "confidence": "unmatched" if words[index] else "no_lyric",
                }
            )
            continue
        share = (index - before) / (after - before)
        t = times[before] + share * (times[after] - times[before])
        result.append({"index": index, "t_s": round(t, 3), "confidence": kind})
    return result


def with_anchor_times(
    song: Song, anchors, lrc_text: str, *, source: str = "lrc", **align_kwargs
) -> Song:
    """``song`` with a ``"time"`` annotation per timed anchor (earlier ones replaced).

    ``anchors`` is a list of ``(offset, word)``: the song offset each anchor sits at and
    the word or syllable under it (``None`` for none). Each annotation is a point at the
    offset, ``body={"ms", "source", "confidence"}``, like :func:`with_lrc`'s plus the
    confidence of :func:`align_anchors`; anchors left without a time get none. Every earlier ``"time"`` annotation is replaced,
    as :func:`with_lrc` does, so line times and anchor times do not mix.

    >>> from songleaf.model import Song
    >>> song = Song("Mary had a little lamb")
    >>> timed = with_anchor_times(song, [(0, "Mar-"), (12, "lit-")], "[00:10.00]Mary had a little lamb")
    >>> [(a.start, a.body["ms"], a.body["confidence"]) for a in timed.of_kind("time")]
    [(0, 10000, 'high'), (12, 11800, 'high')]
    """
    anchors = list(anchors)
    offsets = [at for at, _ in anchors]
    if offsets != sorted(offsets):
        raise ValueError(
            "anchors must be in song order: their offsets are not increasing"
        )
    aligned = align_anchors(
        [w for _, w in anchors], parse_lrc(lrc_text), **align_kwargs
    )
    times = [
        Annotation(
            "time",
            anchors[r["index"]][0],
            anchors[r["index"]][0],
            {
                "ms": round(r["t_s"] * 1000),
                "source": source,
                "confidence": r["confidence"],
            },
        )
        for r in aligned
        if r["t_s"] is not None
    ]
    kept = [a for a in song.annotations if a.kind != "time"]
    return replace(
        song, annotations=sorted(kept + times, key=lambda a: (a.start, a.end))
    )


def with_lrc(song: Song, lrc_text: str, *, source: str = "lrc", **align_kwargs) -> Song:
    """``song`` with ``"time"`` annotations from an LRC (earlier ones replaced).

    Only the times are added; the LRC's text is used to align and then dropped.
    """
    pairs = align_lrc(song, parse_lrc(lrc_text), **align_kwargs)
    times = [
        Annotation("time", at, at, {"ms": ms, "source": source}) for at, ms in pairs
    ]
    kept = [a for a in song.annotations if a.kind != "time"]
    return replace(
        song, annotations=sorted(kept + times, key=lambda a: (a.start, a.end))
    )


def with_media(song: Song, **ids: str | None) -> Song:
    """``song`` with media ids set in ``meta["media"]`` (an empty id removes one).

    >>> from songleaf.model import Song
    >>> with_media(Song("la"), youtube="dQw4w9WgXcQ").meta["media"]
    {'youtube': 'dQw4w9WgXcQ'}
    """
    media = dict(song.meta.get("media") or {})
    for service, value in ids.items():
        if service not in MEDIA_IDS:
            raise ValueError(
                f"unknown media service {service!r}; known: {sorted(MEDIA_IDS)}"
            )
        if not value:
            media.pop(service, None)
        elif not MEDIA_IDS[service].fullmatch(value):
            raise ValueError(f"{value!r} is not a {service} id")
        else:
            media[service] = value
    meta = {k: v for k, v in song.meta.items() if k != "media"}
    return replace(song, meta={**meta, **({"media": media} if media else {})})


#: ``(url, params) -> JSON``: how :func:`fetch_lrclib` reaches the network (inject it).
GetJson = Callable[[str, Mapping[str, str]], object]
LRCLIB_URL = "https://lrclib.net/api/get"


def _http_get_json(url: str, params: Mapping[str, str]):
    import json
    import urllib.parse
    import urllib.request

    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": "songleaf (https://github.com/thorwhalen/songleaf)"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        return json.load(response)


def fetch_lrclib(
    title: str,
    artist: str,
    *,
    duration_s: int | None = None,
    get_json: GetJson | None = None,
) -> str | None:
    """LRCLIB's synced lyrics (LRC text) for a song, or None. Use it with
    :func:`with_lrc`, which keeps the times only."""
    params = {"track_name": title, "artist_name": artist}
    if duration_s:
        params["duration"] = str(duration_s)
    try:
        found = (get_json or _http_get_json)(LRCLIB_URL, params)
    except Exception:  # noqa: BLE001 - not found (404) or offline: no timings
        return None
    synced = found.get("syncedLyrics") if isinstance(found, Mapping) else None
    return synced or None
