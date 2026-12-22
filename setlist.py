"""Parse and render Apple Notes setlist HTML. Round-trip safe."""

import re
from dataclasses import dataclass

_DASHES = '—–-'


@dataclass
class Song:
    header_html: str
    title_raw: str
    name: str
    body_html: str


@dataclass
class Setlist:
    prefix: str
    songs: list[Song]
    gaps: list[str]


def _split_lines(html: str) -> list[str]:
    """Split HTML into segments, each ending with </div>, preserving every character."""
    parts = html.split('</div>')
    lines = []
    for i, part in enumerate(parts):
        if i < len(parts) - 1:
            lines.append(part + '</div>')
        elif part:
            lines.append(part)
    return lines


def _text_only(html_fragment: str) -> str:
    """Remove HTML tags, return plain text."""
    return re.sub(r'<[^>]+>', '', html_fragment)


def _is_empty_line(html_fragment: str) -> bool:
    return not _text_only(html_fragment).strip()


def _is_separator_line(html_fragment: str) -> bool:
    """True if line is only dashes (— – -), min 5, all same type."""
    text = _text_only(html_fragment).strip()
    if len(text) < 5:
        return False
    if not all(c in _DASHES for c in text):
        return False
    return len(set(text)) == 1


def _find_boundaries(lines: list[str]) -> list[tuple[int, int, int]]:
    """Find all (open_idx, title_idx, close_idx) song boundaries."""
    boundaries = []
    i = 0
    while i < len(lines):
        if not _is_separator_line(lines[i]):
            i += 1
            continue

        # Potential open separator at i - find title (skip empty lines)
        j = i + 1
        while j < len(lines) and _is_empty_line(lines[j]):
            j += 1

        if j >= len(lines):
            raise ValueError("Unclosed separator pair: missing title line after separator")

        if _is_separator_line(lines[j]):
            # Separator followed by separator - not a song start
            i += 1
            continue

        title_idx = j

        # Find close separator (skip empty lines)
        k = j + 1
        while k < len(lines) and _is_empty_line(lines[k]):
            k += 1

        if k >= len(lines):
            raise ValueError("Unclosed separator pair: missing close separator after title")

        if not _is_separator_line(lines[k]):
            # Title followed by non-separator - open separator is not a song start
            i += 1
            continue

        close_idx = k
        boundaries.append((open_idx := i, title_idx, close_idx))
        i = close_idx + 1

    return boundaries


def parse(html: str) -> Setlist:
    """Parse Apple Notes HTML into Setlist structure."""
    lines = _split_lines(html)

    boundaries = _find_boundaries(lines)

    if not boundaries:
        if any(_is_separator_line(line) for line in lines):
            raise ValueError("Unclosed separator pair: no complete song found")
        return Setlist(prefix=html, songs=[], gaps=[])

    prefix = ''.join(lines[:boundaries[0][0]])

    songs: list[Song] = []
    gaps: list[str] = []

    for song_idx, (open_idx, title_idx, close_idx) in enumerate(boundaries):
        header_html = ''.join(lines[open_idx:close_idx + 1])
        title_text = _text_only(lines[title_idx]).strip()

        # Body: from close_idx+1 to next song's open_idx or end
        if song_idx + 1 < len(boundaries):
            body_end = boundaries[song_idx + 1][0]
        else:
            body_end = len(lines)

        body_lines = lines[close_idx + 1:body_end]

        # Split body from trailing empty lines
        last_non_empty = -1
        for idx in range(len(body_lines) - 1, -1, -1):
            if not _is_empty_line(body_lines[idx]):
                last_non_empty = idx
                break

        if last_non_empty >= 0:
            body_html = ''.join(body_lines[:last_non_empty + 1])
            trailing_empty = ''.join(body_lines[last_non_empty + 1:])
        else:
            body_html = ''
            trailing_empty = ''.join(body_lines)

        songs.append(Song(
            header_html=header_html,
            title_raw=title_text,
            name=title_text,
            body_html=body_html,
        ))
        gaps.append(trailing_empty)

    return Setlist(prefix=prefix, songs=songs, gaps=gaps)


def render(setlist: Setlist) -> str:
    """Render Setlist back to HTML. render(parse(html)) == html."""
    parts = [setlist.prefix]
    for i, song in enumerate(setlist.songs):
        parts.append(song.header_html)
        parts.append(song.body_html)
        parts.append(setlist.gaps[i])
    return ''.join(parts)
