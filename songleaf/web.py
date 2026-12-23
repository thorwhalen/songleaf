"""The web surface: a JSON API over :mod:`songleaf.tools`, the sheet as a PDF, and the page.

``mk_app()`` is a FastAPI app; mount it anywhere (``/api/songleaf`` on
apps.thorwhalen.com). Its routes:

- ``GET /search?q=&limit=``: one query over your lists' names, titles, artists and lyrics
  (``tools.search``): each song once, tagged with where it matched (``match``: ``list``,
  ``title``, ``artist``, ``lyrics``, in that order), with the matched words as spans and,
  for lyrics, the line that matched. ``title=``, ``artist=``, ``lyrics=`` narrow instead
  (songs matching every field given), as before. ``web=always`` also looks online, once
  (the page's "Search the web" control), only in an app built with ``web_on_request``
- ``GET /web``: whether this app can search the web on request (``available``), the sites it
  asks (as a page names them), and why not when it cannot
- ``GET /songs``: the stored songs, with title and artist
- ``DELETE /songs?key=``: remove one from them, its lists and every Viewed list (``tools.forget``)
- ``GET /viewed``: the songs the viewer opened, the most recent first (``tools.viewed``);
  ``POST /viewed?key=[&at=]`` records an opening (``at``: put it back where an undo found
  it), ``DELETE /viewed?key=`` takes a song out (it stays stored and in its lists). The
  viewer is ``request.state.user_id`` as the host sets it (enlace_auth does, behind a
  login); without one, everyone shares one list. The id is only hashed into a file name
  (:mod:`songleaf.viewed`), never stored
- ``GET /groups``, ``PUT /groups``: the library's lists (zodal-groups calls them groups), a
  snapshot with a revision (:mod:`songleaf.library`); a save from a stale revision is a 409
  carrying the current lists
- ``GET /layouts``: the layout options a sheet can combine, the controls that choose them
  in plain words (:data:`LAYOUT_CONTROLS`), and the default colours
- ``GET /song?key=``: the song as JSON (``tools.song``): text, chords, sections, its
  key and a chord table for every key it can move to; the page draws it as text
- ``PUT /media``: ``{"key", "youtube", "spotify"}`` links the song's recording (an id or a
  link; ``""`` leaves one as it is, ``"-"`` removes it): ``tools.media``
- ``POST /sync``: ``{"key", "lrc"}`` times the song's lines from an LRC's text, or
  ``{"key", "lrclib": true}`` asks LRCLIB; only the times are kept (``tools.sync``). The page
  plays the recording in Read view and scrolls with it
- ``GET /song.cho?key=&transpose=``, ``GET /song.txt?key=&transpose=``: the song as a ChordPro
  or a chords-over-lyrics text download (``tools.export``)
- ``GET /sheet?key=&...``: render the sheet; its title, artist, font size and pages,
  and a ``version`` that changes with what the song holds
- ``GET /sheet.pdf?key=&...``: the sheet itself
- ``GET /sheet.png?key=&...&page=``: one page of it as an image, for browsers that
  show no PDF inline (Android's)

The sheet routes take the parameters of :class:`SheetRequest`: ``layout``,
``transpose`` (semitones), ``scale`` (of the size that fills the page), and the
colours, opacities and chord size the page's reader uses.
- ``GET /ui/app.js``, ``GET /ui/style.css``: the page's script and style

The page is a two-path shell (:func:`page_shell`) that loads its script and
style from ``/ui/``, so it changes with this package, not with the host. The app
carries no authentication: the host gates it.

Run alone, ``/ui/{name}`` serves the page. Under enlace, a host can instead have enlace
serve it: ``[page_from_package]`` in the host's ``app.toml`` with ``package = "songleaf"``,
``assets = "data/web"`` and ``shell = "songleaf.web:page_shell"`` (so the shell stays
this package's own, the one place it lives), and no committed ``frontend/index.html``.
enlace answers first; anything it does not serve falls through to this app, so the
``/ui/`` route stays. A UI change then ships by bumping the host's songleaf pin alone.

A rendered sheet and its page images are kept in memory (the last
``sheet_cache_size`` of each), so the page's requests for one sheet render it once.

Only what a request can get wrong becomes a 4xx: an unknown song (404), a bad
layout or page (400, 404). A corpus that is not on the machine is a 503 saying
where to put it. Anything else is a bug and stays a 500.

Requires ``pip install songleaf[web]`` (FastAPI, pypdfium2). Importing :mod:`songleaf` does
not import this module.
"""

from __future__ import annotations

import hashlib
import html
import io
import json
import os
import tempfile
import re
import threading
import time
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from starlette.requests import (
    Request,
)  # module level: FastAPI resolves annotations here

from songleaf import library, tools
from songleaf.render import (
    FONTS_DIR,
    LAYOUT_OPTIONS,
    DenseStyle,
    layout_named,
    layout_spec,
    make_renderer,
    on_paper,
)
from songleaf.sources import SongNotFound, SourceUnavailable

#: Failures a request can cause, and the HTTP status each becomes. Nothing broader:
#: a KeyError or ValueError from a bug must not read as "not found" or "your fault".
ERROR_STATUS = {SongNotFound: 404, SourceUnavailable: 503}
_UI_FILES = {
    "app.js": "text/javascript",
    "style.css": "text/css",
    "bookmarklet.js": "text/javascript",  # the Ultimate Guitar bookmarklet's source (songleaf#28)
    # zodal-groups (model + vanilla renderers), bundled: see misc/vendor/README.md
    "vendor/zodal-groups.js": "text/javascript",
    "vendor/zodal-groups.css": "text/css",
}
#: How the page offers the layout options, in plain words: one control per thing an option
#: sets, each a list of ``(option, label)`` choices, ``""`` being the default layout's own.
#: Every option of :data:`songleaf.render.LAYOUT_OPTIONS` but ``dense`` is in exactly one
#: control, so the page holds no copy and a new option shows up as soon as it is named here.
LAYOUT_CONTROLS: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    (
        "chords",
        "Chords",
        (("", "Above"), ("overlap", "On the words"), ("inline", "In the line")),
    ),
    (
        "packing",
        "Rows",
        (
            ("", "Fill each row"),
            ("packed", "Break at rhymes"),
            ("lines", "One line a row"),
        ),
    ),
    ("columns", "Columns", (("", "One"), ("two-column", "Two"))),
    ("shading", "Shade sections", (("", "Off"), ("shaded", "On"))),
    (
        "diagrams",
        "Chord diagrams",
        (("", "None"), ("piano", "Piano"), ("guitar", "Guitar")),
    ),
    ("score", "Score snippet", (("", "Off"), ("score", "On"))),
    ("lyrics", "Lyrics", (("", "Shown"), ("chords-only", "Chords only"))),
    (
        "stanzas",
        "Stanzas",
        (("", "Split anywhere"), ("stanzas", "Kept whole, balanced")),
    ),
)
#: How the reader's settings map onto layout options, so a sheet starts as the song reads:
#: ``{setting: {value: option}}`` (values as strings). Served by ``/layouts`` as ``from_reader``.
READER_LAYOUT: dict[str, dict[str, str]] = {
    "chordMode": {"inline": "inline"},
    "columns": {"2": "two-column"},
    "shade": {"true": "shaded"},
}
_MAX_LIMIT = 50
#: The fields of a ``POST /import`` body (``text`` first, the rest optional).
_IMPORT_FIELDS = ("text", "title", "artist", "url", "key", "capo", "format")
#: An LRC longer than this is refused (one is a few KB).
MAX_LRC_CHARS = 100_000
_MAX_QUERY_CHARS = 200  # a remembered line, not a pasted song
_CLOCK_SLACK_SECONDS = (
    300  # an undo's ``at`` may be this far ahead of the server's clock
)
#: A song may change at any time: the browser may keep it, and asks about it at each use.
_ASK_AGAIN = {"Cache-Control": "private, no-cache"}
_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}")
#: Allowed ranges of the numeric sheet parameters: (low, high).
SHEET_LIMITS = {
    "transpose": (-11, 11),
    "scale": (0.3, 3.0),
    "lyric_alpha": (0.0, 1.0),
    "chord_alpha": (0.0, 1.0),
    "chord_scale": (0.3, 1.5),
}


@dataclass(frozen=True)
class SheetRequest:
    """What a sheet is made from: the song, its layout and the reader's look.

    Empty colours and a zero ``chord_scale`` keep the layout's own. Opacities are
    blended onto white paper. Frozen, so with the song's content it is the render cache's key.
    """

    key: str
    layout: str = "dense"
    transpose: int = 0
    scale: float = 1.0
    lyric_color: str = ""
    lyric_alpha: float = 1.0
    chord_color: str = ""
    chord_alpha: float = 1.0
    chord_scale: float = 0.0

    def checked(self) -> SheetRequest:
        """This request in its one spelling, or ``ValueError`` naming what is wrong."""
        for name, (low, high) in SHEET_LIMITS.items():
            value = getattr(self, name)
            if name == "chord_scale" and value == 0:
                continue
            if not low <= value <= high:
                raise ValueError(f"{name} goes from {low:g} to {high:g}, got {value:g}")
        for name in ("lyric_color", "chord_color"):
            if getattr(self, name) and not _COLOR_RE.fullmatch(getattr(self, name)):
                raise ValueError(f"{name} is #rrggbb, got {getattr(self, name)!r}")
        return replace(
            self,
            layout=layout_spec(self.layout),
            lyric_color=self.lyric_color.lower(),
            chord_color=self.chord_color.lower(),
        )

    def renderer(self):
        """The ``(song, output) -> dict`` renderer this request describes."""
        layout = layout_named(self.layout)
        style, base = {}, DenseStyle()
        if self.lyric_color or self.lyric_alpha < 1:
            style["lyric_color"] = on_paper(
                self.lyric_color or base.lyric_color, self.lyric_alpha
            )
        if self.chord_color or self.chord_alpha < 1:
            style["chord_color"] = on_paper(
                self.chord_color or base.chord_color, self.chord_alpha
            )
        if self.chord_scale:
            style["chord_scale"] = self.chord_scale
        layout = replace(layout, style=replace(layout.style, **style))
        return make_renderer(layout, scale=self.scale)


def _digest(*parts) -> str:
    """The same for the same ``parts`` in any process, and another when any of them changed."""
    said = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(said).hexdigest()[:32]


@dataclass(frozen=True)
class _StoredSong:
    """A song as it is stored now. It is equal to another one that holds the same."""

    key: str
    digest: str
    song: object = field(compare=False, repr=False)


def _code_digest() -> str:
    """The same as long as the code and the fonts of this package are: others draw otherwise."""
    here = Path(__file__).parent
    drawn_with = sorted([*here.glob("[!.]*.py"), *FONTS_DIR.glob("[!.]*")])
    said = hashlib.sha256()
    for path in drawn_with:
        said.update(path.read_bytes())
    return said.hexdigest()


def mk_app(
    *,
    sources=None,
    store=None,
    title: str = "songleaf",
    library_root: str | None = None,
    sheet_cache_size: int = 32,
    image_cache_size: int = 8,
    image_scale: float = 2.0,
    get_json=None,
    web_search: str = "off",
    web_on_request: bool = False,
    web_cooldown: float = 5.0,
    fetch=None,
):
    """The FastAPI app. ``sources`` and ``store`` are the seams of :mod:`songleaf.tools`;
    ``library_root`` is where the groups are kept (default: the data root).

    ``web_search`` is the web mode of ``/search`` and ``/sheet`` (:mod:`songleaf.online`):
    ``off`` by default, because the page searches as the reader types and a search that
    goes online would make requests, and keep songs, for every half-typed query.
    ``web_on_request`` lets the page ask once, explicitly (``/search?web=always``, the
    "Search the web" control; songleaf#62): the sites asked are the configured ones
    (``$SONGLEAF_WEB_SITES``, else LRCLIB), and it needs the ``online`` extra. ``fetch``
    (``url -> text``) is how those requests are made (default: ``online.polite_fetch``).
    ``web_cooldown`` is the seconds a viewer must wait between two such requests (a
    stuck or repeated press gets a 429 with ``Retry-After``; 0 turns it off): each press
    makes requests to the sites and writes to the store every viewer shares.

    ``image_scale`` is pixels per PDF point for ``/sheet.png`` (2: an A4 page is
    1190 pixels wide, sharp on a phone). ``get_json`` is how ``POST /sync`` reaches
    LRCLIB (``songleaf.timing.GetJson``; default: one HTTPS request).
    """
    from fastapi import Body, Depends, FastAPI, HTTPException, Query
    from starlette.concurrency import run_in_threadpool
    from fastapi.responses import JSONResponse, Response

    app = FastAPI(title=title)
    pdfium_lock = threading.Lock()  # pdfium is not thread-safe; reportlab needs none
    web_pressed: dict[str, float] = {}  # viewer -> time of their last web search
    web_lock = threading.Lock()

    for error_type, status in ERROR_STATUS.items():

        def handler(request, error, status=status):
            return JSONResponse({"detail": str(error)}, status_code=status)

        app.add_exception_handler(error_type, handler)

    @app.get("/search")
    def search(
        request: Request,
        q: str = Query("", max_length=_MAX_QUERY_CHARS),
        title: str = "",
        artist: str = "",
        lyrics: str = "",
        limit: int = Query(20, ge=1, le=_MAX_LIMIT),
        list_songs: int = Query(3, ge=0, le=_MAX_LIMIT),
        web: str = Query("", pattern="^(always)?$"),
    ) -> list[dict]:
        q, title, artist, lyrics = (text.strip() for text in (q, title, artist, lyrics))
        if not (q or title or artist or lyrics):
            return []
        from songleaf import online

        mode = web_search
        if web:
            if not web_on_request:
                raise HTTPException(403, "This app does not search the web on request")
            reason = "" if fetch else online.unavailable_reason()
            try:
                online.web_sites()
            except ValueError as error:  # a misspelt $SONGLEAF_WEB_SITES
                reason = reason or str(error)
            if reason:
                raise HTTPException(503, reason)
            if web_cooldown > 0:
                viewer, now = viewer_of(request), time.monotonic()
                with web_lock:
                    wait = web_pressed.get(viewer, -web_cooldown) + web_cooldown - now
                    if wait <= 0:
                        web_pressed[viewer] = now
                if wait > 0:
                    raise HTTPException(
                        429,
                        f"Searched the web a moment ago; try again in {wait:.0f} s",
                        headers={"Retry-After": str(max(1, round(wait)))},
                    )
            mode = web
        if title or artist or lyrics:  # the narrower search: no lists
            return tools.search(
                q,
                title=title,
                artist=artist,
                lyrics=lyrics,
                limit=limit,
                web=mode,
                sources=sources,
                store=store,
                fetch=fetch,
            )
        return tools.search(
            q,
            limit=limit,
            list_songs=list_songs,
            web=mode,
            sources=sources,
            store=store,
            library_root=library_root,
            fetch=fetch,
        )

    @app.get("/web")
    def web_status() -> dict:
        from songleaf import online

        reason = "" if web_on_request else "off in this app"
        reason = reason or ("" if fetch else online.unavailable_reason())
        try:
            sites = [online.site_label(site) for site in online.web_sites()]
        except ValueError as error:  # a misspelt $SONGLEAF_WEB_SITES
            sites, reason = [], reason or str(error)
        return {"available": not reason, "sites": sites, "reason": reason}

    @app.get("/viewed")
    def viewed(request: Request) -> list[dict]:
        return tools.viewed(
            user=viewer_of(request), store=store, library_root=library_root
        )

    @app.post("/viewed")
    def view(request: Request, key: str, at: float = Query(0.0, ge=0)) -> dict:
        if at > time.time() + _CLOCK_SLACK_SECONDS:
            raise HTTPException(400, "at is in the future")
        return tools.view(
            key, user=viewer_of(request), at=at, store=store, library_root=library_root
        )

    @app.delete("/viewed")
    def unview(request: Request, key: str) -> dict:
        result = tools.unview(key, user=viewer_of(request), library_root=library_root)
        if not result["removed"]:
            raise SongNotFound(f"{key!r} is not in your Viewed list")
        return result

    @app.post("/import")
    def import_text(payload: dict = Body(...)) -> dict:
        """Store pasted text: ``{"text", "title", "artist", "url", "key", "capo", "format"}`` (only ``text`` is required).

        The Ultimate Guitar bookmarklet fills the page's paste form, and the reader's
        own press of Import sends it here: this route never fetches anything, and it
        refuses official and Pro UG URLs (``songleaf.ultimate_guitar.refusal``).
        """
        fields = {k: payload.get(k, "") for k in _IMPORT_FIELDS}
        if not all(isinstance(v, str) for v in fields.values()):
            raise HTTPException(400, f"{', '.join(_IMPORT_FIELDS)} must be strings")
        try:
            return tools.import_text(**fields, store=store)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    def store_now():
        from songleaf.store import song_store

        return song_store() if store is None else store

    def stored_song(payload: dict) -> str:
        key = payload.get("key")
        if not isinstance(key, str) or not key:
            raise HTTPException(400, "key must be a song key")
        if key not in store_now():
            raise SongNotFound(f"{key!r} is not among the stored songs")
        return key

    @app.put("/media")
    def set_media(payload: dict = Body(...)) -> dict:
        key = stored_song(payload)
        ids = {name: payload.get(name, "") for name in ("youtube", "spotify")}
        if not all(
            isinstance(v, str) and len(v) <= _MAX_QUERY_CHARS for v in ids.values()
        ):
            raise HTTPException(400, "youtube and spotify must be short strings")
        try:
            return tools.media(key, **ids, store=store_now(), sources=sources)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.post("/sync")
    async def sync(payload: dict = Body(...)) -> dict:
        key = stored_song(payload)
        lrc, lrclib = payload.get("lrc", ""), payload.get("lrclib", False)
        if not isinstance(lrc, str) or not isinstance(lrclib, bool):
            raise HTTPException(400, "lrc must be a string and lrclib true or false")
        if len(lrc) > MAX_LRC_CHARS:
            raise HTTPException(
                400, f"The LRC is too long (over {MAX_LRC_CHARS} characters)"
            )
        try:  # LRCLIB is a network call: off the event loop
            return await run_in_threadpool(
                tools.sync,
                key,
                lrc=lrc,
                lrclib=lrclib,
                store=store_now(),
                sources=sources,
                get_json=get_json,
            )
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/songs")
    def songs() -> list[dict]:
        return stored_songs(store=store)

    @app.delete("/songs")
    def forget(key: str) -> dict:
        result = tools.forget(key, store=store, library_root=library_root)
        if not result["deleted"]:
            raise SongNotFound(f"{key!r} is not among the stored songs")
        return result

    @app.get("/layouts")
    def layouts() -> dict:
        # ``sets``: what an option changes; two that change the same thing exclude each other
        labels = {
            option: label
            for _, _, choices in LAYOUT_CONTROLS
            for option, label in choices
            if option
        }
        options = [
            {"name": name, "sets": sorted(changes), "label": labels.get(name, name)}
            for name, changes in LAYOUT_OPTIONS.items()
            if name != "dense"
        ]
        controls = [
            {
                "name": name,
                "label": label,
                "choices": [{"option": o, "label": text} for o, text in choices],
            }
            for name, label, choices in LAYOUT_CONTROLS
        ]
        base = DenseStyle()
        style = {
            "lyric_color": base.lyric_color,
            "chord_color": base.chord_color,
            "chord_scale": base.chord_scale,
        }
        return {
            "default": "dense",
            "options": options,
            "controls": controls,
            "from_reader": READER_LAYOUT,
            "style": style,
            "limits": SHEET_LIMITS,
        }

    @app.get("/song")
    def song(key: str) -> dict:
        return tools.song(key, sources=sources, store=store)

    def exported(key: str, format: str, transpose: int) -> Response:
        from songleaf.export import FORMATS

        result = tools.export(
            key, format=format, transpose=transpose, sources=sources, store=store
        )
        _, extension, media_type = FORMATS[format]
        name = " - ".join(filter(None, (result["artist"], result["title"]))) or "song"
        if transpose:
            name += f" ({transpose:+d})"
        return Response(
            result["text"],
            media_type=media_type,
            headers={
                "Content-Disposition": "attachment; filename*=UTF-8''"
                + quote(f"{name}.{extension}", safe=""),
                **_ASK_AGAIN,
            },
        )

    _transpose = Query(
        0, ge=SHEET_LIMITS["transpose"][0], le=SHEET_LIMITS["transpose"][1]
    )

    @app.get("/song.cho")
    def song_chordpro(key: str, transpose: int = _transpose):
        return exported(key, "chordpro", transpose)

    @app.get("/song.txt")
    def song_text(key: str, transpose: int = _transpose):
        return exported(key, "text", transpose)

    @lru_cache(maxsize=sheet_cache_size)
    def rendered(request: SheetRequest, stored: _StoredSong) -> tuple[bytes, dict]:
        with tempfile.TemporaryDirectory() as tmp:
            output = os.path.join(tmp, "sheet.pdf")
            result = tools.sheet(
                request.key,
                output=output,
                transpose=request.transpose,
                renderer=request.renderer(),
                web="off",
                sources=(),
                store={stored.key: stored.song},  # the very song that was digested
            )
            with open(output, "rb") as file:
                pdf = file.read()
        name = " - ".join(filter(None, (result["artist"], result["title"]))) or "sheet"
        if request.transpose:
            name += f" ({request.transpose:+d})"
        info = {
            **asdict(request),
            "key": result["key"],
            "title": result["title"],
            "artist": result["artist"],
            "font_size": result.get("font_size"),
            "pages": result.get("pages", 1),
            "file_name": name + ".pdf",
            "version": stored.digest,  # for the URLs of its images: another song, another URL
        }
        return pdf, info

    def as_stored(request: SheetRequest) -> tuple[SheetRequest, _StoredSong]:
        """The arguments of ``rendered``: the request in one spelling and with the song's own
        key, so one cache entry, and what the song holds now, so none that is out of date."""
        try:
            request = request.checked()
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        key, song = tools._resolve(
            request.key,
            pick=1,
            refresh=False,
            sources=sources,
            store=store,
            web=web_search,
        )
        stored = _StoredSong(key, _digest(song.to_dict()), song)
        return replace(request, key=key), stored

    code = _code_digest()

    def unless_known(http: Request, what: tuple, draw) -> Response:
        """What ``draw`` returns, or a 304 when the browser has it already.

        ``what`` tells what is drawn, so that a 304 needs no drawing, whichever process
        drew it (the bytes of a PDF differ each time).
        """
        tag = f'"{_digest(code, *what)}"'
        if tag in http.headers.get("if-none-match", ""):
            return Response(status_code=304, headers={**_ASK_AGAIN, "ETag": tag})
        response = draw()
        response.headers.update({**_ASK_AGAIN, "ETag": tag})
        return response

    @lru_cache(maxsize=image_cache_size)  # PNGs are ~10x a PDF's size: keep fewer
    def page_image(request: SheetRequest, stored: _StoredSong, page: int) -> bytes:
        pdf, _ = rendered(request, stored)
        with pdfium_lock:
            return pdf_page_png(pdf, page, scale=image_scale)

    @app.get("/sheet")
    def sheet(request: SheetRequest = Depends()) -> dict:
        return rendered(*as_stored(request))[1]

    @app.get("/sheet.pdf")
    def sheet_pdf(http: Request, request: SheetRequest = Depends()):
        request, stored = as_stored(request)

        def draw():
            pdf, info = rendered(request, stored)
            name = quote(info["file_name"], safe="")
            return Response(
                pdf,
                media_type="application/pdf",
                headers={"Content-Disposition": f"inline; filename*=UTF-8''{name}"},
            )

        return unless_known(http, (asdict(request), stored.digest), draw)

    @app.get("/sheet.png")
    def sheet_png(
        http: Request,
        request: SheetRequest = Depends(),
        page: int = Query(1, ge=1),
    ):
        request, stored = as_stored(request)

        def draw():
            _, info = rendered(request, stored)
            if page > info["pages"]:
                raise HTTPException(
                    404, f"The sheet has {info['pages']} page(s), not {page}"
                )
            return Response(page_image(request, stored, page), media_type="image/png")

        what = asdict(request), stored.digest, page, image_scale
        return unless_known(http, what, draw)

    @app.get("/songbook.pdf")
    def songbook_pdf(
        group: str = Query(..., min_length=1, max_length=_MAX_QUERY_CHARS),
        layout: str = "dense",
        scale: float = Query(
            1.0, ge=SHEET_LIMITS["scale"][0], le=SHEET_LIMITS["scale"][1]
        ),
    ):
        try:
            layout = layout_spec(layout)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        with tempfile.TemporaryDirectory() as tmp:
            output = os.path.join(tmp, "songbook.pdf")
            try:
                result = tools.songbook(
                    group,
                    output=output,
                    layout=layout,
                    scale=scale,
                    library_root=library_root,
                    sources=sources,
                    store=store,
                )
            except LookupError as error:  # no such list, or nothing in it
                raise HTTPException(404, str(error)) from error
            with open(output, "rb") as file:
                pdf = file.read()
        name = quote(result["title"] + " - songbook.pdf", safe="")
        return Response(
            pdf,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"inline; filename*=UTF-8''{name}",
                **_ASK_AGAIN,
            },
        )

    @app.get("/groups")
    def groups() -> dict:
        return library.read_groups(root=library_root)

    @app.put("/groups")
    async def save_groups(request: Request):
        raw = await request.body()
        if len(raw) > library.MAX_BYTES:
            raise HTTPException(413, f"The groups are over {library.MAX_BYTES} bytes")
        try:
            body = json.loads(raw)
        except ValueError as error:
            raise HTTPException(400, "The body is not JSON") from error
        if not isinstance(body, dict):
            raise HTTPException(400, "The body is an object: {revision, snapshot}")
        try:
            return await run_in_threadpool(
                library.save_groups,
                body.get("snapshot"),
                revision=body.get("revision"),
                root=library_root,
                # a member that is not a group must be a stored song (one deleted meanwhile goes)
                keep_item=set(stored_keys(store=store)).__contains__,
            )
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        except library.RevisionConflict as conflict:
            return JSONResponse(
                {"detail": str(conflict), "current": conflict.current}, status_code=409
            )

    @app.get("/ui/{name:path}")
    def ui(name: str):
        if name not in _UI_FILES:
            return JSONResponse({"detail": f"No UI file {name!r}"}, status_code=404)
        body = files("songleaf").joinpath("data", "web", *name.split("/")).read_bytes()
        return Response(body, media_type=_UI_FILES[name])

    return app


def viewer_of(request) -> str:
    """Who is asking, as the host says (``request.state.user_id``), or ``""``: no one in particular.

    Only the host can say: enlace_auth sets it behind a login and strips identity headers
    a client sends, so this never reads a header.
    """
    user = getattr(request.state, "user_id", None)
    return str(user) if user else ""


def stored_keys(*, store=None) -> list[str]:
    """The keys of the stored songs."""
    from songleaf.store import song_store

    return list(song_store() if store is None else store)


def stored_songs(*, store=None) -> list[dict]:
    """Every stored song as ``{key, title, artist}``, by artist then title."""
    from songleaf.store import song_store

    store = song_store() if store is None else store
    rows = []
    for key in store:
        song = store[key]
        rows.append({"key": key, "title": song.title, "artist": song.artist})
    return sorted(rows, key=lambda row: (row["artist"].lower(), row["title"].lower()))


def page_shell(*, api: str, base: str = "", title: str = "songleaf") -> str:
    """The page's HTML: where the page lives (``base``) and where :func:`mk_app` is mounted (``api``).

    >>> "/api/songleaf/ui/app.js" in page_shell(api="/api/songleaf", base="/songleaf")
    True
    """
    config = {"api": api.rstrip("/"), "base": base.rstrip("/"), "title": title}
    config_js = json.dumps(config).replace(
        "<", "\\u003c"
    )  # no "</script>" can close it
    api_attr, title_text = html.escape(config["api"]), html.escape(title)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="color-scheme" content="light dark">
<title>{title_text}</title>
<!-- songleaf page shell, from songleaf.web.page_shell: the script and style load from the API,
     so they upgrade with the package. -->
<script>window.SONGLEAF = {config_js};</script>
<link rel="stylesheet" href="{api_attr}/ui/style.css">
</head>
<body>
<main id="app" aria-live="polite"><p class="muted">Loading…</p></main>
<script src="{api_attr}/ui/app.js"></script>
</body>
</html>
"""


def pdf_page_png(pdf: bytes, page: int = 1, *, scale: float = 2.0) -> bytes:
    """One page (from 1) of a PDF as PNG bytes, ``scale`` pixels per point."""
    import pypdfium2

    buffer = io.BytesIO()
    document = pypdfium2.PdfDocument(pdf)
    try:
        image = document[page - 1].render(scale=scale).to_pil()
        image.save(buffer, format="PNG", optimize=True)
    finally:
        document.close()
    return buffer.getvalue()
