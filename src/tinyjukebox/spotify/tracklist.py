"""The tracks of an album or a playlist, and which of them belong to which door of an advent calendar
(docs/developer/architecture.md, section 4.2).

The tracks come from the page with which Spotify embeds an album on other pages - it needs no account. It is no
official interface: whatever fails leaves the list empty, and the tracks are pasted as links then. The page names the
first 100 tracks at most.

The doors are proposed from the titles ("7. Türchen - ... Teil 01", "Tag 07 - ...", "Day 7"): what comes before the
first door (a summary, the title song) belongs to day 1, what comes after the last (the final song, the outro) to day
24, and a track without a number in between to the door before it. An album without such titles gets a proposal only
if it has exactly one track per day.
"""

import json
import logging
import re
import urllib.request
from collections.abc import Callable
from typing import Any

from tinyjukebox.data.target import CALENDAR_DAYS, CalendarTrack, Door, check_spotify_link, spotify_kind

__all__ = ["EMBED", "pasted_tracks", "propose_doors", "read_tracks"]

EMBED = "https://open.spotify.com/embed/{}/{}"
TIMEOUT = 10.0
MAX_PAGE = 2 * 2**20
MAX_TRACKS = 500

_DATA = re.compile(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)
_WORDS = r"(?:Türchen|Tür|Tag|Kapitel|Dezember|Day|Door|Chapter)"
_DOOR = re.compile(rf"^\s*(?:(\d{{1,2}})\.?\s*{_WORDS}|{_WORDS}\s*(\d{{1,2}}))(?!\d)", re.IGNORECASE)


def read_tracks(
    uri: str, logger: logging.Logger, opener: Callable[..., Any] = urllib.request.urlopen
) -> list[CalendarTrack]:
    """The tracks of the album or playlist ``uri``, empty if Spotify's page cannot be read."""
    _, kind, spotify_id = uri.split(":")
    request = urllib.request.Request(EMBED.format(kind, spotify_id), headers={"User-Agent": "Mozilla/5.0"})  # noqa: S310
    try:
        with opener(request, timeout=TIMEOUT) as response:
            page = response.read(MAX_PAGE + 1)
        match = _DATA.search(page[:MAX_PAGE])
        if match is None:
            raise ValueError("the page has no data")
        entity = json.loads(match.group(1))["props"]["pageProps"]["state"]["data"]["entity"]
        tracks = [_track(item) for item in entity["trackList"]]
    except (OSError, ValueError, KeyError, TypeError) as e:
        logger.warning("the tracks of %s cannot be read from Spotify: %r", uri, e)
        return []
    return [track for track in tracks if track is not None][:MAX_TRACKS]


def _track(item: Any) -> CalendarTrack | None:
    try:
        uri = check_spotify_link(item["uri"])
    except (ValueError, KeyError, TypeError):
        return None
    if spotify_kind(uri) not in ("track", "episode"):
        return None
    title, duration = item.get("title"), item.get("duration")
    return CalendarTrack(
        uri,
        title.strip()[:200] if isinstance(title, str) else "",
        round(duration / 1000, 1) if isinstance(duration, int | float) and duration > 0 else 0.0,
    )


def pasted_tracks(text: str) -> list[CalendarTrack]:
    """The tracks of pasted links, one per line - the Spotify app on a computer copies them this way. :raises
    ValueError: for a line that is no track of Spotify."""
    tracks = []
    for line in (line.strip() for line in text.splitlines()):
        if not line:
            continue
        uri = check_spotify_link(line)
        if spotify_kind(uri) not in ("track", "episode"):
            raise ValueError(f"'{line}' is no track of Spotify.")
        tracks.append(CalendarTrack(uri))
    if len(tracks) > MAX_TRACKS:
        raise ValueError(f"a calendar has {MAX_TRACKS} tracks at most.")
    return tracks


def _numbers(tracks: list[CalendarTrack]) -> list[int | None]:
    """The day that the title of each track names."""
    numbers: list[int | None] = []
    for track in tracks:
        match = _DOOR.match(track.title)
        number = int(match.group(1) or match.group(2)) if match else None
        numbers.append(number if number is not None and 1 <= number <= CALENDAR_DAYS else None)
    return numbers


def propose_doors(tracks: list[CalendarTrack]) -> list[Door | None]:
    """The tracks (first and last, counted from 1) of the 24 days, ``None`` for a day without a proposal."""
    doors: list[Door | None] = [None] * CALENDAR_DAYS
    numbers = _numbers(tracks)
    if not any(numbers):
        if len(tracks) == CALENDAR_DAYS:
            return [(place, place) for place in range(1, CALENDAR_DAYS + 1)]
        return doors
    current: int | None = None
    for place, number in enumerate(numbers, 1):
        if number is not None:
            if current is not None and number < current:  # out of order: a second calendar begins, or a mess
                break
            current = number
        if current is None:
            continue
        door = doors[current - 1]
        doors[current - 1] = (door[0] if door else place, place)
    first = next(door for door in doors if door is not None)
    if doors[0] is not None and doors[0] == first:
        doors[0] = (1, first[1])
    return doors
