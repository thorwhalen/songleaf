> built 2026-12-23 19:09 UTC from 7f86e42 (main) · songleaf 0.0.48. Details: build_info.json

# index.html.md

# songleaf

Dense, readable one-page song sheets: lyrics and chords on one A4 page, with the lyrics as large as will fit.

```bash
pip install songleaf
python -m songleaf sheet "wonderwall oasis"    # -> a one-page PDF in ~/.local/share/songleaf/sheets/
```

The default source is the Kaggle *chords-and-lyrics* corpus (about 135,000 songs), read from a local copy of its zip (see [Sources]()).

## What the sheet looks like

- **One page, largest type that fits.** The lyric font size is found by search for each song. On 2,000 randomly sampled corpus songs, the default layout’s median is about 21.5 pt in the default font (DejaVu Sans; 22.7 pt in Helvetica), and 1,999 of the 2,000 fit on one page (`misc/eval/corpus_eval.py` reruns the measurement). A song that cannot fit at the minimum size spills onto a second page.
- **Any script the font covers.** Text is set in DejaVu Sans, bundled with the package and embedded in each PDF (Bitstream Vera licence, beside the font files), so Turkish, Greek, Cyrillic and other non-Latin-1 text draws correctly. It is wider than Helvetica, so fitted sizes are somewhat smaller than the numbers above, which were measured in Helvetica; `DenseStyle(lyric_font="Helvetica", ...)` restores the old look.
- **Chords take no line of their own.** They are smaller and blue, start over the syllable they land on, and overlap the tops of the letters of their lyric line.
- **Lines share rows.** Consecutive lines of a paragraph are packed onto one row, separated by a light `/`. A blank line or a new section starts a new row.
- **Small labels.** Sections are grey prefixes (`V1`, `Ch`, `Br`); title, artist, capo and key are one small line at the top.

## Layouts

That is the `dense` layout. Other layouts trade looks for larger lyrics. Name one by joining options with `+`:

| option        | what it changes                                                                                                                                                                                       |
|---------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `overlap`     | chords sit lower, on the words themselves, outlined in white and drawn over them: no extra height for chords                                                                                          |
| `inline`      | chords go in the lyric line, right before the syllable they land on; `‹G` marks a chord that sounds *before* its syllable                                                                             |
| `packed`      | rows break where the lyrics break (between couplets, not inside a rhyming pair or a repeated line) instead of as late as fits                                                                         |
| `two-column`  | two columns under a full-width heading                                                                                                                                                                |
| `chords-only` | no lyrics: per section its label (`Verse 1`, `Chorus`; any other marker becomes `Part n`) and its chord symbols, under the title, key and capo. Songbooks take it too: `make_renderer("chords-only")` |
| `shaded`      | light bands for choruses and bridges, dark grey for lines already sung, chords coloured by function in the song’s key (tonic darker, outside the key in orange)                                       |
```bash
python -m songleaf sheet "wonderwall oasis" --layout inline
python -m songleaf sheet "wonderwall oasis" --layout overlap+packed+two-column+shaded
```

The comparison of the largest font size each layout fits, over the same 2,000 songs, is on [songleaf#4](https://github.com/thorwhalen/songleaf/issues/4).

## Command line

```bash
python -m songleaf search "wonderwall oasis"              # one query: list names, then titles, artists, lyrics
python -m songleaf search --artist oasis --lyrics "roads winding"   # narrower: every field given must match
python -m songleaf sheet "wonderwall oasis" --output wonderwall.pdf
python -m songleaf sheet "wonderwall oasis" --pick 2      # the second-best match
python -m songleaf songs                                  # songs already stored
python -m songleaf export kaggle_chords:1234 --output song.cho   # ChordPro (or --format text); --transpose 2
python -m songleaf viewed                                 # the songs opened, the latest first
python -m songleaf sheet kaggle_chords:1234               # a song by its key: no search
python -m songleaf sheet kaggle_chords:1234 --refresh     # fetch it again from its source
python -m songleaf sheet "wonderwall oasis" --transpose 2 # chords up a whole tone, spelled for the new key
python -m songleaf sheet "wonderwall oasis" --scale 0.8   # 80% of the size that fills the page
python -m songleaf songbook Campfire                       # a whole list as one PDF: contents, page numbers, bookmarks, in list order
python -m songleaf import chart.txt --title "Paper Boats"   # paste from any site: Ultimate Guitar markup, ChordPro, OpenSong, plain; "-" reads stdin
python -m songleaf sheet paste:ea2a9d845214                 # the key `import` printed
python -m songleaf song kaggle_chords:1234                # the song as data: text, chords, every key's chord table
python -m songleaf build-index                            # once: search from an index, not the whole corpus in memory
python -m songleaf search "some new song" --web always    # also look online (default: only when nothing here holds the query)
```

The `songleaf` console script is the same command.

## Python

```python
import songleaf

hits = songleaf.search("wonderwall oasis")
song = songleaf.get_song(hits[0].key)  # a Song: lyrics text + annotations
songleaf.render_dense_a4(song, "wonderwall.pdf")  # {'font_size': ..., 'pages': 1, ...}
songleaf.render_sheet(song, "wonderwall-inline.pdf", layout="inline+two-column")

songleaf.sheet("wonderwall oasis")  # search, store and render in one call
songleaf.tools.search(
    "wonderwall oasis"
)  # [{..., "match": "title", "highlight": {...}}, ...]
songleaf.sheet("wonderwall oasis", layout="overlap+shaded")
```

A layout is a `SheetLayout(chords=..., packing=..., columns=..., shading=..., style=DenseStyle(...))`. `chords` and `packing` also take your own strategy objects (a `ChordPlacement`, or a packer function with the signature of `songleaf.packing.pack_greedy`):

```python
from functools import partial
from songleaf import SheetLayout, render_sheet
from songleaf.packing import pack_structured

layout = SheetLayout(
    chords="inline", packing=partial(pack_structured, row_cost=5), columns=2
)
render_sheet(song, "sheet.pdf", layout=layout)
```

## The song model

A `Song` is lyrics text plus *standoff* annotations anchored on character offsets, so annotation layers never touch the text:

- `section`: spans its lines, `{"label": "Chorus"}`;
- `chord`: a point on the first character of the syllable the chord lands on, `{"symbol": "G/B", "timing": "at"}` (`"before"` marks a chord that sounds ahead of that syllable);
- `score`: a link from a stretch of lyrics to a score snippet, `{"source", "id", "url", "format"}`.

Metadata (title, artist, capo, key) and provenance (source, id, url, licence) travel with the song, and `Song.to_dict()` is its JSON form.

```python
from songleaf import Song, chord, section, parse_chords_over_lyrics

song = Song(
    "Paper boats drift", [section(0, 17, "Verse 1"), chord(0, "G"), chord(6, "D")]
)
song = parse_chords_over_lyrics(
    "G     D\nPaper boats drift"
)  # the same chords, from a chart
```

## Storage

Songs are kept in a `MutableMapping` (`songleaf.song_store()`): one JSON file per song under `~/.local/share/songleaf/songs/`. Rendered sheets go to `~/.local/share/songleaf/sheets/`. Set `SONGLEAF_DATA_DIR` to move both.

## Sources

`KaggleChordsSource` reads the [chords-and-lyrics dataset](https://www.kaggle.com/datasets/eitanbentora/chords-and-lyrics-dataset) through `sung`. It needs a local copy of the zip: put it at `~/.local/share/songleaf/datasets/chords-and-lyrics/chords-and-lyrics-dataset.zip` (under the data root, so `SONGLEAF_DATA_DIR` moves it too), point `SUNG_CHORDS_AND_LYRICS_ZIP` at it, or keep it where `haggle` downloads it (`$HAGGLE_ROOTDIR/zips/eitanbentora/chords-and-lyrics-dataset.zip`). Without a local copy, `sung` downloads it from Kaggle, which needs Kaggle credentials. The corpus was scraped from a chords site, so keep it to personal use.

Loading the corpus takes about five seconds on the first search in a process, and it stays in memory: about 1.1 GB, 1.6 GB once a lyrics search has run. Run `songleaf build-index` once to avoid that. It writes one SQLite file beside the zip (about 190 MB: titles, artists, compressed charts and a full-text index of the words), and from then on the default source reads it. A process then holds about 80 MB for search, a lyrics search takes milliseconds instead of seconds, and the songs and their keys are the same. Run it again after replacing the zip.

Other sources surveyed, plus the Ultimate Guitar / MuseScore decisions, are in [`misc/docs/sources.md`]().

`LocalFolderSource` indexes a folder of files you exported yourself from a paid chords/tab or score site (Ultimate Guitar, MuseScore, …) — text charts are parsed like the Kaggle corpus, score/tab files (Guitar Pro, MusicXML, MSCZ, MIDI, PDF) are attached as a score link. Default folder: `~/.local/share/songleaf/imports/` (moved by `SONGLEAF_DATA_DIR`).

## Searching the web

When nothing found locally holds the whole query (another band’s song of the same name, or the artist’s other songs, do not count), `search` looks online, on a list of sites, extract the best result into songleaf’s own format, and keep it in the song store as `web:<site>:<id>`, with the page URL, the site and a `personal` licence in its provenance. The next search finds it locally, with no request. It needs the `online` extra:

```bash
pip install "songleaf[online]"
python -m songleaf search "birds of a feather billie eilish"     # finds it online the first time, locally after
python -m songleaf search "wonderwall oasis" --web always        # look online even when it is here
python -m songleaf search "paper boats" --web off                # never
SONGLEAF_WEB_SITES=lrclib,chordie,azchords python -m songleaf search ...  # which sites to ask
```

`sheet` takes the best local match, chords and all, so it goes online only when nothing here matches at all, or with `--web always`; to choose between a local near miss and the song online, `search` first and make the sheet from the key it shows. `--web` (or `SONGLEAF_WEB_SEARCH`) is `fallback` (the default), `always` or `off`; `--web-sites` (or `SONGLEAF_WEB_SITES`) names the sites, comma-separated. The default list is LRCLIB, an open lyrics API made for automated clients (lyrics with their timings, no chords), and Chordie, which gives chord charts: pages it re-hosts from guitartabs.cc and guitaretab.com, whose terms forbid kept copies, are link only (never stored). AZChords is off by default; it has no search, so it lists an artist’s songs (the query must name the artist). Why each site is in or out is in [`misc/docs/sources.md`](). Every request obeys the site’s robots.txt, waits at least a second between two requests to one host, and says it is songleaf (no browser disguise). The web app does not go online as you type unless built with `mk_app(web_search="fallback")`: its page searches on every keystroke. Built with `mk_app(web_on_request=True)` (and the `online` extra), the page instead shows a **Search the web for “…”** button after the results: one press asks the configured sites once (`/search?web=always`), and a song found there is kept and shown with where it came from ([songleaf#62](https://github.com/thorwhalen/songleaf/issues/62)). `GET /web` says whether it is available.

Lyrics and chord charts are copyrighted. What songleaf fetches stays in your data directory, for your own use.

### A page you name

`import-url` reads one song page you give it and keeps it the same way, so the next search finds it locally:

```bash
python -m songleaf import-url "https://www.chordie.com/chord.pere/..."           # web:chordie:<id>
SONGLEAF_UG_URL=1 python -m songleaf import-url "https://tabs.ultimate-guitar.com/tab/<artist>/<song>-chords-<id>"   # ug:<id>
```

Pages on Chordie, AZChords and Ultimate Guitar are read. The site is picked from the URL (`songleaf.online.site_for_url`); a URL no known site reads is refused with the list of those that do, and pasting the chart (`import`) works for any site. Ultimate Guitar community charts are read only on your own machine with `SONGLEAF_UG_URL=1`, never from the web app, and official or Pro tabs are refused ([songleaf#28](https://github.com/thorwhalen/songleaf/issues/28)). A page already kept is not fetched again unless `--refresh`. Songs you pasted (`paste:`), imported (`ug:`, `web:`) or found online are all searched locally, first.

A site is an entry in `songleaf.online.WEB_SITES`: a `ChartPageSite` (a search URL and a pattern for its result links) covers most chord sites, and any object with `name`, `license`, `chords`, `find(query, *, limit, fetch)` and `extract(candidate, *, fetch)` works. A site that can also read a page by URL has `candidate_for(url)` (a `ChartPageSite` has it when given `page_path=`, a regex over its song pages’ paths). `fetch=` (`url -> text`) is the seam for the network.

## Web app

`songleaf.web.mk_app()` is a FastAPI app over the same functions: search, `POST /import` (paste a song; the page has a “Paste a song” box), the stored songs, the layout options, and the sheet as JSON, PDF and a PNG per page (for phone browsers that show no PDF inline). It also serves its own page, built phone first: the song starts right under the title and one row of controls. That row holds the text size, the key (−1 / +1, and a key picker that lists every chord of the song beside what it becomes), **Aa** and **⋯**. **Aa** holds the reader’s settings: paper (auto, light, sepia, dark, black), where the chords go (above the words, in the line, or off), one or two columns, shaded choruses, and under *Fine tuning* the colour and opacity of lyrics and chords, chord size, line spacing and font. **⋯** leads to **Print**, which shows the one-page PDF sheet. Its layout starts from the reader’s settings and can be changed there in the same words (chords above, on the words or in the line; rows filled or broken at rhymes; one or two columns; shading). Opacity prints as the matching shade on white paper. The page is a two-line HTML shell that loads its script and style from the app, so it changes with the package.

```bash
pip install "songleaf[web]"
```

```python
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from songleaf.web import mk_app, page_shell

site = FastAPI()
site.mount("/api/songleaf", mk_app())
site.get("/songleaf/", response_class=HTMLResponse)(
    lambda: page_shell(api="/api/songleaf", base="/songleaf")
)
```

**One search field** looks in four places at once and shows what it found in sections, in this order: **In your lists** (lists whose name matches, each opening the library on that list, with its first songs), **Titles**, **Artists** and **Lyrics**. A song appears once, in the first section it fits: a song whose title and lyrics both match is a title match. The matched words are marked, a lyrics match shows the line that matched, and when no title matches a quiet line says so. Titles and artists match word by word: a query can be part of a title (`wonder`), or hold a whole title and artist (`wonderwall oasis`), and a word of four letters or more forgives a typo. In each section the songs whose title and artist hold the most words of the query come first, then the closest, then the most popular. The research and design behind it are on [songleaf#34](https://github.com/thorwhalen/songleaf/pull/34).

**Home** is the library on **Viewed**: the songs you opened, the latest first. It is kept on the server, per person when the host says who is asking (enlace passes the signed-in user; songleaf stores only a hash of the id), so it is the same on every device. The × beside a song takes it out of Viewed, with an Undo; it stays stored and in its lists, and the **Not in a list** chip and search still find it. A house icon at the top of every other view (search results, a list, a song) goes back home; when home is a known number of steps back it walks back to it, so it returns as you left it.

**Lists** work like Gmail labels: a song can be in several lists, and a list can hold other lists. Chips above the songs narrow them to a list (Viewed, each list, Not in a list); choosing a list that holds lists shows them in a second row. The chosen list is in the URL, so Back, reload and a shared link keep it. To file songs, tap the “in …” line under a song’s title (or pick several songs with **Edit** and use **Lists…**): both open the same menu, where you tick lists or create one, then Apply. **Edit** also deletes songs (from storage, every list and Viewed). On a wide screen, **Arrange lists** shows the lists as a tree, where you can drag a song or a list onto a list (that is how lists go inside lists). Lists are shared by everyone using the app (one library). They are kept on the server as a [zodal-groups](https://github.com/i2mint/zodal-groups) snapshot with a revision (`songleaf.library`; the model and its file say “groups”). A save made from an out-of-date revision is refused, and the page replays its changes on top of the newer lists, so two people editing at once don’t overwrite each other.

In Read view, the floating ▶ starts **auto-scroll**; while it runs, − and + set the speed. It is remembered per song, pauses when you touch the song, and keeps the screen awake while running.

The app has no login of its own: put it behind whatever gates the host. It takes the same `sources=` and `store=` as `sheet`. A rendered sheet is kept in memory (`sheet_cache_size=`, default 32), so the page’s requests for one sheet render it once.

## Extending

Three keyword arguments are the extension points, on `sheet` (and `search` for sources):

- `sources=`: objects with a `name`, `search(query, *, title, artist, lyrics, limit)` returning `Hit`s, and `get(song_id)` returning a `Song`;
- `store=`: any `MutableMapping[str, Song]` (a `dict` works);
- `renderer=`: any `(song, output) -> dict` function (`songleaf.make_renderer("inline+shaded", page_size="LETTER")` makes one from a layout). It replaces `layout=`.

```python
songleaf.sheet("paper boats", sources=[my_source], store={}, renderer=my_renderer)
```


# api.html.md

# API reference

| [`songleaf`](_autosummary/songleaf.html.md#module-songleaf)   | songleaf: dense, readable one-page song sheets from searchable sources.   |
|-----------------------------------------------------------------------------|---------------------------------------------------------------------------|


# _autosummary/songleaf.html.md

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

| [`chord`](_autosummary/songleaf.html.md#songleaf.chord)(at, symbol, \*[, timing])                    | A chord landing on the syllable that starts at offset `at`.                                                                |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------|
| [`fit_font_size`](_autosummary/songleaf.html.md#songleaf.fit_font_size)(song, \*[, page_size, margin, ...])  | The largest lyric font size at which `song` fits one page in `layout` (default: v1's).                                     |
| [`get_song`](_autosummary/songleaf.html.md#songleaf.get_song)(key, \*[, sources])                       | The song named by `key` (`"<source>:<id>"`).                                                                               |
| [`layout_named`](_autosummary/songleaf.html.md#songleaf.layout_named)(spec, \*[, style])                    | The layout of a spec: options of `LAYOUT_OPTIONS` joined by `+` (`"inline+two-column"`).                                   |
| [`layout_spec`](_autosummary/songleaf.html.md#songleaf.layout_spec)(spec)                                  | The one spelling of a layout spec, for names: `"Dense"` -> `"dense"`.                                                      |
| [`make_renderer`](_autosummary/songleaf.html.md#songleaf.make_renderer)([layout])                            | A `(song, output) -> dict` renderer for `layout`, the shape `sheet`'s `renderer=` takes.                                   |
| [`parse_chords_over_lyrics`](_autosummary/songleaf.html.md#songleaf.parse_chords_over_lyrics)(raw, \*[, meta, ...])     | Parse chords-over-lyrics text into a [`Song`](_autosummary/songleaf.html.md#songleaf.Song).                                |
| [`render_dense_a4`](_autosummary/songleaf.html.md#songleaf.render_dense_a4)(song, output, \*[, ...])           | Render `song` in the v1 layout as a PDF to `output` (a path or a binary file object).                                      |
| [`render_sheet`](_autosummary/songleaf.html.md#songleaf.render_sheet)(song, output, \*[, layout, ...])      | Render `song` in `layout` (a [`SheetLayout`](_autosummary/songleaf.html.md#songleaf.SheetLayout) or a spec) as a PDF to `output`. |
| [`score_link`](_autosummary/songleaf.html.md#songleaf.score_link)(start, end, \*, source, id[, url, ...]) | A link from `[start, end)` to a score snippet held by a source.                                                            |
| [`search`](_autosummary/songleaf.html.md#songleaf.search)([query, title, artist, lyrics, ...])        | Search every source and merge the hits, best first.                                                                        |
| [`section`](_autosummary/songleaf.html.md#songleaf.section)(start, end, label)                         | A section (verse, chorus, ...) spanning `[start, end)`.                                                                    |
| [`sheet`](_autosummary/songleaf.html.md#songleaf.sheet)(query, \*[, output, pick, refresh, ...])     | Make a one-page song sheet (PDF) for the best match of `query`.                                                            |
| [`song_store`](_autosummary/songleaf.html.md#songleaf.song_store)([rootdir])                              | Songs as JSON files in `rootdir` (default: the `songs` data dir).                                                          |
| [`songs`](_autosummary/songleaf.html.md#songleaf.songs)(\*[, store])                                 | The keys of the stored songs.                                                                                              |

### Classes

| [`Annotation`](_autosummary/songleaf.html.md#songleaf.Annotation)(kind, start, end[, body])          | One annotation over `Song.text[start:end]`; a point when `start == end`.   |
|------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`DenseStyle`](_autosummary/songleaf.html.md#songleaf.DenseStyle)([lyric_font, chord_font, ...])     | Typography of the dense layouts.                                           |
| [`Hit`](_autosummary/songleaf.html.md#songleaf.Hit)(source, id, title[, artist, score, meta]) | One search result: a song a source can `get()`.                            |
| [`KaggleChordsSource`](_autosummary/songleaf.html.md#songleaf.KaggleChordsSource)(\*[, loader, min_score])   | The Kaggle *chords-and-lyrics* corpus (~135K songs, chords over lyrics).   |
| [`SheetLayout`](_autosummary/songleaf.html.md#songleaf.SheetLayout)([chords, packing, columns, ...])  | One way to lay a song out on a page.                                       |
| [`Song`](_autosummary/songleaf.html.md#songleaf.Song)(text[, annotations, meta, provenance])   | Lyrics text plus annotations, metadata and provenance.                     |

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

`"<source>:<id>"`, the song’s name for [`get_song()`](_autosummary/songleaf.html.md#songleaf.get_song) and the store.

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

The song with this id, parsed into a [`Song`](_autosummary/songleaf.html.md#songleaf.Song).

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### search(query='', `*`, title='', artist='', lyrics='', limit=10)

Songs matching every given constraint, best first.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]

#### search_tiers(query, `*`, limit=10)

The songs whose title, artist or lyrics match `query`, by where they match.

`{"title": [...], "artist": [...], "lyrics": [...]}`, at most `limit` in each,
best first. A song is in the first kind it matches, even when it ranks below the
limit there, so a song is never shown as an artist match because more titles
matched.

Title and artist match word by word ([`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex)): the query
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
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]]

### *class* songleaf.SheetLayout(chords='over', packing='greedy', columns=1, keep_stanzas=False, balance=False, shading=False, diagrams=None, style=DenseStyle(), score=False, lyrics=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One way to lay a song out on a page.

* **Parameters:**
  * **chords** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`ChordPlacement`](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement)) – Where chords go: `"over"` (overlapping the lyric row) or
    `"inline"` (in the line, before their syllable), or any
    `ChordPlacement`.
  * **packing** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)) – Which lines share a row: `"greedy"` or `"structured"`, or
    any packer with the signature of [`songleaf.packing.pack_greedy()`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_greedy).
  * **columns** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Columns per page.
  * **keep_stanzas** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – A stanza moves whole to the next column rather than split between
    two (unless it is longer than a column).
  * **balance** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – The columns of a one-page sheet are as short as they can be, so
    they end at about the same height instead of the first one filling up.
  * **shading** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Shade sections, repeated lines and chord functions.
  * **diagrams** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – `"piano"` or `"guitar"` draws the song’s chords as a strip
    of diagrams at the foot of the first page ([`songleaf.diagrams`](_autosummary/songleaf.diagrams.html.md#module-songleaf.diagrams));
    the lyrics shrink to make room. `None`: no diagrams.
  * **lyrics** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – `False` draws a chords-only sheet (`chords_only()`): per section,
    its generic label and its chord symbols, no lyric text (songleaf#68).
  * **score** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Draw the song’s score snippet, if its provider has one, above
    the line it belongs to ([`songleaf.snippets`](_autosummary/songleaf.snippets.html.md#module-songleaf.snippets)); the lyrics shrink
    to make room.
  * **style** ([`DenseStyle`](_autosummary/songleaf.render.html.md#songleaf.render.DenseStyle)) – Typography and colours.

#### *property* packer *: [Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)*

The line packer.

#### *property* placement *: [ChordPlacement](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement)*

The chord placement strategy.

### *class* songleaf.Song(text, annotations=list(), meta=dict(), provenance=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Lyrics text plus annotations, metadata and provenance.

* **Parameters:**
  * **text** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The lyrics, lines separated by `"\n"`.
  * **annotations** ([`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)]) – Standoff annotations over `text` (kept sorted by start).
  * **meta** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)) – Descriptive fields: `title`, `artist`, `capo`, `key`, …
  * **provenance** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)) – Where the song came from: `source`, `id`, `url`, `license`.

#### *classmethod* from_dict(data)

The inverse of [`to_dict()`](_autosummary/songleaf.html.md#songleaf.Song.to_dict).

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### lines()

The lines of the text, with their offsets.

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Iterator)[[`Line`](_autosummary/songleaf.model.html.md#songleaf.model.Line)]

#### of_kind(kind)

The annotations of one kind, in text order.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)]

#### to_dict()

The JSON-ready form (what the store persists).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.chord(at, symbol, `*`, timing='at')

A chord landing on the syllable that starts at offset `at`.

* **Return type:**
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.fit_font_size(song, `*`, page_size='A4', margin=14.0, style=None, layout=None, min_font_size=6.0, max_font_size=72.0, precision=0.05, snippets=None)

The largest lyric font size at which `song` fits one page in `layout` (default: v1’s).

`style`, if given, replaces the layout’s style. Returns `min_font_size`
if even that does not fit (the song then needs more pages). `snippets`
is the score-snippet provider of a `score` layout (default
[`songleaf.snippets.default_provider()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider)’s).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### songleaf.get_song(key, `*`, sources=None)

The song named by `key` (`"<source>:<id>"`).

It comes from the source of that name, or else from the first one that holds the
whole key (`get_key`; see the module’s docstring).

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.layout_named(spec, `*`, style=None)

The layout of a spec: options of `LAYOUT_OPTIONS` joined by `+` (`"inline+two-column"`).

Options apply in order, over the v1 layout and `style` (default
[`DenseStyle`](_autosummary/songleaf.html.md#songleaf.DenseStyle)).

* **Return type:**
  [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout)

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

`render_options` are passed to [`render_sheet()`](_autosummary/songleaf.html.md#songleaf.render_sheet) (`page_size`,
`margin`, …). A bad spec fails here, not at render time.

```pycon
>>> make_renderer("packed+shaded").keywords["layout"].packing
'structured'
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)

### songleaf.parse_chords_over_lyrics(raw, `*`, meta=None, provenance=None)

Parse chords-over-lyrics text into a [`Song`](_autosummary/songleaf.html.md#songleaf.Song).

* **Parameters:**
  * **raw** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The chord chart, chord lines column-aligned over lyric lines.
  * **meta** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Metadata to start from (`title`, `artist`, …); `capo`,
    `key` and `tuning` found in the text are added to it.
  * **provenance** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Where the text came from, stored as is.
* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.render_dense_a4(song, output, `*`, page_size='A4', margin=14.0, style=None, min_font_size=6.0, max_font_size=72.0)

Render `song` in the v1 layout as a PDF to `output` (a path or a binary file object).

The same as [`render_sheet()`](_autosummary/songleaf.html.md#songleaf.render_sheet) with `layout="dense"`. Returns
`{"path", "font_size", "pages", "rows"}`; `path` is `None` when
`output` is a file object.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.render_sheet(song, output, `*`, layout='dense', page_size='A4', margin=14.0, min_font_size=6.0, max_font_size=72.0, scale=1.0, snippets=None)

Render `song` in `layout` (a [`SheetLayout`](_autosummary/songleaf.html.md#songleaf.SheetLayout) or a spec) as a PDF to `output`.

The lyric font size is the largest that fits the song on one page, times
`scale`: `1` fills the page, `0.8` leaves room, `1.2` is larger type
that runs onto a second page. It never goes past `max_font_size`.

`snippets` provides a `score` layout’s snippet: `song -> ScoreSnippet | None`
(default [`songleaf.snippets.default_provider()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider)’s).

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
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.search(query='', `*`, title='', artist='', lyrics='', limit=10, sources=None)

Search every source and merge the hits, best first.

```pycon
>>> search("paper boats", sources=[])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]

### songleaf.section(start, end, label)

A section (verse, chorus, …) spanning `[start, end)`.

* **Return type:**
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)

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
  [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)]

### songleaf.songs(`*`, store=None)

The keys of the stored songs.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### Modules

| [`chordpro`](_autosummary/songleaf.chordpro.html.md#module-songleaf.chordpro)               | Parse ChordPro text into a [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song).                              |
|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| [`datasets`](_autosummary/songleaf.datasets.html.md#module-songleaf.datasets)               | Where the `datasets` data kind lives: local files by default, S3 by configuration.                                                 |
| [`diagrams`](_autosummary/songleaf.diagrams.html.md#module-songleaf.diagrams)               | Chord diagrams for the sheet: piano keys or guitar shapes (songleaf#13).                                                           |
| [`engrave`](_autosummary/songleaf.engrave.html.md#module-songleaf.engrave)                 | Score snippets engraved by Verovio: the `score` extra (`pip install songleaf[score]`).                                             |
| [`export`](_autosummary/songleaf.export.html.md#module-songleaf.export)                   | Export a song as ChordPro or as plain text (chords over lyrics), transposition applied.                                            |
| [`harmony`](_autosummary/songleaf.harmony.html.md#module-songleaf.harmony)                 | What a chord does in its song's key, so that sheets can shade chords by function.                                                  |
| [`importers`](_autosummary/songleaf.importers.html.md#module-songleaf.importers)             | Turn pasted text into a [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song): a registry of format importers. |
| [`kaggle_index`](_autosummary/songleaf.kaggle_index.html.md#module-songleaf.kaggle_index)       | A search index of the Kaggle corpus: the same songs and keys, without the corpus in memory.                                        |
| [`library`](_autosummary/songleaf.library.html.md#module-songleaf.library)                 | The library's lists: which stored songs are in which lists, shared by everyone using it.                                           |
| [`match`](_autosummary/songleaf.match.html.md#module-songleaf.match)                     | Where a query matched: the words it shares with a field, as spans to highlight, and the lyric line.                                |
| [`model`](_autosummary/songleaf.model.html.md#module-songleaf.model)                     | The linked-artifact model: a song is lyrics text plus standoff annotations.                                                        |
| [`online`](_autosummary/songleaf.online.html.md#module-songleaf.online)                   | Web expansion: find a song on chord and lyrics sites, extract it, keep it locally.                                                 |
| [`packing`](_autosummary/songleaf.packing.html.md#module-songleaf.packing)                 | Line packing: which consecutive lines of a paragraph share a row.                                                                  |
| [`parse`](_autosummary/songleaf.parse.html.md#module-songleaf.parse)                     | Parse chords-over-lyrics text into a [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song).                    |
| [`render`](_autosummary/songleaf.render.html.md#module-songleaf.render)                   | Render a song onto one dense page, with the lyrics as large as will fit.                                                           |
| [`snippets`](_autosummary/songleaf.snippets.html.md#module-songleaf.snippets)               | Score snippets on the sheet (songleaf#12): which stretch of a song, and a small staff for it.                                      |
| [`songbook`](_autosummary/songleaf.songbook.html.md#module-songleaf.songbook)               | A songbook: several songs in one PDF, with a table of contents, page numbers and bookmarks.                                        |
| [`sources`](_autosummary/songleaf.sources.html.md#module-songleaf.sources)                 | Where songs are found: sources, and a search that composes them.                                                                   |
| [`store`](_autosummary/songleaf.store.html.md#module-songleaf.store)                     | Where songs persist: a `MutableMapping` of songs, JSON files by default.                                                           |
| [`timing`](_autosummary/songleaf.timing.html.md#module-songleaf.timing)                   | Play-along: a song's media links and line timings (songleaf#30).                                                                   |
| [`tools`](_autosummary/songleaf.tools.html.md#module-songleaf.tools)                     | The single source of truth for every surface: plain functions, flat arguments, JSON-ready results.                                 |
| [`ultimate_guitar`](_autosummary/songleaf.ultimate_guitar.html.md#module-songleaf.ultimate_guitar) | Ultimate Guitar: community chord charts the reader opened themselves (songleaf#28).                                                |
| [`viewed`](_autosummary/songleaf.viewed.html.md#module-songleaf.viewed)                   | Each viewer's *Viewed* list: the songs they opened, the most recent first.                                                         |


# _autosummary/songleaf.chordpro.html.md

# songleaf.chordpro

Parse ChordPro text into a [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song).

ChordPro puts chords inline, in square brackets, at the syllable they land on
(`Paper [G]boats [D]drift`), and describes the song with `{directive: value}`
lines.

- `[X]` becomes a `chord` annotation at that character offset of the
  bracket-free lyric line; a line of chords only becomes an empty text line
  carrying its chords in order, as in [`songleaf.parse`](_autosummary/songleaf.parse.html.md#module-songleaf.parse). Only brackets that
  are not something else are chords: a line of bracketed labels only
  (`[Verse 1]`, `[---][Chorus]`) starts a section, and a repeat mark (`[x2]`)
  or a rule (`[---]`) elsewhere stays in the text as written.
- `{title}`, `{artist}`, `{key}`, `{capo}`, `{tempo}` (and their short
  forms) become metadata.
- `{soc}`/`{eoc}` (and verse, bridge, tab-less variants) and `{c: label}`
  comments become `section` annotations. An end directive, of whatever kind, ends
  the open section: lines after it are in none until another starts. A section with no lines of its own is
  a *marker* (`{"marker": True}`), as in [`songleaf.parse`](_autosummary/songleaf.parse.html.md#module-songleaf.parse).
- `{x_songleaf_before: 0, 3}` (written by [`songleaf.export.to_chordpro()`](_autosummary/songleaf.export.html.md#songleaf.export.to_chordpro)) marks the
  chords at those positions, counted over the song’s chords in text order, as sounding
  *before* their syllable (`timing="before"`): ChordPro has no way to say it.
- `# comments` and other unknown directives are dropped.

```pycon
>>> song = parse_chordpro("{title: Paper Boats}\n{soc}\nPaper [G]boats [D]drift\n{eoc}")
>>> song.text
'Paper boats drift'
>>> [(a.start, a.body["symbol"]) for a in song.of_kind("chord")]
[(6, 'G'), (12, 'D')]
>>> song.meta["title"], song.of_kind("section")[0].body["label"]
('Paper Boats', 'Chorus')
```

### Module Attributes

| [`BEFORE_DIRECTIVE`](_autosummary/songleaf.chordpro.html.md#songleaf.chordpro.BEFORE_DIRECTIVE)   | The namespaced directive carrying `timing="before"` chords; apps that don't know it skip it.   |
|---------------------------------------------------------------------|------------------------------------------------------------------------------------------------|

### Functions

| [`parse_chordpro`](_autosummary/songleaf.chordpro.html.md#songleaf.chordpro.parse_chordpro)(raw, \*[, meta, provenance])   | Parse ChordPro text into a `Song`.   |
|------------------------------------------------------------------------------------------------|--------------------------------------|

### songleaf.chordpro.BEFORE_DIRECTIVE *= 'x_songleaf_before'*

The namespaced directive carrying `timing="before"` chords; apps that don’t know it skip it.

### songleaf.chordpro.parse_chordpro(raw, `*`, meta=None, provenance=None)

Parse ChordPro text into a `Song`.

* **Parameters:**
  * **raw** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The ChordPro text.
  * **meta** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Metadata to start from; directives in the text override it.
  * **provenance** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Where the text came from, stored as is.
* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)


# _autosummary/songleaf.datasets.html.md

# songleaf.datasets

Where the `datasets` data kind lives: local files by default, S3 by configuration.

The corpus files (`chords-and-lyrics/...`) are addressed by their path relative
to the `datasets` kind. ADR-0024 makes the S3 key mirror the local layout, so a
store over disk (`dol.Files`) and a store over S3 (`s3dol`) hold the same
relative keys, and [`dataset_path()`](_autosummary/songleaf.datasets.html.md#songleaf.datasets.dataset_path) is the one place that turns a key into a
real file (SQLite and zip readers need one).

Configuration (environment; `SONGLEAF_DATA_DIR` always wins, so a pinned local
root is never overridden by S3):

- `SONGLEAF_DATASETS_URI`: `s3://bucket/prefix` of the `datasets` kind
  (for example `s3://tw-apps/thorwhalen/songleaf/datasets`). Unset means local.
- `SONGLEAF_S3_PROFILE`: the AWS profile to read with (optional).
- `SONGLEAF_CACHE_DIR`: where S3 objects are cached (default
  `~/.cache/songleaf/datasets`).

### Functions

| [`dataset_path`](_autosummary/songleaf.datasets.html.md#songleaf.datasets.dataset_path)(key, \*[, location])        | The path of a real file for the dataset `key` (relative path), cached if remote.   |
|-------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------|
| [`datasets_store`](_autosummary/songleaf.datasets.html.md#songleaf.datasets.datasets_store)(\*[, location, readonly]) | The `datasets` kind as a `MutableMapping[str, bytes]` keyed by relative path.      |
| [`s3_location`](_autosummary/songleaf.datasets.html.md#songleaf.datasets.s3_location)([environ])                   | The configured S3 home of the datasets, or `None` when they are local.             |

### Classes

| [`S3Location`](_autosummary/songleaf.datasets.html.md#songleaf.datasets.S3Location)(bucket, prefix[, profile])   |    |
|------------------------------------------------------------------------------------------|----|

### *class* songleaf.datasets.S3Location(bucket, prefix, profile=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

### songleaf.datasets.dataset_path(key, `*`, location=None)

The path of a real file for the dataset `key` (relative path), cached if remote.

Local: `<data root>/datasets/<key>` (it may not exist). On S3: the object is
downloaded once to the cache (a missing object leaves no file, so the path
does not exist) and the cached path is returned; an object whose size changed
on S3 is fetched again. When S3 does not say what the object is (no network, no
credentials, a refusal), the cached copy is returned with a warning in the log, or
the error is raised if there is none.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.datasets.datasets_store(`*`, location=None, readonly=True)

The `datasets` kind as a `MutableMapping[str, bytes]` keyed by relative path.

`dol.Files` over the local folder unless S3 is configured (or `location`
is given), then `s3dol` (the `s3` extra).

### songleaf.datasets.s3_location(environ=None)

The configured S3 home of the datasets, or `None` when they are local.

```pycon
>>> s3_location({"SONGLEAF_DATASETS_URI": "s3://b/x/datasets"})
S3Location(bucket='b', prefix='x/datasets/', profile=None)
>>> s3_location({})
```

* **Return type:**
  [`S3Location`](_autosummary/songleaf.datasets.html.md#songleaf.datasets.S3Location) | [`None`](https://docs.python.org/3/builtins/constants.html#None)


# _autosummary/songleaf.diagrams.html.md

# songleaf.diagrams

Chord diagrams for the sheet: piano keys or guitar shapes (songleaf#13).

The chords a song uses ([`song_chords()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.song_chords), in order of first use) are drawn as a strip
of small diagrams. Both kinds come from the chord’s pitch classes alone
([`chord_tones()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.chord_tones)), so no fingering table is needed, and none has to be licensed:

- **piano**: a two-octave keyboard with the chord’s notes marked, in close position
  from the bass;
- **guitar**: a shape in standard tuning found by search ([`guitar_shape()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.guitar_shape)): the
  lowest sounding string plays the bass (the root, or the slash bass), every chord
  tone sounds, the fret span is at most four frets and four fingers (notes at the
  lowest fret share one barre finger, unless an open string lies under the barre),
  and fewer muted strings, lower positions, fewer fingers and no open string between
  fretted ones are preferred.

The layout reserves the strip’s height before it fits the font size, so the lyrics
shrink to make room ([`strip_height()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.strip_height)); [`draw_strip()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.draw_strip) draws it.

```pycon
>>> chord_tones("Cmaj7"), chord_tones("Am/G"), chord_tones("F#m7b5")
((0, 4, 7, 11), (7, 9, 0, 4), (6, 9, 0, 4))
>>> guitar_shape("C"), guitar_shape("E"), guitar_shape("G")
((None, 3, 2, 0, 1, 0), (0, 2, 2, 1, 0, 0), (3, 2, 0, 0, 0, 3))
```

### Module Attributes

| [`STANDARD_TUNING`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.STANDARD_TUNING)   | Standard guitar tuning, low to high, as pitch classes (E A D G B E).   |
|--------------------------------------------------------------------|------------------------------------------------------------------------|

### Functions

| [`chord_tones`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.chord_tones)(symbol)                              | The chord's pitch classes, bass first (the root, or the bass of a slash chord).                                           |
|---------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------|
| [`draw_strip`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.draw_strip)(canvas, symbols, kind, \*, left, ...) | Draw the diagrams in rows, left to right, the strip's bottom at `bottom`.                                                 |
| [`guitar_shape`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.guitar_shape)(symbol, \*[, tuning, max_fret])     | Frets per string, low to high (`None` = not played), or None if none is found.                                            |
| [`song_chords`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.song_chords)(song)                                | The distinct chord symbols of `song` that [`chord_tones()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.chord_tones) reads, in order. |
| [`strip_height`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.strip_height)(n, kind, size, width, \*[, style])  | The height a strip of `n` diagrams takes across `width` (0 for none).                                                     |

### Classes

| [`DiagramStyle`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.DiagramStyle)([piano_width, piano_height, ...])   | Sizes of a diagram, in units of the lyric font size, and its colours.   |
|---------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------|

### *class* songleaf.diagrams.DiagramStyle(piano_width=4.2, piano_height=1.5, guitar_width=1.9, guitar_height=2.2, label_scale=0.6, gap=0.7, line_color='#555555', mark_color='#222222', black_key_color='#444444')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Sizes of a diagram, in units of the lyric font size, and its colours.

### songleaf.diagrams.STANDARD_TUNING *= (4, 9, 2, 7, 11, 4)*

Standard guitar tuning, low to high, as pitch classes (E A D G B E).

### songleaf.diagrams.chord_tones(symbol)

The chord’s pitch classes, bass first (the root, or the bass of a slash chord).

Triads by quality (`m`, `dim`, `aug`/`+`, `sus2`, `sus4`, `5`), then
sevenths (`7`, `maj7`, `dim7`, `m7b5`), sixths and added ninths. `None`
for what [`songleaf.harmony.parse_chord()`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.parse_chord) does not read as a chord.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.diagrams.draw_strip(canvas, symbols, kind, `*`, left, bottom, width, size, font, style=DiagramStyle(piano_width=4.2, piano_height=1.5, guitar_width=1.9, guitar_height=2.2, label_scale=0.6, gap=0.7, line_color='#555555', mark_color='#222222', black_key_color='#444444'))

Draw the diagrams in rows, left to right, the strip’s bottom at `bottom`.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.diagrams.guitar_shape(symbol, `*`, tuning=(4, 9, 2, 7, 11, 4), max_fret=12)

Frets per string, low to high (`None` = not played), or None if none is found.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.diagrams.song_chords(song)

The distinct chord symbols of `song` that [`chord_tones()`](_autosummary/songleaf.diagrams.html.md#songleaf.diagrams.chord_tones) reads, in order.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.diagrams.strip_height(n, kind, size, width, `*`, style=DiagramStyle(piano_width=4.2, piano_height=1.5, guitar_width=1.9, guitar_height=2.2, label_scale=0.6, gap=0.7, line_color='#555555', mark_color='#222222', black_key_color='#444444'))

The height a strip of `n` diagrams takes across `width` (0 for none).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)


# _autosummary/songleaf.engrave.html.md

# songleaf.engrave

Score snippets engraved by Verovio: the `score` extra (`pip install songleaf[score]`).

The default snippet provider ([`songleaf.snippets.abc_snippet()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.abc_snippet)) draws a
short ABC subset with reportlab lines. With this extra, [`engraved_snippet()`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.engraved_snippet)
engraves the notation recorded on the song’s `score` annotation properly
(clef, key and time signatures, beams, ties, chord names) from ABC (a body, or a
whole tune with its header), MusicXML or MEI: Verovio renders it to SVG, and
`svglib` turns the SVG into a reportlab drawing placed on the sheet.

[`songleaf.snippets.default_provider()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider) prefers this provider when the extra
is installed. Nothing here touches the network: the notation is the text stored
on the song.

Both libraries are LGPL-3.0 and only imported when a snippet is drawn.

### Module Attributes

| [`ENGRAVE_FORMATS`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.ENGRAVE_FORMATS)   | The notation formats Verovio reads here, as recorded in a score annotation's `format`.   |
|--------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| [`MAX_ENGRAVE_CHARS`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.MAX_ENGRAVE_CHARS) | Notation longer than this is not engraved (a snippet is a few bars).                     |
| [`VEROVIO_UNIT`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.VEROVIO_UNIT)      | Verovio's half staff space, in its units at scale 100 (its default).                     |
| [`ABC_HEADER`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.ABC_HEADER)        | the same eighth-note unit as the subset.                                                 |

### Functions

| [`as_abc_tune`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.as_abc_tune)(notation)              | *notation* as a whole ABC tune: a body with no `X:` header gets [`ABC_HEADER`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.ABC_HEADER).       |
|-------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| [`available`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.available)()                        | Whether the `score` extra (verovio, svglib) is installed.                                                                          |
| [`engrave_svg`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.engrave_svg)(notation[, format])    | The SVG of *notation* (`format`: a key of [`ENGRAVE_FORMATS`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.ENGRAVE_FORMATS)), cropped to the music. |
| [`engraved_snippet`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.engraved_snippet)(song)             | The provider: the song's first `score` annotation with notation Verovio reads, engraved.                                           |
| [`snippet_from_svg`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.snippet_from_svg)(svg, \*[, start]) | A `ScoreSnippet` drawing a Verovio *svg*, sized in its staff spaces.                                                               |

### songleaf.engrave.ABC_HEADER *= 'X:1\\nL:1/8\\nK:C\\n'*

the same eighth-note unit as the subset.

* **Type:**
  The header given to an ABC body with none

### songleaf.engrave.ENGRAVE_FORMATS *= {'abc': 'abc', 'mei': 'mei', 'musicxml': 'musicxml'}*

The notation formats Verovio reads here, as recorded in a score annotation’s `format`.

### songleaf.engrave.MAX_ENGRAVE_CHARS *= 200000*

Notation longer than this is not engraved (a snippet is a few bars).

### songleaf.engrave.VEROVIO_UNIT *= 9*

Verovio’s half staff space, in its units at scale 100 (its default).

### songleaf.engrave.as_abc_tune(notation)

*notation* as a whole ABC tune: a body with no `X:` header gets [`ABC_HEADER`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.ABC_HEADER).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.engrave.available()

Whether the `score` extra (verovio, svglib) is installed.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.engrave.engrave_svg(notation, format='abc')

The SVG of *notation* (`format`: a key of [`ENGRAVE_FORMATS`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.ENGRAVE_FORMATS)), cropped to the music.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.engrave.engraved_snippet(song)

The provider: the song’s first `score` annotation with notation Verovio reads, engraved.

`None` when there is none, or when it cannot be engraved (the sheet is then drawn without it).

* **Return type:**
  [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.engrave.snippet_from_svg(svg, `*`, start=0)

A `ScoreSnippet` drawing a Verovio *svg*, sized in its staff spaces.

* **Return type:**
  [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet)


# _autosummary/songleaf.export.html.md

# songleaf.export

Export a song as ChordPro or as plain text (chords over lyrics), transposition applied.

ChordPro is the fleet’s text interchange: Songbook Pro, OnSong and the ChordPro app read it.
[`to_chordpro()`](_autosummary/songleaf.export.html.md#songleaf.export.to_chordpro) writes what [`songleaf.chordpro.parse_chordpro()`](_autosummary/songleaf.chordpro.html.md#songleaf.chordpro.parse_chordpro) reads, so a song
survives the round trip (text, chords, sections, `title`/`artist`/`key`/`capo`/`tempo`).
A chord that sounds ahead of its syllable (`timing="before"`) has no ChordPro spelling; the
song carries it in the namespaced directive `{x_songleaf_before: ...}`, which other apps ignore.

[`to_text()`](_autosummary/songleaf.export.html.md#songleaf.export.to_text) is the monospaced form: each line of lyrics with its chords on the line above,
a `[Label]` line at each section. It is for reading and pasting; it does not carry timing.

```pycon
>>> from songleaf.model import Song, chord, section
>>> song = Song("Paper boats drift", [chord(6, "G"), chord(12, "D"), section(0, 17, "Chorus")],
...             meta={"title": "Paper Boats"})
>>> print(to_chordpro(song), end="")
{title: Paper Boats}
{start_of_chorus: Chorus}
Paper [G]boats [D]drift
{end_of_chorus}
>>> print(to_text(song), end="")
Paper Boats

[Chorus]
      G     D
Paper boats drift
```

### Module Attributes

| [`FORMATS`](_autosummary/songleaf.export.html.md#songleaf.export.FORMATS)   | name -> (function, file extension, media type).   |
|------------------------------------------------------------|---------------------------------------------------|

### Functions

| [`to_chordpro`](_autosummary/songleaf.export.html.md#songleaf.export.to_chordpro)(song, \*[, transpose])   | The song as ChordPro text, every chord moved by `transpose` semitones.           |
|---------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`to_text`](_autosummary/songleaf.export.html.md#songleaf.export.to_text)(song, \*[, transpose])       | The song as plain text: chords above their syllables, `[Label]` at each section. |

### songleaf.export.FORMATS *= {'chordpro': (<function to_chordpro>, 'cho', 'text/plain; charset=utf-8'), 'text': (<function to_text>, 'txt', 'text/plain; charset=utf-8')}*

name -> (function, file extension, media type).

* **Type:**
  Export formats

### songleaf.export.to_chordpro(song, `*`, transpose=0)

The song as ChordPro text, every chord moved by `transpose` semitones.

Metadata become directives, sections `start_of_*`/`end_of_*` environments carrying
their label, chords go inline in brackets at the syllable they land on.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.export.to_text(song, `*`, transpose=0)

The song as plain text: chords above their syllables, `[Label]` at each section.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/songleaf.harmony.html.md

# songleaf.harmony

What a chord does in its song’s key, so that sheets can shade chords by function.

The key is estimated from the chords alone (a key given in a chart often names
the sounding key while the chords are written for a capo), and each chord is
then the `"tonic"`, `"diatonic"` (another chord of the key), or `"outside"`
the key (borrowed, secondary dominant, chromatic).

```pycon
>>> key = estimate_key(["G", "D", "Em", "C", "G", "D", "G"])
>>> key
Key(tonic=7, minor=False)
>>> [chord_function(symbol, key) for symbol in ["G", "Em", "C", "Bb", "N.C."]]
['tonic', 'diatonic', 'diatonic', 'outside', None]
>>> estimate_key(["Am", "Dm", "E7", "Am"])
Key(tonic=9, minor=True)
```

### Functions

| [`chord_function`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.chord_function)(symbol, key)                        | `"tonic"`, `"diatonic"` or `"outside"` in `key`; None if `symbol` is not a chord.   |
|-----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------|
| [`estimate_key`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.estimate_key)(symbols)                              | The key that best explains a song's chords, in order; None if there are no chords.  |
| [`key_name`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.key_name)(key, \*[, flats])                         | `"G"`, `"Bb"`, `"F#m"`: the key spelled as its tonic chord.                         |
| [`parse_chord`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.parse_chord)(symbol)                                | `(root pitch class, quality)`, or None for what is not a chord.                     |
| [`transpose`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.transpose)(song, semitones)                         | A copy of `song` with every chord moved by `semitones`, spelled for the new key.    |
| [`transpose_chord`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.transpose_chord)(symbol, semitones, \*[, flats])    | `symbol` moved by `semitones`: root and bass move, the rest is kept as written.     |
| [`transpose_key_name`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.transpose_key_name)(name, semitones, \*[, flats])   | A key as a chart writes it, moved by `semitones`; None if it cannot be read.        |
| [`transposition_table`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.transposition_table)(symbols, semitones, \*[, key]) | The chords of a song moved by `semitones`, spelled for the new key.                 |
| [`uses_flats`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.uses_flats)(key)                                    | Whether chords in `key` are spelled with flats (Bb, Eb) rather than sharps.         |

### Classes

| [`Key`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.Key)(tonic[, minor])   | A key: its tonic as a pitch class (C = 0, C# = 1, .   |
|------------------------------------------------------------------------|-------------------------------------------------------|

### *class* songleaf.harmony.Key(tonic, minor=False)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A key: its tonic as a pitch class (C = 0, C# = 1, … B = 11), major or minor.

### songleaf.harmony.chord_function(symbol, key)

`"tonic"`, `"diatonic"` or `"outside"` in `key`; None if `symbol` is not a chord.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.harmony.estimate_key(symbols)

The key that best explains a song’s chords, in order; None if there are no chords.

Each chord scores for a key when it belongs to it, and more when it is its
tonic; a song that starts or ends on a key’s tonic chord scores extra for
that key. Ties go to the major key, and to the lower tonic.

* **Return type:**
  [`Key`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.Key) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.harmony.key_name(key, `*`, flats=None)

`"G"`, `"Bb"`, `"F#m"`: the key spelled as its tonic chord.

```pycon
>>> key_name(Key(10)), key_name(Key(6, minor=True)), key_name(Key(6, minor=True), flats=True)
('Bb', 'F#m', 'Gbm')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.harmony.parse_chord(symbol)

`(root pitch class, quality)`, or None for what is not a chord.

The quality is `"major"`, `"minor"`, `"diminished"`, or `"open"` (a
suspended or power chord, which has no third). A bass note is ignored. What
the chart parser would not read as a chord (`is_chord_token`) is not one.

```pycon
>>> parse_chord("F#m7"), parse_chord("Bbmaj7/D"), parse_chord("A7sus4"), parse_chord("Bm7b5")
((6, 'minor'), (10, 'major'), (9, 'open'), (11, 'diminished'))
>>> parse_chord("C-7"), parse_chord("Bridge")
((0, 'minor'), None)
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.harmony.transpose(song, semitones)

A copy of `song` with every chord moved by `semitones`, spelled for the new key.

The key written in the song’s metadata moves with the chords; one that cannot be read
([`transpose_key_name()`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.transpose_key_name)) is left out, since it no longer names the song’s key.

### songleaf.harmony.transpose_chord(symbol, semitones, `*`, flats=False)

`symbol` moved by `semitones`: root and bass move, the rest is kept as written.

`flats` spells moved notes with flats (choose it from the target key with
[`uses_flats()`](_autosummary/songleaf.harmony.html.md#songleaf.harmony.uses_flats)). What is not a chord comes back unchanged.

```pycon
>>> transpose_chord("G", 2), transpose_chord("F#m7", 1), transpose_chord("C/E", 3, flats=True)
('A', 'Gm7', 'Eb/G')
>>> transpose_chord("Bbmaj7", -1, flats=True), transpose_chord("N.C.", 4), transpose_chord("Am", 0)
('Amaj7', 'N.C.', 'Am')
>>> [transpose_chord(c, 2) for c in ("D7/9", "Bm5-/7", "C6/9", "C(4/9)", "(Em7)", "Am7/G)")]
['E7/9', 'C#m5-/7', 'D6/9', 'D(4/9)', '(F#m7)', 'Bm7/A)']
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.harmony.transpose_key_name(name, semitones, `*`, flats=None)

A key as a chart writes it, moved by `semitones`; None if it cannot be read.

Read are a tonic chord (`G`, `F#m`) and a note with its mode (`A minor`).
`flats` spells the new key with flats or sharps; by default as its signature does.

```pycon
>>> [transpose_key_name(name, 3) for name in ("G", "F#m", "A minor", "D dorian")]
['Bb', 'Am', 'C minor', 'F dorian']
>>> transpose_key_name("Sol", 3) is None
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.harmony.transposition_table(symbols, semitones, `*`, key=None)

The chords of a song moved by `semitones`, spelled for the new key.

`symbols` are the song’s chords in order (they give the key when `key` is
not given). Returns `{"semitones", "key", "chords"}`: the new key’s name
(`""` when there are no chords) and `{original: transposed}` over the
distinct chords, in order of first appearance.

```pycon
>>> transposition_table(["G", "D", "Em", "C", "G"], 3)
{'semitones': 3, 'key': 'Bb', 'chords': {'G': 'Bb', 'D': 'F', 'Em': 'Gm', 'C': 'Eb'}}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.harmony.uses_flats(key)

Whether chords in `key` are spelled with flats (Bb, Eb) rather than sharps.

```pycon
>>> uses_flats(Key(5)), uses_flats(Key(7)), uses_flats(Key(2, minor=True)), uses_flats(None)
(True, False, True, False)
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)


# _autosummary/songleaf.importers.html.md

# songleaf.importers

Turn pasted text into a [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song): a registry of format importers.

Each [`Importer`](_autosummary/songleaf.importers.html.md#songleaf.importers.Importer) is a strategy: `detect(text)` says whether the text is
in its format, `parse(text, meta=, provenance=)` builds the song. The registry
[`IMPORTERS`](_autosummary/songleaf.importers.html.md#songleaf.importers.IMPORTERS) is tried in order and the first match wins; the last one
(plain chords-over-lyrics) matches anything, so `import_text()` always
answers. A new format is a new [`Importer`](_autosummary/songleaf.importers.html.md#songleaf.importers.Importer) in the registry, or one passed
as `importers=`.

- `ultimate-guitar`: `[ch]G[/ch]` / `[tab]...[/tab]` markup, stripped to
  columns, then parsed as chords-over-lyrics (`[Verse 1]` headers become
  sections).
- `chordpro`: `{directive}` lines or `[G]` chords inline in the lyrics.
- `opensong`: lines prefixed `.` (chords), \`\` \`\` (lyrics), `;` (comment),
  `[V1]`-style section tags.
- `chords-over-lyrics`: the fallback.

songleaf never contacts the site the text came from.

```pycon
>>> import_song("[ch]G[/ch]    [ch]D[/ch]\nPaper boats drift").format
'ultimate-guitar'
```

### Module Attributes

| [`PASTE_PROVENANCE`](_autosummary/songleaf.importers.html.md#songleaf.importers.PASTE_PROVENANCE)   | Provenance recorded for every pasted song (`url` is added when known).   |
|---------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`KEY_HASH_CHARS`](_autosummary/songleaf.importers.html.md#songleaf.importers.KEY_HASH_CHARS)     | Characters of the text hashed into the `paste:<hash>` key.               |
| [`MAX_META_CHARS`](_autosummary/songleaf.importers.html.md#songleaf.importers.MAX_META_CHARS)     | Characters a given `key` or `capo` may have at most (`"F#m"`, `"2"`).    |
| [`MAX_PASTE_CHARS`](_autosummary/songleaf.importers.html.md#songleaf.importers.MAX_PASTE_CHARS)    | Pasted text longer than this is refused (a chord chart is a few KB).     |
| [`IMPORTERS`](_autosummary/songleaf.importers.html.md#songleaf.importers.IMPORTERS)          | Tried in order; the last one accepts anything.                           |

### Functions

| [`detect_format`](_autosummary/songleaf.importers.html.md#songleaf.importers.detect_format)(text, \*[, importers])             | The name of the first importer that recognises *text*.                        |
|---------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| `format_names`([importers])                                                                       |                                                                               |
| [`import_song`](_autosummary/songleaf.importers.html.md#songleaf.importers.import_song)(text, \*[, title, artist, url, ...]) | Parse pasted *text* with the first importer that recognises it (or *format*). |
| [`paste_key`](_autosummary/songleaf.importers.html.md#songleaf.importers.paste_key)(text)                                  | The store key of pasted *text*: `paste:<hash>` (the same text, the same key). |

### Classes

| [`Imported`](_autosummary/songleaf.importers.html.md#songleaf.importers.Imported)(key, format, song)   | A parsed paste: the song, its key and the format that read it.   |
|--------------------------------------------------------------------------------|------------------------------------------------------------------|
| [`Importer`](_autosummary/songleaf.importers.html.md#songleaf.importers.Importer)(name, detect, parse) | One text format: how to recognise it and how to read it.         |

### songleaf.importers.IMPORTERS *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Importer](_autosummary/songleaf.importers.html.md#songleaf.importers.Importer), ...]* *= (Importer(name='ultimate-guitar', detect=<function <lambda>>, parse=<function \_parse_ultimate_guitar>), Importer(name='chordpro', detect=<function \_is_chordpro>, parse=<function parse_chordpro>), Importer(name='opensong', detect=<function <lambda>>, parse=<function \_parse_opensong>), Importer(name='chords-over-lyrics', detect=<function <lambda>>, parse=<function parse_chords_over_lyrics>))*

Tried in order; the last one accepts anything.

### *class* songleaf.importers.Imported(key, format, song)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A parsed paste: the song, its key and the format that read it.

### *class* songleaf.importers.Importer(name, detect, parse)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One text format: how to recognise it and how to read it.

### songleaf.importers.KEY_HASH_CHARS *= 12*

Characters of the text hashed into the `paste:<hash>` key.

### songleaf.importers.MAX_META_CHARS *= 20*

Characters a given `key` or `capo` may have at most (`"F#m"`, `"2"`).

### songleaf.importers.MAX_PASTE_CHARS *= 200000*

Pasted text longer than this is refused (a chord chart is a few KB).

### songleaf.importers.PASTE_PROVENANCE *= {'license': 'personal', 'source': 'paste'}*

Provenance recorded for every pasted song (`url` is added when known).

### songleaf.importers.detect_format(text, \*, importers=(Importer(name='ultimate-guitar', detect=<function <lambda>>, parse=<function \_parse_ultimate_guitar>), Importer(name='chordpro', detect=<function \_is_chordpro>, parse=<function parse_chordpro>), Importer(name='opensong', detect=<function <lambda>>, parse=<function \_parse_opensong>), Importer(name='chords-over-lyrics', detect=<function <lambda>>, parse=<function parse_chords_over_lyrics>)))

The name of the first importer that recognises *text*.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.importers.import_song(text, \*, title='', artist='', url='', key='', capo='', format='', importers=(Importer(name='ultimate-guitar', detect=<function <lambda>>, parse=<function \_parse_ultimate_guitar>), Importer(name='chordpro', detect=<function \_is_chordpro>, parse=<function parse_chordpro>), Importer(name='opensong', detect=<function <lambda>>, parse=<function \_parse_opensong>), Importer(name='chords-over-lyrics', detect=<function <lambda>>, parse=<function parse_chords_over_lyrics>)))

Parse pasted *text* with the first importer that recognises it (or *format*).

`title`/`artist`/`key`/`capo` given here win over those in the text.
A `url` on ultimate-guitar.com is checked first (official and Pro pages are
refused, see [`songleaf.ultimate_guitar`](_autosummary/songleaf.ultimate_guitar.html.md#module-songleaf.ultimate_guitar)), keys the song `ug:<id>`
instead of `paste:<hash>`, and is noted as `provenance.site`.

* **Return type:**
  [`Imported`](_autosummary/songleaf.importers.html.md#songleaf.importers.Imported)

### songleaf.importers.paste_key(text)

The store key of pasted *text*: `paste:<hash>` (the same text, the same key).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/songleaf.kaggle_index.html.md

# songleaf.kaggle_index

A search index of the Kaggle corpus: the same songs and keys, without the corpus in memory.

[`KaggleChordsSource`](_autosummary/songleaf.sources.html.md#songleaf.sources.KaggleChordsSource) holds the whole corpus as a
DataFrame: about 1.1 GB per process, 1.6 GB once a lyrics search has run, and
every web worker holds its own copy. [`build_kaggle_index()`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.build_kaggle_index) writes it once
to one SQLite file beside the zip (`datasets/chords-and-lyrics/`): titles,
artists, popularity, each chart zlib-compressed, and an FTS5 table of the
charts’ words. [`KaggleChordsIndex`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.KaggleChordsIndex) reads that file. It keeps only the
titles, artists and popularity in memory (for fuzzy matching, a few tens of MB)
and answers lyrics searches and song lookups from disk.

Search results are the DataFrame source’s: the ranking code is shared, and only
where the data comes from differs. The one difference is how lyrics split into
words: FTS5’s tokenizer treats `_` as a separator and does not compose
decomposed accents, where the DataFrame source’s regular expression does the
opposite. Rebuilding the index while a server runs is safe: a process that
notices the file changed reloads it.

The file format, its writing and its raw reads belong to `sung.chords_index`
(stdlib only, so reading the index never imports pandas); this module adds where
songleaf keeps the file and the ranking shared with the DataFrame source.

```pycon
>>> import pandas as pd, tempfile, os
>>> corpus = pd.DataFrame({
...     "Unnamed: 0": [1, 2], "artist_name": ["The Band", "Other"],
...     "song_name": ["Paper Boats", "Quiet Road"], "lang": ["en", "en"],
...     "popularity": [3, 1], "chords&lyrics": ["G\nPaper boats drift", "C\nquiet road"],
... })
>>> path = os.path.join(tempfile.mkdtemp(), "index.sqlite")
>>> build_kaggle_index(path=path, loader=lambda: corpus)["songs"]
2
>>> [hit.key for hit in KaggleChordsIndex(path).search(lyrics="boats")]
['kaggle_chords:1']
```

### Module Attributes

| [`KAGGLE_INDEX_NAME`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.KAGGLE_INDEX_NAME)   | The index's file name, beside the corpus zip under `datasets/`.   |
|----------------------------------------------------------------------|-------------------------------------------------------------------|

### Functions

| [`build_kaggle_index`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.build_kaggle_index)(\*[, path, loader, batch_size])   | Write the index of the Kaggle corpus (`loader`: as for `KaggleChordsSource`).   |
|-------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`kaggle_index_path`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.kaggle_index_path)()                                  | Where the index is read from: beside the corpus zip under the data root.        |

### Classes

| [`KaggleChordsIndex`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.KaggleChordsIndex)([path, min_score])   | The Kaggle corpus read from its index ([`build_kaggle_index()`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.build_kaggle_index)).   |
|-----------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------|

### songleaf.kaggle_index.KAGGLE_INDEX_NAME *= 'chords-and-lyrics.sqlite'*

The index’s file name, beside the corpus zip under `datasets/`.

### *class* songleaf.kaggle_index.KaggleChordsIndex(path=None, `*`, min_score=70)

Bases: [`KaggleChordsSource`](_autosummary/songleaf.sources.html.md#songleaf.sources.KaggleChordsSource)

The Kaggle corpus read from its index ([`build_kaggle_index()`](_autosummary/songleaf.kaggle_index.html.md#songleaf.kaggle_index.build_kaggle_index)).

The same `name` and ids as `KaggleChordsSource`, so song keys and
stored songs carry over. Only the columns fuzzy matching needs are held in
memory; charts and lyrics matches come from the file.

#### get(song_id)

The song with this id, parsed into a `Song`.

#### search(query='', \*\*constraints)

Songs matching every given constraint, best first.

#### search_tiers(query, `*`, limit=10)

The songs whose title, artist or lyrics match `query`, by where they match.

`{"title": [...], "artist": [...], "lyrics": [...]}`, at most `limit` in each,
best first. A song is in the first kind it matches, even when it ranks below the
limit there, so a song is never shown as an artist match because more titles
matched.

Title and artist match word by word ([`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex)): the query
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

### songleaf.kaggle_index.build_kaggle_index(`*`, path=None, loader=None, batch_size=5000)

Write the index of the Kaggle corpus (`loader`: as for `KaggleChordsSource`).

Loading the corpus takes the memory the index exists to avoid, so run this
once, apart from any server (`songleaf build-index`). The index format and
its writing are `sung.chords_index`’s; this picks the corpus and the path.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.kaggle_index.kaggle_index_path()

Where the index is read from: beside the corpus zip under the data root.

When the datasets live on S3 (`songleaf.datasets`), this is the cached
download of the index (fetched on first use), a real file for SQLite.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/songleaf.library.html.md

# songleaf.library

The library’s lists: which stored songs are in which lists, shared by everyone using it.

The page calls them *lists*; the model and the stored file keep the name zodal-groups gives
them (groups), so this module and `groups.json` say “groups”.

The groups are a zodal-groups snapshot (`{"nodes": [...], "edges": [...]}`: songs and
groups are nodes, a membership is an edge from a group to a song or to another group). The
page edits them with zodal-groups and saves the whole snapshot; this module keeps it as one
JSON document under the data root (`library/groups.json`) with a revision number.

A save names the revision it was made from. If the document has moved on since (someone
else saved), the save is refused with [`RevisionConflict`](_autosummary/songleaf.library.html.md#songleaf.library.RevisionConflict), which carries the current
document, so no one’s change is silently overwritten.

```pycon
>>> import tempfile
>>> root = tempfile.mkdtemp()
>>> read_groups(root=root)
{'revision': 0, 'snapshot': {'nodes': [], 'edges': []}}
>>> snapshot = {"nodes": [{"id": "Family"}, {"id": "memory:1"}],
...             "edges": [{"id": "e1", "parent": "Family", "child": "memory:1",
...                        "kind": "contains"}]}
>>> save_groups(snapshot, revision=0, root=root)["revision"]
1
>>> drop_item("memory:1", root=root)["snapshot"]["edges"]
[]
```

### Module Attributes

| [`MAX_BYTES`](_autosummary/songleaf.library.html.md#songleaf.library.MAX_BYTES)   | thousands of songs fit many times over.   |
|--------------------------------------------------------------|-------------------------------------------|

### Functions

| [`checked_snapshot`](_autosummary/songleaf.library.html.md#songleaf.library.checked_snapshot)(snapshot)                       | `snapshot` if it has the shape of a zodal-groups snapshot, else `ValueError`.                    |
|---------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------|
| [`drop_item`](_autosummary/songleaf.library.html.md#songleaf.library.drop_item)(item, \*[, root])                      | Take `item` (a song key) out of every group; returns the document, saved if it changed.          |
| [`file_lock`](_autosummary/songleaf.library.html.md#songleaf.library.file_lock)(path)                                  | One writer of `path` at a time: threads of this process, and other processes where fcntl exists. |
| [`list_members`](_autosummary/songleaf.library.html.md#songleaf.library.list_members)(snapshot, list_id)                  | The songs in a list or in any list inside it, each once, in the order they were added.           |
| [`list_names`](_autosummary/songleaf.library.html.md#songleaf.library.list_names)(snapshot)                             | `{id: name}` of every list (group) in a snapshot: its nodes, and every edge's parent.            |
| [`lists_matching`](_autosummary/songleaf.library.html.md#songleaf.library.lists_matching)(query, snapshot)                  | The lists whose name the query names, best first: `[{"id", "name", "spans"}]`.                   |
| [`read_groups`](_autosummary/songleaf.library.html.md#songleaf.library.read_groups)(\*[, root])                          | `{"revision", "snapshot"}`: the current groups, revision 0 when there are none.                  |
| [`save_groups`](_autosummary/songleaf.library.html.md#songleaf.library.save_groups)(snapshot, \*, revision[, root, ...]) | Replace the groups with `snapshot`, made from `revision`; returns the new document.              |
| [`write_json_atomically`](_autosummary/songleaf.library.html.md#songleaf.library.write_json_atomically)(path, document)            | Write `document` to `path` so that readers see the old file or the new one, never half.          |

### Exceptions

| [`RevisionConflict`](_autosummary/songleaf.library.html.md#songleaf.library.RevisionConflict)(current)   | The groups changed since the revision a save was made from.   |
|------------------------------------------------------------------------------|---------------------------------------------------------------|

### songleaf.library.MAX_BYTES *= 2000000*

thousands of songs fit many times over.

* **Type:**
  The largest groups document accepted, in bytes

### *exception* songleaf.library.RevisionConflict(current)

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

The groups changed since the revision a save was made from.

### songleaf.library.checked_snapshot(snapshot)

`snapshot` if it has the shape of a zodal-groups snapshot, else `ValueError`.

The checks are zodal-groups’ own read-path rules (`parseSnapshot`: non-empty string
ids, unique node and edge ids, every edge with a parent, a child and a kind), plus no
self-loop and no cycle, so a page can always load what was saved. The profile’s other
rules are zodal-groups’, applied where the edit is made.

```pycon
>>> edge = {"id": "e", "parent": "a", "child": "a", "kind": "contains"}
>>> checked_snapshot({"nodes": [], "edges": [edge]})
Traceback (most recent call last):
...
ValueError: edges[0]: a group cannot contain itself ('a')
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.library.drop_item(item, `*`, root=None)

Take `item` (a song key) out of every group; returns the document, saved if it changed.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.library.file_lock(path)

One writer of `path` at a time: threads of this process, and other processes where fcntl exists.

### songleaf.library.list_members(snapshot, list_id)

The songs in a list or in any list inside it, each once, in the order they were added.

```pycon
>>> snap = {"nodes": [], "edges": [
...     {"id": "1", "parent": "Campfire", "child": "x:1", "kind": "contains"},
...     {"id": "2", "parent": "Campfire", "child": "Slow", "kind": "contains"},
...     {"id": "3", "parent": "Slow", "child": "x:2", "kind": "contains"},
...     {"id": "4", "parent": "Slow", "child": "x:1", "kind": "contains"}]}
>>> list_members(snap, "Campfire")
['x:1', 'x:2']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.library.list_names(snapshot)

`{id: name}` of every list (group) in a snapshot: its nodes, and every edge’s parent.

```pycon
>>> list_names({"nodes": [{"id": "a", "label": "Campfire"}],
...             "edges": [{"id": "e", "parent": "b", "child": "x:1", "kind": "contains"}]})
{'a': 'Campfire', 'b': 'b'}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.library.lists_matching(query, snapshot)

The lists whose name the query names, best first: `[{"id", "name", "spans"}]`.

A list matches when every word of the query starts a word of its name (`"camp"`
finds Campfire, `"to le"` finds To learn; a one-letter word must be a whole word), or
when the whole name, four letters or more, is the query give or take one typo (a
letter added, dropped, changed or two swapped). So a short name (`Fun`) is not found
by every query that holds it (`funeral`, `funk`). `spans` are the matched parts
of the name.

```pycon
>>> snap = {"nodes": [{"id": "Campfire"}, {"id": "To learn"}, {"id": "Fun"}], "edges": []}
>>> [m["id"] for m in lists_matching("camp", snap)]
['Campfire']
>>> [m["id"] for m in lists_matching("campfier", snap)], lists_matching("funk", snap)
(['Campfire'], [])
>>> lists_matching("t", snap)
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### songleaf.library.read_groups(`*`, root=None)

`{"revision", "snapshot"}`: the current groups, revision 0 when there are none.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.library.save_groups(snapshot, `*`, revision, root=None, keep_item=None)

Replace the groups with `snapshot`, made from `revision`; returns the new document.

`keep_item(id) -> bool`, when given, decides whether a member that is not a group (an
item: a song key) may stay; memberships of the others are dropped (a song deleted while
a page that still showed it was saving). Raises [`RevisionConflict`](_autosummary/songleaf.library.html.md#songleaf.library.RevisionConflict) when the
stored revision is not `revision`, and `ValueError` when `snapshot` is not a
snapshot or `revision` not a whole number.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.library.write_json_atomically(path, document)

Write `document` to `path` so that readers see the old file or the new one, never half.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)


# _autosummary/songleaf.match.html.md

# songleaf.match

Where a query matched: the words it shares with a field, as spans to highlight, and the lyric line.

Pure text functions, no corpus and no I/O. The search tags each hit with the field it
matched ([`MATCH_KINDS`](_autosummary/songleaf.match.html.md#songleaf.match.MATCH_KINDS)); these say *where* in that field, so the page can mark the
matched part without tokenizing anything itself.

Words are runs of letters and digits, compared case-insensitively; a query word marks a
word of the text that it starts (`"wond"` marks `"Wonderwall"`), so a partly typed
word is shown too. A fuzzy match with a typo marks nothing, which is honest: the words
are not there.

```pycon
>>> word_spans("Paper Boats", "paper")
[[0, 5]]
>>> lyric_snippet("G       D\nPaper boats drift down\nC\nthe silver stream", "silver stream")
{'text': 'the silver stream', 'spans': [[4, 10], [11, 17]]}
```

### Module Attributes

| [`MATCH_KINDS`](_autosummary/songleaf.match.html.md#songleaf.match.MATCH_KINDS)       | a song in a list whose name matches, then title, artist and lyrics.                                                                                                     |
|--------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`TYPO_MIN_LENGTH`](_autosummary/songleaf.match.html.md#songleaf.match.TYPO_MIN_LENGTH)   | A query word this long or longer also finds the words one edit away (a letter added, dropped, changed, or two swapped); from `TWO_TYPOS_MIN_LENGTH` letters, two edits. |
| [`PREFIX_MIN_LENGTH`](_autosummary/songleaf.match.html.md#songleaf.match.PREFIX_MIN_LENGTH) | A query word shorter than this finds only itself, not every word it starts ("a").                                                                                       |
| [`MAX_QUERY_WORDS`](_autosummary/songleaf.match.html.md#songleaf.match.MAX_QUERY_WORDS)   | a pasted verse stops here.                                                                                                                                              |

### Functions

| [`covers`](_autosummary/songleaf.match.html.md#songleaf.match.covers)(query, text)                     | Whether `text` holds the whole `query` word by word, as [`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex) matches.   |
|------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------|
| [`lyric_snippet`](_autosummary/songleaf.match.html.md#songleaf.match.lyric_snippet)(text, query, \*[, width]) | The line of `text` holding the most words of `query` (whole words), with their spans.                                         |
| [`query_words`](_autosummary/songleaf.match.html.md#songleaf.match.query_words)(query)                      | The distinct words of a query, lowercased, in order; `10,000` is the word `10000`.                                            |
| [`shared_words`](_autosummary/songleaf.match.html.md#songleaf.match.shared_words)(query, text)               | How many distinct words of `query` are words of `text`.                                                                       |
| [`word_spans`](_autosummary/songleaf.match.html.md#songleaf.match.word_spans)(text, query)                 | `[start, end]` of each word of `text` that a word of `query` starts, in order.                                                |

### Classes

| [`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex)(texts)   | Which of a list of texts (titles, say) hold which words, for matching a query word by word.   |
|---------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|

### songleaf.match.MATCH_KINDS *= ('list', 'title', 'artist', 'lyrics')*

a song in a list
whose name matches, then title, artist and lyrics. A song is reported once, in its first kind.

* **Type:**
  The kinds of match a search reports, in the order the page shows them

### songleaf.match.MAX_QUERY_WORDS *= 12*

a pasted verse stops here.

* **Type:**
  The words of a query that are matched against titles and artists

### songleaf.match.PREFIX_MIN_LENGTH *= 2*

A query word shorter than this finds only itself, not every word it starts (“a”).

### songleaf.match.TYPO_MIN_LENGTH *= 4*

A query word this long or longer also finds the words one edit away (a letter added,
dropped, changed, or two swapped); from `TWO_TYPOS_MIN_LENGTH` letters, two edits.

### *class* songleaf.match.WordIndex(texts)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Which of a list of texts (titles, say) hold which words, for matching a query word by word.

A text matches a query when the query is *inside* it (every query word is a word of the
text, or starts one: `"paper bo"` finds *Paper Boats*) or the text is inside the query
(every word of the text is a word of the query, two at least: `"paper boats band"`
finds *Paper Boats*). In the first direction, a query word of [`TYPO_MIN_LENGTH`](_autosummary/songleaf.match.html.md#songleaf.match.TYPO_MIN_LENGTH) letters or more
also matches the words it is a typo of; in the second, the text’s words must be there as
typed, or every short title would be a typo of some word of a long query. Unlike a fuzzy score over the whole string, a word is never matched by
a piece of another word, so *As* is not a match for `"oasis"`.

Memory: one sorted vocabulary, one array of row numbers per text word, and one word
count per text, a few MB for 135K titles.

```pycon
>>> titles = WordIndex(["Paper Boats", "Quiet Road", "Paper Moon", "As"])
>>> sorted(titles.matching("paper"))
[0, 2]
>>> sorted(titles.matching("paper boats by the band")), sorted(titles.matching("papr boats"))
([0], [0])
>>> sorted(WordIndex(["Scream"]).matching("silver stream"))  # one letter from "stream"
[]
>>> sorted(WordIndex(["Day", "The Day"]).matching("is gonna be the day"))  # one word is not enough
[1]
>>> sorted(titles.matching("oasis")), sorted(titles.matching("qui"))
([], [1])
```

#### matching(query)

The rows whose text holds the query, or is held by it, word by word.

* **Return type:**
  [`set`](https://docs.python.org/3/builtins/stdtypes.html#set)[[`int`](https://docs.python.org/3/builtins/functions.html#int)]

#### rows_with(word)

The rows holding `word` (a query word, lowercased), a word it starts, or one it is a typo of.

```pycon
>>> sorted(WordIndex(["Paper Boats", "Paperback", "Quiet"]).rows_with("paper"))
[0, 1]
```

* **Return type:**
  [`set`](https://docs.python.org/3/builtins/stdtypes.html#set)[[`int`](https://docs.python.org/3/builtins/functions.html#int)]

### songleaf.match.covers(query, text)

Whether `text` holds the whole `query` word by word, as [`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex) matches.

What says a search found *the* song a query names, not just a song sharing some of its
words (the web expansion goes online when no title and artist covers the query).

```pycon
>>> covers("wonderwal oasis", "Wonderwall Oasis"), covers("birds of a feather", "Birds Of A Feather The Band")
(True, True)
>>> covers("birds of a feather billie", "Birds Of A Feather The Band")
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.match.lyric_snippet(text, query, `*`, width=90)

The line of `text` holding the most words of `query` (whole words), with their spans.

Lyrics match on whole words (as the search does), so a span here is a whole word.
A line longer than `width` is cut around its first match, with `…` marking each
cut. `None` when no line holds any of the words.

```pycon
>>> lyric_snippet("la la\nno match here", "boats") is None
True
>>> long = "word " * 30 + "boats " + "word " * 30
>>> cut = lyric_snippet(long, "boats", width=30)
>>> cut["text"].startswith("…") and cut["text"].endswith("…"), len(cut["text"]) <= 32
(True, True)
>>> cut["text"][slice(*cut["spans"][0])]
'boats'
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.match.query_words(query)

The distinct words of a query, lowercased, in order; `10,000` is the word `10000`.

```pycon
>>> query_words("Paper  boats, PAPER!"), query_words("10,000 Hours")
(['paper', 'boats'], ['10000', 'hours'])
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.match.shared_words(query, text)

How many distinct words of `query` are words of `text`.

```pycon
>>> shared_words("10000 hours justin bieber", "10,000 Hours Justin Bieber")
4
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### songleaf.match.word_spans(text, query)

`[start, end]` of each word of `text` that a word of `query` starts, in order.

```pycon
>>> word_spans("Wonderwall (Remastered)", "wonder rem")
[[0, 10], [12, 22]]
>>> word_spans("Quiet Road", "road quiet")
[[0, 5], [6, 10]]
>>> word_spans("Quiet Road", "")
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`int`](https://docs.python.org/3/builtins/functions.html#int)]]


# _autosummary/songleaf.model.html.md

# songleaf.model

The linked-artifact model: a song is lyrics text plus standoff annotations.

A [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song) keeps its lyrics as one plain string and everything else as
[`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation) records anchored on character offsets into that string.
The text is never marked up, so any number of annotation layers can coexist
and be added later without touching the lyrics (the standoff design of
`lacing`, over characters instead of seconds).

Kinds used so far:

- `"section"`: spans the section’s lines, `body={"label": "Chorus"}`. A
  label-only section (a bare `[Chorus]` marker meaning “repeat the chorus”) is
  empty (`start == end`), sits on an empty line of its own, and has
  `"marker": True` in its body.
- `"chord"`: a point (`start == end`) on the first character of the
  syllable the chord lands on, `body={"symbol": "G/B", "timing": "at"}`.
  `timing` is `"at"` (the chord sounds with that syllable, the default) or
  `"before"` (it sounds ahead of it). Chords of a line with no lyrics (an
  intro, an instrumental bar) sit, in order, on an empty line of the text.
- `"score"`: a link to a score snippet for `[start, end)`,
  `body={"source": ..., "id": ..., "url": ..., "format": ...}`.
- `"time"`: a point at the start of a lyric line, when the recording reaches it,
  `body={"ms": 61230, "source": "lrc"}` ([`songleaf.timing`](_autosummary/songleaf.timing.html.md#module-songleaf.timing)). Only times, never
  the text they were aligned from.

`meta["media"]` holds the recording’s ids: `{"youtube": ..., "spotify": ...}`.

```pycon
>>> song = Song("Hello there", [chord(0, "C"), chord(6, "G")], meta={"title": "Hi"})
>>> [(a.start, a.body["symbol"]) for a in song.of_kind("chord")]
[(0, 'C'), (6, 'G')]
>>> Song.from_dict(song.to_dict()) == song
True
```

### Module Attributes

| [`CHORD_TIMINGS`](_autosummary/songleaf.model.html.md#songleaf.model.CHORD_TIMINGS)   | When a chord sounds, relative to the syllable it is anchored on.   |
|------------------------------------------------------------------|--------------------------------------------------------------------|

### Functions

| [`chord`](_autosummary/songleaf.model.html.md#songleaf.model.chord)(at, symbol, \*[, timing])                    | A chord landing on the syllable that starts at offset `at`.     |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------|
| [`score_link`](_autosummary/songleaf.model.html.md#songleaf.model.score_link)(start, end, \*, source, id[, url, ...]) | A link from `[start, end)` to a score snippet held by a source. |
| [`section`](_autosummary/songleaf.model.html.md#songleaf.model.section)(start, end, label)                         | A section (verse, chorus, ...) spanning `[start, end)`.         |

### Classes

| [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)(kind, start, end[, body])        | One annotation over `Song.text[start:end]`; a point when `start == end`.   |
|----------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`Line`](_autosummary/songleaf.model.html.md#songleaf.model.Line)(start, end, text)                      | One line of a song's text: `text == song.text[start:end]`.                 |
| [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)(text[, annotations, meta, provenance]) | Lyrics text plus annotations, metadata and provenance.                     |

### *class* songleaf.model.Annotation(kind, start, end, body=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One annotation over `Song.text[start:end]`; a point when `start == end`.

#### to_dict()

The JSON-ready form.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.model.CHORD_TIMINGS *= ('at', 'before')*

When a chord sounds, relative to the syllable it is anchored on.

### *class* songleaf.model.Line(start, end, text)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One line of a song’s text: `text == song.text[start:end]`.

### *class* songleaf.model.Song(text, annotations=list(), meta=dict(), provenance=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Lyrics text plus annotations, metadata and provenance.

* **Parameters:**
  * **text** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The lyrics, lines separated by `"\n"`.
  * **annotations** ([`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)]) – Standoff annotations over `text` (kept sorted by start).
  * **meta** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)) – Descriptive fields: `title`, `artist`, `capo`, `key`, …
  * **provenance** ([`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)) – Where the song came from: `source`, `id`, `url`, `license`.

#### *classmethod* from_dict(data)

The inverse of [`to_dict()`](_autosummary/songleaf.model.html.md#songleaf.model.Song.to_dict).

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### lines()

The lines of the text, with their offsets.

* **Return type:**
  [`Iterator`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Iterator)[[`Line`](_autosummary/songleaf.model.html.md#songleaf.model.Line)]

#### of_kind(kind)

The annotations of one kind, in text order.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)]

#### to_dict()

The JSON-ready form (what the store persists).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.model.chord(at, symbol, `*`, timing='at')

A chord landing on the syllable that starts at offset `at`.

* **Return type:**
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.model.score_link(start, end, `*`, source, id, url='', format='', notation='', rule='')

A link from `[start, end)` to a score snippet held by a source.

`notation` holds a short snippet inline (`format` says in what, such as
`"abc"`); `rule` names the rule that chose the stretch (`"chosen"`
when picked by hand). Both are left out of the body when empty.

* **Return type:**
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)

### songleaf.model.section(start, end, label)

A section (verse, chorus, …) spanning `[start, end)`.

* **Return type:**
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation)


# _autosummary/songleaf.online.html.md

# songleaf.online

Web expansion: find a song on chord and lyrics sites, extract it, keep it locally.

When the local search finds nothing by title or artist (or when asked), songleaf asks a
list of web *sites*. Each site is a strategy with one interface:

- `find(query, *, limit, fetch) -> list[Candidate]`: the site’s own search;
- `extract(candidate, *, fetch) -> Song`: one result, in songleaf’s own format.

[`expand()`](_autosummary/songleaf.online.html.md#songleaf.online.expand) ranks every site’s candidates against the query, extracts the best one
that passes [`is_usable()`](_autosummary/songleaf.online.html.md#songleaf.online.is_usable), and writes it to the song store (seam 2) as
`web:<site>:<id>`, with the page URL, site and licence in its provenance.
[`StoredWebSource`](_autosummary/songleaf.online.html.md#songleaf.online.StoredWebSource) (the `web` source among [`songleaf.sources.default_sources()`](_autosummary/songleaf.sources.html.md#songleaf.sources.default_sources))
searches those stored songs, so the next search for the same song is local and makes no
request.

The list of sites is configuration, not code. [`WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES) is the registry,
[`DEFAULT_WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.DEFAULT_WEB_SITES) the default list, `$SONGLEAF_WEB_SITES` (comma-separated
names) or `sites=` override it, and a new site is a new entry: a
[`ChartPageSite`](_autosummary/songleaf.online.html.md#songleaf.online.ChartPageSite) (a search URL and a result-link pattern) for most chord sites, or
any object with `name`, `license`, `chords`, `find` and `extract`. Why each
site is or is not in the default list is in `misc/docs/sources.md`.

Every request goes through `fetch` (`url -> text`). The default is
[`polite_fetch()`](_autosummary/songleaf.online.html.md#songleaf.online.polite_fetch): `scraped.acquire` on its plain urllib transport, robots.txt
enforced, one request per second per host at most, and a User-Agent that says what it
is (no browser disguise). It needs the `online` extra (`pip install songleaf[online]`).

Lyrics and charts are copyrighted: what this module fetches is kept in the reader’s own
data directory, for personal use, and never belongs in a repository.

```pycon
>>> site_names("lrclib, chordie")
['lrclib', 'chordie']
>>> web_key("lrclib", "123")
'web:lrclib:123'
```

### Module Attributes

| [`Fetch`](_autosummary/songleaf.online.html.md#songleaf.online.Fetch)                | how this module reaches the network (inject it to test or to cache).                                                                                                                                                                    |
|-----------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`WEB_MODE_ENVVAR`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_MODE_ENVVAR)      | The environment variable choosing the web mode (one of [`WEB_MODES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_MODES)).                                                                                                                     |
| [`WEB_SITES_ENVVAR`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES_ENVVAR)     | The environment variable listing the sites to ask, comma-separated (see [`WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES)).                                                                                                    |
| [`WEB_MODES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_MODES)            | every search; `off`: never.                                                                                                                                                                                                             |
| [`WEB_SOURCE`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SOURCE)           | their keys are `web:<site>:<id>`.                                                                                                                                                                                                       |
| [`USER_AGENT`](_autosummary/songleaf.online.html.md#songleaf.online.USER_AGENT)           | What every request says it is.                                                                                                                                                                                                          |
| [`MIN_INTERVAL_SECONDS`](_autosummary/songleaf.online.html.md#songleaf.online.MIN_INTERVAL_SECONDS) | Seconds between two requests to one host, at least (a site's Crawl-delay wins when longer).                                                                                                                                             |
| [`TIMEOUT_SECONDS`](_autosummary/songleaf.online.html.md#songleaf.online.TIMEOUT_SECONDS)      | Seconds before one request gives up.                                                                                                                                                                                                    |
| [`MAX_PAGE_CHARS`](_autosummary/songleaf.online.html.md#songleaf.online.MAX_PAGE_CHARS)       | Characters of a fetched page kept at most (a chart page is a few hundred KB).                                                                                                                                                           |
| [`MIN_CLOSENESS`](_autosummary/songleaf.online.html.md#songleaf.online.MIN_CLOSENESS)        | How close a candidate's title and artist must be to the query (0-1) to be considered.                                                                                                                                                   |
| [`CHORDS_BONUS`](_autosummary/songleaf.online.html.md#songleaf.online.CHORDS_BONUS)         | Added to a candidate's closeness when its site gives chords, not lyrics alone.                                                                                                                                                          |
| [`RESULTS_PER_SITE`](_autosummary/songleaf.online.html.md#songleaf.online.RESULTS_PER_SITE)     | all of them are ranked, so this is not the number kept.                                                                                                                                                                                 |
| [`MAX_EXTRACTIONS`](_autosummary/songleaf.online.html.md#songleaf.online.MAX_EXTRACTIONS)      | Candidates extracted at most before giving up on a query.                                                                                                                                                                               |
| [`MIN_LYRIC_LINES`](_autosummary/songleaf.online.html.md#songleaf.online.MIN_LYRIC_LINES)      | A usable song has at least this many lyric lines...                                                                                                                                                                                     |
| [`MIN_CHORDS`](_autosummary/songleaf.online.html.md#songleaf.online.MIN_CHORDS)           | ...and, from a site that gives chords, at least this many chords.                                                                                                                                                                       |
| [`URL_ID_CHARS`](_autosummary/songleaf.online.html.md#songleaf.online.URL_ID_CHARS)         | Characters of a candidate id hashed from its URL (sites with no id of their own).                                                                                                                                                       |
| [`LINK_ONLY`](_autosummary/songleaf.online.html.md#songleaf.online.LINK_ONLY)            | The licence of a search result whose chart songleaf may link to but not keep.                                                                                                                                                           |
| [`MAX_LABEL_CHARS`](_autosummary/songleaf.online.html.md#songleaf.online.MAX_LABEL_CHARS)      | Characters of a title-and-artist label kept at most (a page's <title> can be anything).                                                                                                                                                 |
| [`CHORDIE`](_autosummary/songleaf.online.html.md#songleaf.online.CHORDIE)              | a chord search engine.                                                                                                                                                                                                                  |
| [`QUERY_NOISE`](_autosummary/songleaf.online.html.md#songleaf.online.QUERY_NOISE)          | Words of a query that name neither a title nor an artist (`"X by Y chords"`).                                                                                                                                                           |
| [`ARTISTS_MAX_AGE`](_autosummary/songleaf.online.html.md#songleaf.online.ARTISTS_MAX_AGE)      | How long the list of AZChords artists is kept before it is fetched again (seconds).                                                                                                                                                     |
| [`AZCHORDS`](_autosummary/songleaf.online.html.md#songleaf.online.AZCHORDS)             | chords over lyrics in `<pre id="content">`.                                                                                                                                                                                             |
| [`WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES)            | Every site songleaf knows, by name.                                                                                                                                                                                                     |
| [`DEFAULT_WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.DEFAULT_WEB_SITES)    | those whose terms allow automated access.                                                                                                                                                                                               |
| [`SAME_WORD_RATIO`](_autosummary/songleaf.online.html.md#songleaf.online.SAME_WORD_RATIO)      | A word of the query and a word of a label are the same word from this fuzzy ratio (0-100), for words of [`songleaf.match.TYPO_MIN_LENGTH`](_autosummary/songleaf.match.html.md#songleaf.match.TYPO_MIN_LENGTH) letters or more. |
| [`KEPT_SOURCES`](_autosummary/songleaf.online.html.md#songleaf.online.KEPT_SOURCES)         | found on the web or imported by URL (`web:`), Ultimate Guitar charts (`ug:`), pasted songs (`paste:`).                                                                                                                                  |

### Functions

| [`canonical_url`](_autosummary/songleaf.online.html.md#songleaf.online.canonical_url)(url, site_url)                       | `url` as one spelling: https, the host as `site_url` spells it, no `#fragment`.                                                                                                     |
|-----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`chart_counts`](_autosummary/songleaf.online.html.md#songleaf.online.chart_counts)(song)                                 | `(lyric lines, chords)` of a song: what [`chart_text()`](_autosummary/songleaf.online.html.md#songleaf.online.chart_text) and [`is_usable()`](_autosummary/songleaf.online.html.md#songleaf.online.is_usable) weigh.       |
| [`chart_text`](_autosummary/songleaf.online.html.md#songleaf.online.chart_text)(page)                                   | The chord chart in a chord site's page: of its text blocks, the one that reads best.                                                                                                |
| [`closeness`](_autosummary/songleaf.online.html.md#songleaf.online.closeness)(query, candidate)                        | How well a candidate names the song the query asks for, 0-1, word by word.                                                                                                          |
| [`expand`](_autosummary/songleaf.online.html.md#songleaf.online.expand)(query, \*[, sites, fetch, store, ...])      | Find `query` on the web sites, keep the best usable result, and return it.                                                                                                          |
| [`find_online`](_autosummary/songleaf.online.html.md#songleaf.online.find_online)(query, \*[, sites, fetch, limit, ...]) | Every site's candidates for `query`, best first: `(score, candidate, site)`.                                                                                                        |
| [`import_url`](_autosummary/songleaf.online.html.md#songleaf.online.import_url)(url, \*[, sites, fetch, store, ...])    | Read the song page at `url` and keep it, like a song a search found.                                                                                                                |
| [`is_usable`](_autosummary/songleaf.online.html.md#songleaf.online.is_usable)(song, \*, chords[, ...])                 | Whether an extracted song is worth keeping: enough lyrics, and chords if promised.                                                                                                  |
| [`kept_keys`](_autosummary/songleaf.online.html.md#songleaf.online.kept_keys)(store, \*[, kinds])                      | The keys of `store` holding songs the reader brought in (see [`KEPT_SOURCES`](_autosummary/songleaf.online.html.md#songleaf.online.KEPT_SOURCES)).                                                        |
| [`label_of`](_autosummary/songleaf.online.html.md#songleaf.online.label_of)(site_name)                                | How a page names the site a kept song's provenance names (`""` for none).                                                                                                           |
| [`page_heading`](_autosummary/songleaf.online.html.md#songleaf.online.page_heading)(page)                                 | A song page's own label: its first `<h1>` (inner HTML), else [`page_title()`](_autosummary/songleaf.online.html.md#songleaf.online.page_title).                                                         |
| [`page_title`](_autosummary/songleaf.online.html.md#songleaf.online.page_title)(page)                                   | The song a page's `<title>` names (`title - artist`), without the site's words.                                                                                                     |
| [`polite_fetch`](_autosummary/songleaf.online.html.md#songleaf.online.polite_fetch)(url)                                  | The text at `url`: robots.txt obeyed, paced per host, honest User-Agent.                                                                                                            |
| [`site_for_url`](_autosummary/songleaf.online.html.md#songleaf.online.site_for_url)(url, \*[, sites])                     | The site that reads the page at `url`, and the page as a [`Candidate`](_autosummary/songleaf.online.html.md#songleaf.online.Candidate).                                                                |
| [`site_label`](_autosummary/songleaf.online.html.md#songleaf.online.site_label)(site)                                   | How a page names `site`: its `label` when it has one, else its name.                                                                                                                |
| [`site_names`](_autosummary/songleaf.online.html.md#songleaf.online.site_names)(spec)                                   | The site names in a comma-separated list (blanks dropped).                                                                                                                          |
| [`text_blocks`](_autosummary/songleaf.online.html.md#songleaf.online.text_blocks)(page)                                  | The preformatted text of a page (`<pre>` and `<textarea>` elements), unescaped.                                                                                                     |
| [`unavailable_reason`](_autosummary/songleaf.online.html.md#songleaf.online.unavailable_reason)()                               | Why this process cannot fetch with [`polite_fetch()`](_autosummary/songleaf.online.html.md#songleaf.online.polite_fetch) (no `online` extra), or `""`.                                                    |
| [`url_id`](_autosummary/songleaf.online.html.md#songleaf.online.url_id)(url)                                        | A short, stable id for a page with no id of its own (a hash of its URL).                                                                                                            |
| [`web_key`](_autosummary/songleaf.online.html.md#songleaf.online.web_key)(site, song_id)                             | The store key of a song found on `site`: `web:<site>:<id>`.                                                                                                                         |
| [`web_mode`](_autosummary/songleaf.online.html.md#songleaf.online.web_mode)([mode])                                   | The web mode: `mode`, else `$SONGLEAF_WEB_SEARCH`, else `DEFAULT_WEB_MODE`.                                                                                                         |
| [`web_sites`](_autosummary/songleaf.online.html.md#songleaf.online.web_sites)([sites, registry])                       | The sites to ask: `sites` (names, comma-separated or a list, or site objects), else `$SONGLEAF_WEB_SITES`, else [`DEFAULT_WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.DEFAULT_WEB_SITES). |

### Classes

| [`AzchordsSite`](_autosummary/songleaf.online.html.md#songleaf.online.AzchordsSite)(name, search_url, result_link)    | AZChords: it has no search of its own (its box is Google's), so it lists instead.                                 |
|-------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------|
| [`Candidate`](_autosummary/songleaf.online.html.md#songleaf.online.Candidate)(site, id, title[, artist, url, ...]) | One search result on a site: what `WebSite.extract()` turns into a song.                                          |
| [`ChartPageSite`](_autosummary/songleaf.online.html.md#songleaf.online.ChartPageSite)(name, search_url, result_link)   | A chord site with a search page and one chart per page: most of them.                                             |
| [`Found`](_autosummary/songleaf.online.html.md#songleaf.online.Found)(key, song, score, cached)                | The song [`expand()`](_autosummary/songleaf.online.html.md#songleaf.online.expand) kept: its key, the song, and how it was found. |
| [`LrclibSite`](_autosummary/songleaf.online.html.md#songleaf.online.LrclibSite)([name, license, chords, ...])       | LRCLIB (lrclib.net): an open lyrics API, made for automated clients.                                              |
| [`StoredWebSource`](_autosummary/songleaf.online.html.md#songleaf.online.StoredWebSource)([store, kinds])                | The songs the reader brought in and kept in the song store: searched locally.                                     |
| [`WebSite`](_autosummary/songleaf.online.html.md#songleaf.online.WebSite)(\*args, \*\*kwargs)                    | A site songleaf may search: its own search, and one result as a `Song`.                                           |

### Exceptions

| [`FetchFailed`](_autosummary/songleaf.online.html.md#songleaf.online.FetchFailed)       | A request did not return a page (an HTTP error, a block, a challenge).          |
|--------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`LinkOnly`](_autosummary/songleaf.online.html.md#songleaf.online.LinkOnly)          | A page whose chart may be opened but not kept (its host forbids stored copies). |
| [`OnlineUnavailable`](_autosummary/songleaf.online.html.md#songleaf.online.OnlineUnavailable) | The web expansion cannot run here (the `online` extra is not installed).        |

### songleaf.online.ARTISTS_MAX_AGE *= 2592000*

How long the list of AZChords artists is kept before it is fetched again (seconds).

### songleaf.online.AZCHORDS *= AzchordsSite(name='azchords', search_url='', result_link='', label_separator='\\\\s\*\\\\xa0+\\\\s\*| - ', license='personal', chords=True, page_path='^/[a-z0-9]/[a-z0-9]+-tabs-\\\\d+/[a-z0-9]+-tabs-\\\\d+\\\\.html$', home='https://www.azchords.com/', heading='title', label='AZChords', rehost_path='', link_only_hosts=(), sitemap_url='https://www.azchords.com/assets/sitemap/sitemap_azc_s.xml')*

chords over lyrics in `<pre id="content">`. Its robots.txt
allows song and artist pages; it publishes no terms beyond a footer limiting use to
“private study, scholarship, research”. It lists by artist (see [`AzchordsSite`](_autosummary/songleaf.online.html.md#songleaf.online.AzchordsSite))
and reads pages named by URL.

* **Type:**
  AZChords (azchords.com)

### *class* songleaf.online.AzchordsSite(name, search_url, result_link, label_separator='\\\\s\*\\\\xa0+\\\\s\*| - ', license='personal', chords=True, page_path='', home='', heading='h1', label='', rehost_path='', link_only_hosts=(), sitemap_url='')

Bases: [`ChartPageSite`](_autosummary/songleaf.online.html.md#songleaf.online.ChartPageSite)

AZChords: it has no search of its own (its box is Google’s), so it lists instead.

Its robots.txt allows the sitemap, the artist pages and the song pages, and bars
`/tabs/` and `*/chords/*`. `find()` therefore works from an *artist*: it
spells the query’s words as an artist’s slug in the sitemap (`neil sedaka` is
`sedakaneil`; the list is kept for [`ARTISTS_MAX_AGE`](_autosummary/songleaf.online.html.md#songleaf.online.ARTISTS_MAX_AGE)), fetches that artist’s
chords page, and lists its songs, keeping those whose title the other words name.
A query with no artist in it finds nothing: it does not guess.

* **Parameters:**
  **sitemap_url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Where the site lists its artist pages.

### songleaf.online.CHORDIE *= ChartPageSite(name='chordie', search_url='https://www.chordie.com/result.php?q={query}', result_link='<a[^>]+href="(?P<url>/(?:chord|song)\\\\.pere/[^"]+)"[^>]\*>(?P<label>.\*?)</a>', label_separator='\\\\s\*\\\\xa0+\\\\s\*', license='personal', chords=True, page_path='^/(?:chord|song)\\\\.pere/', home='', heading='h1', label='Chordie', rehost_path='^/(?:chord|song)\\\\.pere/(?:chordiearchive\\\\.chordie\\\\.com/chord\\\\.pere/)?(?P<host>[^/]+)/', link_only_hosts=('guitartabs.cc', 'guitaretab.com'))*

a chord search engine. Its robots.txt invites every robot and it
publishes no terms, but many of its pages re-host other sites’ charts (some of which
forbid stored copies), so it is not in the default list (see misc/docs/sources.md).

* **Type:**
  Chordie (chordie.com)

### songleaf.online.CHORDS_BONUS *= 0.1*

Added to a candidate’s closeness when its site gives chords, not lyrics alone.

### *class* songleaf.online.Candidate(site, id, title, artist='', url='', payload=dict(), license='', store_key='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One search result on a site: what `WebSite.extract()` turns into a song.

`payload` carries what the search already returned (an API that answers with the
lyrics, say), so extracting it needs no second request. `license` overrides the
site’s for this one result (a site that searches other hosts knows each one’s).
`store_key` overrides the `web:<site>:<id>` key (Ultimate Guitar keeps `ug:<id>`).

### *class* songleaf.online.ChartPageSite(name, search_url, result_link, label_separator='\\\\s\*\\\\xa0+\\\\s\*| - ', license='personal', chords=True, page_path='', home='', heading='h1', label='', rehost_path='', link_only_hosts=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A chord site with a search page and one chart per page: most of them.

* **Parameters:**
  * **name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Registry name, and the `<site>` of its keys.
  * **search_url** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The search page, `{query}` standing for the URL-quoted query.
    `""` for a site with no search of its own: it then only reads pages
    named by URL ([`candidate_for()`](_autosummary/songleaf.online.html.md#songleaf.online.ChartPageSite.candidate_for)), on the host of `home`.
  * **result_link** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – A regex over the search page with named groups `url` (the
    result’s href, relative or absolute) and `label` (the link’s inner HTML).
  * **label_separator** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Splits a label’s text into title and artist (title first).
  * **license** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The licence tag stored with every song from here.
  * **chords** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Whether its pages carry chords.
  * **page_path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – A regex over the path of one of its song pages: a URL on its host
    whose path matches can be imported ([`candidate_for()`](_autosummary/songleaf.online.html.md#songleaf.online.ChartPageSite.candidate_for)). `""`: none.
  * **home** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – The site’s root URL; its host is the site’s when `search_url` is `""`.
  * **heading** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Where a page named by URL says its title and artist: `"h1"` (its first
    heading, else its `<title>`) or `"title"` (its `<title>`, for a site whose
    first heading is a breadcrumb, artist first).
  * **label** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – How a page names the site (`""`: its name).
  * **rehost_path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – A regex over a page’s path with a named group `host`: the site a
    page re-hosts (Chordie’s `/chord.pere/<host>/...`). `""`: pages are its own.
  * **link_only_hosts** ([`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]) – Re-hosted sites whose terms forbid a kept copy. A page from one
    is a link, never a stored chart: its search result is marked
    [`LINK_ONLY`](_autosummary/songleaf.online.html.md#songleaf.online.LINK_ONLY) and `extract()` refuses it ([`LinkOnly`](_autosummary/songleaf.online.html.md#songleaf.online.LinkOnly)).

#### candidate_for(url)

The song page at `url`, when it is one of this site’s (else `None`).

The URL is made canonical first ([`canonical_url()`](_autosummary/songleaf.online.html.md#songleaf.online.canonical_url)), as the search’s results
are, so a song found by a search and the same page imported by URL (with or
without `www.`, a `#fragment`, capitals in the host) are one song. Title and
artist come from the page itself (`extract()`).

* **Return type:**
  [`Candidate`](_autosummary/songleaf.online.html.md#songleaf.online.Candidate) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

#### link_only(url)

Whether `url` is a page re-hosting a site that forbids kept copies.

```pycon
>>> chordie = ChartPageSite("c", "", "", rehost_path=r"^/chord\.pere/(?P<host>[^/]+)/",
...                         link_only_hosts=("copies.example",))
>>> chordie.link_only("https://c.example/chord.pere/www.copies.example/a.html")
True
>>> chordie.link_only("https://c.example/chord.pere/other.example/a.html")
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.online.DEFAULT_WEB_SITES *= ('lrclib', 'chordie')*

those whose terms allow automated access.

* **Type:**
  The sites asked when none are configured

### songleaf.online.Fetch

how this module reaches the network (inject it to test or to cache).

* **Type:**
  `url -> text`

alias of [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### *exception* songleaf.online.FetchFailed

Bases: [`RuntimeError`](https://docs.python.org/3/builtins/exceptions.html#RuntimeError)

A request did not return a page (an HTTP error, a block, a challenge).

### *class* songleaf.online.Found(key, song, score, cached)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The song [`expand()`](_autosummary/songleaf.online.html.md#songleaf.online.expand) kept: its key, the song, and how it was found.

#### hit()

The [`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit) a search reports for it.

### songleaf.online.KEPT_SOURCES *= ('web', 'ug', 'paste')*

found on the web
or imported by URL (`web:`), Ultimate Guitar charts (`ug:`), pasted songs (`paste:`).

* **Type:**
  The kinds of stored song the reader brought in, and local search finds

### songleaf.online.LINK_ONLY *= 'link-only'*

The licence of a search result whose chart songleaf may link to but not keep.

### *exception* songleaf.online.LinkOnly

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A page whose chart may be opened but not kept (its host forbids stored copies).

### *class* songleaf.online.LrclibSite(name='lrclib', license='personal', chords=False, base_url='https://lrclib.net', label='LRCLIB')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

LRCLIB (lrclib.net): an open lyrics API, made for automated clients. Lyrics, no chords.

One search request answers with the lyrics, so extracting a result costs nothing more.
Synced lyrics, when there are any, become `time` annotations (see
[`songleaf.timing.with_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_lrc)).

### songleaf.online.MAX_EXTRACTIONS *= 3*

Candidates extracted at most before giving up on a query.

### songleaf.online.MAX_LABEL_CHARS *= 200*

Characters of a title-and-artist label kept at most (a page’s <title> can be anything).

### songleaf.online.MAX_PAGE_CHARS *= 3000000*

Characters of a fetched page kept at most (a chart page is a few hundred KB).

### songleaf.online.MIN_CHORDS *= 4*

…and, from a site that gives chords, at least this many chords.

### songleaf.online.MIN_CLOSENESS *= 0.6*

How close a candidate’s title and artist must be to the query (0-1) to be considered.

### songleaf.online.MIN_INTERVAL_SECONDS *= 1.0*

Seconds between two requests to one host, at least (a site’s Crawl-delay wins when longer).

### songleaf.online.MIN_LYRIC_LINES *= 4*

A usable song has at least this many lyric lines…

### *exception* songleaf.online.OnlineUnavailable

Bases: [`RuntimeError`](https://docs.python.org/3/builtins/exceptions.html#RuntimeError)

The web expansion cannot run here (the `online` extra is not installed).

### songleaf.online.QUERY_NOISE *= frozenset({'by', 'chord', 'chords', 'lyrics', 'song', 'tab', 'tabs'})*

Words of a query that name neither a title nor an artist (`"X by Y chords"`).

### songleaf.online.RESULTS_PER_SITE *= 20*

all of them are ranked, so this is not the number kept.

* **Type:**
  Results asked of each site

### songleaf.online.SAME_WORD_RATIO *= 85*

A word of the query and a word of a label are the same word from this fuzzy ratio (0-100),
for words of [`songleaf.match.TYPO_MIN_LENGTH`](_autosummary/songleaf.match.html.md#songleaf.match.TYPO_MIN_LENGTH) letters or more.

### *class* songleaf.online.StoredWebSource(store=None, `*`, kinds=('web', 'ug', 'paste'))

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The songs the reader brought in and kept in the song store: searched locally.

A source like any other (`name` `"web"`, `search`, `search_tiers`, `get`):
it reads the store’s keys of the `kinds` the reader brought in (found on the web,
imported by URL, pasted), so a song kept by [`expand()`](_autosummary/songleaf.online.html.md#songleaf.online.expand), [`import_url()`](_autosummary/songleaf.online.html.md#songleaf.online.import_url) or a
paste is found again with no request. Each hit’s `source` is its key’s own prefix. Title and artist match word by word, as the corpus does
([`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex): the query inside the title and artist, or the
title and artist inside the query, typos forgiven); lyrics hold every word.

Each kept song is read when it is first seen and when it was written again since
([`song_stamp()`](_autosummary/songleaf.store.html.md#songleaf.store.song_stamp)): a search lists the store’s keys and reads only
the new and the changed ones (title, artist, words). A file that cannot be read is logged and
skipped, never fatal to a search.

* **Parameters:**
  * **store** ([`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – The song store (default: [`songleaf.store.song_store()`](_autosummary/songleaf.store.html.md#songleaf.store.song_store), resolved on
    each use, since the data root may move).
  * **kinds** ([`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)) – The key prefixes searched (default [`KEPT_SOURCES`](_autosummary/songleaf.online.html.md#songleaf.online.KEPT_SOURCES)). Corpus songs
    cached in the store are not among them: their own source finds them.

#### get(song_id)

The kept song `web:<song_id>`.

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### get_key(key)

The kept song of a whole key, of any of the `kinds` (`"paste:<id>"`).

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### search(query='', `*`, title='', artist='', lyrics='', limit=10)

The kept web songs matching every given constraint, the most query words first.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)

#### search_tiers(query, `*`, limit=10)

The kept web songs by where `query` matched (see [`songleaf.sources.search_tiers()`](_autosummary/songleaf.sources.html.md#songleaf.sources.search_tiers)).

One pass over the kept songs: a song whose title and artist hold the query (or
are held by it) is a title match when its title shares a word with the query,
else an artist match; otherwise a lyrics match when its lyrics hold every word.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.online.TIMEOUT_SECONDS *= 20.0*

Seconds before one request gives up.

### songleaf.online.URL_ID_CHARS *= 12*

Characters of a candidate id hashed from its URL (sites with no id of their own).

### songleaf.online.USER_AGENT *= 'songleaf (+https://github.com/thorwhalen/songleaf)'*

What every request says it is.

### songleaf.online.WEB_MODES *= ('fallback', 'always', 'off')*

every
search; `off`: never.

* **Type:**
  `fallback`
* **Type:**
  only when the local search has no title or artist match; `always`

### songleaf.online.WEB_MODE_ENVVAR *= 'SONGLEAF_WEB_SEARCH'*

The environment variable choosing the web mode (one of [`WEB_MODES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_MODES)).

### songleaf.online.WEB_SITES *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [WebSite](_autosummary/songleaf.online.html.md#songleaf.online.WebSite)]* *= {'azchords': AzchordsSite(name='azchords', search_url='', result_link='', label_separator='\\\\s\*\\\\xa0+\\\\s\*| - ', license='personal', chords=True, page_path='^/[a-z0-9]/[a-z0-9]+-tabs-\\\\d+/[a-z0-9]+-tabs-\\\\d+\\\\.html$', home='https://www.azchords.com/', heading='title', label='AZChords', rehost_path='', link_only_hosts=(), sitemap_url='https://www.azchords.com/assets/sitemap/sitemap_azc_s.xml'), 'chordie': ChartPageSite(name='chordie', search_url='https://www.chordie.com/result.php?q={query}', result_link='<a[^>]+href="(?P<url>/(?:chord|song)\\\\.pere/[^"]+)"[^>]\*>(?P<label>.\*?)</a>', label_separator='\\\\s\*\\\\xa0+\\\\s\*', license='personal', chords=True, page_path='^/(?:chord|song)\\\\.pere/', home='', heading='h1', label='Chordie', rehost_path='^/(?:chord|song)\\\\.pere/(?:chordiearchive\\\\.chordie\\\\.com/chord\\\\.pere/)?(?P<host>[^/]+)/', link_only_hosts=('guitartabs.cc', 'guitaretab.com')), 'lrclib': LrclibSite(name='lrclib', license='personal', chords=False, base_url='https://lrclib.net', label='LRCLIB'), 'ug': <songleaf.ultimate_guitar.UltimateGuitarURLSource object>}*

Every site songleaf knows, by name. A new site is a new entry. `ug` never searches:
it only reads a page the reader names, and only when `SONGLEAF_UG_URL=1` (songleaf#28).

### songleaf.online.WEB_SITES_ENVVAR *= 'SONGLEAF_WEB_SITES'*

The environment variable listing the sites to ask, comma-separated (see [`WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES)).

### songleaf.online.WEB_SOURCE *= 'web'*

their keys are `web:<site>:<id>`.

* **Type:**
  The source name of songs found on the web

### *class* songleaf.online.WebSite(\*args, \*\*kwargs)

Bases: [`Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol)

A site songleaf may search: its own search, and one result as a `Song`.

### songleaf.online.canonical_url(url, site_url)

`url` as one spelling: https, the host as `site_url` spells it, no `#fragment`.

```pycon
>>> canonical_url("https://WWW.Chords.example/a.html#top", "https://chords.example/s")
'https://chords.example/a.html'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.chart_counts(song)

`(lyric lines, chords)` of a song: what [`chart_text()`](_autosummary/songleaf.online.html.md#songleaf.online.chart_text) and [`is_usable()`](_autosummary/songleaf.online.html.md#songleaf.online.is_usable) weigh.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]

### songleaf.online.chart_text(page)

The chord chart in a chord site’s page: of its text blocks, the one that reads best.

Each `<pre>` / `<textarea>` is parsed as a song (the importers detect ChordPro,
Ultimate Guitar markup, OpenSong or chords over lyrics), and the block with the most
lyric lines and chords together wins; one with no lyrics never does. `""` when no
block holds a chart.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.closeness(query, candidate)

How well a candidate names the song the query asks for, 0-1, word by word.

The smaller of two shares: the query’s words found in the candidate’s title and
artist, and the title’s words found in the query. Both must be high: a candidate
whose title is one word of a long query (*Dream* for “silver morning dream river
song”) scores low, and so does a query that names only part of the title. A word
of four letters or more forgives a typo or an inflection (`rivers`/`river`).

```pycon
>>> c = Candidate("s", "1", "Birds of a Feather", "Billie Eilish")
>>> closeness("birds of a feather billie eilish", c), closeness("birds of a feather", c)
(1.0, 1.0)
>>> closeness("silver morning dream river song", Candidate("s", "2", "Dream", "Rivers"))
0.4
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### songleaf.online.expand(query, `*`, sites=None, fetch=None, store=None, max_extractions=3, \*\*find_kwargs)

Find `query` on the web sites, keep the best usable result, and return it.

Candidates are tried best first ([`find_online()`](_autosummary/songleaf.online.html.md#songleaf.online.find_online)); one already in `store` is
returned as it is, without a request. Otherwise it is extracted, judged
([`is_usable()`](_autosummary/songleaf.online.html.md#songleaf.online.is_usable)), given its provenance and stored under `web:<site>:<id>`.
At most `max_extractions` are extracted; `None` when none is usable.

* **Return type:**
  [`Found`](_autosummary/songleaf.online.html.md#songleaf.online.Found) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.online.find_online(query, `*`, sites=None, fetch=None, limit=20, min_closeness=0.6, chords_bonus=0.1)

Every site’s candidates for `query`, best first: `(score, candidate, site)`.

Each site is asked for `limit` results, in its own order, and all of them are
ranked here: a site’s first result is often not the cleanest one. Equal scores go
to the title and artist with fewer words, then to the sites’ order.

The score is the [`closeness()`](_autosummary/songleaf.online.html.md#songleaf.online.closeness) of the candidate, plus `chords_bonus` for a
site that gives chords; candidates below `min_closeness` are dropped, ties keep
the sites’ order. A site that fails (offline, robots.txt, a changed page) is logged
and skipped.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`Candidate`](_autosummary/songleaf.online.html.md#songleaf.online.Candidate), [`WebSite`](_autosummary/songleaf.online.html.md#songleaf.online.WebSite)]]

### songleaf.online.import_url(url, `*`, sites=None, fetch=None, store=None, refresh=False)

Read the song page at `url` and keep it, like a song a search found.

The site is found by [`site_for_url()`](_autosummary/songleaf.online.html.md#songleaf.online.site_for_url); the song is stored under its key
(`web:<site>:<id>`, or `ug:<id>` for Ultimate Guitar) with its provenance, and
from then on found by local search ([`StoredWebSource`](_autosummary/songleaf.online.html.md#songleaf.online.StoredWebSource)). A page already kept
is not fetched again unless `refresh`. `fetch` defaults to the site’s own
(`site.fetch`) or [`polite_fetch()`](_autosummary/songleaf.online.html.md#songleaf.online.polite_fetch). Raises `ValueError` for a page with
neither lyrics nor chords (no [`is_usable()`](_autosummary/songleaf.online.html.md#songleaf.online.is_usable) bar: the reader chose this page).

* **Return type:**
  [`Found`](_autosummary/songleaf.online.html.md#songleaf.online.Found)

### songleaf.online.is_usable(song, `*`, chords, min_lyric_lines=4, min_chords=4)

Whether an extracted song is worth keeping: enough lyrics, and chords if promised.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.online.kept_keys(store, `*`, kinds=('web', 'ug', 'paste'))

The keys of `store` holding songs the reader brought in (see [`KEPT_SOURCES`](_autosummary/songleaf.online.html.md#songleaf.online.KEPT_SOURCES)).

```pycon
>>> kept_keys({"web:lrclib:1": 0, "paste:ab": 0, "kaggle_chords:9": 0})
['web:lrclib:1', 'paste:ab']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.online.label_of(site_name)

How a page names the site a kept song’s provenance names (`""` for none).

A registry name, or the name a site writes in provenance (`site_name`: Ultimate
Guitar’s `ultimate-guitar`); an unknown name is shown as it is.

```pycon
>>> label_of("lrclib"), label_of("ultimate-guitar"), label_of("elsewhere"), label_of("")
('LRCLIB', 'Ultimate Guitar', 'elsewhere', '')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.page_heading(page)

A song page’s own label: its first `<h1>` (inner HTML), else [`page_title()`](_autosummary/songleaf.online.html.md#songleaf.online.page_title).

Chord sites title a song page as their search results label it (title, then
artist), so `ChartPageSite._title_and_artist()` splits either the same way.

```pycon
>>> page_heading("<title>x</title><h1>Paper Boats&nbsp;<a>Invented Band</a></h1>")
'Paper Boats&nbsp;<a>Invented Band</a>'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.page_title(page)

The song a page’s `<title>` names (`title - artist`), without the site’s words.

```pycon
>>> page_title("<title>Paper Boats - Invented Band chords | Some Site</title>")
'Paper Boats - Invented Band'
>>> page_title("<title>Paper Boats  Chords &ndash; Invented Band | Version #2</title>")
'Paper Boats - Invented Band'
>>> page_title("<title>Paper Boats Invented Band Chords and Lyrics for Guitar</title>")
'Paper Boats Invented Band'
>>> page_title("<title>Gentle Guitar Rain Chords - Invented Band | Version #1</title>")
'Gentle Guitar Rain - Invented Band'
```

The kind word that ends the song’s name is the first one followed only by \`\` - artist\`\`
or by the site’s own words: a “Guitar” inside the title does not cut it.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.polite_fetch(url)

The text at `url`: robots.txt obeyed, paced per host, honest User-Agent.

Raises [`OnlineUnavailable`](_autosummary/songleaf.online.html.md#songleaf.online.OnlineUnavailable) without the `online` extra, scraped’s
`RobotsDisallowed` when robots.txt forbids the URL, and [`FetchFailed`](_autosummary/songleaf.online.html.md#songleaf.online.FetchFailed) for a
response that is not a page.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.site_for_url(url, `*`, sites=None)

The site that reads the page at `url`, and the page as a [`Candidate`](_autosummary/songleaf.online.html.md#songleaf.online.Candidate).

Every site with a `candidate_for` is asked, in order (default: all of
[`WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES), whatever the search list says: naming a page is not a search).
No request is made. Raises `ValueError` when no site reads that URL, or when its
site refuses it (a URL that is not plain, an official Ultimate Guitar tab); whether
Ultimate Guitar fetching is on is checked when the page is read.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`WebSite`](_autosummary/songleaf.online.html.md#songleaf.online.WebSite), [`Candidate`](_autosummary/songleaf.online.html.md#songleaf.online.Candidate)]

### songleaf.online.site_label(site)

How a page names `site`: its `label` when it has one, else its name.

```pycon
>>> site_label(LrclibSite()), site_label(CHORDIE)
('LRCLIB', 'Chordie')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.site_names(spec)

The site names in a comma-separated list (blanks dropped).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.online.text_blocks(page)

The preformatted text of a page (`<pre>` and `<textarea>` elements), unescaped.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.online.unavailable_reason()

Why this process cannot fetch with [`polite_fetch()`](_autosummary/songleaf.online.html.md#songleaf.online.polite_fetch) (no `online` extra), or `""`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.url_id(url)

A short, stable id for a page with no id of its own (a hash of its URL).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.web_key(site, song_id)

The store key of a song found on `site`: `web:<site>:<id>`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.web_mode(mode='')

The web mode: `mode`, else `$SONGLEAF_WEB_SEARCH`, else `DEFAULT_WEB_MODE`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.online.web_sites(sites=None, \*, registry={'azchords': AzchordsSite(name='azchords', search_url='', result_link='', label_separator='\\\\s\*\\\\xa0+\\\\s\*| - ', license='personal', chords=True, page_path='^/[a-z0-9]/[a-z0-9]+-tabs-\\\\d+/[a-z0-9]+-tabs-\\\\d+\\\\.html$', home='https://www.azchords.com/', heading='title', label='AZChords', rehost_path='', link_only_hosts=(), sitemap_url='https://www.azchords.com/assets/sitemap/sitemap_azc_s.xml'), 'chordie': ChartPageSite(name = 'chordie', search_url='https://www.chordie.com/result.php?q={query}', result_link='<a[^>]+href="(?P<url>/(?:chord|song)\\\\.pere/[^"]+)"[^>]\*>(?P<label>.\*?)</a>', label_separator='\\\\s\*\\\\xa0+\\\\s\*', license='personal', chords=True, page_path='^/(?:chord|song)\\\\.pere/', home='', heading='h1', label='Chordie', rehost_path='^/(?:chord|song)\\\\.pere/(?:chordiearchive\\\\.chordie\\\\.com/chord\\\\.pere/)?(?P<host>[^/]+)/', link_only_hosts=('guitartabs.cc', 'guitaretab.com')), 'lrclib': LrclibSite(name = 'lrclib', license='personal', chords=False, base_url='https://lrclib.net', label='LRCLIB'), 'ug': <songleaf.ultimate_guitar.UltimateGuitarURLSource object>})

The sites to ask: `sites` (names, comma-separated or a list, or site objects),
else `$SONGLEAF_WEB_SITES`, else [`DEFAULT_WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.DEFAULT_WEB_SITES).

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)


# _autosummary/songleaf.packing.html.md

# songleaf.packing

Line packing: which consecutive lines of a paragraph share a row.

A *packer* takes the widths of consecutive units (lines, or the parts of a
wrapped line), the row `width` and the `separator` width, and returns the
rows as `(start, stop)` index ranges, in order. It never reorders units, and a
unit wider than the row gets a row of its own.

- [`pack_greedy()`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_greedy) puts as many units on each row as fit (the v1 packing).
- [`pack_lines()`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_lines) gives every unit a row of its own.
- [`pack_structured()`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_structured) finds the packing of least total cost: every row costs
  `row_cost`, and every break between rows costs what breaking the lyric there
  costs (`break_costs`, usually from [`line_break_costs()`](_autosummary/songleaf.packing.html.md#songleaf.packing.line_break_costs)): nothing
  between quatrains, little between couplets, a lot inside a rhyming pair or
  between a line and its repeat.

A five-line verse where three lines fit on a row: greedy packing leaves a
couplet split across rows, structured packing does not, on as many rows.

```pycon
>>> verse = ["one", "two", "three", "four", "five"]
>>> pack_greedy([2] * 5, width=6.5, separator=0.25)
[(0, 3), (3, 5)]
>>> pack_structured([2] * 5, width=6.5, separator=0.25, break_costs=line_break_costs(verse))
[(0, 2), (2, 5)]
>>> rhyme_key("Paper boats on a silver stream"), rhyme_key("a morning dream")
('eam', 'eam')
```

### Functions

| [`line_break_costs`](_autosummary/songleaf.packing.html.md#songleaf.packing.line_break_costs)(lines, \*[, ...])               | The cost of a row break after each line of a paragraph but the last.                          |
|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| [`pack_greedy`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_greedy)(widths, \*, width, separator[, ...]) | As many units on each row as fit.                                                             |
| [`pack_lines`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_lines)(widths, \*, width, separator[, ...])  | One unit to a row: a lyrics handout, where a line is never run on into the next.              |
| [`pack_structured`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_structured)(widths, \*, width, separator)    | The rows of least `row_cost * rows + sum(break_costs at the breaks)`.                         |
| [`rhyme_key`](_autosummary/songleaf.packing.html.md#songleaf.packing.rhyme_key)(line)                                  | The sound a line ends on, as letters: the last vowel group of its last word and what follows. |

### songleaf.packing.line_break_costs(lines, `*`, between_quatrains=0.0, between_couplets=0.3, inside_couplet=1.0, rhyme=1.0, repeat=0.5)

The cost of a row break after each line of a paragraph but the last.

Counting from the paragraph’s first line, a break after every fourth line
costs `between_quatrains`, after every other even line
`between_couplets`, and after an odd line `inside_couplet`. A break
right before or after a rhyming pair costs no more than
`between_couplets` (so a pickup line shifts the couplets), a break
between two lines that rhyme costs `rhyme` more, and one between a line
and its repeat `repeat` more.

```pycon
>>> line_break_costs(["a stream", "a dream", "go slow", "go low"])
[2.0, 0.3, 2.0]
>>> line_break_costs(["well", "a stream", "a dream", "go slow", "go slow"])
[0.3, 1.3, 0.3, 1.5]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

### songleaf.packing.pack_greedy(widths, `*`, width, separator, break_costs=())

As many units on each row as fit. `break_costs` is accepted and ignored.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]]

### songleaf.packing.pack_lines(widths, `*`, width, separator, break_costs=())

One unit to a row: a lyrics handout, where a line is never run on into the next.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]]

### songleaf.packing.pack_structured(widths, `*`, width, separator, break_costs=(), row_cost=2.0)

The rows of least `row_cost * rows + sum(break_costs at the breaks)`.

`break_costs[k]` is the cost of a break between unit `k` and `k + 1`
(missing entries cost nothing). With every break free this uses as few rows
as [`pack_greedy()`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_greedy), and ties go to the greedy packing.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]]

### songleaf.packing.rhyme_key(line)

The sound a line ends on, as letters: the last vowel group of its last word and what follows.

A silent final `e` is dropped first, so `love` and `above` share
`"ov"`. Accents are ignored, and a trailing note such as `(x2)` is skipped.

```pycon
>>> rhyme_key("sing it low (x2)"), rhyme_key("Coração"), rhyme_key("")
('ow', 'ao', '')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/songleaf.parse.html.md

# songleaf.parse

Parse chords-over-lyrics text into a [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song).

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

| [`is_chord_line`](_autosummary/songleaf.parse.html.md#songleaf.parse.is_chord_line)(line)                            | True if every token is a chord or chord-line filler, and at least one is a chord.   |
|-------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------|
| [`is_chord_token`](_autosummary/songleaf.parse.html.md#songleaf.parse.is_chord_token)(token)                          | True if `token` reads as a chord symbol (`G`, `F#m7b5`, `E7(#9)`, `C/G`).           |
| [`parse_chords_over_lyrics`](_autosummary/songleaf.parse.html.md#songleaf.parse.parse_chords_over_lyrics)(raw, \*[, meta, ...]) | Parse chords-over-lyrics text into a `Song`.                                        |

### Classes

| [`SongBuilder`](_autosummary/songleaf.parse.html.md#songleaf.parse.SongBuilder)()   | Builds a `Song` from a chart read line by line: its lines, chords and sections.   |
|------------------------------------------------------------------|-----------------------------------------------------------------------------------|

### *class* songleaf.parse.SongBuilder

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Builds a `Song` from a chart read line by line: its lines, chords and sections.

Shared by the parsers of both chart notations (this module and
[`songleaf.chordpro`](_autosummary/songleaf.chordpro.html.md#module-songleaf.chordpro)), which only decide what each line is. A section opened
with [`open_section()`](_autosummary/songleaf.parse.html.md#songleaf.parse.SongBuilder.open_section) starts at the next line added, and runs to
[`end_section()`](_autosummary/songleaf.parse.html.md#songleaf.parse.SongBuilder.end_section), to the next section, or to the end of the song. One with no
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
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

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
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)


# _autosummary/songleaf.render.html.md

# songleaf.render

Render a song onto one dense page, with the lyrics as large as will fit.

A [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) is one way of laying a song out: where the chords go
(`chords`), which lines share a row (`packing`), how many `columns`, and
whether sections, repeated lines and chord functions are `shading`-ed.
[`render_sheet()`](_autosummary/songleaf.render.html.md#songleaf.render.render_sheet) draws any layout, and [`render_dense_a4()`](_autosummary/songleaf.render.html.md#songleaf.render.render_dense_a4) is the v1
layout. A layout can be named by a spec that joins the options of
[`LAYOUT_OPTIONS`](_autosummary/songleaf.render.html.md#songleaf.render.LAYOUT_OPTIONS) with `+` ([`layout_named()`](_autosummary/songleaf.render.html.md#songleaf.render.layout_named)), and
[`make_renderer()`](_autosummary/songleaf.render.html.md#songleaf.render.make_renderer) turns a spec into the `(song, output) -> dict` function
that the `renderer=` seam of [`songleaf.tools.sheet()`](_autosummary/songleaf.tools.html.md#songleaf.tools.sheet) takes.

Every layout finds the largest lyric font size at which the whole song fits on
one page ([`fit_font_size()`](_autosummary/songleaf.render.html.md#songleaf.render.fit_font_size)), then draws it:

- consecutive lines of a paragraph share a row, separated by a light `/`: as
  many as fit (`packing="greedy"`), or breaking where the lyrics break
  (`"structured"`: between couplets and quatrains, not inside a rhyming pair
  or a repeat; see [`songleaf.packing`](_autosummary/songleaf.packing.html.md#module-songleaf.packing)). A blank line or a new section
  starts a new row, and a line too long for its column wraps at a space (inside
  a word only when a single word is wider than the column);
- `chords="over"`: chords ride on their lyric row, smaller and in a lighter
  colour, overlapping the letters instead of taking a line of their own. A chord
  starts over the syllable it lands on, and a `timing="before"` chord ends
  there. `DenseStyle.chord_rise` sets how deep they overlap: the tops of the
  letters by default, the words themselves with the `overlap` option;
- `chords="inline"`: chords sit in the lyric line itself, in a lighter colour,
  right before the syllable they land on. A chord that sounds before its
  syllable is preceded by a small marker (`DenseStyle.before_marker`);
- `columns=2`: the rows flow down two columns, under a full-width heading;
- `shading`: chorus-like sections get a light warm band and pre-chorus or
  bridge sections a light cool one, lines sung earlier in the song are set in
  dark grey, and chords are coloured by their function in the key estimated
  from the chords ([`songleaf.harmony`](_autosummary/songleaf.harmony.html.md#module-songleaf.harmony)): the tonic darker, the key’s other
  chords in the usual blue, chords outside the key in a warm accent;
- `keep_stanzas` and `balance`: a stanza moves whole to the next column, and the columns
  of a one-page sheet end at about the same height; with `packing="lines"` (a line to a
  row) and `shading` they are the `handout` preset, a lyrics-only sheet (songleaf#76);
- section labels are small grey prefixes (`V1`, `Ch`) on a section’s first row;
- only a song that cannot fit at `min_font_size` spills onto more pages.

Text is set in DejaVu Sans, a TrueType font bundled in `songleaf/data/fonts`
(Bitstream Vera licence, which allows embedding and redistribution; the licence
text is beside the files) and embedded in each PDF. It covers Latin Extended
(Turkish ş ğ ı), Greek, Cyrillic and more, where reportlab’s built-in Helvetica
stops at its single-byte cp1252 encoding (songleaf#9). If a bundled file cannot
be loaded, the matching Helvetica is used instead, with a warning. Emoji are
not covered by either.

```pycon
>>> short_label("Verse 1"), short_label("Pre-Chorus"), short_label("Coda")
('V1', 'Pre', 'Coda')
>>> layout = layout_named("inline+two-column")
>>> layout.chords, layout.columns, layout.packing
('inline', 2, 'greedy')
```

### Module Attributes

| [`DFLT_MARGIN`](_autosummary/songleaf.render.html.md#songleaf.render.DFLT_MARGIN)      | Page margin in points (5 mm), about the least a printer leaves blank anyway.                                                                                                              |
|-------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`FONTS_DIR`](_autosummary/songleaf.render.html.md#songleaf.render.FONTS_DIR)        | Where the bundled TrueType fonts live (with their licence).                                                                                                                               |
| [`BUNDLED_FONTS`](_autosummary/songleaf.render.html.md#songleaf.render.BUNDLED_FONTS)    | name -> (file in [`FONTS_DIR`](_autosummary/songleaf.render.html.md#songleaf.render.FONTS_DIR), standard font used when that file cannot be loaded).                                                         |
| [`CHORD_PLACEMENTS`](_autosummary/songleaf.render.html.md#songleaf.render.CHORD_PLACEMENTS) | The chord placements a [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) can name.                                                                                             |
| [`PACKERS`](_autosummary/songleaf.render.html.md#songleaf.render.PACKERS)          | The line packers a [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) can name (see [`songleaf.packing`](_autosummary/songleaf.packing.html.md#module-songleaf.packing)). |
| [`LAYOUT_OPTIONS`](_autosummary/songleaf.render.html.md#songleaf.render.LAYOUT_OPTIONS)   | What each option of a layout spec changes, from the v1 layout (`dense`).                                                                                                                  |
| [`LAYOUT_PRESETS`](_autosummary/songleaf.render.html.md#songleaf.render.LAYOUT_PRESETS)   | `"handout"` is a lyrics-only sheet (songleaf#76).                                                                                                                                         |

### Functions

| [`chords_only`](_autosummary/songleaf.render.html.md#songleaf.render.chords_only)(song)                                 | `song` with its lyrics replaced by its chord symbols, one line of symbols per chord line.                                               |
|----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| [`fit_font_size`](_autosummary/songleaf.render.html.md#songleaf.render.fit_font_size)(song, \*[, page_size, margin, ...]) | The largest lyric font size at which `song` fits one page in `layout` (default: v1's).                                                  |
| [`layout_named`](_autosummary/songleaf.render.html.md#songleaf.render.layout_named)(spec, \*[, style])                   | The layout of a spec: options of [`LAYOUT_OPTIONS`](_autosummary/songleaf.render.html.md#songleaf.render.LAYOUT_OPTIONS) joined by `+` (`"inline+two-column"`). |
| [`layout_spec`](_autosummary/songleaf.render.html.md#songleaf.render.layout_spec)(spec)                                 | The one spelling of a layout spec, for names: `"Dense"` -> `"dense"`.                                                                   |
| [`make_renderer`](_autosummary/songleaf.render.html.md#songleaf.render.make_renderer)([layout])                           | A `(song, output) -> dict` renderer for `layout`, the shape `sheet`'s `renderer=` takes.                                                |
| [`on_paper`](_autosummary/songleaf.render.html.md#songleaf.render.on_paper)(color[, alpha, paper])                   | `color` at opacity `alpha` over `paper`, as one opaque colour: what ink at that opacity shows.                                          |
| [`render_dense_a4`](_autosummary/songleaf.render.html.md#songleaf.render.render_dense_a4)(song, output, \*[, ...])          | Render `song` in the v1 layout as a PDF to `output` (a path or a binary file object).                                                   |
| [`render_sheet`](_autosummary/songleaf.render.html.md#songleaf.render.render_sheet)(song, output, \*[, layout, ...])     | Render `song` in `layout` (a [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) or a spec) as a PDF to `output`.              |
| [`section_family`](_autosummary/songleaf.render.html.md#songleaf.render.section_family)(label)                             | `"chorus"` for a chorus or refrain, `"bridge"` for a pre-chorus or bridge, else `""`.                                                   |
| [`short_label`](_autosummary/songleaf.render.html.md#songleaf.render.short_label)(label)                                | A compact section label: `"Verse 1"` -> `"V1"`, `"Chorus x2"` -> `"Ch x2"`.                                                             |
| [`usable_font`](_autosummary/songleaf.render.html.md#songleaf.render.usable_font)(name)                                 | The reportlab font name to set `name` in, registering a bundled TTF once.                                                               |

### Classes

| [`ChordPlacement`](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement)(\*args, \*\*kwargs)           | Where a piece's chords go relative to its lyrics: the strategy behind `SheetLayout.chords`.   |
|-----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| [`DenseStyle`](_autosummary/songleaf.render.html.md#songleaf.render.DenseStyle)([lyric_font, chord_font, ...])    | Typography of the dense layouts.                                                              |
| [`InlineChords`](_autosummary/songleaf.render.html.md#songleaf.render.InlineChords)(\*[, snap_to_syllables])        | Chords in the lyric line, right before their syllable; a chord-only line is a row of chords.  |
| [`OverChords`](_autosummary/songleaf.render.html.md#songleaf.render.OverChords)()                                 | Chords above their syllables, smaller and lighter, overlapping the lyric row by `chord_rise`. |
| [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout)([chords, packing, columns, ...]) | One way to lay a song out on a page.                                                          |

### songleaf.render.BUNDLED_FONTS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]]* *= {'DejaVuSans': ('DejaVuSans.ttf', 'Helvetica'), 'DejaVuSans-Bold': ('DejaVuSans-Bold.ttf', 'Helvetica-Bold')}*

name -> (file in [`FONTS_DIR`](_autosummary/songleaf.render.html.md#songleaf.render.FONTS_DIR), standard font used
when that file cannot be loaded). Any other name is passed to reportlab as is:
one of its standard fonts, or a TTF the caller registered with `pdfmetrics`.

* **Type:**
  Fonts songleaf ships

### songleaf.render.CHORD_PLACEMENTS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [ChordPlacement](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement)]* *= {'inline': InlineChords(snap_to_syllables=True), 'over': OverChords()}*

The chord placements a [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) can name.

### *class* songleaf.render.ChordPlacement(\*args, \*\*kwargs)

Bases: [`Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol)

Where a piece’s chords go relative to its lyrics: the strategy behind `SheetLayout.chords`.

#### extent(piece, size, style)

The width the piece takes, chords included (its label excluded).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### fitting_length(piece, available, size, style)

How many leading characters of the piece’s text fit in `available`.

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

#### items(piece, x, size, style, paint)

What to draw for the piece, starting at `x`.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[`_Item`]

### songleaf.render.DFLT_MARGIN *= 14.0*

Page margin in points (5 mm), about the least a printer leaves blank anyway.

### *class* songleaf.render.DenseStyle(lyric_font='DejaVuSans', chord_font='DejaVuSans-Bold', label_font='DejaVuSans-Bold', title_font='DejaVuSans-Bold', lyric_color='#000000', chord_color='#3b73c4', label_color='#8c8c8c', separator_color='#a6a6a6', title_color='#595959', chord_scale=0.62, label_scale=0.5, title_scale=0.6, chord_rise=0.56, chord_halo='', chord_halo_width=0.16, ascent=0.72, descent=0.21, row_gap=0.06, paragraph_gap=0.3, separator=' / ', chord_gap=0.3, bare_chord_gap=0.9, label_gap=0.4, inline_chord_scale=0.7, inline_chord_rise=0.2, inline_chord_pad=0.15, before_marker='‹', column_gap=0.8, column_rule_color='#d9d9d9', chorus_shade='#f3efe4', bridge_shade='#e8eef6', band_pad=0.12, repeat_color='#4d4d4d', tonic_chord_color='#1c4a91', outside_chord_color='#c0602a', staff_space=0.4, snippet_color='#333333')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Typography of the dense layouts. Lengths are fractions of the lyric font size.

### songleaf.render.FONTS_DIR *= PosixPath('/home/runner/work/songleaf/songleaf/songleaf/data/fonts')*

Where the bundled TrueType fonts live (with their licence).

### *class* songleaf.render.InlineChords(`*`, snap_to_syllables=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Chords in the lyric line, right before their syllable; a chord-only line is a row of chords.

* **Parameters:**
  **snap_to_syllables** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Show a chord that lands inside a word at the word’s
  or the syllable’s start (see `_syllable_start()`); the song’s
  annotations are not changed.

### songleaf.render.LAYOUT_OPTIONS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)]* *= {'chords-only': {'lyrics': False}, 'dense': {}, 'guitar': {'diagrams': 'guitar'}, 'inline': {'chords': 'inline'}, 'lines': {'packing': 'lines'}, 'overlap': {'chords': 'over', 'style': {'chord_halo': '#ffffff', 'chord_rise': 0.42}}, 'packed': {'packing': 'structured'}, 'piano': {'diagrams': 'piano'}, 'score': {'score': True}, 'shaded': {'shading': True}, 'stanzas': {'balance': True, 'keep_stanzas': True}, 'two-column': {'columns': 2}}*

What each option of a layout spec changes, from the v1 layout (`dense`).

### songleaf.render.LAYOUT_PRESETS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= {'handout': 'lines+two-column+stanzas+shaded'}*

`"handout"` is a lyrics-only sheet (songleaf#76).

* **Type:**
  Named bundles of options

### *class* songleaf.render.OverChords

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Chords above their syllables, smaller and lighter, overlapping the lyric row by `chord_rise`.

### songleaf.render.PACKERS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)]* *= {'greedy': <function pack_greedy>, 'lines': <function pack_lines>, 'structured': <function pack_structured>}*

The line packers a [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) can name (see [`songleaf.packing`](_autosummary/songleaf.packing.html.md#module-songleaf.packing)).

### *class* songleaf.render.SheetLayout(chords='over', packing='greedy', columns=1, keep_stanzas=False, balance=False, shading=False, diagrams=None, style=DenseStyle(), score=False, lyrics=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One way to lay a song out on a page.

* **Parameters:**
  * **chords** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`ChordPlacement`](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement)) – Where chords go: `"over"` (overlapping the lyric row) or
    `"inline"` (in the line, before their syllable), or any
    [`ChordPlacement`](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement).
  * **packing** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)) – Which lines share a row: `"greedy"` or `"structured"`, or
    any packer with the signature of [`songleaf.packing.pack_greedy()`](_autosummary/songleaf.packing.html.md#songleaf.packing.pack_greedy).
  * **columns** ([`int`](https://docs.python.org/3/builtins/functions.html#int)) – Columns per page.
  * **keep_stanzas** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – A stanza moves whole to the next column rather than split between
    two (unless it is longer than a column).
  * **balance** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – The columns of a one-page sheet are as short as they can be, so
    they end at about the same height instead of the first one filling up.
  * **shading** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Shade sections, repeated lines and chord functions.
  * **diagrams** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – `"piano"` or `"guitar"` draws the song’s chords as a strip
    of diagrams at the foot of the first page ([`songleaf.diagrams`](_autosummary/songleaf.diagrams.html.md#module-songleaf.diagrams));
    the lyrics shrink to make room. `None`: no diagrams.
  * **lyrics** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – `False` draws a chords-only sheet ([`chords_only()`](_autosummary/songleaf.render.html.md#songleaf.render.chords_only)): per section,
    its generic label and its chord symbols, no lyric text (songleaf#68).
  * **score** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – Draw the song’s score snippet, if its provider has one, above
    the line it belongs to ([`songleaf.snippets`](_autosummary/songleaf.snippets.html.md#module-songleaf.snippets)); the lyrics shrink
    to make room.
  * **style** ([`DenseStyle`](_autosummary/songleaf.render.html.md#songleaf.render.DenseStyle)) – Typography and colours.

#### *property* packer *: [Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)*

The line packer.

#### *property* placement *: [ChordPlacement](_autosummary/songleaf.render.html.md#songleaf.render.ChordPlacement)*

The chord placement strategy.

### songleaf.render.chords_only(song)

`song` with its lyrics replaced by its chord symbols, one line of symbols per chord line.

Sections keep their structure-word labels (`Verse 1`, `Chorus`); any other marker
becomes `Part n`, and a song with no markers numbers its paragraphs `Part n`, so
no lyric text survives. Lines with no chords are dropped. Title, key, capo and
provenance are kept; the chords are no longer annotations, they *are* the text.

```pycon
>>> from songleaf.parse import parse_chords_over_lyrics
>>> song = parse_chords_over_lyrics("[Verse]\nC   G\nla la la\n\n[Chorus]\nAm  F\nna na")
>>> chords_only(song).text
'C G\n\nAm F'
```

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.render.fit_font_size(song, `*`, page_size='A4', margin=14.0, style=None, layout=None, min_font_size=6.0, max_font_size=72.0, precision=0.05, snippets=None)

The largest lyric font size at which `song` fits one page in `layout` (default: v1’s).

`style`, if given, replaces the layout’s style. Returns `min_font_size`
if even that does not fit (the song then needs more pages). `snippets`
is the score-snippet provider of a `score` layout (default
[`songleaf.snippets.default_provider()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider)’s).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### songleaf.render.layout_named(spec, `*`, style=None)

The layout of a spec: options of [`LAYOUT_OPTIONS`](_autosummary/songleaf.render.html.md#songleaf.render.LAYOUT_OPTIONS) joined by `+` (`"inline+two-column"`).

Options apply in order, over the v1 layout and `style` (default
[`DenseStyle`](_autosummary/songleaf.render.html.md#songleaf.render.DenseStyle)).

* **Return type:**
  [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout)

### songleaf.render.layout_spec(spec)

The one spelling of a layout spec, for names: `"Dense"` -> `"dense"`.

```pycon
>>> layout_spec("2col + INLINE"), layout_spec("dense+"), layout_spec("inline+2col+inline")
('two-column+inline', 'dense', 'two-column+inline')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.render.make_renderer(layout='dense', \*\*render_options)

A `(song, output) -> dict` renderer for `layout`, the shape `sheet`’s `renderer=` takes.

`render_options` are passed to [`render_sheet()`](_autosummary/songleaf.render.html.md#songleaf.render.render_sheet) (`page_size`,
`margin`, …). A bad spec fails here, not at render time.

```pycon
>>> make_renderer("packed+shaded").keywords["layout"].packing
'structured'
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)

### songleaf.render.on_paper(color, alpha=1.0, `*`, paper='#ffffff')

`color` at opacity `alpha` over `paper`, as one opaque colour: what ink at that opacity shows.

```pycon
>>> on_paper("#000000", 0.5), on_paper("#3b73c4"), on_paper("#ff0000", 0)
('#808080', '#3b73c4', '#ffffff')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.render.render_dense_a4(song, output, `*`, page_size='A4', margin=14.0, style=None, min_font_size=6.0, max_font_size=72.0)

Render `song` in the v1 layout as a PDF to `output` (a path or a binary file object).

The same as [`render_sheet()`](_autosummary/songleaf.render.html.md#songleaf.render.render_sheet) with `layout="dense"`. Returns
`{"path", "font_size", "pages", "rows"}`; `path` is `None` when
`output` is a file object.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.render.render_sheet(song, output, `*`, layout='dense', page_size='A4', margin=14.0, min_font_size=6.0, max_font_size=72.0, scale=1.0, snippets=None)

Render `song` in `layout` (a [`SheetLayout`](_autosummary/songleaf.render.html.md#songleaf.render.SheetLayout) or a spec) as a PDF to `output`.

The lyric font size is the largest that fits the song on one page, times
`scale`: `1` fills the page, `0.8` leaves room, `1.2` is larger type
that runs onto a second page. It never goes past `max_font_size`.

`snippets` provides a `score` layout’s snippet: `song -> ScoreSnippet | None`
(default [`songleaf.snippets.default_provider()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider)’s).

`output` is a path or a binary file object. Returns
`{"path", "font_size", "pages", "rows"}`; `path` is `None` when
`output` is a file object.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.render.section_family(label)

`"chorus"` for a chorus or refrain, `"bridge"` for a pre-chorus or bridge, else `""`.

```pycon
>>> section_family("Pre-Chorus"), section_family("Refrão 2"), section_family("Verse")
('bridge', 'chorus', '')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.render.short_label(label)

A compact section label: `"Verse 1"` -> `"V1"`, `"Chorus x2"` -> `"Ch x2"`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.render.usable_font(name)

The reportlab font name to set `name` in, registering a bundled TTF once.

A name in [`BUNDLED_FONTS`](_autosummary/songleaf.render.html.md#songleaf.render.BUNDLED_FONTS) is registered from [`FONTS_DIR`](_autosummary/songleaf.render.html.md#songleaf.render.FONTS_DIR) on first
use; if its file cannot be loaded, the paired standard font is returned and a
warning says so. Any other name is returned unchanged.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/songleaf.snippets.html.md

# songleaf.snippets

Score snippets on the sheet (songleaf#12): which stretch of a song, and a small staff for it.

A snippet is a few bars of notation drawn above one line of the lyrics, for a
sense of the melody or the rhythm. Three parts, each replaceable:

- **Which stretch**: [`choose_segment()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.choose_segment) picks a line by rule (the first line
  of the chorus, else the most repeated line, else the first line), and
  [`mark_segment()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.mark_segment) records the choice, with the notation, as the song’s
  > `score` annotation ([`songleaf.model.score_link()`](_autosummary/songleaf.model.html.md#songleaf.model.score_link)). A recorded annotation
  > wins over the rule, so it is how a choice is overridden.
- **What to draw**: a *snippet provider*, `song -> ScoreSnippet | None`, is
  injected into [`songleaf.render.render_sheet()`](_autosummary/songleaf.render.html.md#songleaf.render.render_sheet) (`snippets=`) and never
  imported by it. [`abc_snippet()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.abc_snippet) draws the short ABC notation recorded on
  the annotation with reportlab lines only: one voice, treble staff, notes,
  rests, accidentals, bar lines and chord names (no clef is drawn). With the `score` extra,
  [`songleaf.engrave.engraved_snippet()`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.engraved_snippet) engraves ABC, MusicXML or MEI
  > properly; [`default_provider()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider) picks it when installed.
- **Where it goes**: the `score` layout option makes the renderer place the
  snippet as a row above its line; the font fit counts its height, so the
  lyrics shrink to make room.

ABC subset read by [`parse_abc()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.parse_abc): notes `A-G a-g` with `,` / `'`
octave marks, `^` `_` `=` accidentals, lengths `2` `/2` `3/2` `/`
(the unit is an eighth note), rests `z`, bar lines `|` `||` `|]` `|:`
`:|`, and `"G"` chord names over the next note. A length that needs a tie
(`5`) is refused. Header lines (`K:G`), decorations (`!fermata!`) and
anything else (ties, slurs, spaces) are skipped.

```pycon
>>> [(n.pitch, n.length) for n in parse_abc("C2 D/2 z |").notes]
[(28, 0.25), (29, 0.0625), (None, 0.125)]
```

### Module Attributes

| [`UNIT_LENGTH`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.UNIT_LENGTH)        | The length of an unmarked ABC note, as a fraction of a whole note.                              |
|---------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| [`MIN_LENGTH`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.MIN_LENGTH)         | The shortest and longest note lengths read, in whole notes.                                     |
| [`MAX_LENGTH`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.MAX_LENGTH)         | The shortest and longest note lengths read, in whole notes.                                     |
| [`MAX_NOTATION_CHARS`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.MAX_NOTATION_CHARS) | a snippet is a few bars.                                                                        |
| [`NOTATION_FORMATS`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.NOTATION_FORMATS)   | The notation formats a score annotation may hold inline (all but `abc` need the `score` extra). |
| [`INLINE_SOURCE`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.INLINE_SOURCE)      | What a provider-less recorded snippet is noted as.                                              |
| [`SnippetProvider`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.SnippetProvider)    | what the sheet draws for a song, or `None` for no snippet.                                      |

### Functions

| [`abc_snippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.abc_snippet)(song)                                | The default provider: the ABC notation recorded on the song's `score` annotation, drawn.                                       |
|---------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------|
| [`choose_segment`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.choose_segment)(song)                             | The line a snippet goes with: the first line of the chorus, else the most repeated line, else the first.                       |
| [`default_provider`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.default_provider)()                               | The provider a `score` sheet uses when none is injected.                                                                       |
| [`first_snippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.first_snippet)(providers)                         | A provider asking each of *providers* in turn: the first snippet wins.                                                         |
| [`layout_tune`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.layout_tune)(tune)                                | A [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet) drawing *tune* on one treble staff, with reportlab lines only. |
| [`mark_segment`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.mark_segment)(song, notation, \*[, segment, ...]) | A copy of *song* whose one `score` annotation holds *notation* over *segment*.                                                 |
| [`parse_abc`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.parse_abc)(notation)                              | The notes, rests and bars of a short ABC *notation* (see the module docstring).                                                |
| [`recorded_snippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.recorded_snippet)(song, \*[, format])             | The song's first `score` annotation carrying *format* notation, if any.                                                        |
| [`segment_at_line`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.segment_at_line)(song, line)                      | The 1-based lyric *line* (blank lines not counted) as a segment chosen by hand.                                                |

### Classes

| [`Bar`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Bar)([kind])                                | A bar line (`kind`: `|`, `||`, `|]`, `|:` or `:|`).                               |
|---------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|
| [`Note`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Note)(pitch, length[, accidental, chord])   | One note (`pitch` a diatonic number, C4 = 28) or rest (`pitch` None).             |
| [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet)(width, height, draw[, start]) | A drawable snippet, sized in staff spaces, placed above the line holding `start`. |
| [`Segment`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Segment)(start, end, rule)                  | A stretch of a song's text and the rule that chose it.                            |
| [`Tune`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Tune)(events)                               | A parsed snippet: notes, rests and bar lines in order.                            |

### *class* songleaf.snippets.Bar(kind='|')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A bar line (`kind`: `|`, `||`, `|]`, `|:` or `:|`).

### songleaf.snippets.INLINE_SOURCE *= 'inline'*

What a provider-less recorded snippet is noted as.

### songleaf.snippets.MAX_LENGTH *= Fraction(4, 1)*

The shortest and longest note lengths read, in whole notes.

### songleaf.snippets.MAX_NOTATION_CHARS *= 400*

a snippet is a few bars.

* **Type:**
  Notations longer than this are refused

### songleaf.snippets.MIN_LENGTH *= Fraction(1, 64)*

The shortest and longest note lengths read, in whole notes.

### songleaf.snippets.NOTATION_FORMATS *= ('abc', 'musicxml', 'mei')*

The notation formats a score annotation may hold inline (all but `abc` need the `score` extra).

### *class* songleaf.snippets.Note(pitch, length, accidental='', chord='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One note (`pitch` a diatonic number, C4 = 28) or rest (`pitch` None).

### *class* songleaf.snippets.ScoreSnippet(width, height, draw, start=0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A drawable snippet, sized in staff spaces, placed above the line holding `start`.

`draw(canvas, left, bottom, space, *, color, font)` draws it with its
lower-left corner at `(left, bottom)`, `space` points per staff space;
it then takes `width * space` by `height * space` points.

### *class* songleaf.snippets.Segment(start, end, rule)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A stretch of a song’s text and the rule that chose it.

### songleaf.snippets.SnippetProvider

what the sheet draws for a song, or `None` for no snippet.

* **Type:**
  A snippet provider

alias of [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)], ScoreSnippet | None]

### *class* songleaf.snippets.Tune(events)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A parsed snippet: notes, rests and bar lines in order.

### songleaf.snippets.UNIT_LENGTH *= Fraction(1, 8)*

The length of an unmarked ABC note, as a fraction of a whole note.

### songleaf.snippets.abc_snippet(song)

The default provider: the ABC notation recorded on the song’s `score` annotation, drawn.

`None` when the song has no such annotation, or its notation cannot be read.

* **Return type:**
  [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.snippets.choose_segment(song)

The line a snippet goes with: the first line of the chorus, else the most repeated line, else the first.

`None` for a song with no lyric line.

* **Return type:**
  [`Segment`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Segment) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.snippets.default_provider()

The provider a `score` sheet uses when none is injected.

The engraved one ([`songleaf.engrave.engraved_snippet()`](_autosummary/songleaf.engrave.html.md#songleaf.engrave.engraved_snippet)) when the
`score` extra is installed, falling back to [`abc_snippet()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.abc_snippet); else
[`abc_snippet()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.abc_snippet) alone.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)], [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet) | [`None`](https://docs.python.org/3/builtins/constants.html#None)]

### songleaf.snippets.first_snippet(providers)

A provider asking each of *providers* in turn: the first snippet wins.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)], [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet) | [`None`](https://docs.python.org/3/builtins/constants.html#None)]

### songleaf.snippets.layout_tune(tune)

A [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet) drawing *tune* on one treble staff, with reportlab lines only.

* **Return type:**
  [`ScoreSnippet`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.ScoreSnippet)

### songleaf.snippets.mark_segment(song, notation, `*`, segment=None, format='abc')

A copy of *song* whose one `score` annotation holds *notation* over *segment*.

*segment* defaults to [`choose_segment()`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.choose_segment)’s. Earlier `score`
annotations are replaced: the recorded one is what the sheet draws.

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.snippets.parse_abc(notation)

The notes, rests and bars of a short ABC *notation* (see the module docstring).

Raises `ValueError` for an empty or over-long notation, or one with no note.

* **Return type:**
  [`Tune`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Tune)

### songleaf.snippets.recorded_snippet(song, `*`, format='abc')

The song’s first `score` annotation carrying *format* notation, if any.

* **Return type:**
  [`Annotation`](_autosummary/songleaf.model.html.md#songleaf.model.Annotation) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.snippets.segment_at_line(song, line)

The 1-based lyric *line* (blank lines not counted) as a segment chosen by hand.

* **Return type:**
  [`Segment`](_autosummary/songleaf.snippets.html.md#songleaf.snippets.Segment)


# _autosummary/songleaf.songbook.html.md

# songleaf.songbook

A songbook: several songs in one PDF, with a table of contents, page numbers and bookmarks.

`render_songbook(songs, output)` renders each song through the same renderer
a single sheet uses (so each is at its fitted size), puts a table of contents
in front, stamps “page n of N” at the foot of every page and adds one PDF
bookmark per song. The renderer is a seam, as in [`songleaf.tools.sheet()`](_autosummary/songleaf.tools.html.md#songleaf.tools.sheet).

### Functions

| [`render_songbook`](_autosummary/songleaf.songbook.html.md#songleaf.songbook.render_songbook)(songs, output, \*[, title, ...])   | Render `songs` (`(key, song)` pairs, in set-list order) as one PDF to `output`.   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|

### songleaf.songbook.render_songbook(songs, output, `*`, title='Songbook', renderer=None, page_size='A4', toc_size=12.0, footer_size=8.0)

Render `songs` (`(key, song)` pairs, in set-list order) as one PDF to `output`.

`output` is a path or a binary file object. `renderer` is a
`(song, output) -> dict` renderer (default: the dense layout). Returns
`{"path", "title", "pages", "songs": [{"key", "title", "artist", "page"}]}`
where `page` is the song’s first page in the book.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)


# _autosummary/songleaf.sources.html.md

# songleaf.sources

Where songs are found: sources, and a search that composes them.

A *source* is any object with a `name`, a
`search(query, *, title, artist, lyrics, limit) -> list[Hit]` method and a
`get(song_id) -> Song` method that raises `KeyError` for an id it does not
have ([`get_song()`](_autosummary/songleaf.sources.html.md#songleaf.sources.get_song) reports that as [`SongNotFound`](_autosummary/songleaf.sources.html.md#songleaf.sources.SongNotFound); a source that cannot
load its data at all raises [`SourceUnavailable`](_autosummary/songleaf.sources.html.md#songleaf.sources.SourceUnavailable)). [`search()`](_autosummary/songleaf.sources.html.md#songleaf.sources.search) and [`get_song()`](_autosummary/songleaf.sources.html.md#songleaf.sources.get_song) take
several through `sources=`; the default is the Kaggle chords-and-lyrics
corpus, read through `sung`.

A hit’s [`Hit.key`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit.key) (`"<source>:<id>"`) names the song everywhere: it is
what [`get_song()`](_autosummary/songleaf.sources.html.md#songleaf.sources.get_song) resolves and what the store is keyed by. A source whose hits carry
other prefixes than its `name` (the songs the reader brought in: `web:`, `ug:`,
`paste:`) adds a `get_key(key) -> Song` method, which takes the whole key and raises
`KeyError` for one it does not hold.

[`search_tiers()`](_autosummary/songleaf.sources.html.md#songleaf.sources.search_tiers) is the one-field search: the songs whose title, artist or lyrics
match a query, each reported once, in the first of those that matches. A source may answer
it itself with a `search_tiers(query, *, limit)` method (the Kaggle sources do, in one
pass); any other source is asked three times through `search`.

### Module Attributes

| [`KAGGLE_CHORDS_ZIP`](_autosummary/songleaf.sources.html.md#songleaf.sources.KAGGLE_CHORDS_ZIP)   | Where a copy of the corpus zip is found under the data root, before sung looks.   |
|----------------------------------------------------------------------|-----------------------------------------------------------------------------------|
| [`SONG_TIERS`](_autosummary/songleaf.sources.html.md#songleaf.sources.SONG_TIERS)          | a song is in the first that fits.                                                 |

### Functions

| [`default_sources`](_autosummary/songleaf.sources.html.md#songleaf.sources.default_sources)()                           | The sources used when none are given, built once per process.                                                                           |
|----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| [`get_song`](_autosummary/songleaf.sources.html.md#songleaf.sources.get_song)(key, \*[, sources])                | The song named by `key` (`"<source>:<id>"`).                                                                                            |
| [`kaggle_chords_zip`](_autosummary/songleaf.sources.html.md#songleaf.sources.kaggle_chords_zip)()                         | The corpus zip under the data root (`datasets/` + [`KAGGLE_CHORDS_ZIP`](_autosummary/songleaf.sources.html.md#songleaf.sources.KAGGLE_CHORDS_ZIP)), if there is one. |
| [`search`](_autosummary/songleaf.sources.html.md#songleaf.sources.search)([query, title, artist, lyrics, ...]) | Search every source and merge the hits, best first.                                                                                     |
| [`search_tiers`](_autosummary/songleaf.sources.html.md#songleaf.sources.search_tiers)(query, \*[, limit, sources])   | Every source's songs whose title, artist or lyrics match `query`, by where they match.                                                  |

### Classes

| [`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)(source, id, title[, artist, score, meta])   | One search result: a song a source can `get()`.                          |
|--------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`KaggleChordsSource`](_autosummary/songleaf.sources.html.md#songleaf.sources.KaggleChordsSource)(\*[, loader, min_score])     | The Kaggle *chords-and-lyrics* corpus (~135K songs, chords over lyrics). |
| [`LocalFolderSource`](_autosummary/songleaf.sources.html.md#songleaf.sources.LocalFolderSource)([root, name])                 | A folder of files you exported yourself, indexed and searched by name.   |

### Exceptions

| [`SongNotFound`](_autosummary/songleaf.sources.html.md#songleaf.sources.SongNotFound)      | No song by that key, id or query.                                                  |
|--------------------------------------------------------------------|------------------------------------------------------------------------------------|
| [`SourceUnavailable`](_autosummary/songleaf.sources.html.md#songleaf.sources.SourceUnavailable) | A source's data cannot be loaded here (a corpus that is not on this machine, say). |

### *class* songleaf.sources.Hit(source, id, title, artist='', score=0.0, meta=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One search result: a song a source can `get()`.

#### *property* key *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

`"<source>:<id>"`, the song’s name for [`get_song()`](_autosummary/songleaf.sources.html.md#songleaf.sources.get_song) and the store.

#### to_dict()

The JSON-ready form.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.sources.KAGGLE_CHORDS_ZIP *= 'chords-and-lyrics/chords-and-lyrics-dataset.zip'*

Where a copy of the corpus zip is found under the data root, before sung looks.

### *class* songleaf.sources.KaggleChordsSource(`*`, loader=None, min_score=70)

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

The song with this id, parsed into a `Song`.

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### search(query='', `*`, title='', artist='', lyrics='', limit=10)

Songs matching every given constraint, best first.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]

#### search_tiers(query, `*`, limit=10)

The songs whose title, artist or lyrics match `query`, by where they match.

`{"title": [...], "artist": [...], "lyrics": [...]}`, at most `limit` in each,
best first. A song is in the first kind it matches, even when it ranks below the
limit there, so a song is never shown as an artist match because more titles
matched.

Title and artist match word by word ([`WordIndex`](_autosummary/songleaf.match.html.md#songleaf.match.WordIndex)): the query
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
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]]

### *class* songleaf.sources.LocalFolderSource(root=None, `*`, name='local_folder')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A folder of files you exported yourself, indexed and searched by name.

For files a chords/tab site lets a paying user export – Ultimate Guitar’s
Guitar Pro/PDF downloads, MuseScore’s MusicXML/MSCZ/MIDI/PDF exports – with
no automated route into either site (songleaf#5, songleaf#6): the user
exports the file through the site as usual and drops it here. No network
calls, no login; this only reads what is already on disk.

Text files (`.txt`, `.cho`, `.chopro`, `.crd`, `.pro`) are parsed
as chords-over-lyrics charts, the same format as the Kaggle corpus. Files
with no lyrics to parse (Guitar Pro, MusicXML, MSCZ, MIDI, PDF) become a
[`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song) with empty text and one
[`score_link()`](_autosummary/songleaf.model.html.md#songleaf.model.score_link) annotation pointing at the file, so a
renderer can still show it as an attached score snippet.

A file is named `"Artist - Title.ext"` (the artist part is optional; a
plain `"Title.ext"` works too).

* **Parameters:**
  * **root** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Directory to index (searched recursively). Defaults to the
    `imports` data dir (`~/.local/share/songleaf/imports/`,
    moved by `SONGLEAF_DATA_DIR`).
  * **name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Registry name (default `"local_folder"`).

```pycon
>>> import tempfile, pathlib
>>> root = tempfile.mkdtemp()
>>> _ = (pathlib.Path(root) / "Nobody - Paper Boats.txt").write_text(
...     "C\nla la la"
... )
>>> local = LocalFolderSource(root)
>>> hit = local.search("paper boats")[0]
>>> (hit.title, hit.artist)
('Paper Boats', 'Nobody')
>>> local.get(hit.id).of_kind("chord")[0].body["symbol"]
'C'
```

#### get(song_id)

The song at this relative path, parsed if it’s a chart, else score-linked.

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

#### search(query='', `*`, title='', artist='', lyrics='', limit=10)

Substring-match the query/title/artist against each file’s name.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]

### songleaf.sources.SONG_TIERS *= ('title', 'artist', 'lyrics')*

a song is in the first that fits.

* **Type:**
  The kinds of match [`search_tiers()`](_autosummary/songleaf.sources.html.md#songleaf.sources.search_tiers) reports, in order

### *exception* songleaf.sources.SongNotFound

Bases: [`KeyError`](https://docs.python.org/3/builtins/exceptions.html#KeyError)

No song by that key, id or query. A `KeyError`, so `except KeyError` still catches it.

### *exception* songleaf.sources.SourceUnavailable

Bases: [`RuntimeError`](https://docs.python.org/3/builtins/exceptions.html#RuntimeError)

A source’s data cannot be loaded here (a corpus that is not on this machine, say).

### songleaf.sources.default_sources()

The sources used when none are given, built once per process.

The Kaggle corpus is read from its search index when one has been built
(`songleaf build-index`): the same songs and keys, in tens of MB rather
than the GB the whole corpus takes in memory. Before it, the songs found on
the web and kept in the song store ([`songleaf.online.StoredWebSource`](_autosummary/songleaf.online.html.md#songleaf.online.StoredWebSource)),
so a song fetched once is found locally from then on. They come first: each
kind of match keeps `limit` songs, sources in order, and a song the reader
went online for must not be cut by the corpus’s near misses.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)

### songleaf.sources.get_song(key, `*`, sources=None)

The song named by `key` (`"<source>:<id>"`).

It comes from the source of that name, or else from the first one that holds the
whole key (`get_key`; see the module’s docstring).

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.sources.kaggle_chords_zip()

The corpus zip under the data root (`datasets/` + [`KAGGLE_CHORDS_ZIP`](_autosummary/songleaf.sources.html.md#songleaf.sources.KAGGLE_CHORDS_ZIP)), if there is one.

`$SUNG_CHORDS_AND_LYRICS_ZIP`, when set, wins: then this is `None` and
sung reads the variable itself.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.sources.search(query='', `*`, title='', artist='', lyrics='', limit=10, sources=None)

Search every source and merge the hits, best first.

```pycon
>>> search("paper boats", sources=[])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]

### songleaf.sources.search_tiers(query, `*`, limit=10, sources=None)

Every source’s songs whose title, artist or lyrics match `query`, by where they match.

`{"title": [...], "artist": [...], "lyrics": [...]}` ([`SONG_TIERS`](_autosummary/songleaf.sources.html.md#songleaf.sources.SONG_TIERS)), at most
`limit` in each; each song in the first kind it matches. Within a kind, each
source’s hits come in its own ranking, the sources in the order given.

```pycon
>>> search_tiers("paper boats", sources=[])
{'title': [], 'artist': [], 'lyrics': []}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Hit`](_autosummary/songleaf.sources.html.md#songleaf.sources.Hit)]]


# _autosummary/songleaf.store.html.md

# songleaf.store

Where songs persist: a `MutableMapping` of songs, JSON files by default.

Data lives under `~/.local/share/songleaf/<kind>/` (`songs/` for the store,
`sheets/` for rendered PDFs); `SONGLEAF_DATA_DIR` overrides the root.
Keys are song keys (`"<source>:<id>"`). Each song is one JSON file named after
its key, percent-encoded so that any key is a safe file name, and two keys that
differ only in letter case never share a file on a case-insensitive file system.

```pycon
>>> import tempfile
>>> from songleaf.model import Song
>>> songs = song_store(tempfile.mkdtemp())
>>> songs["demo:1"] = Song("la la la", meta={"title": "Demo"})
>>> list(songs), songs["demo:1"].title
(['demo:1'], 'Demo')
```

### Module Attributes

| [`DATA_DIR_ENVVAR`](_autosummary/songleaf.store.html.md#songleaf.store.DATA_DIR_ENVVAR)   | Environment variable overriding the data root.   |
|--------------------------------------------------------------------|--------------------------------------------------|

### Functions

| [`data_dir`](_autosummary/songleaf.store.html.md#songleaf.store.data_dir)(kind)         | The directory holding one kind of data (created if missing).                                |
|-------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|
| [`file_name_of_key`](_autosummary/songleaf.store.html.md#songleaf.store.file_name_of_key)(key)  | The file name a song key is stored under.                                                   |
| [`song_stamp`](_autosummary/songleaf.store.html.md#songleaf.store.song_stamp)(store, key) | What tells that the song stored under `key` is another one than before, without reading it. |
| [`song_store`](_autosummary/songleaf.store.html.md#songleaf.store.song_store)([rootdir])  | Songs as JSON files in `rootdir` (default: the `songs` data dir).                           |

### songleaf.store.DATA_DIR_ENVVAR *= 'SONGLEAF_DATA_DIR'*

Environment variable overriding the data root.

### songleaf.store.data_dir(kind)

The directory holding one kind of data (created if missing).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.store.file_name_of_key(key)

The file name a song key is stored under.

Every byte but lowercase ASCII letters, digits and `-_.` is percent-encoded
(uppercase letters included), so the name is safe everywhere and distinct from
every other key’s name even when letter case is ignored.

```pycon
>>> file_name_of_key("kaggle_chords:0"), file_name_of_key("src:Abc")
('kaggle_chords%3A0.json', 'src%3A%41bc.json')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.store.song_stamp(store, key)

What tells that the song stored under `key` is another one than before, without reading it.

The time and size of its file, in a store of files; the song itself, in a `dict`;
`None` in any other store, where only reading it would tell.

### songleaf.store.song_store(rootdir=None)

Songs as JSON files in `rootdir` (default: the `songs` data dir).

* **Return type:**
  [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)]


# _autosummary/songleaf.timing.html.md

# songleaf.timing

Play-along: a song’s media links and line timings (songleaf#30).

- **Media** ([`with_media()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_media)): the song’s recording on YouTube or Spotify, as ids
  in `meta["media"]` (`{"youtube": "dQw4w9WgXcQ"}`), checked against each
  service’s id format so the page can embed a player without trusting free text.
- **Timings** ([`with_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_lrc)): an `.lrc` file (or LRCLIB’s synced lyrics) gives
  a time per lyric line; [`align_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.align_lrc) matches its lines to the song’s lines by
  word overlap (token F1, in order, skipping what does not match), and each matched
  line gets a `"time"` annotation: a point at the line’s start,
  `body={"ms": 61230, "source": "lrc"}`. **Only the times are kept, never the
  LRC’s text**, so a song’s lyrics stay the ones it was imported with.
- **Sparse anchors** ([`align_anchors()`](_autosummary/songleaf.timing.html.md#songleaf.timing.align_anchors), [`with_anchor_times()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_anchor_times)): a chart that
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

| [`MEDIA_LINKS`](_autosummary/songleaf.timing.html.md#songleaf.timing.MEDIA_LINKS)        | Where each service's id sits in a link to it (a watch, share, embed or track URL).                                                                                 |
|---------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`DFLT_MIN_WORD_LEN`](_autosummary/songleaf.timing.html.md#songleaf.timing.DFLT_MIN_WORD_LEN)  | words shorter than this match only exactly and count for less.                                                                                                     |
| [`DFLT_PREFIX_WEIGHT`](_autosummary/songleaf.timing.html.md#songleaf.timing.DFLT_PREFIX_WEIGHT) | A prefix match (a syllable of a word, a word inside a longer one) counts for a bit less than an equal word, so exact words win a tie.                              |
| [`DFLT_LAST_LINE_MS`](_autosummary/songleaf.timing.html.md#songleaf.timing.DFLT_LAST_LINE_MS)  | How long the last LRC line is taken to last, and the longest a line is stretched over (an instrumental gap after a line must not spread its words across the gap). |
| [`GetJson`](_autosummary/songleaf.timing.html.md#songleaf.timing.GetJson)            | how [`fetch_lrclib()`](_autosummary/songleaf.timing.html.md#songleaf.timing.fetch_lrclib) reaches the network (inject it).                                                               |

### Functions

| [`align_anchors`](_autosummary/songleaf.timing.html.md#songleaf.timing.align_anchors)(anchors, lrc, \*[, ...])             | Times for sparse word anchors: `[{"index", "t_s", "confidence"}]`, one per anchor.     |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------|
| [`align_lrc`](_autosummary/songleaf.timing.html.md#songleaf.timing.align_lrc)(song, lrc, \*[, min_f1, lookahead])      | `(line start offset, ms)` pairs: LRC lines matched in order to the song's lines.       |
| [`fetch_lrclib`](_autosummary/songleaf.timing.html.md#songleaf.timing.fetch_lrclib)(title, artist, \*[, duration_s, ...]) | LRCLIB's synced lyrics (LRC text) for a song, or None.                                 |
| [`media_id`](_autosummary/songleaf.timing.html.md#songleaf.timing.media_id)(service, text)                            | The *service* id in *text*: an id, or a link to it (watch, share, embed or track URL). |
| [`parse_lrc`](_autosummary/songleaf.timing.html.md#songleaf.timing.parse_lrc)(text)                                    | `(milliseconds, line text)` per timed line of an LRC, sorted by time.                  |
| [`token_f1`](_autosummary/songleaf.timing.html.md#songleaf.timing.token_f1)(a, b)                                     | Word-overlap F1 of two lines (case and punctuation ignored).                           |
| [`with_anchor_times`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_anchor_times)(song, anchors, lrc_text, \*)     | `song` with a `"time"` annotation per timed anchor (earlier ones replaced).            |
| [`with_lrc`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_lrc)(song, lrc_text, \*[, source])             | `song` with `"time"` annotations from an LRC (earlier ones replaced).                  |
| [`with_media`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_media)(song, \*\*ids)                          | `song` with media ids set in `meta["media"]` (an empty id removes one).                |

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

how [`fetch_lrclib()`](_autosummary/songleaf.timing.html.md#songleaf.timing.fetch_lrclib) reaches the network (inject it).

* **Type:**
  `(url, params) -> JSON`

alias of [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]], [`object`](https://docs.python.org/3/builtins/functions.html#object)]

### songleaf.timing.MEDIA_LINKS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Pattern](https://docs.python.org/3/library/re.html#re.Pattern)]* *= {'spotify': re.compile('(?:/track/|spotify:track:)([A-Za-z0-9]{22})(?![A-Za-z0-9])'), 'youtube': re.compile('(?:youtu\\\\.be/|[?&]v=|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])')}*

Where each service’s id sits in a link to it (a watch, share, embed or track URL).

### songleaf.timing.align_anchors(anchors, lrc, `*`, min_word_len=3, short_word_weight=0.3, prefix_weight=0.8, last_line_ms=3000, max_line_ms=8000)

Times for sparse word anchors: `[{"index", "t_s", "confidence"}]`, one per anchor.

`anchors` is the ordered words or syllables printed under chords (or any other
annotation), `None` for an anchor over a rest or a held note; `lrc` is
[`parse_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.parse_lrc)’s output. The alignment is global and in order (a weighted longest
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
[`with_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_lrc), which keeps the times only.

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
offset, `body={"ms", "source", "confidence"}`, like [`with_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_lrc)’s plus the
confidence of [`align_anchors()`](_autosummary/songleaf.timing.html.md#songleaf.timing.align_anchors); anchors left without a time get none. Every earlier `"time"` annotation is replaced,
as [`with_lrc()`](_autosummary/songleaf.timing.html.md#songleaf.timing.with_lrc) does, so line times and anchor times do not mix.

```pycon
>>> from songleaf.model import Song
>>> song = Song("Mary had a little lamb")
>>> timed = with_anchor_times(song, [(0, "Mar-"), (12, "lit-")], "[00:10.00]Mary had a little lamb")
>>> [(a.start, a.body["ms"], a.body["confidence"]) for a in timed.of_kind("time")]
[(0, 10000, 'high'), (12, 11800, 'high')]
```

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.timing.with_lrc(song, lrc_text, `*`, source='lrc', \*\*align_kwargs)

`song` with `"time"` annotations from an LRC (earlier ones replaced).

Only the times are added; the LRC’s text is used to align and then dropped.

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)

### songleaf.timing.with_media(song, \*\*ids)

`song` with media ids set in `meta["media"]` (an empty id removes one).

```pycon
>>> from songleaf.model import Song
>>> with_media(Song("la"), youtube="dQw4w9WgXcQ").meta["media"]
{'youtube': 'dQw4w9WgXcQ'}
```

* **Return type:**
  [`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song)


# _autosummary/songleaf.tools.html.md

# songleaf.tools

The single source of truth for every surface: plain functions, flat arguments, JSON-ready results.

The CLI (`python -m songleaf`) is `cw` over [`TOOLS`](_autosummary/songleaf.tools.html.md#songleaf.tools.TOOLS). Nothing here
knows about any surface. `sources`, `store` and `renderer` are the seams:
library callers pass them, the CLI hides them. Code that wants objects rather
than dicts uses [`songleaf.sources`](_autosummary/songleaf.sources.html.md#module-songleaf.sources), [`songleaf.store`](_autosummary/songleaf.store.html.md#module-songleaf.store) and
[`songleaf.render`](_autosummary/songleaf.render.html.md#module-songleaf.render) directly.

### Module Attributes

| [`TOOLS`](_autosummary/songleaf.tools.html.md#songleaf.tools.TOOLS)   | Every operation, in the order the CLI lists them.   |
|----------------------------------------------------------|-----------------------------------------------------|

### Functions

| [`build_index`](_autosummary/songleaf.tools.html.md#songleaf.tools.build_index)(\*[, path])                           | Build the search index of the Kaggle corpus, once, where the corpus zip is.                                |
|----------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------|
| [`export`](_autosummary/songleaf.tools.html.md#songleaf.tools.export)(query, \*[, format, transpose, ...])       | Export a song as ChordPro (`chordpro`) or plain text with chords over lyrics (`text`).                     |
| [`forget`](_autosummary/songleaf.tools.html.md#songleaf.tools.forget)(key, \*[, store, library_root])            | Remove a song from the stored songs, from every list it was in, and from every Viewed list.                |
| [`import_file`](_autosummary/songleaf.tools.html.md#songleaf.tools.import_file)([path, title, artist, url, ...])      | Read pasted song text from a file (`-`: standard input) and store it; see `import_text`.                   |
| [`import_text`](_autosummary/songleaf.tools.html.md#songleaf.tools.import_text)(text, \*[, title, artist, url, ...])  | Store a song pasted from anywhere: Ultimate Guitar markup, ChordPro, OpenSong or plain chords over lyrics. |
| [`import_url`](_autosummary/songleaf.tools.html.md#songleaf.tools.import_url)(url, \*[, refresh, web_sites, ...])    | Read one song page you name (a chord site's URL) and keep it, so search finds it.                          |
| [`media`](_autosummary/songleaf.tools.html.md#songleaf.tools.media)(query, \*[, youtube, spotify, pick, ...])   | Link the song's recording: a YouTube video and/or a Spotify track, by id or link.                          |
| [`search`](_autosummary/songleaf.tools.html.md#songleaf.tools.search)([query, title, artist, lyrics, ...])       | Find songs with one query: in your lists' names, then titles, artists and lyrics.                          |
| [`sheet`](_autosummary/songleaf.tools.html.md#songleaf.tools.sheet)(query, \*[, output, pick, refresh, ...])    | Make a one-page song sheet (PDF) for the best match of `query`.                                            |
| [`snippet`](_autosummary/songleaf.tools.html.md#songleaf.tools.snippet)(query, notation, \*[, line, format, ...]) | Put a score snippet over one line of a song; the `score` layout draws it on the sheet.                     |
| [`song`](_autosummary/songleaf.tools.html.md#songleaf.tools.song)(query, \*[, pick, refresh, ...])             | The song itself as JSON: lyrics text, chords and sections, and every key it can move to.                   |
| [`songbook`](_autosummary/songleaf.tools.html.md#songleaf.tools.songbook)(group, \*[, output, title, layout, ...]) | Render a list (group) of songs as one PDF: a table of contents, then every song at its fitted size.        |
| [`songs`](_autosummary/songleaf.tools.html.md#songleaf.tools.songs)(\*[, store])                                | The keys of the stored songs.                                                                              |
| [`sync`](_autosummary/songleaf.tools.html.md#songleaf.tools.sync)(query, \*[, lrc, lrclib, pick, store, ...])  | Time the song's lines from an LRC, so the page can scroll with the recording.                              |
| [`unview`](_autosummary/songleaf.tools.html.md#songleaf.tools.unview)(key, \*[, user, library_root])             | Take a song out of `user`'s Viewed list.                                                                   |
| [`view`](_autosummary/songleaf.tools.html.md#songleaf.tools.view)(key, \*[, user, at, store, library_root])    | Put a stored song at the top of `user`'s Viewed list: they just opened it.                                 |
| [`viewed`](_autosummary/songleaf.tools.html.md#songleaf.tools.viewed)(\*[, user, store, library_root])           | The songs `user` opened, the most recent first: `key`, `title`, `artist`, `viewed_at`.                     |

### songleaf.tools.TOOLS *= (<function search>, <function sheet>, <function songbook>, <function song>, <function export>, <function songs>, <function import_file>, <function import_url>, <function viewed>, <function view>, <function unview>, <function forget>, <function build_index>, <function sync>, <function media>, <function snippet>)*

Every operation, in the order the CLI lists them.

### songleaf.tools.build_index(`*`, path='')

Build the search index of the Kaggle corpus, once, where the corpus zip is.

Searching then reads the index instead of loading the whole corpus into
memory (tens of MB instead of over a GB per process). Run it again after
replacing the zip. `path` defaults to beside the zip under the data root.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.export(query, `*`, format='chordpro', transpose=0, output='', pick=1, refresh=False, sources=None, store=None)

Export a song as ChordPro (`chordpro`) or plain text with chords over lyrics (`text`).

`query` is a song key or a search, as for `sheet`. `transpose` moves every chord
by that many semitones (the stored song keeps its chords). The result has the `text`;
with `output` set it is also written to that file, and `path` says where.
ChordPro is the fleet’s interchange (Songbook Pro, OnSong and the ChordPro app read it);
chords that sound before their syllable travel in the `x_songleaf_before` directive.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.forget(key, `*`, store=None, library_root=None)

Remove a song from the stored songs, from every list it was in, and from every Viewed list.

It can be found and stored again by searching. Returns `{"key", "deleted"}`;
`deleted` is False when it was not stored.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.import_file(path='-', `*`, title='', artist='', url='', format='', store=None)

Read pasted song text from a file (`-`: standard input) and store it; see `import_text`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.import_text(text, `*`, title='', artist='', url='', key='', capo='', format='', store=None)

Store a song pasted from anywhere: Ultimate Guitar markup, ChordPro, OpenSong or plain chords over lyrics.

The format is detected (`format` forces one of `ultimate-guitar`,
`chordpro`, `opensong`, `chords-over-lyrics`). `url` is only
recorded as provenance: songleaf never contacts it (an official or Pro
Ultimate Guitar URL is refused). The song is stored under `paste:<hash>`
(the same text, the same key), or `ug:<id>` for an Ultimate Guitar URL,
and is then usable like any other: `sheet <key>`, `song <key>`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.import_url(url, `*`, refresh=False, web_sites='', store=None, source=None, fetch=None)

Read one song page you name (a chord site’s URL) and keep it, so search finds it.

The site is picked from the URL (`songleaf.online.WEB_SITES`: Chordie, and
Ultimate Guitar community charts). The song is stored under `web:<site>:<id>`,
or `ug:<id>` for Ultimate Guitar, and is found by local search from then on. A
page already kept is not fetched again unless `refresh`. `web_sites` limits the
sites that may read it (comma-separated names; default: every known one).

Ultimate Guitar is local command line only and off unless `SONGLEAF_UG_URL=1`;
official and Pro pages are refused (prefer pasting, or the bookmarklet run on the
page you opened: `songleaf.ultimate_guitar`). `source` is a site object to read
with instead of the registry’s (for tests or a site of your own).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.media(query, `*`, youtube='', spotify='', pick=1, store=None, sources=None)

Link the song’s recording: a YouTube video and/or a Spotify track, by id or link.

An id given as `""` is left as it is; `"-"` removes it. Returns
`{"key", "media"}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.search(query='', `*`, title='', artist='', lyrics='', limit=10, list_songs=3, web='', web_sites='', sources=None, store=None, library_root=None, fetch=None)

Find songs with one query: in your lists’ names, then titles, artists and lyrics.

With only `query`, every song comes once, tagged with where it matched (`match`):
`"list"` (the first `list_songs` stored songs of each list whose name the query
names; `list` and `list_name` say which, and the list’s other songs are found in
the later kinds as usual), then `"title"`, `"artist"` and `"lyrics"`, in that order,
at most `limit` of each, best first within each. A song that matches its title and
its lyrics is a title match only. `highlight` holds the matched words of the title and
artist (and of `list_name`) as `[start, end]` spans; a lyrics match carries
`snippet`, the line that matched, with its spans.

With `title`, `artist` or `lyrics`, it is a narrower search instead: songs that
match every field given (and `query`, fuzzily over title and artist), `match: ""`.

`web` says when to look online too ([`songleaf.online`](_autosummary/songleaf.online.html.md#module-songleaf.online)): `fallback` (the
default, or `$SONGLEAF_WEB_SEARCH`) when no title or artist found here holds the
whole query (another song of the same name, or the artist’s other songs, do not),
`always`, or `off`. `web_sites` names the sites to ask, comma-separated (default:
`$SONGLEAF_WEB_SITES`, else `lrclib`). The best usable result is stored as
`web:<site>:<id>` and reported first after the title and artist matches, with
`match: "web"`; from then on it is found locally (`source: "web"`).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### songleaf.tools.sheet(query, `*`, output='', pick=1, refresh=False, layout='dense', transpose=0, scale=1.0, web='', sources=None, store=None, renderer=None)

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

### songleaf.tools.snippet(query, notation, `*`, line=0, format='abc', pick=1, store=None, sources=None)

Put a score snippet over one line of a song; the `score` layout draws it on the sheet.

`notation` is a few bars of ABC (`"G2 AB c2 | d4"`; the unit is an eighth
note). `line` is the 1-based lyric line it goes with; `0` lets the rule
choose (the first line of the chorus, else the most repeated line, else the
first). `format` may also be `musicxml` or `mei` (drawn with the
`score` extra only). Returns `{"key", "start", "end", "rule"}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.song(query, `*`, pick=1, refresh=False, transpositions=6, sources=None, store=None)

The song itself as JSON: lyrics text, chords and sections, and every key it can move to.

`query` is a song key or a search, as for `sheet`; the song is stored
the same way. Besides the song’s own fields (`text`, `annotations`,
`meta`, `provenance`), the result has `chords` (the distinct chords,
in order of first appearance), `sections` (`{"start", "end", "label",
"family"}`, the family as the printed sheet shades it: `"chorus"`,
`"bridge"` or `""`), `song_key` (the estimated key, `""` with
no chords) and `transpositions`: one table per shift from
`-transpositions + 1` to `transpositions` semitones, each
`{"semitones", "key", "chords": {original: transposed}}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.songbook(group, `*`, output='', title='', layout='dense', scale=1.0, library_root=None, sources=None, store=None, renderer=None)

Render a list (group) of songs as one PDF: a table of contents, then every song at its fitted size.

`group` is a list’s id or its name (the best match of the name). The
songs come in the order they were filed in the list, nested lists
included, so the list order is the set list. Page numbers are stamped on
every page and each song is a PDF bookmark. `title` defaults to the
list’s name. `layout` and `scale` are as for `sheet`. The PDF goes to
`output`, by default the `sheets` data directory.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.songs(`*`, store=None)

The keys of the stored songs.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### songleaf.tools.sync(query, `*`, lrc='', lrclib=False, pick=1, store=None, sources=None, get_json=None)

Time the song’s lines from an LRC, so the page can scroll with the recording.

`lrc` is the LRC text (an `.lrc` file’s content); with `lrclib` and no
`lrc`, LRCLIB is asked for the song’s synced lyrics. Only the times are stored
(`"time"` annotations), never the LRC’s text. Returns `{"key", "timed",
"lines"}`: how many lyric lines got a time, of how many.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.unview(key, `*`, user='', library_root=None)

Take a song out of `user`’s Viewed list. It stays stored, and in its lists.

Returns `{"key", "removed", "viewed_at"}`: when it had been viewed, so the same
time can be given back to [`view()`](_autosummary/songleaf.tools.html.md#songleaf.tools.view) to undo.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.view(key, `*`, user='', at=0.0, store=None, library_root=None)

Put a stored song at the top of `user`’s Viewed list: they just opened it.

`at` (seconds since the epoch) records that time instead, which is how an undo puts
a song it took out back where it was. Returns `{"key", "viewed_at"}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.tools.viewed(`*`, user='', store=None, library_root=None)

The songs `user` opened, the most recent first: `key`, `title`, `artist`, `viewed_at`.

`user` is who the host says is asking (no one: the list everyone shares). Songs no
longer stored are left out. `viewed_at` is in seconds since the epoch.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]


# _autosummary/songleaf.ultimate_guitar.html.md

# songleaf.ultimate_guitar

Ultimate Guitar: community chord charts the reader opened themselves (songleaf#28).

A community “Chords” or “Tabs” page on ultimate-guitar.com carries its chart in
the page’s store (`.js-store`’s `data-content`, or `window.UGAPP.store`):
`page.data.tab_view.wiki_tab.content`, in `[ch]`/`[tab]` markup, with the
tab’s `song_name`, `artist_name`, `tonality_name` and the view’s `capo`.

“Official” and “Pro” pages are refused: their content lives in UG’s own player,
behind its subscription, and songleaf does not circumvent content protection
(terms of service, section 6.2). [`refusal()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.refusal) says why, in words a reader
understands; the bookmarklet (`data/web/bookmarklet.js`) applies the same rule
in the browser, and [`songleaf.importers.import_song()`](_autosummary/songleaf.importers.html.md#songleaf.importers.import_song) applies it to every
import that names a UG URL.

Three routes, in the order songleaf prefers them (the terms are in
`misc/docs/sources.md`):

1. paste the chart into the page (no contact with UG at all);
2. the bookmarklet, run in the reader’s own browser on a page they opened: it
   reads the chart from that page and hands it to songleaf’s import form, where
   the reader confirms it;
3. [`UltimateGuitarURLSource`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource), which fetches one URL per call. It is for a
   local command line only: off unless `SONGLEAF_UG_URL=1` is set, never in
   [`songleaf.sources.default_sources()`](_autosummary/songleaf.sources.html.md#songleaf.sources.default_sources), never behind an HTTP route, and it
   > never searches.

All UG-derived songs carry `provenance.license = "personal"`.

```pycon
>>> refusal("https://tabs.ultimate-guitar.com/tab/invented/song-official-123")[:22]
'This is an official or'
>>> refusal("https://tabs.ultimate-guitar.com/tab/invented/song-chords-123")
''
>>> ug_key("https://tabs.ultimate-guitar.com/tab/invented/song-chords-123")
'ug:123'
```

### Module Attributes

| [`SITE_NAME`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.SITE_NAME)             | The site's name in a song's provenance (`provenance.site`), by every route.                                              |
|------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------|
| [`URL_SOURCE_ENVVAR`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.URL_SOURCE_ENVVAR)     | The environment variable that turns on [`UltimateGuitarURLSource`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource) (`"1"`). |
| [`REFUSED_TYPES`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.REFUSED_TYPES)         | Tab types whose page has no text chart songleaf may read (UG's own player, or video).                                    |
| [`USER_AGENT`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.USER_AGENT)            | What a request for a page says it is (UG scores bots; songleaf does not pretend to be a browser).                        |
| [`FETCH_TIMEOUT_SECONDS`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.FETCH_TIMEOUT_SECONDS) | Seconds before a page fetch gives up.                                                                                    |
| [`MAX_PAGE_BYTES`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.MAX_PAGE_BYTES)        | Bytes read from a page at most (a chart page is a few hundred KB).                                                       |

### Functions

| [`chart_from_html`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.chart_from_html)(page, \*[, url])   | The chart in a UG page's HTML (its `.js-store` element); see [`chart_from_store()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.chart_from_store).   |
|-------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|
| [`chart_from_store`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.chart_from_store)(store, \*[, url]) | The chart in a UG page's store: `{"id", "text", "title", "artist", "key", "capo", "type", "url"}`.                                  |
| [`fetch_page`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.fetch_page)(url)                    | The HTML at *url*: one honest request, no retries, no browser disguise.                                                             |
| [`is_ultimate_guitar_url`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.is_ultimate_guitar_url)(url)        | Whether *url* is on ultimate-guitar.com (any subdomain).                                                                            |
| [`refusal`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.refusal)([url, tab_type])           | Why songleaf will not read this UG page, or `""` when it may.                                                                       |
| [`safe_page_url`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.safe_page_url)(url)                 | *url*, rebuilt from its parts, if it is a plain https URL on ultimate-guitar.com.                                                   |
| [`tab_id`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.tab_id)(url)                        | The tab's numeric id from a UG URL (`.../song-chords-123` -> `"123"`), or `""`.                                                     |
| [`ug_key`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.ug_key)(url)                        | The store key of a UG chart (`ug:<id>`), or `""` when *url* names none.                                                             |
| [`url_source_enabled`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.url_source_enabled)()               | Whether this process may fetch UG pages (`SONGLEAF_UG_URL=1`).                                                                      |

### Classes

| [`UltimateGuitarURLSource`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource)(\*[, fetch, enabled])   | One UG chord page, by URL: local command line only, off by default.   |
|--------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------|

### Exceptions

| [`RefusedPage`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.RefusedPage)   | A UG page songleaf will not read (official or Pro content, or no text chart).   |
|----------------------------------------------------------------|---------------------------------------------------------------------------------|

### songleaf.ultimate_guitar.FETCH_TIMEOUT_SECONDS *= 20*

Seconds before a page fetch gives up.

### songleaf.ultimate_guitar.MAX_PAGE_BYTES *= 5000000*

Bytes read from a page at most (a chart page is a few hundred KB).

### songleaf.ultimate_guitar.REFUSED_TYPES *= frozenset({'official', 'power', 'pro', 'video'})*

Tab types whose page has no text chart songleaf may read (UG’s own player, or video).

### *exception* songleaf.ultimate_guitar.RefusedPage

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

A UG page songleaf will not read (official or Pro content, or no text chart).

### songleaf.ultimate_guitar.SITE_NAME *= 'ultimate-guitar'*

The site’s name in a song’s provenance (`provenance.site`), by every route.

### songleaf.ultimate_guitar.URL_SOURCE_ENVVAR *= 'SONGLEAF_UG_URL'*

The environment variable that turns on [`UltimateGuitarURLSource`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource) (`"1"`).

### songleaf.ultimate_guitar.USER_AGENT *= 'songleaf (personal, one page per request)'*

What a request for a page says it is (UG scores bots; songleaf does not pretend to be a browser).

### *class* songleaf.ultimate_guitar.UltimateGuitarURLSource(\*, fetch=<function fetch_page>, enabled=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One UG chord page, by URL: local command line only, off by default.

It never searches ([`search()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.search) and [`find()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.find) return nothing) and is never
among [`songleaf.sources.default_sources()`](_autosummary/songleaf.sources.html.md#songleaf.sources.default_sources). [`get()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.get) fetches the one page
it is given, refuses official and Pro pages, and returns the chart as a
[`Song`](_autosummary/songleaf.model.html.md#songleaf.model.Song) keyed `ug:<id>` (see [`ug_key()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.ug_key)).

It is also the `ug` entry of [`songleaf.online.WEB_SITES`](_autosummary/songleaf.online.html.md#songleaf.online.WEB_SITES), for
[`songleaf.online.import_url()`](_autosummary/songleaf.online.html.md#songleaf.online.import_url): [`candidate_for()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.candidate_for) claims a UG URL,
[`extract()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.extract) reads it. Its `fetch` is the one an import uses unless the
caller gives another (one plain request that stays on UG).

* **Parameters:**
  * **fetch** ([`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]) – `url -> html`; the default makes one plain HTTPS request.
  * **enabled** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Whether fetching is allowed; defaults to `SONGLEAF_UG_URL=1`,
    read when asked (so a process can turn it on after import).

#### candidate_for(url)

The page at a UG *url*, to [`extract()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.extract) (`None` for another host).

Raises `ValueError` when the URL is not plain, and [`RefusedPage`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.RefusedPage) for
an official or Pro page. Whether fetching is on is checked by [`extract()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.extract),
so a page already kept is still found while it is off.

#### extract(candidate, `*`, fetch=None)

The chart of a [`candidate_for()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.candidate_for) page as a song (`ValueError` when off).

#### find(query, `*`, limit=0, fetch=None)

Nothing, as [`search()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.UltimateGuitarURLSource.search): a web search never asks UG.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)

#### get(url)

The chart at *url* as a song (raises [`RefusedPage`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.RefusedPage), or `ValueError` when off).

#### search(\*args, \*\*kwargs)

Nothing: this source reads the one page it is given and never searches UG.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)

### songleaf.ultimate_guitar.chart_from_html(page, `*`, url='')

The chart in a UG page’s HTML (its `.js-store` element); see [`chart_from_store()`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.chart_from_store).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.ultimate_guitar.chart_from_store(store, `*`, url='')

The chart in a UG page’s store: `{"id", "text", "title", "artist", "key", "capo", "type", "url"}`.

Raises [`RefusedPage`](_autosummary/songleaf.ultimate_guitar.html.md#songleaf.ultimate_guitar.RefusedPage) for an official or Pro page, or one with no text chart.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### songleaf.ultimate_guitar.fetch_page(url)

The HTML at *url*: one honest request, no retries, no browser disguise.

Only https ultimate-guitar.com URLs are fetched, and a redirect anywhere else is refused.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.ultimate_guitar.is_ultimate_guitar_url(url)

Whether *url* is on ultimate-guitar.com (any subdomain).

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### songleaf.ultimate_guitar.refusal(url='', `*`, tab_type='')

Why songleaf will not read this UG page, or `""` when it may.

Only URLs on ultimate-guitar.com are judged; any other URL gets `""`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.ultimate_guitar.safe_page_url(url)

*url*, rebuilt from its parts, if it is a plain https URL on ultimate-guitar.com.

Raises `ValueError` otherwise: another scheme or host, user info, backslashes,
whitespace or control characters (where URL parsers disagree).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.ultimate_guitar.tab_id(url)

The tab’s numeric id from a UG URL (`.../song-chords-123` -> `"123"`), or `""`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.ultimate_guitar.ug_key(url)

The store key of a UG chart (`ug:<id>`), or `""` when *url* names none.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### songleaf.ultimate_guitar.url_source_enabled()

Whether this process may fetch UG pages (`SONGLEAF_UG_URL=1`).

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)


# _autosummary/songleaf.viewed.html.md

# songleaf.viewed

Each viewer’s *Viewed* list: the songs they opened, the most recent first.

Kept on the server, one JSON document per viewer under the data root
(`library/viewed/<viewer>.json`: `{"views": {song key: seconds since the epoch}}`).
A viewer is whoever the host says is asking (the platform’s user id, under enlace); the
file is named after a hash of that id ([`viewer_file_stem()`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.viewer_file_stem)), so no identity is
written to disk in the clear. With no identity (a local run, or a host with no login),
everyone shares one list, `anyone`.

Viewed is not a list of the library: it is never in `groups.json`, a song leaves it
without leaving any list, and leaving it does not delete the song.

```pycon
>>> import tempfile
>>> root = tempfile.mkdtemp()
>>> _ = record_view("x:1", root=root, at=100.0)
>>> _ = record_view("x:2", root=root, at=200.0)
>>> [v["key"] for v in read_viewed(root=root)]
['x:2', 'x:1']
>>> remove_view("x:2", root=root)
200.0
>>> [v["key"] for v in read_viewed(root=root)], read_viewed(user="someone", root=root)
(['x:1'], [])
```

### Module Attributes

| [`ANYONE`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.ANYONE)    | The file stem of the list everyone shares when the host names no viewer.         |
|------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`MAX_VIEWS`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.MAX_VIEWS) | The most songs one Viewed list keeps; opening one more forgets the least recent. |

### Functions

| [`drop_everywhere`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.drop_everywhere)(key, \*[, root])       | Take `key` out of every viewer's list (the song was deleted); returns how many held it.         |
|-----------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| [`read_viewed`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.read_viewed)(\*[, user, root])          | `user`'s Viewed list, the most recent first: `[{"key", "viewed_at"}]`.                          |
| [`record_view`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.record_view)(key, \*[, user, at, root]) | Put `key` at the top of `user`'s Viewed list (or at time `at`); returns the time used.          |
| [`remove_view`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.remove_view)(key, \*[, user, root])     | Take `key` out of `user`'s Viewed list; returns when it was viewed, `None` if it was not there. |
| [`viewer_file_stem`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.viewer_file_stem)(user)                 | The file name (without `.json`) of `user`'s list: a hash of the id, never the id.               |

### songleaf.viewed.ANYONE *= 'anyone'*

The file stem of the list everyone shares when the host names no viewer.

### songleaf.viewed.MAX_VIEWS *= 2000*

The most songs one Viewed list keeps; opening one more forgets the least recent.

### songleaf.viewed.drop_everywhere(key, `*`, root=None)

Take `key` out of every viewer’s list (the song was deleted); returns how many held it.

```pycon
>>> import tempfile
>>> root = tempfile.mkdtemp()
>>> _ = record_view("x:1", root=root); _ = record_view("x:1", user="b", root=root)
>>> drop_everywhere("x:1", root=root), read_viewed(user="b", root=root)
(2, [])
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### songleaf.viewed.read_viewed(`*`, user=None, root=None)

`user`’s Viewed list, the most recent first: `[{"key", "viewed_at"}]`.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### songleaf.viewed.record_view(key, `*`, user=None, at=None, root=None)

Put `key` at the top of `user`’s Viewed list (or at time `at`); returns the time used.

`at` puts a song back where it was (an undo of [`remove_view()`](_autosummary/songleaf.viewed.html.md#songleaf.viewed.remove_view)).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### songleaf.viewed.remove_view(key, `*`, user=None, root=None)

Take `key` out of `user`’s Viewed list; returns when it was viewed, `None` if it was not there.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### songleaf.viewed.viewer_file_stem(user)

The file name (without `.json`) of `user`’s list: a hash of the id, never the id.

```pycon
>>> viewer_file_stem(None), viewer_file_stem("")
('anyone', 'anyone')
>>> stem = viewer_file_stem("user-1234")
>>> stem.startswith("u-") and len(stem) == 34 and "1234" not in stem
True
>>> stem == viewer_file_stem("user-1234") != viewer_file_stem("other")
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# ai-agents.html.md

# For AI agents

`songleaf` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Instruction files

Files agents read before working in this repository.

- [`.claude/CLAUDE.md`](https://github.com/thorwhalen/songleaf/tree/HEAD/.claude/CLAUDE.md): read by Claude Code

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://thorwhalen.github.io/songleaf/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`songleaf.md`](https://thorwhalen.github.io/songleaf/songleaf.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://thorwhalen.github.io/songleaf/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-23 19:09 UTC** from commit 7f86e42 on branch main, for **songleaf 0.0.48** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.48) is behind the latest release on PyPI (0.0.49): `pip install songleaf` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 7f86e42755b66b2101a250733c85b404a1e529d3 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 51414782345                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 7f86e42755b66b2101a250733c85b404a1e529d3 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #8e3c00                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.0.49, newer than the documented version (0.0.48).

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout 7f86e42755b66b2101a250733c85b404a1e529d3
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


