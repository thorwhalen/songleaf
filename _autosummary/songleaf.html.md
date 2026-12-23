# songleaf

songleaf: dense, readable one-page song sheets from searchable sources.

Find a song, keep it as lyrics plus anchored annotations (sections, chords,
provenance, score links), and render it onto one A4 page with the lyrics as
large as will fit.

```pycon
>>> import songleaf
>>> song = songleaf.parse_chords_over_lyrics("C       G\nHello there my friend")
>>> [a.body["symbol"] for a in song.of_kind("chord")]
['C', 'G']
```

From a query to a PDF, on the Kaggle chords-and-lyrics corpus:

```default
songleaf.sheet("wonderwall oasis")   # -> {'path': '.../sheets/oasis-wonderwall.pdf', ...}
```

or `python -m songleaf sheet "wonderwall oasis"`.

### Functions

| [`chord`](#songleaf.chord)(at, symbol, \*[, timing])                    | A chord landing on the syllable that starts at offset `at`.                                                                |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------|
| [`fit_font_size`](#songleaf.fit_font_size)(song, \*[, page_size, margin, ...])  | The largest lyric font size at which `song` fits one page in `layout` (default: v1's).                                     |
| [`get_song`](#songleaf.get_song)(key, \*[, sources])                       | The song named by `key` (`"<source>:<id>"`).                                                                               |
| [`layout_named`](#songleaf.layout_named)(spec, \*[, style])                    | The layout of a spec: options of `LAYOUT_OPTIONS` joined by `+` (`"inline+two-column"`).                                   |
| [`layout_spec`](#songleaf.layout_spec)(spec)                                  | The one spelling of a layout spec, for names: `"Dense"` -> `"dense"`.                                                      |
| [`make_renderer`](#songleaf.make_renderer)([layout])                            | A `(song, output) -> dict` renderer for `layout`, the shape `sheet`'s `renderer=` takes.                                   |
| [`parse_chords_over_lyrics`](#songleaf.parse_chords_over_lyrics)(raw, \*[, meta, ...])     | Parse chords-over-lyrics text into a [`Song`](#songleaf.Song).                                |
| [`render_dense_a4`](#songleaf.render_dense_a4)(song, output, \*[, ...])           | Render `song` in the v1 layout as a PDF to `output` (a path or a binary file object).                                      |
| [`render_sheet`](#songleaf.render_sheet)(song, output, \*[, layout, ...])      | Render `song` in `layout` (a [`SheetLayout`](#songleaf.SheetLayout) or a spec) as a PDF to `output`. |
| [`score_link`](#songleaf.score_link)(start, end, \*, source, id[, url, ...]) | A link from `[start, end)` to a score snippet held by a source.                                                            |
| [`search`](#songleaf.search)([query, title, artist, lyrics, ...])        | Search every source and merge the hits, best first.                                                                        |
| [`section`](#songleaf.section)(start, end, label)                         | A section (verse, chorus, ...) spanning `[start, end)`.                                                                    |
| [`sheet`](#songleaf.sheet)(query, \*[, output, pick, refresh, ...])     | Make a one-page song sheet (PDF) for the best match of `query`.                                                            |
| [`song_store`](#songleaf.song_store)([rootdir])                              | Songs as JSON files in `rootdir` (default: the `songs` data dir).                                                          |
| [`songs`](#songleaf.songs)(\*[, store])                                 | The keys of the stored songs.                                                                                              |

### Classes

| [`Annotation`](#songleaf.Annotation)(kind, start, end[, body])          | One annotation over `Song.text[start:end]`; a point when `start == end`.   |
|------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`DenseStyle`](#songleaf.DenseStyle)([lyric_font, chord_font, ...])     | Typography of the dense layouts.                                           |
| [`Hit`](#songleaf.Hit)(source, id, title[, artist, score, meta]) | One search result: a song a source can `get()`.                            |
| [`KaggleChordsSource`](#songleaf.KaggleChordsSource)(\*[, loader, min_score])   | The Kaggle *chords-and-lyrics* corpus (~135K songs, chords over lyrics).   |
| [`SheetLayout`](#songleaf.SheetLayout)([chords, packing, columns, ...])  | One way to lay a song out on a page.                                       |
| [`Song`](#songleaf.Song)(text[, annotations, meta, provenance])   | Lyrics text plus annotations, metadata and provenance.                     |

### *class* songleaf.Annotation(kind, start, end, body=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One annotation over `Song.text[start:end]`; a point when `start == end`.

#### to_dict()

The JSON-ready form.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* songleaf.DenseStyle(lyric_font='DejaVuSans', chord_font='DejaVuSans-Bold', label_font='DejaVuSans-Bold', title_font='DejaVuSans-Bold', lyric_color='#000000', chord_color='#3b73c4', label_color='#8c8c8c', separator_color='#a6a6a6', title_color='#595959', chord_scale=0.62, label_scale=0.5, title_scale=0.6, chord_rise=0.56, chord_halo='', chord_halo_width=0.16, ascent=0.72, descent=0.21, row_gap=0.06, paragraph_gap=0.3, separator=' / ', chord_gap=0.3, bare_chord_gap=0.9, label_gap=0.4, inline_chord_scale=0.7, inline_chord_rise=0.2, inline_chord_pad=0.15, before_marker='‹', column_gap=0.8, column_rule_color='#d9d9d9', chorus_shade='#f3efe4', bridge_shade='#e8eef6', band_pad=0.12, repeat_color='#4d4d4d', tonic_chord_color='#1c4a91', outside_chord_color='#c0602a', staff_space=0.4, snippet_color='#333333')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Typography of the dense layouts. Lengths are fractions of the lyric font size.

### *class* songleaf.Hit(source, id, title, artist='', score=0.0, meta=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One search result: a song a source can `get()`.

#### *property* key *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

`"<source>:<id>"`, the song’s name for [`get_song()`](#songleaf.get_song) and the store.

#### to_dict()

The JSON-ready form.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### *class* songleaf.KaggleChordsSource(`*`, loader=None, min_score=70)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The Kaggle *chords-and-lyrics* corpus (~135K songs, chords over lyrics).

Read through `sung` from a local copy of the zip, with no Kaggle
credentials needed when that copy exists. The corpus was scraped from a
chords site: personal use only (licence tag `gray`).

Title and artist are matched fuzzily (typos, punctuation and word order
do not matter); lyrics must contain every word of the `lyrics` query as a
whole word. Lyrics matches are not ranked beyond popularity.

* **Parameters:**
  * **loader** – `() -> pandas.DataFrame` with `columns`. Defaults to
    sung’s loader of the local corpus zip.
  * **min_score** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Fuzzy-match cutoff, 0-100.

#### get(song_id)

The song with this id, parsed into a [`Song`](#songleaf.Song).

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

#### search(query='', `*`, title='', artist='', lyrics='', limit=10)

Songs matching every given constraint, best first.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](songleaf.sources.html.md#songleaf.sources.Hit)]

#### search_tiers(query, `*`, limit=10)

The songs whose title, artist or lyrics match `query`, by where they match.

`{"title": [...], "artist": [...], "lyrics": [...]}`, at most `limit` in each,
best first. A song is in the first kind it matches, even when it ranks below the
limit there, so a song is never shown as an artist match because more titles
matched.

Title and artist match word by word ([`WordIndex`](songleaf.match.html.md#songleaf.match.WordIndex)): the query
is inside the field (`"wonder"` finds *Wonderwall*) or the field is inside the
query (`"wonderwall oasis"` finds the title *Wonderwall* and the artist *Oasis*),
a word of four letters or more forgiving a typo; or every word of the query is in
the title or in the artist (`"paper boats invented band"`). A song whose title
holds a word of the query that its artist does not is a title match
(`"wonderwall oasis"`: *Wonderwall (ver. 2)* by Oasis), otherwise an artist match. Within each kind, the songs whose
title and artist together hold the most words of the query come first (so
*Wonderwall* by Oasis leads), then the closest by fuzzy score (of the title, or of
title and artist, whichever is closer; of the artist), then the most popular.
Lyrics hold every word of the query, rank by popularity, and carry
`meta["snippet"]`: the line that matched, with its spans.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](songleaf.sources.html.md#songleaf.sources.Hit)]]

### *class* songleaf.SheetLayout(chords='over', packing='greedy', columns=1, keep_stanzas=False, balance=False, shading=False, diagrams=None, style=DenseStyle(), score=False, lyrics=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One way to lay a song out on a page.

* **Parameters:**
  * **chords** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`ChordPlacement`](songleaf.render.html.md#songleaf.render.ChordPlacement)) – Where chords go: `"over"` (overlapping the lyric row) or
    `"inline"` (in the line, before their syllable), or any
    `ChordPlacement`.
  * **packing** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)) – Which lines share a row: `"greedy"` or `"structured"`, or
    any packer with the signature of [`songleaf.packing.pack_greedy()`](songleaf.packing.html.md#songleaf.packing.pack_greedy).
  * **columns** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Columns per page.
  * **keep_stanzas** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – A stanza moves whole to the next column rather than split between
    two (unless it is longer than a column).
  * **balance** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – The columns of a one-page sheet are as short as they can be, so
    they end at about the same height instead of the first one filling up.
  * **shading** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Shade sections, repeated lines and chord functions.
  * **diagrams** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – `"piano"` or `"guitar"` draws the song’s chords as a strip
    of diagrams at the foot of the first page ([`songleaf.diagrams`](songleaf.diagrams.html.md#module-songleaf.diagrams));
    the lyrics shrink to make room. `None`: no diagrams.
  * **lyrics** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – `False` draws a chords-only sheet (`chords_only()`): per section,
    its generic label and its chord symbols, no lyric text (songleaf#68).
  * **score** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Draw the song’s score snippet, if its provider has one, above
    the line it belongs to ([`songleaf.snippets`](songleaf.snippets.html.md#module-songleaf.snippets)); the lyrics shrink
    to make room.
  * **style** ([`DenseStyle`](songleaf.render.html.md#songleaf.render.DenseStyle)) – Typography and colours.

#### *property* packer *: [Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)*

The line packer.

#### *property* placement *: [ChordPlacement](songleaf.render.html.md#songleaf.render.ChordPlacement)*

The chord placement strategy.

### *class* songleaf.Song(text, annotations=list(), meta=dict(), provenance=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Lyrics text plus annotations, metadata and provenance.

* **Parameters:**
  * **text** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The lyrics, lines separated by `"\n"`.
  * **annotations** ([`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Annotation`](songleaf.model.html.md#songleaf.model.Annotation)]) – Standoff annotations over `text` (kept sorted by start).
  * **meta** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)) – Descriptive fields: `title`, `artist`, `capo`, `key`, …
  * **provenance** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)) – Where the song came from: `source`, `id`, `url`, `license`.

#### *classmethod* from_dict(data)

The inverse of [`to_dict()`](#songleaf.Song.to_dict).

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

#### lines()

The lines of the text, with their offsets.

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Iterator)[[`Line`](songleaf.model.html.md#songleaf.model.Line)]

#### of_kind(kind)

The annotations of one kind, in text order.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Annotation`](songleaf.model.html.md#songleaf.model.Annotation)]

#### to_dict()

The JSON-ready form (what the store persists).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.chord(at, symbol, `*`, timing='at')

A chord landing on the syllable that starts at offset `at`.

* **Return type:**
  [`Annotation`](songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.fit_font_size(song, `*`, page_size='A4', margin=14.0, style=None, layout=None, min_font_size=6.0, max_font_size=72.0, precision=0.05, snippets=None)

The largest lyric font size at which `song` fits one page in `layout` (default: v1’s).

`style`, if given, replaces the layout’s style. Returns `min_font_size`
if even that does not fit (the song then needs more pages). `snippets`
is the score-snippet provider of a `score` layout (default
[`songleaf.snippets.default_provider()`](songleaf.snippets.html.md#songleaf.snippets.default_provider)’s).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### songleaf.get_song(key, `*`, sources=None)

The song named by `key` (`"<source>:<id>"`).

It comes from the source of that name, or else from the first one that holds the
whole key (`get_key`; see the module’s docstring).

* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

### songleaf.layout_named(spec, `*`, style=None)

The layout of a spec: options of `LAYOUT_OPTIONS` joined by `+` (`"inline+two-column"`).

Options apply in order, over the v1 layout and `style` (default
[`DenseStyle`](#songleaf.DenseStyle)).

* **Return type:**
  [`SheetLayout`](songleaf.render.html.md#songleaf.render.SheetLayout)

### songleaf.layout_spec(spec)

The one spelling of a layout spec, for names: `"Dense"` -> `"dense"`.

```pycon
>>> layout_spec("2col + INLINE"), layout_spec("dense+"), layout_spec("inline+2col+inline")
('two-column+inline', 'dense', 'two-column+inline')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.make_renderer(layout='dense', \*\*render_options)

A `(song, output) -> dict` renderer for `layout`, the shape `sheet`’s `renderer=` takes.

`render_options` are passed to [`render_sheet()`](#songleaf.render_sheet) (`page_size`,
`margin`, …). A bad spec fails here, not at render time.

```pycon
>>> make_renderer("packed+shaded").keywords["layout"].packing
'structured'
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)

### songleaf.parse_chords_over_lyrics(raw, `*`, meta=None, provenance=None)

Parse chords-over-lyrics text into a [`Song`](#songleaf.Song).

* **Parameters:**
  * **raw** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The chord chart, chord lines column-aligned over lyric lines.
  * **meta** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Metadata to start from (`title`, `artist`, …); `capo`,
    `key` and `tuning` found in the text are added to it.
  * **provenance** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Where the text came from, stored as is.
* **Return type:**
  [`Song`](songleaf.model.html.md#songleaf.model.Song)

### songleaf.render_dense_a4(song, output, `*`, page_size='A4', margin=14.0, style=None, min_font_size=6.0, max_font_size=72.0)

Render `song` in the v1 layout as a PDF to `output` (a path or a binary file object).

The same as [`render_sheet()`](#songleaf.render_sheet) with `layout="dense"`. Returns
`{"path", "font_size", "pages", "rows"}`; `path` is `None` when
`output` is a file object.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.render_sheet(song, output, `*`, layout='dense', page_size='A4', margin=14.0, min_font_size=6.0, max_font_size=72.0, scale=1.0, snippets=None)

Render `song` in `layout` (a [`SheetLayout`](#songleaf.SheetLayout) or a spec) as a PDF to `output`.

The lyric font size is the largest that fits the song on one page, times
`scale`: `1` fills the page, `0.8` leaves room, `1.2` is larger type
that runs onto a second page. It never goes past `max_font_size`.

`snippets` provides a `score` layout’s snippet: `song -> ScoreSnippet | None`
(default [`songleaf.snippets.default_provider()`](songleaf.snippets.html.md#songleaf.snippets.default_provider)’s).

`output` is a path or a binary file object. Returns
`{"path", "font_size", "pages", "rows"}`; `path` is `None` when
`output` is a file object.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.score_link(start, end, `*`, source, id, url='', format='', notation='', rule='')

A link from `[start, end)` to a score snippet held by a source.

`notation` holds a short snippet inline (`format` says in what, such as
`"abc"`); `rule` names the rule that chose the stretch (`"chosen"`
when picked by hand). Both are left out of the body when empty.

* **Return type:**
  [`Annotation`](songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.search(query='', `*`, title='', artist='', lyrics='', limit=10, sources=None)

Search every source and merge the hits, best first.

```pycon
>>> search("paper boats", sources=[])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](songleaf.sources.html.md#songleaf.sources.Hit)]

### songleaf.section(start, end, label)

A section (verse, chorus, …) spanning `[start, end)`.

* **Return type:**
  [`Annotation`](songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.sheet(query, `*`, output='', pick=1, refresh=False, layout='dense', transpose=0, scale=1.0, web='', sources=None, store=None, renderer=None)

Make a one-page song sheet (PDF) for the best match of `query`.

`query` may also be a song key, as `search` and `songs` show them
(`kaggle_chords:1234`): a stored song renders without searching, and the
key of a known source is fetched from it directly. `pick` chooses the n-th
best match instead of the best. The song is saved to the store; `refresh`
fetches it from its source again, replacing the stored copy. The PDF goes to
`output`, by default the `sheets` data directory.

`layout` is `dense` (the default), or options joined with `+`:
`overlap` (chords over the words themselves), `inline` (chords in the
line, before their syllable), `packed` (rows break where the lyrics do),
`two-column`, `shaded` (sections, repeated lines and chord functions);
for example `inline+packed+two-column`. A `renderer` decides the layout
itself, so it does not go with `layout` or `scale`.

`transpose` moves every chord by that many semitones (spelled for the new
key); the stored song keeps its chords. `scale` multiplies the font size
that fills the page: `0.8` for smaller type, `1.2` for larger type over
more pages.

`web` (default `$SONGLEAF_WEB_SEARCH`, else `fallback`): with `fallback` the
song is looked for online (as `search` does) only when nothing here matches the
query at all, since a sheet takes the best local match, chords and all; with
`always` online first, the local best match when nothing usable is found; `off`
never. To choose between a local near miss and the song online, `search` first and
make the sheet from the key it shows.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.song_store(rootdir=None)

Songs as JSON files in `rootdir` (default: the `songs` data dir).

* **Return type:**
  [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Song`](songleaf.model.html.md#songleaf.model.Song)]

### songleaf.songs(`*`, store=None)

The keys of the stored songs.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### Modules

| [`chordpro`](songleaf.chordpro.html.md#module-songleaf.chordpro)               | Parse ChordPro text into a [`Song`](songleaf.model.html.md#songleaf.model.Song).                              |
|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| [`datasets`](songleaf.datasets.html.md#module-songleaf.datasets)               | Where the `datasets` data kind lives: local files by default, S3 by configuration.                                                 |
| [`diagrams`](songleaf.diagrams.html.md#module-songleaf.diagrams)               | Chord diagrams for the sheet: piano keys or guitar shapes (songleaf#13).                                                           |
| [`engrave`](songleaf.engrave.html.md#module-songleaf.engrave)                 | Score snippets engraved by Verovio: the `score` extra (`pip install songleaf[score]`).                                             |
| [`export`](songleaf.export.html.md#module-songleaf.export)                   | Export a song as ChordPro or as plain text (chords over lyrics), transposition applied.                                            |
| [`harmony`](songleaf.harmony.html.md#module-songleaf.harmony)                 | What a chord does in its song's key, so that sheets can shade chords by function.                                                  |
| [`importers`](songleaf.importers.html.md#module-songleaf.importers)             | Turn pasted text into a [`Song`](songleaf.model.html.md#songleaf.model.Song): a registry of format importers. |
| [`kaggle_index`](songleaf.kaggle_index.html.md#module-songleaf.kaggle_index)       | A search index of the Kaggle corpus: the same songs and keys, without the corpus in memory.                                        |
| [`library`](songleaf.library.html.md#module-songleaf.library)                 | The library's lists: which stored songs are in which lists, shared by everyone using it.                                           |
| [`match`](songleaf.match.html.md#module-songleaf.match)                     | Where a query matched: the words it shares with a field, as spans to highlight, and the lyric line.                                |
| [`model`](songleaf.model.html.md#module-songleaf.model)                     | The linked-artifact model: a song is lyrics text plus standoff annotations.                                                        |
| [`online`](songleaf.online.html.md#module-songleaf.online)                   | Web expansion: find a song on chord and lyrics sites, extract it, keep it locally.                                                 |
| [`packing`](songleaf.packing.html.md#module-songleaf.packing)                 | Line packing: which consecutive lines of a paragraph share a row.                                                                  |
| [`parse`](songleaf.parse.html.md#module-songleaf.parse)                     | Parse chords-over-lyrics text into a [`Song`](songleaf.model.html.md#songleaf.model.Song).                    |
| [`render`](songleaf.render.html.md#module-songleaf.render)                   | Render a song onto one dense page, with the lyrics as large as will fit.                                                           |
| [`snippets`](songleaf.snippets.html.md#module-songleaf.snippets)               | Score snippets on the sheet (songleaf#12): which stretch of a song, and a small staff for it.                                      |
| [`songbook`](songleaf.songbook.html.md#module-songleaf.songbook)               | A songbook: several songs in one PDF, with a table of contents, page numbers and bookmarks.                                        |
| [`sources`](songleaf.sources.html.md#module-songleaf.sources)                 | Where songs are found: sources, and a search that composes them.                                                                   |
| [`store`](songleaf.store.html.md#module-songleaf.store)                     | Where songs persist: a `MutableMapping` of songs, JSON files by default.                                                           |
| [`timing`](songleaf.timing.html.md#module-songleaf.timing)                   | Play-along: a song's media links and line timings (songleaf#30).                                                                   |
| [`tools`](songleaf.tools.html.md#module-songleaf.tools)                     | The single source of truth for every surface: plain functions, flat arguments, JSON-ready results.                                 |
| [`ultimate_guitar`](songleaf.ultimate_guitar.html.md#module-songleaf.ultimate_guitar) | Ultimate Guitar: community chord charts the reader opened themselves (songleaf#28).                                                |
| [`viewed`](songleaf.viewed.html.md#module-songleaf.viewed)                   | Each viewer's *Viewed* list: the songs they opened, the most recent first.                                                         |
