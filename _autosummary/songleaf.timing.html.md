# songleaf.timing

Play-along: a song’s media links and line timings (songleaf#30).

- **Media** ([`with_media()`](#songleaf.timing.with_media)): the song’s recording on YouTube or Spotify, as ids
  in `meta["media"]` (`{"youtube": "dQw4w9WgXcQ"}`), checked against each
  service’s id format so the page can embed a player without trusting free text.
- **Timings** ([`with_lrc()`](#songleaf.timing.with_lrc)): an `.lrc` file (or LRCLIB’s synced lyrics) gives
  a time per lyric line; [`align_lrc()`](#songleaf.timing.align_lrc) matches its lines to the song’s lines by
  word overlap (token F1, in order, skipping what does not match), and each matched
  line gets a `"time"` annotation: a point at the line’s start,
  `body={"ms": 61230, "source": "lrc"}`. \*\*Only the times are kept, never the
  LRC’s text\*\*, so a song’s lyrics stay the ones it was imported with.
- **Sparse anchors** ([`align_anchors()`](#songleaf.timing.align_anchors), [`with_anchor_times()`](#songleaf.timing.with_anchor_times)): a chart that
  prints only a word or syllable under each chord cannot be aligned line by line. The
  anchors are aligned to the LRC’s word stream as a whole (a weighted longest common
  subsequence), so one bad spot does not desynchronise the rest; each time carries a
  `confidence`.

The page then follows the recording: the line whose time has come scrolls into
view.

```pycon
>>> from songleaf.model import Song
>>> song = Song("Paper boats on a stream\ncarry the names of a dream")
>>> lrc = "[ar:Someone]\n[00:12.50]Paper boats on the stream\n[00:17.00]Carry the names of my dream"
>>> timed = with_lrc(song, lrc)
>>> [(a.start, a.body["ms"]) for a in timed.of_kind("time")]
[(0, 12500), (24, 17000)]
```

### Module Attributes

| [`MEDIA_LINKS`](#songleaf.timing.MEDIA_LINKS)        | Where each service's id sits in a link to it (a watch, share, embed or track URL).                                                                                 |
|---------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`DFLT_MIN_WORD_LEN`](#songleaf.timing.DFLT_MIN_WORD_LEN)  | words shorter than this match only exactly and count for less.                                                                                                     |
| [`DFLT_PREFIX_WEIGHT`](#songleaf.timing.DFLT_PREFIX_WEIGHT) | A prefix match (a syllable of a word, a word inside a longer one) counts for a bit less than an equal word, so exact words win a tie.                              |
| [`DFLT_LAST_LINE_MS`](#songleaf.timing.DFLT_LAST_LINE_MS)  | How long the last LRC line is taken to last, and the longest a line is stretched over (an instrumental gap after a line must not spread its words across the gap). |
| [`GetJson`](#songleaf.timing.GetJson)            | how [`fetch_lrclib()`](#songleaf.timing.fetch_lrclib) reaches the network (inject it).                                                               |

### Functions

| [`align_anchors`](#songleaf.timing.align_anchors)(anchors, lrc, \*[, ...])             | Times for sparse word anchors: `[{"index", "t_s", "confidence"}]`, one per anchor.     |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------|
| [`align_lrc`](#songleaf.timing.align_lrc)(song, lrc, \*[, min_f1, lookahead])      | `(line start offset, ms)` pairs: LRC lines matched in order to the song's lines.       |
| [`fetch_lrclib`](#songleaf.timing.fetch_lrclib)(title, artist, \*[, duration_s, ...]) | LRCLIB's synced lyrics (LRC text) for a song, or None.                                 |
| [`media_id`](#songleaf.timing.media_id)(service, text)                            | The *service* id in *text*: an id, or a link to it (watch, share, embed or track URL). |
| [`parse_lrc`](#songleaf.timing.parse_lrc)(text)                                    | `(milliseconds, line text)` per timed line of an LRC, sorted by time.                  |
| [`token_f1`](#songleaf.timing.token_f1)(a, b)                                     | Word-overlap F1 of two lines (case and punctuation ignored).                           |
| [`with_anchor_times`](#songleaf.timing.with_anchor_times)(song, anchors, lrc_text, \*)     | `song` with a `"time"` annotation per timed anchor (earlier ones replaced).            |
| [`with_lrc`](#songleaf.timing.with_lrc)(song, lrc_text, \*[, source])             | `song` with `"time"` annotations from an LRC (earlier ones replaced).                  |
| [`with_media`](#songleaf.timing.with_media)(song, \*\*ids)                          | `song` with media ids set in `meta["media"]` (an empty id removes one).                |

### songleaf.timing.DFLT_LAST_LINE_MS *= 3000*

How long the last LRC line is taken to last, and the longest a line is stretched
over (an instrumental gap after a line must not spread its words across the gap).

### songleaf.timing.DFLT_MIN_WORD_LEN *= 3*

words shorter than this match only exactly and count for less.

* **Type:**
  Anchor alignment

### songleaf.timing.DFLT_PREFIX_WEIGHT *= 0.8*

A prefix match (a syllable of a word, a word inside a longer one) counts for a bit
less than an equal word, so exact words win a tie.

### songleaf.timing.GetJson

how [`fetch_lrclib()`](#songleaf.timing.fetch_lrclib) reaches the network (inject it).

* **Type:**
  `(url, params) -> JSON`

alias of [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]], [`object`](https://docs.python.org/3/builtins/functions.html#object)]

### songleaf.timing.MEDIA_LINKS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Pattern](https://docs.python.org/3/library/re.html#re.Pattern)]* *= {'spotify': re.compile('(?:/track/|spotify:track:)([A-Za-z0-9]{22})(?![A-Za-z0-9])'), 'youtube': re.compile('(?:youtu\\\\.be/|[?&]v=|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])')}*

Where each service’s id sits in a link to it (a watch, share, embed or track URL).

### songleaf.timing.align_anchors(anchors, lrc, `*`, min_word_len=3, short_word_weight=0.3, prefix_weight=0.8, last_line_ms=3000, max_line_ms=8000)

Times for sparse word anchors: `[{"index", "t_s", "confidence"}]`, one per anchor.

`anchors` is the ordered words or syllables printed under chords (or any other
annotation), `None` for an anchor over a rest or a held note; `lrc` is
[`parse_lrc()`](#songleaf.timing.parse_lrc)’s output. The alignment is global and in order (a weighted longest
common subsequence of the anchors’ words against the LRC’s word stream), so one bad
spot, an ad lib missing from the LRC or a section the chart repeats, cannot
desynchronise what follows. `confidence` says where each time came from:

- `"high"`: the anchor matched a word of the LRC;
- `"interpolated"`: no match, timed between its matched neighbours;
- `"no_lyric"`: the anchor is `None` (or has no letters), timed likewise;
- `"unmatched"`: no match and no neighbour on one side; `t_s` is `None`
  (as it is for a `"no_lyric"` anchor before the first match or after the last).

Matching ignores case, accents and apostrophes. When a word repeats in the LRC, an
anchor takes its earliest occurrence that keeps the order, so a chart that prints
only the first chorus is not pulled to the last.

There is no repeat handling: a long run of `"interpolated"` or `"unmatched"`
signals that the chart and the recording differ in structure. Memory is
O(anchors x words), fine for a song.

```pycon
>>> lrc = [(10000, "Mary had a little lamb"), (14000, "its fleece was white")]
>>> [(r["index"], r["t_s"], r["confidence"]) for r in
...  align_anchors(["Mar-", None, "lit-", "lamb", "fleece"], lrc)]
[(0, 10.0, 'high'), (1, 11.2, 'no_lyric'), (2, 12.4, 'high'), (3, 13.2, 'high'), (4, 14.75, 'high')]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### songleaf.timing.align_lrc(song, lrc, `*`, min_f1=0.5, lookahead=4)

`(line start offset, ms)` pairs: LRC lines matched in order to the song’s lines.

Each LRC line is matched to the best of the next `lookahead` unmatched song
lines with lyrics, if its token F1 is at least `min_f1`; an LRC line that
matches none is skipped (an ad lib, a line the song does not have).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]]

### songleaf.timing.fetch_lrclib(title, artist, `*`, duration_s=None, get_json=None)

LRCLIB’s synced lyrics (LRC text) for a song, or None. Use it with
[`with_lrc()`](#songleaf.timing.with_lrc), which keeps the times only.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.timing.media_id(service, text)

The *service* id in *text*: an id, or a link to it (watch, share, embed or track URL).

```pycon
>>> media_id("youtube", "https://youtu.be/dQw4w9WgXcQ?t=3")
'dQw4w9WgXcQ'
>>> media_id("spotify", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC?si=x")
'4uLU6hMCjMI75M1A2tKUQC'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.timing.parse_lrc(text)

`(milliseconds, line text)` per timed line of an LRC, sorted by time.

A line with several time tags (a repeated chorus) appears once per tag; an
`[offset:+/-ms]` tag shifts every time (positive: earlier, as the format says);
metadata tags (`[ar:...]`) and untimed lines are skipped.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]

### songleaf.timing.token_f1(a, b)

Word-overlap F1 of two lines (case and punctuation ignored).

```pycon
>>> token_f1("Carry the names", "carry the NAMES of my dream")
0.6667
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### songleaf.timing.with_anchor_times(song, anchors, lrc_text, `*`, source='lrc', \*\*align_kwargs)

`song` with a `"time"` annotation per timed anchor (earlier ones replaced).

`anchors` is a list of `(offset, word)`: the song offset each anchor sits at and
the word or syllable under it (`None` for none). Each annotation is a point at the
offset, `body={"ms", "source", "confidence"}`, like [`with_lrc()`](#songleaf.timing.with_lrc)’s plus the
confidence of [`align_anchors()`](#songleaf.timing.align_anchors); anchors left without a time get none. Every earlier `"time"` annotation is replaced,
as [`with_lrc()`](#songleaf.timing.with_lrc) does, so line times and anchor times do not mix.

```pycon
>>> from songleaf.model import Song
>>> song = Song("Mary had a little lamb")
>>> timed = with_anchor_times(song, [(0, "Mar-"), (12, "lit-")], "[00:10.00]Mary had a little lamb")
>>> [(a.start, a.body["ms"], a.body["confidence"]) for a in timed.of_kind("time")]
[(0, 10000, 'high'), (12, 11800, 'high')]
```

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

### songleaf.timing.with_lrc(song, lrc_text, `*`, source='lrc', \*\*align_kwargs)

`song` with `"time"` annotations from an LRC (earlier ones replaced).

Only the times are added; the LRC’s text is used to align and then dropped.

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

### songleaf.timing.with_media(song, \*\*ids)

`song` with media ids set in `meta["media"]` (an empty id removes one).

```pycon
>>> from songleaf.model import Song
>>> with_media(Song("la"), youtube="dQw4w9WgXcQ").meta["media"]
{'youtube': 'dQw4w9WgXcQ'}
```

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)
