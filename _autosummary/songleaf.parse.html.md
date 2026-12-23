# songleaf.parse

Parse chords-over-lyrics text into a [`Song`](songleaf.model.html.md#songleaf.model.Song).

This is the format most chord sites use, and the one in the Kaggle corpus: a
line of chord symbols, column-aligned over the lyric line it belongs to.

- Each chord is anchored on the syllable under it (a chord over a space moves
  to the start of the next syllable).
- A chord line with no lyric line under it (an intro, a solo) becomes an empty
  text line carrying its chords in order.
- Section headers (`Verse 1:`, `[Chorus]`, `Intro 2x: G D`) become
  section annotations; a header with no lines of its own is a *marker*
  (`{"marker": True}`), usually meaning “play that section again”.
- `Capo`, `Key`/`Tom` and `Tuning` lines become metadata.
- Tablature and decoration lines (`e|--3--|`, `=====`) are dropped.

```pycon
>>> song = parse_chords_over_lyrics("Verse 1:\nC       G\nHello there my friend")
>>> song.text
'Hello there my friend'
>>> [(a.start, a.body["symbol"]) for a in song.of_kind("chord")]
[(0, 'C'), (8, 'G')]
>>> song.of_kind("section")[0].body["label"]
'Verse 1'
```

### Functions

| [`is_chord_line`](#songleaf.parse.is_chord_line)(line)                            | True if every token is a chord or chord-line filler, and at least one is a chord.   |
|-------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------|
| [`is_chord_token`](#songleaf.parse.is_chord_token)(token)                          | True if `token` reads as a chord symbol (`G`, `F#m7b5`, `E7(#9)`, `C/G`).           |
| [`parse_chords_over_lyrics`](#songleaf.parse.parse_chords_over_lyrics)(raw, \*[, meta, ...]) | Parse chords-over-lyrics text into a `Song`.                                        |

### Classes

| [`SongBuilder`](#songleaf.parse.SongBuilder)()   | Builds a `Song` from a chart read line by line: its lines, chords and sections.   |
|------------------------------------------------------------------|-----------------------------------------------------------------------------------|

### *class* songleaf.parse.SongBuilder

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Builds a `Song` from a chart read line by line: its lines, chords and sections.

Shared by the parsers of both chart notations (this module and
[`songleaf.chordpro`](songleaf.chordpro.html.md#module-songleaf.chordpro)), which only decide what each line is. A section opened
with [`open_section()`](#songleaf.parse.SongBuilder.open_section) starts at the next line added, and runs to
[`end_section()`](#songleaf.parse.SongBuilder.end_section), to the next section, or to the end of the song. One with no
lines of its own is a *marker* (“[Chorus]”: play the chorus again), on an empty line.

```pycon
>>> builder = SongBuilder()
>>> builder.open_section("Chorus")
>>> builder.add_line("Sing it slow", [(0, "G")])
>>> builder.end_section()
>>> builder.add_line("carry the names")
>>> song = builder.build()
>>> [song.text[a.start : a.end] for a in song.of_kind("section")]
['Sing it slow']
```

#### add_blank()

Add an empty line, unless one is there already or a section is about to start.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### add_line(text, chords=())

Add a line of lyrics with its `(offset, symbol)` chords; with neither, a blank line.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### build(`*`, meta=None, provenance=None, before=())

The song. `before`: positions, among its chords in text order, of the
chords that sound ahead of their syllable (`timing="before"`).

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

#### end_section()

End the open section here: the lines that follow are in none.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### open_section(label)

Start a section at the next line; one still waiting for a line is a marker.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### relabel_section(label)

Name the section waiting for its first line, or open one.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.parse.is_chord_line(line)

True if every token is a chord or chord-line filler, and at least one is a chord.

```pycon
>>> is_chord_line("G   D/F#   Em  (x2)")
True
>>> is_chord_line("Bad Dad")
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.parse.is_chord_token(token)

True if `token` reads as a chord symbol (`G`, `F#m7b5`, `E7(#9)`, `C/G`).

```pycon
>>> is_chord_token("Bb7(4)(9)"), is_chord_token("A7/sus4"), is_chord_token("Bridge")
(True, True, False)
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.parse.parse_chords_over_lyrics(raw, `*`, meta=None, provenance=None)

Parse chords-over-lyrics text into a `Song`.

* **Parameters:**
  * **raw** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The chord chart, chord lines column-aligned over lyric lines.
  * **meta** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Metadata to start from (`title`, `artist`, …); `capo`,
    `key` and `tuning` found in the text are added to it.
  * **provenance** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Where the text came from, stored as is.
* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)
