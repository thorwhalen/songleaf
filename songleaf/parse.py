"""Parse chords-over-lyrics text into a :class:`~songleaf.model.Song`.

This is the format most chord sites use, and the one in the Kaggle corpus: a
line of chord symbols, column-aligned over the lyric line it belongs to.

- Each chord is anchored on the syllable under it (a chord over a space moves
  to the start of the next syllable).
- A chord line with no lyric line under it (an intro, a solo) becomes an empty
  text line carrying its chords in order.
- Section headers (``Verse 1:``, ``[Chorus]``, ``Intro 2x: G D``) become
  section annotations; a header with no lines of its own is a *marker*
  (``{"marker": True}``), usually meaning "play that section again".
- ``Capo``, ``Key``/``Tom`` and ``Tuning`` lines become metadata.
- Tablature and decoration lines (``e|--3--|``, ``=====``) are dropped.

>>> song = parse_chords_over_lyrics("Verse 1:\\nC       G\\nHello there my friend")
>>> song.text
'Hello there my friend'
>>> [(a.start, a.body["symbol"]) for a in song.of_kind("chord")]
[(0, 'C'), (8, 'G')]
>>> song.of_kind("section")[0].body["label"]
'Verse 1'
"""

from __future__ import annotations

import re
from collections.abc import Container, Iterable, Mapping

from songleaf.model import Annotation, Song, chord, section

_CHORD_RE = re.compile(
    r"[*.]{0,3}\(?"  # leading marks: *D, ...Dm6
    r"[A-G][#b]?"  # root
    r"(?:maj|min|dim|aug|sus|add|m|M|\+|°|º|ø)?"  # quality
    r"\d{0,2}[M+\-]?"  # extension: 7, 9, 13; Brazilian 7M, 7+, 5-
    r"(?:sus\d{0,2}|(?:maj|add|dim|aug|no|m|b|#|\+|-)\d{1,2}[+\-]?)*"  # b5, sus, add9
    r"(?:/(?:[#b]?\d{1,2}[+\-#b]?|sus\d{0,2}))*"  # stacked: 7/9, 4/7, 5-/7, /b13, 7/9b, 7/sus4
    r"(?:\([^()\s]{1,10}\))*"  # parenthesised alterations: (#9), (4/9), (b5), 7(4)(9)
    r"(?:/[A-G][#b]?)?"  # bass
    r"\)?\*?"
)
# Tokens allowed on a chord line besides chords: bars, repeats, "no chord", stray
# marks, and short notes such as "(riff)" or "(walking bass)".
_FILLER_RE = re.compile(
    r"\|+:?|:?\|+|-+|/+|%|\.+|\*+|[()?]|x|\d{1,2}"
    r"|\(?(?:x\s*\d+|\d+\s*x)\)?|N\.?C\.?|\(\w{1,12}\)?|\w{1,12}\)"
    r"|\w{1,12}:|tab|end|\{\w{1,12}\}"  # notes: "Intro:", "tab", "end", "{Fill}"
    r"|/[A-G][#b]?",  # a bare bass note: "/B"
    re.IGNORECASE,
)
_SECTION_WORDS = (
    r"(?:pr[eé]-?|post-?)?"
    r"(?:intro\w*|intr\.|verses?|verso|estrofa|chorus|refr[aã]o|coro|estribillo|bridge|ponte"
    r"|puente|outro|final|solo|interlude|instrumental|refrain|hook|coda|ending|break"
    r"|tag|riff)"
)
_HEADER_PLAIN_RE = re.compile(
    rf"^\s*(?P<label>{_SECTION_WORDS}(?:\s*\d+)?"
    r"(?:\s*\(?\s*(?:x\s*\d+|\d+\s*x)\s*\)?)?"  # repeats: x2, 2x, (x2)
    r"(?:\s*\([^)]{1,20}\))?)"  # a note: (repeat)
    r"\s*(?::\s*(?P<rest>.*))?$",
    re.IGNORECASE,
)
_HEADER_BRACKET_RE = re.compile(
    rf"^\s*\[\s*(?P<label>{_SECTION_WORDS}[^\]]*)\]\s*(?P<rest>.*)$", re.IGNORECASE
)
# "Intro G D Em": a section word followed directly by its chords, no colon.
_HEADER_INLINE_RE = re.compile(
    rf"^\s*(?P<label>{_SECTION_WORDS}(?:\s*\d+)?)\s*[:.]?\s+(?P<rest>\S.*)$",
    re.IGNORECASE,
)
_CAPO_RE = re.compile(r"^\s*capo\b\D*(\d+)", re.IGNORECASE)
_NO_CAPO_RE = re.compile(r"^\s*(?:no|sem|sin)\s+capo\b.*$", re.IGNORECASE)
_META_RE = re.compile(
    r"^\s*(?P<field>tuning|afina[cç][aã]o|afinaci[oó]n|key|tom|tono)\s*:\s*(?P<value>.+)$",
    re.IGNORECASE,
)
_META_FIELDS = {"tom": "key", "tono": "key", "key": "key"}
_TAB_RE = re.compile(r"[A-Ga-g]?[#b]?\s*[|:]?[-0-9hpbrvx/\\~|*.()\s]+")
_DECORATION_RE = re.compile(r"[=_\-~*.#^\s]{3,}")


def is_chord_token(token: str) -> bool:
    """True if ``token`` reads as a chord symbol (``G``, ``F#m7b5``, ``E7(#9)``, ``C/G``).

    >>> is_chord_token("Bb7(4)(9)"), is_chord_token("A7/sus4"), is_chord_token("Bridge")
    (True, True, False)
    """
    return bool(_CHORD_RE.fullmatch(token))


def _chords_in(token: str) -> list[tuple[int, str]]:
    """The ``(offset in token, chord)`` pairs of a chord token, or of chords joined by ``-``; else ``[]``.

    >>> _chords_in("F#m-E"), _chords_in("(B-E9)"), _chords_in("G"), _chords_in("Bridge")
    ([(0, 'F#m'), (4, 'E')], [(1, 'B'), (3, 'E9')], [(0, 'G')], [])
    """
    if is_chord_token(token):
        return [(0, token)]
    inner = token.strip("()")
    pieces = inner.split("-")
    if len(pieces) < 2 or not all(is_chord_token(p) for p in pieces):
        return []
    start = token.index(inner)
    out, at = [], start
    for piece in pieces:
        out.append((at, piece))
        at += len(piece) + 1
    return out


def is_chord_line(line: str) -> bool:
    """True if every token is a chord or chord-line filler, and at least one is a chord.

    >>> is_chord_line("G   D/F#   Em  (x2)")
    True
    >>> is_chord_line("Bad Dad")
    False
    """
    tokens = line.split()
    return any(_chords_in(t) for t in tokens) and all(
        _chords_in(t) or _FILLER_RE.fullmatch(t) for t in tokens
    )


def _is_tab_line(line: str) -> bool:
    stripped = line.strip()
    if _DECORATION_RE.fullmatch(stripped):
        return True
    looks_like_tab = "|" in stripped or any(ch.isdigit() for ch in stripped)
    return (
        stripped.count("-") >= 4
        and looks_like_tab
        and bool(_TAB_RE.fullmatch(stripped))
    )


def _header(line: str) -> tuple[str, str] | None:
    match = _HEADER_BRACKET_RE.match(line) or _HEADER_PLAIN_RE.match(line)
    if not match:
        match = _HEADER_INLINE_RE.match(line)
        if not (match and is_chord_line(match.group("rest"))):
            return None
    label = " ".join(match.group("label").split()).strip(" :")
    rest = (match.group("rest") or "").strip()
    if rest and all(_FILLER_RE.fullmatch(token) for token in rest.split()):
        return f"{label} {rest}", ""  # "Chorus: x2"
    return label, rest


def _kind(line: str) -> str:
    if not line.strip():
        return "blank"
    if _CAPO_RE.match(line) or _NO_CAPO_RE.match(line) or _META_RE.match(line):
        return "meta"
    if _is_tab_line(line):
        return "tab"
    if _header(line):
        return "header"
    if is_chord_line(line):
        return "chords"
    return "lyric"


def _meta_of(line: str) -> dict:
    if capo := _CAPO_RE.match(line):
        return {"capo": int(capo.group(1))}
    if field := _META_RE.match(line):
        name = field.group("field").lower()
        return {_META_FIELDS.get(name, "tuning"): field.group("value").strip()}
    return {}


def _anchored_chords(chord_line: str, lyric_line: str) -> tuple[str, list]:
    """The stripped lyric text, and its chords as ``(offset, symbol)``."""
    indent = len(lyric_line) - len(lyric_line.lstrip())
    text = lyric_line.strip()
    chords = []
    for match in re.finditer(r"\S+", chord_line):
        for delta, symbol in _chords_in(match.group()):
            offset = min(max(match.start() + delta - indent, 0), len(text))
            while offset < len(text) and text[offset] == " ":
                offset += 1
            chords.append((offset, symbol))
    return text, chords


def _bare_chords(line: str) -> list:
    return [(0, symbol) for token in line.split() for _, symbol in _chords_in(token)]


class SongBuilder:
    """Builds a :class:`Song` from a chart read line by line: its lines, chords and sections.

    Shared by the parsers of both chart notations (this module and
    :mod:`songleaf.chordpro`), which only decide what each line is. A section opened
    with :meth:`open_section` starts at the next line added, and runs to
    :meth:`end_section`, to the next section, or to the end of the song. One with no
    lines of its own is a *marker* ("[Chorus]": play the chorus again), on an empty line.

    >>> builder = SongBuilder()
    >>> builder.open_section("Chorus")
    >>> builder.add_line("Sing it slow", [(0, "G")])
    >>> builder.end_section()
    >>> builder.add_line("carry the names")
    >>> song = builder.build()
    >>> [song.text[a.start : a.end] for a in song.of_kind("section")]
    ['Sing it slow']
    """

    def __init__(self):
        self._lines: list[tuple[str, list]] = []  # (text, [(offset, symbol)])
        # each section: its label, first line, the line after its last, and marker or not
        self._sections: list[dict] = []
        self._markers: set[int] = set()  # the empty lines that carry a marker section
        self._pending: str | None = None  # a label waiting for its section's first line

    def _is_blank(self, index: int) -> bool:
        text, chords = self._lines[index]
        return not text and not chords and index not in self._markers

    def _start_section(self, *, marker: bool) -> None:
        self._close_last()
        self._sections.append(
            {
                "label": self._pending,
                "first": len(self._lines),
                "stop": None,
                "marker": marker,
            }
        )
        self._pending = None

    def _close_last(self) -> None:
        if self._sections and self._sections[-1]["stop"] is None:
            self._sections[-1]["stop"] = len(self._lines)

    def _mark_pending(self) -> None:
        if self._pending is not None:
            self._start_section(marker=True)
            self._markers.add(len(self._lines))
            self._lines.append(("", []))

    def add_line(self, text: str, chords: Iterable[tuple[int, str]] = ()) -> None:
        """Add a line of lyrics with its ``(offset, symbol)`` chords; with neither, a blank line."""
        chords = list(chords)
        if not text and not chords:
            return self.add_blank()
        if self._pending is not None:
            self._start_section(marker=False)
        self._lines.append((text, chords))

    def add_blank(self) -> None:
        """Add an empty line, unless one is there already or a section is about to start."""
        if self._pending is None and self._lines:
            if not self._is_blank(len(self._lines) - 1):
                self._lines.append(("", []))

    def open_section(self, label: str) -> None:
        """Start a section at the next line; one still waiting for a line is a marker."""
        self._mark_pending()
        self._pending = label

    def relabel_section(self, label: str) -> None:
        """Name the section waiting for its first line, or open one."""
        self._pending = label

    def end_section(self) -> None:
        """End the open section here: the lines that follow are in none."""
        self._mark_pending()
        self._close_last()

    def build(
        self,
        *,
        meta: Mapping | None = None,
        provenance: Mapping | None = None,
        before: Container[int] = (),
    ) -> Song:
        """The song. ``before``: positions, among its chords in text order, of the
        chords that sound ahead of their syllable (``timing="before"``)."""
        self.end_section()
        lines = self._lines
        while lines and self._is_blank(len(lines) - 1):
            lines.pop()

        starts, offset = [], 0
        for text, _ in lines:
            starts.append(offset)
            offset += len(text) + 1

        placed = [
            (starts[index] + at, symbol)
            for index, (_, chords) in enumerate(lines)
            for at, symbol in chords
        ]
        annotations: list[Annotation] = [
            chord(at, symbol, timing="before" if n in before else "at")
            for n, (at, symbol) in enumerate(placed)
        ]
        for part in self._sections:
            first, label = part["first"], part["label"]
            start = starts[first]
            if part["marker"]:
                annotations.append(
                    Annotation(
                        "section", start, start, {"label": label, "marker": True}
                    )
                )
                continue
            last = min(part["stop"], len(lines)) - 1
            while last > first and self._is_blank(last):
                last -= 1
            annotations.append(
                section(start, starts[last] + len(lines[last][0]), label)
            )
        return Song(
            "\n".join(text for text, _ in lines),
            annotations,
            meta=dict(meta or {}),
            provenance=dict(provenance or {}),
        )


def parse_chords_over_lyrics(
    raw: str, *, meta: Mapping | None = None, provenance: Mapping | None = None
) -> Song:
    """Parse chords-over-lyrics text into a :class:`Song`.

    Args:
        raw: The chord chart, chord lines column-aligned over lyric lines.
        meta: Metadata to start from (``title``, ``artist``, ...); ``capo``,
            ``key`` and ``tuning`` found in the text are added to it.
        provenance: Where the text came from, stored as is.
    """
    raw_lines = [line.expandtabs(8).rstrip() for line in re.split(r"\r\n|\r|\n", raw)]
    builder = SongBuilder()
    meta = dict(meta or {})

    i = 0
    while i < len(raw_lines):
        line = raw_lines[i]
        kind = _kind(line)
        if kind == "blank":
            builder.add_blank()
        elif kind == "meta":
            meta.update(_meta_of(line))
        elif kind == "header":
            label, rest = _header(line)
            builder.open_section(label)
            if rest and is_chord_line(rest):
                builder.add_line("", _bare_chords(rest))
            elif rest:
                builder.add_line(rest)
        elif kind == "chords":
            if i + 1 < len(raw_lines) and _kind(raw_lines[i + 1]) == "lyric":
                builder.add_line(*_anchored_chords(line, raw_lines[i + 1]))
                i += 2
                continue
            builder.add_line("", _bare_chords(line))
        elif kind == "lyric":
            builder.add_line(line.strip())
        i += 1
    return builder.build(meta=meta, provenance=provenance)
