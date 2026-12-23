"""Web expansion: find a song on chord and lyrics sites, extract it, keep it locally.

When the local search finds nothing by title or artist (or when asked), songleaf asks a
list of web *sites*. Each site is a strategy with one interface:

- ``find(query, *, limit, fetch) -> list[Candidate]``: the site's own search;
- ``extract(candidate, *, fetch) -> Song``: one result, in songleaf's own format.

:func:`expand` ranks every site's candidates against the query, extracts the best one
that passes :func:`is_usable`, and writes it to the song store (seam 2) as
``web:<site>:<id>``, with the page URL, site and licence in its provenance.
:class:`StoredWebSource` (the ``web`` source among :func:`songleaf.sources.default_sources`)
searches those stored songs, so the next search for the same song is local and makes no
request.

The list of sites is configuration, not code. :data:`WEB_SITES` is the registry,
:data:`DEFAULT_WEB_SITES` the default list, ``$SONGLEAF_WEB_SITES`` (comma-separated
names) or ``sites=`` override it, and a new site is a new entry: a
:class:`ChartPageSite` (a search URL and a result-link pattern) for most chord sites, or
any object with ``name``, ``license``, ``chords``, ``find`` and ``extract``. Why each
site is or is not in the default list is in ``misc/docs/sources.md``.

Every request goes through ``fetch`` (``url -> text``). The default is
:func:`polite_fetch`: :mod:`scraped.acquire` on its plain urllib transport, robots.txt
enforced, one request per second per host at most, and a User-Agent that says what it
is (no browser disguise). It needs the ``online`` extra (``pip install songleaf[online]``).

Lyrics and charts are copyrighted: what this module fetches is kept in the reader's own
data directory, for personal use, and never belongs in a repository.

>>> site_names("lrclib, chordie")
['lrclib', 'chordie']
>>> web_key("lrclib", "123")
'web:lrclib:123'
"""

from __future__ import annotations

import hashlib
import html as _html
import json
import logging
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Protocol, runtime_checkable
from urllib.parse import quote_plus, urljoin, urlsplit

from songleaf.model import Song
from songleaf.ultimate_guitar import UltimateGuitarURLSource

log = logging.getLogger(__name__)

#: ``url -> text``: how this module reaches the network (inject it to test or to cache).
Fetch = Callable[[str], str]

#: The environment variable choosing the web mode (one of :data:`WEB_MODES`).
WEB_MODE_ENVVAR = "SONGLEAF_WEB_SEARCH"
#: The environment variable listing the sites to ask, comma-separated (see :data:`WEB_SITES`).
WEB_SITES_ENVVAR = "SONGLEAF_WEB_SITES"
#: ``fallback``: only when the local search has no title or artist match; ``always``: every
#: search; ``off``: never.
WEB_MODES = ("fallback", "always", "off")
DEFAULT_WEB_MODE = "fallback"
#: The source name of songs found on the web: their keys are ``web:<site>:<id>``.
WEB_SOURCE = "web"
#: What every request says it is.
USER_AGENT = "songleaf (+https://github.com/thorwhalen/songleaf)"
#: Seconds between two requests to one host, at least (a site's Crawl-delay wins when longer).
MIN_INTERVAL_SECONDS = 1.0
#: Seconds before one request gives up.
TIMEOUT_SECONDS = 20.0
#: Characters of a fetched page kept at most (a chart page is a few hundred KB).
MAX_PAGE_CHARS = 3_000_000
#: How close a candidate's title and artist must be to the query (0-1) to be considered.
MIN_CLOSENESS = 0.6
#: Added to a candidate's closeness when its site gives chords, not lyrics alone.
CHORDS_BONUS = 0.1
#: Results asked of each site: all of them are ranked, so this is not the number kept.
RESULTS_PER_SITE = 20
#: Candidates extracted at most before giving up on a query.
MAX_EXTRACTIONS = 3
#: A usable song has at least this many lyric lines...
MIN_LYRIC_LINES = 4
#: ...and, from a site that gives chords, at least this many chords.
MIN_CHORDS = 4
#: Characters of a candidate id hashed from its URL (sites with no id of their own).
URL_ID_CHARS = 12


class OnlineUnavailable(RuntimeError):
    """The web expansion cannot run here (the ``online`` extra is not installed)."""


class FetchFailed(RuntimeError):
    """A request did not return a page (an HTTP error, a block, a challenge)."""


def web_key(site: str, song_id: str) -> str:
    """The store key of a song found on ``site``: ``web:<site>:<id>``."""
    return f"{WEB_SOURCE}:{site}:{song_id}"


@dataclass(frozen=True)
class Candidate:
    """One search result on a site: what :meth:`WebSite.extract` turns into a song.

    ``payload`` carries what the search already returned (an API that answers with the
    lyrics, say), so extracting it needs no second request. ``license`` overrides the
    site's for this one result (a site that searches other hosts knows each one's).
    ``store_key`` overrides the ``web:<site>:<id>`` key (Ultimate Guitar keeps ``ug:<id>``).
    """

    site: str
    id: str
    title: str
    artist: str = ""
    url: str = ""
    payload: Mapping = field(default_factory=dict, compare=False, repr=False)
    license: str = ""
    store_key: str = ""

    @property
    def key(self) -> str:
        return self.store_key or web_key(self.site, self.id)


@runtime_checkable
class WebSite(Protocol):
    """A site songleaf may search: its own search, and one result as a :class:`Song`."""

    name: str
    license: str
    chords: bool  # whether its songs carry chords (lyrics-only sites rank lower)

    def find(self, query: str, *, limit: int, fetch: Fetch) -> list[Candidate]: ...

    def extract(self, candidate: Candidate, *, fetch: Fetch) -> Song: ...


# A site that can also read a page the reader names has ``candidate_for(url)``: the
# :class:`Candidate` for a URL on its host (raising ``ValueError`` for one it refuses), or
# ``None`` for a URL that is not its own. A site may carry its own ``fetch`` too, used by
# :func:`import_url` when the caller gives none (see :func:`site_for_url`).


# --------------------------------------------------------------------------------------
# Sites


@dataclass(frozen=True)
class LrclibSite:
    """LRCLIB (lrclib.net): an open lyrics API, made for automated clients. Lyrics, no chords.

    One search request answers with the lyrics, so extracting a result costs nothing more.
    Synced lyrics, when there are any, become ``time`` annotations (see
    :func:`songleaf.timing.with_lrc`).
    """

    name: str = "lrclib"
    license: str = "personal"
    chords: bool = False
    base_url: str = "https://lrclib.net"
    label: str = "LRCLIB"  # how a page names it

    def find(self, query: str, *, limit: int, fetch: Fetch) -> list[Candidate]:
        records = json.loads(fetch(f"{self.base_url}/api/search?q={quote_plus(query)}"))
        candidates = []
        for record in records if isinstance(records, list) else ():
            if not isinstance(record, Mapping) or record.get("id") in (None, ""):
                continue  # one odd record does not drop the others
            lyrics = record.get("plainLyrics")
            if record.get("instrumental") or not (
                isinstance(lyrics, str) and lyrics.strip()
            ):
                continue
            candidates.append(self._candidate(record))
        return candidates[:limit]

    def _candidate(self, record: Mapping) -> Candidate:
        return Candidate(
            site=self.name,
            id=str(record["id"]),
            title=str(record.get("trackName") or ""),
            artist=str(record.get("artistName") or ""),
            url=f"{self.base_url}/api/get/{record['id']}",
            payload=record,
        )

    def extract(self, candidate: Candidate, *, fetch: Fetch) -> Song:
        from songleaf.parse import parse_chords_over_lyrics
        from songleaf.timing import with_lrc

        record = candidate.payload or json.loads(fetch(candidate.url))
        meta = {"title": candidate.title, "artist": candidate.artist}
        if record.get("albumName"):
            meta["album"] = str(record["albumName"])
        song = parse_chords_over_lyrics(str(record.get("plainLyrics") or ""), meta=meta)
        synced = record.get("syncedLyrics")
        return with_lrc(song, synced, source=self.name) if synced else song


#: The licence of a search result whose chart songleaf may link to but not keep.
LINK_ONLY = "link-only"


class LinkOnly(ValueError):
    """A page whose chart may be opened but not kept (its host forbids stored copies)."""


@dataclass(frozen=True)
class ChartPageSite:
    """A chord site with a search page and one chart per page: most of them.

    Args:
        name: Registry name, and the ``<site>`` of its keys.
        search_url: The search page, ``{query}`` standing for the URL-quoted query.
            ``""`` for a site with no search of its own: it then only reads pages
            named by URL (:meth:`candidate_for`), on the host of ``home``.
        result_link: A regex over the search page with named groups ``url`` (the
            result's href, relative or absolute) and ``label`` (the link's inner HTML).
        label_separator: Splits a label's text into title and artist (title first).
        license: The licence tag stored with every song from here.
        chords: Whether its pages carry chords.
        page_path: A regex over the path of one of its song pages: a URL on its host
            whose path matches can be imported (:meth:`candidate_for`). ``""``: none.
        home: The site's root URL; its host is the site's when ``search_url`` is ``""``.
        heading: Where a page named by URL says its title and artist: ``"h1"`` (its first
            heading, else its ``<title>``) or ``"title"`` (its ``<title>``, for a site whose
            first heading is a breadcrumb, artist first).
        label: How a page names the site (``""``: its name).
        rehost_path: A regex over a page's path with a named group ``host``: the site a
            page re-hosts (Chordie's ``/chord.pere/<host>/...``). ``""``: pages are its own.
        link_only_hosts: Re-hosted sites whose terms forbid a kept copy. A page from one
            is a link, never a stored chart: its search result is marked
            :data:`LINK_ONLY` and :meth:`extract` refuses it (:class:`LinkOnly`).
    """

    name: str
    search_url: str
    result_link: str
    label_separator: str = r"\s*\xa0+\s*| - "
    license: str = "personal"
    chords: bool = True
    page_path: str = ""
    home: str = ""
    heading: str = "h1"
    label: str = ""
    rehost_path: str = ""
    link_only_hosts: tuple[str, ...] = ()

    def link_only(self, url: str) -> bool:
        """Whether ``url`` is a page re-hosting a site that forbids kept copies.

        >>> chordie = ChartPageSite("c", "", "", rehost_path=r"^/chord\\.pere/(?P<host>[^/]+)/",
        ...                         link_only_hosts=("copies.example",))
        >>> chordie.link_only("https://c.example/chord.pere/www.copies.example/a.html")
        True
        >>> chordie.link_only("https://c.example/chord.pere/other.example/a.html")
        False
        """
        found = self.rehost_path and re.search(self.rehost_path, urlsplit(url).path)
        if not found:
            return False
        host = found.group("host").lower().removeprefix("www.")
        return any(
            host == blocked or host.endswith(f".{blocked}")
            for blocked in self.link_only_hosts
        )

    @property
    def site_url(self) -> str:
        return self.search_url or self.home

    def find(self, query: str, *, limit: int, fetch: Fetch) -> list[Candidate]:
        if not self.search_url:
            return []  # a site that only reads pages named by URL
        page_url = self.search_url.format(query=quote_plus(query))
        page = fetch(page_url)
        found: dict[str, Candidate] = {}
        for match in re.finditer(self.result_link, page, re.DOTALL | re.IGNORECASE):
            url = urljoin(page_url, _html.unescape(match.group("url")))
            if not _same_site(url, page_url):
                continue
            url = canonical_url(url, self.site_url)
            if url in found:
                continue
            title, artist = self._title_and_artist(match.group("label"))
            if title:
                found[url] = Candidate(
                    self.name,
                    url_id(url),
                    title,
                    artist,
                    url,
                    license=LINK_ONLY if self.link_only(url) else "",
                )
            if len(found) >= limit:
                break
        return list(found.values())

    def _title_and_artist(self, label: str) -> tuple[str, str]:
        text = _html.unescape(re.sub(r"<[^>]+>", " ", label)).strip()[:MAX_LABEL_CHARS]
        title, _, artist = (
            part.strip() for part in _split_once(self.label_separator, text)
        )
        return title, artist

    def candidate_for(self, url: str) -> Candidate | None:
        """The song page at ``url``, when it is one of this site's (else ``None``).

        The URL is made canonical first (:func:`canonical_url`), as the search's results
        are, so a song found by a search and the same page imported by URL (with or
        without ``www.``, a ``#fragment``, capitals in the host) are one song. Title and
        artist come from the page itself (:meth:`extract`).
        """
        url = url.strip()
        parts = urlsplit(url)
        if not self.page_path or not _same_site(url, self.site_url):
            return None
        if (
            parts.username
            or parts.password
            or not re.search(self.page_path, parts.path)
        ):
            return None
        url = canonical_url(url, self.site_url)
        return Candidate(self.name, url_id(url), "", url=url)

    def extract(self, candidate: Candidate, *, fetch: Fetch) -> Song:
        from songleaf.importers import import_song

        if self.link_only(candidate.url):
            raise LinkOnly(
                f"{candidate.url} re-hosts a site that forbids kept copies: "
                "open it in a browser, songleaf keeps no copy"
            )
        page = fetch(candidate.url)
        text = chart_text(page)
        if not text:
            raise ValueError(f"No chord chart found on {candidate.url}")
        title, artist = candidate.title, candidate.artist
        if not title:  # a page named by URL: its heading (or <title>) says what it is
            named = page_title(page) if self.heading == "title" else page_heading(page)
            title, artist = self._title_and_artist(named)
        return import_song(text, title=title, artist=artist).song


#: Characters of a title-and-artist label kept at most (a page's <title> can be anything).
MAX_LABEL_CHARS = 200


def canonical_url(url: str, site_url: str) -> str:
    """``url`` as one spelling: https, the host as ``site_url`` spells it, no ``#fragment``.

    >>> canonical_url("https://WWW.Chords.example/a.html#top", "https://chords.example/s")
    'https://chords.example/a.html'
    """
    from urllib.parse import urlunsplit

    parts = urlsplit(url)
    host = urlsplit(site_url).hostname or parts.hostname or ""
    netloc = host if parts.port is None else f"{host}:{parts.port}"
    return urlunsplit(("https", netloc, parts.path or "/", parts.query, ""))


def _split_once(pattern: str, text: str) -> tuple[str, str, str]:
    parts = re.split(f"({pattern})", text, maxsplit=1)
    return (parts[0], parts[1], parts[2]) if len(parts) == 3 else (text, "", "")


def _same_site(url: str, page_url: str) -> bool:
    """Whether ``url`` is an https page on the host of ``page_url`` (results never leave it).

    ``www.`` does not count: ``chordie.com`` and ``www.chordie.com`` are one host.
    """
    a, b = urlsplit(url), urlsplit(page_url)

    def host(parts):
        return (parts.hostname or "").removeprefix("www.")

    return a.scheme == "https" and bool(host(a)) and host(a) == host(b)


_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title\s*>", re.DOTALL | re.IGNORECASE)
_H1_RE = re.compile(r"<h1\b[^>]*>(.*?)</h1\s*>", re.DOTALL | re.IGNORECASE)
#: The ``| Site name`` (or ``| Version #2``) a page title ends with.
_TITLE_SITE_RE = re.compile(r"\s*\|[^|]*$")
#: The kind of page a title names after the song (``chords``, ``tab``...).
_TITLE_KIND_RE = re.compile(
    r"\s+\b(?:chords?|lyrics|tabs?|ukulele|bass|guitar)\b", re.I
)
#: After the kind, `` – Artist`` (kept as `` - Artist``).
_TITLE_ARTIST_RE = re.compile(r"\s*[-\u2013\u2014]\s*(?P<artist>\S.*)$")
#: After the kind, only the site's own words ("and Lyrics for Guitar").
_TITLE_FILLER_RE = re.compile(
    r"(?:\s*(?:chords?|lyrics|tabs?|ukulele|bass|guitar|and|for|with|&|\+|,))*\s*$",
    re.I,
)


def page_heading(page: str) -> str:
    """A song page's own label: its first ``<h1>`` (inner HTML), else :func:`page_title`.

    Chord sites title a song page as their search results label it (title, then
    artist), so :meth:`ChartPageSite._title_and_artist` splits either the same way.

    >>> page_heading("<title>x</title><h1>Paper Boats&nbsp;<a>Invented Band</a></h1>")
    'Paper Boats&nbsp;<a>Invented Band</a>'
    """
    found = _H1_RE.search(page)
    if found and _TAG_RE.sub("", found.group(1)).strip():
        return found.group(1).strip()
    return page_title(page)


def page_title(page: str) -> str:
    """The song a page's ``<title>`` names (``title - artist``), without the site's words.

    >>> page_title("<title>Paper Boats - Invented Band chords | Some Site</title>")
    'Paper Boats - Invented Band'
    >>> page_title("<title>Paper Boats  Chords &ndash; Invented Band | Version #2</title>")
    'Paper Boats - Invented Band'
    >>> page_title("<title>Paper Boats Invented Band Chords and Lyrics for Guitar</title>")
    'Paper Boats Invented Band'
    >>> page_title("<title>Gentle Guitar Rain Chords - Invented Band | Version #1</title>")
    'Gentle Guitar Rain - Invented Band'

    The kind word that ends the song's name is the first one followed only by `` - artist``
    or by the site's own words: a "Guitar" inside the title does not cut it.
    """
    found = _TITLE_RE.search(page)
    if not found:
        return ""
    text = " ".join(_html.unescape(_TAG_RE.sub("", found.group(1))).split())
    text = _TITLE_SITE_RE.sub("", text)[:MAX_LABEL_CHARS]
    for kind in _TITLE_KIND_RE.finditer(text):
        rest = text[kind.end() :]
        artist = _TITLE_ARTIST_RE.match(rest)
        if artist:
            text = f"{text[: kind.start()]} - {artist.group('artist')}"
            break
        if _TITLE_FILLER_RE.fullmatch(rest):
            text = text[: kind.start()]
            break
    return text.strip(" -")


def url_id(url: str) -> str:
    """A short, stable id for a page with no id of its own (a hash of its URL)."""
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:URL_ID_CHARS]


#: Chordie (chordie.com): a chord search engine. Its robots.txt invites every robot and it
#: publishes no terms, but many of its pages re-host other sites' charts (some of which
#: forbid stored copies), so it is not in the default list (see misc/docs/sources.md).
CHORDIE = ChartPageSite(
    name="chordie",
    search_url="https://www.chordie.com/result.php?q={query}",
    result_link=r'<a[^>]+href="(?P<url>/(?:chord|song)\.pere/[^"]+)"[^>]*>(?P<label>.*?)</a>',
    # the title and the artist are two spans apart by &nbsp;: a " - " inside a title is not the split
    label_separator=r"\s*\xa0+\s*",
    page_path=r"^/(?:chord|song)\.pere/",
    # /chord.pere/<host>/... re-hosts <host>; some of those forbid kept copies (sources.md)
    rehost_path=r"^/(?:chord|song)\.pere/(?:chordiearchive\.chordie\.com/chord\.pere/)?(?P<host>[^/]+)/",
    link_only_hosts=("guitartabs.cc", "guitaretab.com"),
    label="Chordie",
)

#: Words of a query that name neither a title nor an artist (``"X by Y chords"``).
QUERY_NOISE = frozenset({"by", "chord", "chords", "lyrics", "tab", "tabs", "song"})
#: How long the list of AZChords artists is kept before it is fetched again (seconds).
ARTISTS_MAX_AGE = 30 * 24 * 3600
_AZ_ARTIST_URL = re.compile(
    r"/(?P<letter>[a-z0-9])/(?P<slug>[a-z0-9]+)-(?:tabs|chords|guitarpro|ukulele|bass)-(?P<id>\d+)\.html$"
)
_AZ_SONG_LINK = re.compile(
    r'<a(?P<attrs>[^>]*)href="(?P<url>/[a-z0-9]/[a-z0-9]+-tabs-\d+/[a-z0-9]+-tabs-\d+\.html)"[^>]*>'
    r"(?P<label>.*?)</a>",
    re.DOTALL | re.IGNORECASE,
)
_AZ_ROW = re.compile(r"<tr\b.*?</tr>", re.DOTALL | re.IGNORECASE)
_AZ_ROW_TITLE = re.compile(
    r"<a[^>]*>(?P<label>[^<]*?)\s+Chords\s*</a>", re.DOTALL | re.IGNORECASE
)


@dataclass(frozen=True)
class AzchordsSite(ChartPageSite):
    """AZChords: it has no search of its own (its box is Google's), so it lists instead.

    Its robots.txt allows the sitemap, the artist pages and the song pages, and bars
    ``/tabs/`` and ``*/chords/*``. :meth:`find` therefore works from an *artist*: it
    spells the query's words as an artist's slug in the sitemap (``neil sedaka`` is
    ``sedakaneil``; the list is kept for :data:`ARTISTS_MAX_AGE`), fetches that artist's
    chords page, and lists its songs, keeping those whose title the other words name.
    A query with no artist in it finds nothing: it does not guess.

    Args:
        sitemap_url: Where the site lists its artist pages.
    """

    sitemap_url: str = ""

    def find(self, query: str, *, limit: int, fetch: Fetch) -> list[Candidate]:
        artists = self._artists(fetch)
        words = _words_of(query)
        found = _artist_in(words, artists)
        if found is None:
            return []
        (letter, slug, artist_id), title_words = found
        page_url = urljoin(self.home, f"{letter}/{slug}-chords-{artist_id}.html")
        page = fetch(page_url)
        artist = self._artist_name(page) or slug
        wanted = "".join(w for w in title_words if w not in QUERY_NOISE)
        candidates: dict[str, Candidate] = {}
        for title, url in _az_songs(page):
            if wanted and wanted not in "".join(_words_of(title)):
                continue
            url = canonical_url(url, self.site_url)
            if url not in candidates:
                candidates[url] = Candidate(self.name, url_id(url), title, artist, url)
            if len(candidates) >= limit:
                break
        return list(candidates.values())

    @staticmethod
    def _artist_name(page: str) -> str:
        found = _TITLE_RE.search(page)
        text = _html.unescape(found.group(1)).strip() if found else ""
        return re.split(r"\s*\((?:Tabs|Chords)[^)]*\)", text)[0].strip()

    def _artists(self, fetch: Fetch) -> dict[str, tuple[str, str, str]]:
        """``{slug: (letter, slug, id)}`` from the sitemap, kept on disk for a month."""
        from songleaf.store import data_dir

        path = os.path.join(data_dir("cache"), f"{self.name}-artists.json")
        try:
            with open(path, encoding="utf-8") as file:
                kept = json.load(file)
            if time.time() - kept["fetched"] < ARTISTS_MAX_AGE and kept["artists"]:
                return {slug: tuple(row) for slug, row in kept["artists"].items()}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        artists = {}
        for url in re.findall(r"<loc>(.*?)</loc>", fetch(self.sitemap_url)):
            match = _AZ_ARTIST_URL.search(url)
            if match:
                letter, slug, artist_id = match.group("letter", "slug", "id")
                artists.setdefault(slug, (letter, slug, artist_id))
        if artists:  # an empty list is a changed sitemap: not worth keeping
            with open(path, "w", encoding="utf-8") as file:
                json.dump({"fetched": time.time(), "artists": artists}, file)
        return artists


def _words_of(text: str) -> list[str]:
    """The lowercase words of ``text`` without accents (``"Beyoncé"`` -> ``"beyonce"``)."""
    import unicodedata

    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", plain.lower())


def _artist_in(words: list[str], artists: Mapping) -> tuple | None:
    """The artist whose slug the longest run of ``words`` spells, and the other words.

    A run spells a slug in reading order (``paper boats`` -> ``paperboats``) or with its
    words reversed (``neil sedaka`` -> ``sedakaneil``: the site files people by surname).
    """
    best = None
    for start in range(len(words)):
        for stop in range(len(words), start, -1):
            run = words[start:stop]
            for spelling in ("".join(run), "".join(reversed(run))):
                row = artists.get(spelling)
                if row and (best is None or len(run) > best[0]):
                    best = (len(run), row, words[:start] + words[stop:])
    return None if best is None else (best[1], best[2])


def _az_songs(page: str) -> Iterable[tuple[str, str]]:
    """``(title, song page path)`` of an artist's chords page, a title's versions included."""
    for row in _AZ_ROW.findall(page):
        titled = _AZ_ROW_TITLE.search(row)
        title = _html.unescape(titled.group("label")).strip() if titled else ""
        if not title:
            continue
        for link in _AZ_SONG_LINK.finditer(row):
            yield title, link.group("url")


#: AZChords (azchords.com): chords over lyrics in ``<pre id="content">``. Its robots.txt
#: allows song and artist pages; it publishes no terms beyond a footer limiting use to
#: "private study, scholarship, research". It lists by artist (see :class:`AzchordsSite`)
#: and reads pages named by URL.
AZCHORDS = AzchordsSite(
    name="azchords",
    search_url="",
    result_link="",
    page_path=r"^/[a-z0-9]/[a-z0-9]+-tabs-\d+/[a-z0-9]+-tabs-\d+\.html$",
    home="https://www.azchords.com/",
    sitemap_url="https://www.azchords.com/assets/sitemap/sitemap_azc_s.xml",
    heading="title",  # its first <h1> is a breadcrumb, artist first
    label="AZChords",
)

#: Every site songleaf knows, by name. A new site is a new entry. ``ug`` never searches:
#: it only reads a page the reader names, and only when ``SONGLEAF_UG_URL=1`` (songleaf#28).
WEB_SITES: dict[str, WebSite] = {
    "lrclib": LrclibSite(),
    "chordie": CHORDIE,
    "azchords": AZCHORDS,
    "ug": UltimateGuitarURLSource(),
}
#: The sites asked when none are configured: those whose terms allow automated access.
DEFAULT_WEB_SITES = ("lrclib", "chordie")


def site_label(site: WebSite) -> str:
    """How a page names ``site``: its ``label`` when it has one, else its name.

    >>> site_label(LrclibSite()), site_label(CHORDIE)
    ('LRCLIB', 'Chordie')
    """
    return getattr(site, "label", "") or site.name


def label_of(site_name: str) -> str:
    """How a page names the site a kept song's provenance names (``""`` for none).

    A registry name, or the name a site writes in provenance (``site_name``: Ultimate
    Guitar's ``ultimate-guitar``); an unknown name is shown as it is.

    >>> label_of("lrclib"), label_of("ultimate-guitar"), label_of("elsewhere"), label_of("")
    ('LRCLIB', 'Ultimate Guitar', 'elsewhere', '')
    """
    if not site_name:
        return ""
    for site in WEB_SITES.values():
        if site_name in (site.name, getattr(site, "site_name", "")):
            return site_label(site)
    return site_name


def site_names(spec: str) -> list[str]:
    """The site names in a comma-separated list (blanks dropped)."""
    return [name.strip() for name in spec.split(",") if name.strip()]


def web_sites(
    sites: str | Sequence | None = None, *, registry: Mapping[str, WebSite] = WEB_SITES
) -> tuple:
    """The sites to ask: ``sites`` (names, comma-separated or a list, or site objects),
    else ``$SONGLEAF_WEB_SITES``, else :data:`DEFAULT_WEB_SITES`."""
    if not sites:
        sites = os.environ.get(WEB_SITES_ENVVAR, "") or DEFAULT_WEB_SITES
    if isinstance(sites, str):
        sites = site_names(sites)
    resolved = []
    for site in sites:
        if isinstance(site, str):
            if site not in registry:
                raise ValueError(
                    f"No web site named {site!r} (known: {', '.join(registry)})"
                )
            site = registry[site]
        resolved.append(site)
    return tuple(resolved)


def web_mode(mode: str = "") -> str:
    """The web mode: ``mode``, else ``$SONGLEAF_WEB_SEARCH``, else :data:`DEFAULT_WEB_MODE`."""
    mode = (
        (mode or os.environ.get(WEB_MODE_ENVVAR, "") or DEFAULT_WEB_MODE)
        .strip()
        .lower()
    )
    if mode not in WEB_MODES:
        raise ValueError(f"The web mode is one of {', '.join(WEB_MODES)}, not {mode!r}")
    return mode


# --------------------------------------------------------------------------------------
# Fetching


@lru_cache(maxsize=1)
def _polite_fetcher():
    try:
        from scraped.acquire import (
            HttpFetcher,
            Politeness,
            RobotsPolicy,
            UrllibTransport,
        )
        from scraped.acquire.fetchers.http import robots_reader
    except ImportError as error:
        raise OnlineUnavailable(
            "Searching the web needs the online extra: pip install 'songleaf[online]'"
            f" (it could not import scraped: {error})"
        ) from error
    transport = (
        UrllibTransport()
    )  # plain HTTP: songleaf does not pretend to be a browser
    return HttpFetcher(
        transport=transport,
        timeout=TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
        robots=RobotsPolicy(
            get_robots_txt=robots_reader(transport), user_agent=USER_AGENT
        ),
        politeness=Politeness(min_interval=MIN_INTERVAL_SECONDS),
    )


def unavailable_reason() -> str:
    """Why this process cannot fetch with :func:`polite_fetch` (no ``online`` extra), or ``""``."""
    try:
        _polite_fetcher()
    except OnlineUnavailable as error:
        return str(error)
    return ""


def polite_fetch(url: str) -> str:
    """The text at ``url``: robots.txt obeyed, paced per host, honest User-Agent.

    Raises :class:`OnlineUnavailable` without the ``online`` extra, scraped's
    ``RobotsDisallowed`` when robots.txt forbids the URL, and :class:`FetchFailed` for a
    response that is not a page.
    """
    if urlsplit(url).scheme != "https":
        raise FetchFailed(f"Only https URLs are fetched, not {url!r}")
    fetcher = _polite_fetcher()  # raises OnlineUnavailable without the extra
    from scraped.acquire import Request

    capture = fetcher(Request(url))
    if not capture.ok:
        raise FetchFailed(f"{url} answered {capture.response.status}")
    return capture.text()[:MAX_PAGE_CHARS]


# --------------------------------------------------------------------------------------
# Extraction


_BLOCK_RE = re.compile(
    r"<(pre|textarea)\b[^>]*>(.*?)</\1\s*>", re.DOTALL | re.IGNORECASE
)
_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")


def text_blocks(page: str) -> list[str]:
    """The preformatted text of a page (``<pre>`` and ``<textarea>`` elements), unescaped."""
    blocks = []
    for match in _BLOCK_RE.finditer(page):
        text = _TAG_RE.sub("", _BR_RE.sub("\n", match.group(2)))
        text = _html.unescape(text).replace("\r\n", "\n").replace("\xa0", " ")
        if text.strip():
            blocks.append(text.strip("\n"))
    return blocks


def chart_counts(song: Song) -> tuple[int, int]:
    """``(lyric lines, chords)`` of a song: what :func:`chart_text` and :func:`is_usable` weigh."""
    lyric_lines = sum(
        1 for line in song.lines() if re.search(r"[^\W\d_]{2}", line.text)
    )
    return lyric_lines, len(song.of_kind("chord"))


def chart_text(page: str) -> str:
    """The chord chart in a chord site's page: of its text blocks, the one that reads best.

    Each ``<pre>`` / ``<textarea>`` is parsed as a song (the importers detect ChordPro,
    Ultimate Guitar markup, OpenSong or chords over lyrics), and the block with the most
    lyric lines and chords together wins; one with no lyrics never does. ``""`` when no
    block holds a chart.
    """
    from songleaf.importers import import_song

    best, best_score = "", 0
    for block in text_blocks(page):
        try:
            lines, chords = chart_counts(import_song(block).song)
        except Exception:  # noqa: BLE001 - one odd block (too long, unparsable) is skipped
            continue
        score = lines + chords if lines else 0
        if score > best_score:
            best, best_score = block, score
    return best


def is_usable(
    song: Song,
    *,
    chords: bool,
    min_lyric_lines: int = MIN_LYRIC_LINES,
    min_chords: int = MIN_CHORDS,
) -> bool:
    """Whether an extracted song is worth keeping: enough lyrics, and chords if promised."""
    lines, found = chart_counts(song)
    return lines >= min_lyric_lines and (found >= min_chords or not chords)


# --------------------------------------------------------------------------------------
# Search, pick, persist


#: A word of the query and a word of a label are the same word from this fuzzy ratio (0-100),
#: for words of :data:`songleaf.match.TYPO_MIN_LENGTH` letters or more.
SAME_WORD_RATIO = 85


def _same_word(a: str, b: str) -> bool:
    from rapidfuzz import fuzz

    from songleaf.match import TYPO_MIN_LENGTH

    if a == b:
        return True
    if min(len(a), len(b)) < TYPO_MIN_LENGTH:
        return False
    return a.startswith(b) or b.startswith(a) or fuzz.ratio(a, b) >= SAME_WORD_RATIO


def _share(words: list[str], others: list[str]) -> float:
    """The fraction of ``words`` that are (typo-tolerantly) among ``others``."""
    if not words:
        return 0.0
    return sum(any(_same_word(w, o) for o in others) for w in words) / len(words)


def closeness(query: str, candidate: Candidate) -> float:
    """How well a candidate names the song the query asks for, 0-1, word by word.

    The smaller of two shares: the query's words found in the candidate's title and
    artist, and the title's words found in the query. Both must be high: a candidate
    whose title is one word of a long query (*Dream* for "silver morning dream river
    song") scores low, and so does a query that names only part of the title. A word
    of four letters or more forgives a typo or an inflection (``rivers``/``river``).

    >>> c = Candidate("s", "1", "Birds of a Feather", "Billie Eilish")
    >>> closeness("birds of a feather billie eilish", c), closeness("birds of a feather", c)
    (1.0, 1.0)
    >>> closeness("silver morning dream river song", Candidate("s", "2", "Dream", "Rivers"))
    0.4
    """
    from songleaf.match import query_words

    asked = query_words(query)
    title = query_words(candidate.title)
    label = title + query_words(candidate.artist)
    return round(min(_share(asked, label), _share(title, asked)), 4)


def find_online(
    query: str,
    *,
    sites: str | Sequence | None = None,
    fetch: Fetch | None = None,
    limit: int = RESULTS_PER_SITE,
    min_closeness: float = MIN_CLOSENESS,
    chords_bonus: float = CHORDS_BONUS,
) -> list[tuple[float, Candidate, WebSite]]:
    """Every site's candidates for ``query``, best first: ``(score, candidate, site)``.

    Each site is asked for ``limit`` results, in its own order, and all of them are
    ranked here: a site's first result is often not the cleanest one. Equal scores go
    to the title and artist with fewer words, then to the sites' order.

    The score is the :func:`closeness` of the candidate, plus ``chords_bonus`` for a
    site that gives chords; candidates below ``min_closeness`` are dropped, ties keep
    the sites' order. A site that fails (offline, robots.txt, a changed page) is logged
    and skipped.
    """
    fetch = fetch or polite_fetch
    ranked = []
    for order, site in enumerate(web_sites(sites)):
        try:
            candidates = site.find(query, limit=limit, fetch=fetch)
        except OnlineUnavailable:
            raise
        except Exception as error:  # noqa: BLE001 - one site down must not stop the others
            log.warning("songleaf: searching %s failed: %s", site.name, error)
            continue
        for rank, candidate in enumerate(candidates):
            near = closeness(query, candidate)
            if near >= min_closeness:
                score = near + (chords_bonus if site.chords else 0.0)
                # equal scores: the plainest label ("X" by "A", not "A - X (Official Video)")
                plain = len(re.findall(r"\w+", f"{candidate.title} {candidate.artist}"))
                ranked.append((score, plain, order, rank, candidate, site))
    ranked.sort(key=lambda r: (-r[0], r[1], r[2], r[3]))
    return [(round(r[0], 4), r[4], r[5]) for r in ranked]


def _with_provenance(song: Song, candidate: Candidate, site: WebSite) -> Song:
    source, _, song_id = candidate.key.partition(":")
    provenance = {
        "source": source,
        "id": song_id,
        "site": song.provenance.get("site")
        or site.name,  # UG: "ultimate-guitar", as pasted
        "url": candidate.url,
        "license": candidate.license or site.license,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    meta = {**song.meta}
    for name, value in (("title", candidate.title), ("artist", candidate.artist)):
        if value and meta.get(name, "Pasted song") == "Pasted song":
            meta[name] = value
    return replace(song, meta=meta, provenance=provenance)


@dataclass(frozen=True)
class Found:
    """The song :func:`expand` kept: its key, the song, and how it was found."""

    key: str
    song: Song
    score: float
    cached: bool  # already stored: no page was fetched for it

    def hit(self):
        """The :class:`~songleaf.sources.Hit` a search reports for it."""
        from songleaf.sources import Hit

        provenance = self.song.provenance
        source, _, song_id = self.key.partition(":")
        return Hit(
            source=source,
            id=song_id,
            title=self.song.title,
            artist=self.song.artist,
            score=min(self.score, 1.0),
            meta={"site": provenance.get("site", ""), "url": provenance.get("url", "")},
        )


def expand(
    query: str,
    *,
    sites: str | Sequence | None = None,
    fetch: Fetch | None = None,
    store: MutableMapping | None = None,
    max_extractions: int = MAX_EXTRACTIONS,
    **find_kwargs,
) -> Found | None:
    """Find ``query`` on the web sites, keep the best usable result, and return it.

    Candidates are tried best first (:func:`find_online`); one already in ``store`` is
    returned as it is, without a request. Otherwise it is extracted, judged
    (:func:`is_usable`), given its provenance and stored under ``web:<site>:<id>``.
    At most ``max_extractions`` are extracted; ``None`` when none is usable.
    """
    from songleaf.store import song_store

    if not query.strip():
        return None
    store = song_store() if store is None else store
    fetch = fetch or polite_fetch
    ranked = find_online(query, sites=sites, fetch=fetch, **find_kwargs)
    tried = 0
    for score, candidate, site in ranked:
        if candidate.license == LINK_ONLY:  # a link, never a kept copy
            log.info("songleaf: %s may be opened, not kept", candidate.url)
            continue
        if candidate.key in store:
            return Found(candidate.key, store[candidate.key], score, cached=True)
        if tried >= max_extractions:
            break
        tried += 1
        try:
            song = site.extract(candidate, fetch=fetch)
        except Exception as error:  # noqa: BLE001 - a bad page: try the next candidate
            log.warning("songleaf: reading %s failed: %s", candidate.url, error)
            continue
        if not is_usable(song, chords=site.chords):
            log.info("songleaf: %s is not a usable song, skipped", candidate.url)
            continue
        song = _with_provenance(song, candidate, site)
        store[candidate.key] = song
        return Found(candidate.key, song, score, cached=False)
    return None


def site_for_url(
    url: str, *, sites: str | Sequence | None = None
) -> tuple[WebSite, Candidate]:
    """The site that reads the page at ``url``, and the page as a :class:`Candidate`.

    Every site with a ``candidate_for`` is asked, in order (default: all of
    :data:`WEB_SITES`, whatever the search list says: naming a page is not a search).
    No request is made. Raises ``ValueError`` when no site reads that URL, or when its
    site refuses it (a URL that is not plain, an official Ultimate Guitar tab); whether
    Ultimate Guitar fetching is on is checked when the page is read.
    """
    if not url.strip():
        raise ValueError("No URL given")
    asked = web_sites(sites) if sites else tuple(WEB_SITES.values())
    readers = [site for site in asked if callable(getattr(site, "candidate_for", None))]
    for site in readers:
        candidate = site.candidate_for(url)
        if candidate is not None:
            return site, candidate
    names = ", ".join(site.name for site in readers) or "none"
    raise ValueError(
        f"No known site reads {url!r} (sites that read pages: {names}). Paste the"
        " chart instead: songleaf import <file>, or the page's 'Paste a song'."
    )


def import_url(
    url: str,
    *,
    sites: str | Sequence | None = None,
    fetch: Fetch | None = None,
    store: MutableMapping | None = None,
    refresh: bool = False,
) -> Found:
    """Read the song page at ``url`` and keep it, like a song a search found.

    The site is found by :func:`site_for_url`; the song is stored under its key
    (``web:<site>:<id>``, or ``ug:<id>`` for Ultimate Guitar) with its provenance, and
    from then on found by local search (:class:`StoredWebSource`). A page already kept
    is not fetched again unless ``refresh``. ``fetch`` defaults to the site's own
    (``site.fetch``) or :func:`polite_fetch`. Raises ``ValueError`` for a page with
    neither lyrics nor chords (no :func:`is_usable` bar: the reader chose this page).
    """
    from songleaf.store import song_store

    site, candidate = site_for_url(url, sites=sites)
    store = song_store() if store is None else store
    if not refresh and candidate.key in store:
        return Found(candidate.key, store[candidate.key], 1.0, cached=True)
    fetch = fetch or getattr(site, "fetch", None) or polite_fetch
    song = site.extract(candidate, fetch=fetch)
    if not any(
        chart_counts(song)
    ):  # the reader chose this page: anything at all is kept
        raise ValueError(f"{candidate.url} holds no lyrics and no chords")
    song = _with_provenance(song, candidate, site)
    store[candidate.key] = song
    return Found(candidate.key, song, 1.0, cached=False)


# --------------------------------------------------------------------------------------
# The local source over what was found


#: The kinds of stored song the reader brought in, and local search finds: found on the web
#: or imported by URL (``web:``), Ultimate Guitar charts (``ug:``), pasted songs (``paste:``).
KEPT_SOURCES = (WEB_SOURCE, "ug", "paste")


def kept_keys(store: Mapping, *, kinds: Iterable = KEPT_SOURCES) -> list[str]:
    """The keys of ``store`` holding songs the reader brought in (see :data:`KEPT_SOURCES`).

    >>> kept_keys({"web:lrclib:1": 0, "paste:ab": 0, "kaggle_chords:9": 0})
    ['web:lrclib:1', 'paste:ab']
    """
    kinds = frozenset(kinds)
    return [key for key in store if key.partition(":")[0] in kinds]


class StoredWebSource:
    """The songs the reader brought in and kept in the song store: searched locally.

    A source like any other (``name`` ``"web"``, ``search``, ``search_tiers``, ``get``):
    it reads the store's keys of the ``kinds`` the reader brought in (found on the web,
    imported by URL, pasted), so a song kept by :func:`expand`, :func:`import_url` or a
    paste is found again with no request. Each hit's ``source`` is its key's own prefix. Title and artist match word by word, as the corpus does
    (:class:`~songleaf.match.WordIndex`: the query inside the title and artist, or the
    title and artist inside the query, typos forgiven); lyrics hold every word.

    Each kept song is read when it is first seen and when it was written again since
    (:func:`~songleaf.store.song_stamp`): a search lists the store's keys and reads only
    the new and the changed ones (title, artist, words). A file that cannot be read is logged and
    skipped, never fatal to a search.

    Args:
        store: The song store (default: :func:`songleaf.store.song_store`, resolved on
            each use, since the data root may move).
        kinds: The key prefixes searched (default :data:`KEPT_SOURCES`). Corpus songs
            cached in the store are not among them: their own source finds them.
    """

    name = WEB_SOURCE

    def __init__(
        self, store: MutableMapping | None = None, *, kinds: Sequence = KEPT_SOURCES
    ):
        self._store = store
        self.kinds = frozenset(kinds)
        # (store id, key) -> (song_stamp, (title, artist, lyric words, site))
        self._index: dict = {}

    @property
    def store(self) -> MutableMapping:
        if self._store is None:
            from songleaf.store import song_store

            return song_store()
        return self._store

    def _store_id(self) -> str:
        if self._store is None:
            from songleaf.store import data_dir

            return data_dir("songs")
        return f"given:{id(self._store)}"

    def _entries(self) -> list[tuple[str, str, str, frozenset, str]]:
        """``(key, title, artist, lyric words, site)`` of every kept song, as it is now."""
        from songleaf.match import query_words
        from songleaf.store import song_stamp

        store, where = self.store, self._store_id()
        keys = kept_keys(store, kinds=self.kinds)
        entries = []
        for key in keys:
            known, entry = self._index.get((where, key), (None, None))
            try:
                stamp = song_stamp(store, key)
                song = store[key] if entry is None or known != stamp else None
            except Exception as error:  # noqa: BLE001 - one bad file must not stop search
                log.warning("songleaf: skipping unreadable %s: %s", key, error)
                continue
            if song is not None:
                entry = (
                    song.title,
                    song.artist,
                    frozenset(query_words(song.text)),
                    song.provenance.get("site", ""),
                )
                self._index[(where, key)] = stamp, entry
            entries.append((key, *entry))
        live = {(where, key) for key in keys}
        for gone in [k for k in self._index if k[0] == where and k not in live]:
            del self._index[gone]
        return entries

    def _hit(self, key: str, title: str, artist: str, score: float, site: str = ""):
        from songleaf.sources import Hit

        source, _, song_id = key.partition(":")
        return Hit(
            source=source,
            id=song_id,
            title=title,
            artist=artist,
            score=round(score, 4),
            meta={"site": site} if site else {},
        )

    def search(
        self,
        query: str = "",
        *,
        title: str = "",
        artist: str = "",
        lyrics: str = "",
        limit: int = 10,
    ) -> list:
        """The kept web songs matching every given constraint, the most query words first."""
        from songleaf.match import covers, query_words, shared_words

        if not (query or title or artist or lyrics):
            return []

        def holds(needle, text):
            return covers(needle, text) or covers(text, needle)

        hits = []
        for key, song_title, song_artist, words, site in self._entries():
            label = f"{song_title} {song_artist}"
            if query and not holds(query, label):
                continue
            if title and not holds(title, song_title):
                continue
            if artist and not holds(artist, song_artist):
                continue
            if lyrics and not set(query_words(lyrics)) <= words:
                continue
            asked = " ".join(filter(None, (query, title, artist))) or lyrics
            score = shared_words(asked, label) / max(len(query_words(asked)), 1)
            hits.append(
                self._hit(key, song_title, song_artist, min(score, 1.0) or 1.0, site)
            )
        hits.sort(key=lambda hit: (-hit.score, hit.id))
        return hits[:limit]

    def search_tiers(self, query: str, *, limit: int = 10) -> dict:
        """The kept web songs by where ``query`` matched (see :func:`songleaf.sources.search_tiers`).

        One pass over the kept songs: a song whose title and artist hold the query (or
        are held by it) is a title match when its title shares a word with the query,
        else an artist match; otherwise a lyrics match when its lyrics hold every word.
        """
        from songleaf.match import covers, query_words, shared_words

        tiers = {"title": [], "artist": [], "lyrics": []}
        asked = query_words(query)
        if not asked:
            return tiers
        for key, song_title, song_artist, words, site in self._entries():
            label = f"{song_title} {song_artist}"
            share = shared_words(query, label) / len(asked)
            if covers(query, label) or covers(label, query):
                kind = "title" if shared_words(query, song_title) else "artist"
                tiers[kind].append(
                    self._hit(key, song_title, song_artist, share or 1.0, site)
                )
            elif set(asked) <= words:
                tiers["lyrics"].append(
                    self._hit(key, song_title, song_artist, 1.0, site)
                )
        for kind in tiers:
            tiers[kind] = sorted(tiers[kind], key=lambda h: (-h.score, h.id))[:limit]
        return tiers

    def get(self, song_id: str) -> Song:
        """The kept song ``web:<song_id>``."""
        return self.get_key(f"{WEB_SOURCE}:{song_id}")

    def get_key(self, key: str) -> Song:
        """The kept song of a whole key, of any of the ``kinds`` (``"paste:<id>"``)."""
        from songleaf.sources import SongNotFound

        if key.partition(":")[0] in self.kinds:
            try:
                return self.store[key]
            except (KeyError, ValueError):
                pass
        raise SongNotFound(f"No song {key!r} is kept here")
