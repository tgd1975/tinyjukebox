"""Advent calendars of Spotify: the calendar and its figures in the catalog, the open days, the REST interface and
the console, the locked figure on the box, and how a chapter and a growing playlist play
(docs/developer/architecture.md, section 4.2)."""

import datetime
import io
import json
import time
from typing import Any, cast

import jsonschema
import pytest

from tests.support import CREATED, TAG_UNMAPPED, deliver_rfid, noop, wait_for
from tests.unit.test_spotify_play import FakeEngine, FakePlayer, FakeSoloist, item, playing
from tests.unit.test_web import JPEG, _fast_server, certificate, make_box, quote  # noqa: F401 - fixtures
from tinyjukebox.albumplayer.spotifyplayer import OWN_WINDOW, SpotifyPlayer, SpotifyState, Track
from tinyjukebox.data.activity import ActivityAlbum, calendar_key
from tinyjukebox.data.common import TargetType
from tinyjukebox.data.opendays import OpenDays
from tinyjukebox.data.tag import Tag
from tinyjukebox.data.target import CalendarTrack, TargetCalendar, check_calendar_doors, check_calendar_link
from tinyjukebox.data.targets import Targets
from tinyjukebox.rgbled import Color
from tinyjukebox.schema.tags import schema as tags_schema
from tinyjukebox.schema.targets import schema as targets_schema
from tinyjukebox.spotify.oembed import Found
from tinyjukebox.spotify.tracklist import pasted_tracks, propose_doors, read_tracks
from tinyjukebox.stm.playspotify import PlaySpotify, States
from tinyjukebox.stm.stmoperation import States as StmStates
from tinyjukebox.stm.stmoperation import STMOperation

URI = "spotify:album:4aawyAB9vmqN3uQ7FjRGTy"
CALENDAR = {"target-id": "31", "target-type": "calendar", "name": "Adventskalender", "uri": URI, "mode": "chapters",
            "year": 2026, "locked": True, "created": CREATED}  # fmt: skip
TRACKS = [f"spotify:track:c{i}" for i in range(40)]
TITLES = ["Inhaltsangabe", "Titelsong"]
for number in range(1, 25):
    parts = 2 if number in (3, 7, 10, *range(19, 25)) else 1
    TITLES += [f"{number}. Türchen - A" + (f" - Teil 0{part}" if parts > 1 else "") for part in range(1, parts + 1)]
TITLES += ["Schlusssong", "Outro"]
"""As "Die drei !!!" 2026 on Spotify: 37 tracks."""
SOURCE = [CalendarTrack(f"spotify:track:d{i}", title, 100.0 + i) for i, title in enumerate(TITLES)]
WITH_DOORS: dict[str, Any] = {**CALENDAR, "tracks": [track.to_dict() for track in SOURCE],
                              "doors": [door and list(door) for door in propose_doors(SOURCE)]}  # fmt: skip


def day(n: int, year: int = 2026) -> datetime.date:
    return datetime.date(year, 12, n)


class Today:
    """The date of the box - the tests set it."""

    def __init__(self, date: datetime.date) -> None:
        self.date = date

    def __call__(self) -> datetime.date:
        return self.date


# --- the calendar in the catalog --------------------------------------------------------------------------------------


def test_calendar(logger):
    changes = []
    calendar = TargetCalendar(dict(CALENDAR), logger, lambda: changes.append(1))
    assert calendar.target_type == TargetType.calendar
    assert (calendar.kind, calendar.growing) == ("album", False)
    assert calendar.to_dict() == CALENDAR
    assert calendar.sanity_check() == (True, "")
    jsonschema.validate({"31": calendar.to_dict()}, targets_schema)
    calendar.update_calendar(mode="growing", year="2027", locked=False)
    assert (calendar.mode, calendar.year, calendar.locked, len(changes)) == ("growing", 2027, False, 1)
    with pytest.raises(ValueError, match="album or a playlist"):
        calendar.update_calendar(uri="spotify:track:abc")
    with pytest.raises(ValueError, match="kind"):
        calendar.update_calendar(mode="weekly")
    with pytest.raises(ValueError, match="year"):
        calendar.update_calendar(year=1999)
    assert calendar.uri == URI


def test_calendar_links():
    assert check_calendar_link("https://open.spotify.com/playlist/abc?si=1") == "spotify:playlist:abc"
    for link in ("https://open.spotify.com/show/abc", "spotify:track:abc", "nope"):
        with pytest.raises(ValueError, match=r"album or a playlist|Spotify|link"):
            check_calendar_link(link)


def test_a_broken_calendar_fails_the_sanity_check(logger):
    passed, errors = TargetCalendar(dict(CALENDAR, mode="x", year=3000), logger, noop).sanity_check()
    assert not passed
    assert "kind" in errors
    assert "year" in errors


def test_the_days_open(logger):
    calendar = TargetCalendar(dict(CALENDAR), logger, noop)
    assert calendar.opens(17) == day(17)
    assert not calendar.is_open(17, day(16))
    assert calendar.is_open(17, day(17))
    assert calendar.is_open(24, datetime.date(2027, 3, 1))
    calendar.update_calendar(locked=False)
    assert calendar.is_open(24, datetime.date(2026, 6, 1))


def test_targets_keep_calendars_apart_from_entries(library, logger):
    calendar = library.targets.add_target(
        {"target-type": "calendar", "name": "x", "uri": URI, "mode": "growing", "year": 2026}
    )
    library.targets.add_target({"target-type": "spotify", "name": "y", "uri": URI})
    assert isinstance(calendar, TargetCalendar)
    assert calendar.locked
    reloaded = Targets(library.targets_file, library.albums_folder, logger)
    assert [c.to_dict() for c in reloaded.calendars()] == [calendar.to_dict()]
    assert [e.name for e in reloaded.spotify_entries()] == ["y"]
    with pytest.raises(ValueError, match="album or a playlist"):
        library.targets.add_target({"target-type": "calendar", "name": "x", "uri": "spotify:show:a", "mode": "growing",
                                    "year": 2026})  # fmt: skip


def test_a_figure_has_its_day(library, logger):
    library.targets.add_target(dict(CALENDAR, **{"target-id": "31"}), create_id=False)
    library.tags.assign_target(TAG_UNMAPPED, TargetType.calendar, "31", 17)
    tag = library.tags.get_tag(TAG_UNMAPPED)
    assert tag.to_dict()["target"] == {"type": "calendar", "id": "31", "day": 17}
    jsonschema.validate({TAG_UNMAPPED: tag.to_dict()}, tags_schema)
    with pytest.raises(ValueError, match="day"):
        library.tags.assign_target(TAG_UNMAPPED, TargetType.calendar, "31")
    with pytest.raises(ValueError, match="day"):
        library.tags.assign_target(TAG_UNMAPPED, TargetType.album, "1", 3)
    library.tags.assign_target(TAG_UNMAPPED, TargetType.album, "1")
    assert "day" not in library.tags.get_tag(TAG_UNMAPPED).to_dict()["target"]
    loaded = Tag(logger, {"tag": {"uid": "a"}, "target": {"type": "calendar", "id": "31", "day": 3}}, None)
    assert loaded.day == 3


def test_a_growing_calendar_has_one_position(library):
    activity = library.activities.calendar_activity("31")
    assert activity.tag_uid == calendar_key("31") == "calendar:31"
    assert library.activities.calendar_activity("31") is activity
    activity.update(4, 12.5, True, TRACKS[4])
    with open(library.activities_file) as f:
        stored = json.load(f)["calendar:31"]
    assert stored == {"tag-uid": "calendar:31", "target-id": "31", "track-id": 4, "track-time": 12.5,
                      "album-finished": True, "target-type": "spotify", "track-uri": TRACKS[4]}  # fmt: skip


# --- the tracks and the doors -----------------------------------------------------------------------------------------


def page(entity):
    data = {"props": {"pageProps": {"state": {"data": {"entity": entity}}}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'.encode()


def opener(answer):
    def open_(request, timeout):
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer)

    return open_


def test_the_tracks_are_read_from_the_page_of_spotify(logger):
    entity = {"trackList": [{"uri": "spotify:track:abc", "title": " 1. Türchen ", "duration": 332709},
                            {"uri": "spotify:episode:def"}, {"uri": "nope"}, 7]}  # fmt: skip
    assert read_tracks(URI, logger, opener(page(entity))) == [
        CalendarTrack("spotify:track:abc", "1. Türchen", 332.7), CalendarTrack("spotify:episode:def")]  # fmt: skip
    for answer in (b"<html>", page({}), page({"trackList": 3}), OSError("x"), b'id="__NEXT_DATA__">{</script>'):
        assert read_tracks(URI, logger, opener(answer)) == []


def test_pasted_links():
    text = "https://open.spotify.com/track/abc?si=1\n\n spotify:track:def \n"
    assert pasted_tracks(text) == [CalendarTrack("spotify:track:abc"), CalendarTrack("spotify:track:def")]
    for wrong in ("spotify:album:abc", "hello"):
        with pytest.raises(ValueError, match="Spotify"):
            pasted_tracks(wrong)


def titled(*titles):
    return [CalendarTrack(f"spotify:track:t{i}", title) for i, title in enumerate(titles)]


def test_doors_are_proposed_from_the_titles():
    doors = propose_doors(SOURCE)
    assert len(SOURCE) == 37
    assert doors[:7] == [(1, 3), (4, 4), (5, 6), (7, 7), (8, 8), (9, 9), (10, 11)]  # summary and title song: day 1
    assert doors[23] == (34, 37)  # final song and outro: day 24
    assert sorted(place for door in doors if door for place in range(door[0], door[1] + 1)) == list(range(1, 38))
    # other ways to number them
    assert propose_doors(titled("Titelsong", "Tag 01 - A - Teil 01", "Tag 02 - B", "Tag 02 - C"))[:3] == [
        (1, 2), (3, 4), None]  # fmt: skip
    assert propose_doors(titled("Day 1", "an interlude", "Day 2"))[:2] == [(1, 2), (3, 3)]
    # a track per day without numbers; anything else has no proposal
    assert propose_doors(titled(*"x" * 24)) == [(place, place) for place in range(1, 25)]
    assert propose_doors(titled(*"x" * 23)) == [None] * 24
    assert propose_doors([]) == [None] * 24
    # without day 1 the beginning belongs to no day, and a second calendar in a playlist is not taken
    assert propose_doors(titled("Titelsong", "Tag 2", "Tag 3", "Tag 1"))[:3] == [None, (2, 2), (3, 3)]


def test_doors_of_a_calendar(logger):
    calendar = TargetCalendar(dict(WITH_DOORS), logger, noop)
    assert calendar.to_dict() == WITH_DOORS
    jsonschema.validate({"31": calendar.to_dict()}, targets_schema)
    assert [track.title for track in calendar.door(1)] == ["Inhaltsangabe", "Titelsong", "1. Türchen - A"]
    doors: list[Any] = [None] * 24
    doors[2] = [5, 5]
    calendar.set_tracks(calendar.tracks, doors)
    assert [len(calendar.door(day)) for day in (1, 3)] == [0, 1]
    for wrong in (None, [], [[1, 1]] * 23, [[0, 1]] + [None] * 23, [[2, 1]] + [None] * 23, [[1, 38]] + [None] * 23,
                  [[1]] + [None] * 23, [["1", "2"]] + [None] * 23, [[True, True]] + [None] * 23):  # fmt: skip
        with pytest.raises(ValueError, match=r"day"):
            check_calendar_doors(wrong, 37)
    damaged = TargetCalendar({**WITH_DOORS, "doors": [[1, 99]] + [None] * 23}, logger, noop)
    assert damaged.door(1) == []


# --- the open days ----------------------------------------------------------------------------------------------------


def test_open_days_follow_the_date_and_stay_open(logger, tmp_path):
    today = Today(day(16))
    filename = str(tmp_path / "calendar-days.json")
    days = OpenDays(filename, logger, today)
    calendar = TargetCalendar(dict(CALENDAR), logger, noop)
    assert days.is_open(calendar, 16)
    assert not days.is_open(calendar, 17)
    today.date = day(17)
    assert days.is_open(calendar, 17)
    today.date = day(5)  # the clock is behind after a power cut: an open day stays open
    assert OpenDays(filename, logger, today).is_open(calendar, 17)
    assert not OpenDays(filename, logger, today).is_open(calendar, 18)
    calendar.update_calendar(year=2027)  # the calendar of another year opens its own days
    assert not OpenDays(filename, logger, Today(datetime.date(2027, 11, 30))).is_open(calendar, 1)
    calendar.update_calendar(locked=False)
    assert OpenDays(filename, logger, Today(datetime.date(2027, 11, 30))).is_open(calendar, 24)


def test_open_days_before_and_after_december(logger):
    calendar = TargetCalendar(dict(CALENDAR), logger, noop)
    assert not OpenDays(None, logger, Today(datetime.date(2026, 11, 30))).is_open(calendar, 1)
    assert OpenDays(None, logger, Today(datetime.date(2026, 12, 31))).is_open(calendar, 24)
    assert OpenDays(None, logger, Today(datetime.date(2030, 1, 1))).is_open(calendar, 24)


def test_a_damaged_file_of_open_days(logger, tmp_path):
    filename = tmp_path / "calendar-days.json"
    filename.write_text("{not json")
    calendar = TargetCalendar(dict(CALENDAR), logger, noop)
    assert OpenDays(str(filename), logger, Today(day(3))).is_open(calendar, 3)
    assert json.loads(filename.read_text()) == {"31": {"year": 2026, "day": 3}}


# --- REST and console -------------------------------------------------------------------------------------------------


@pytest.fixture
def calendars(make_box):  # noqa: F811 - the fixture
    box = make_box()
    box.control.spotify_lookup = lambda uri: Found("Adventskalender 2026", JPEG)
    box.control.calendar_tracks = lambda uri: list(SOURCE)
    box.control.open_days = OpenDays(None, box.logger, Today(day(10)))
    return box


def test_calendars_crud(calendars, library):
    admin, user = calendars.admin(), calendars.user()
    assert admin.get("/api/calendars").json == []
    link = "https://open.spotify.com/album/4aawyAB9vmqN3uQ7FjRGTy"
    assert user.post("/api/calendars", {"link": link, "mode": "chapters", "year": 2026}).status == 403
    assert admin.post("/api/calendars", {"link": "spotify:show:abc", "mode": "chapters", "year": 2026}).status == 400
    assert admin.post("/api/calendars", {"link": link, "mode": "daily", "year": 2026}).status == 400
    assert admin.post("/api/calendars", {"link": link, "mode": "chapters"}).status == 400
    created = admin.post("/api/calendars", {"link": link, "mode": "chapters", "year": 2026})
    assert created.status == 201
    calendar = created.json
    calendar_id = calendar["id"]
    assert (calendar["name"], calendar["uri"], calendar["mode"], calendar["year"], calendar["locked"]) == (
        "Adventskalender 2026", URI, "chapters", 2026, True)  # fmt: skip
    assert [d["day"] for d in calendar["days"]] == list(range(1, 25))
    assert calendar["days"][9] == {"day": 10, "opens": "2026-12-10", "open": True, "tags": [], "door": [14, 15],
                                   "seconds": 227}  # fmt: skip
    assert calendar["days"][10]["open"] is False
    assert user.get(f"/api/calendars/{calendar_id}/cover").content == JPEG
    assert admin.get("/api/spotify").json == []  # a calendar is no entry of Spotify
    assert admin.get(f"/api/spotify/{calendar_id}").status == 404
    assert admin.get("/api/calendars/1").status == 404  # an album

    changed = admin.patch(f"/api/calendars/{calendar_id}", {"name": "Mine", "mode": "growing", "locked": False}).json
    assert (changed["name"], changed["mode"], changed["locked"]) == ("Mine", "growing", False)
    assert all(d["open"] for d in changed["days"])
    assert admin.patch(f"/api/calendars/{calendar_id}", {"year": "next"}).status == 400
    with open(library.targets_file) as f:
        stored = json.load(f)[calendar_id]
    assert [track["title"] for track in stored.pop("tracks")] == TITLES
    assert stored.pop("doors")[0] == [1, 3]
    assert stored | {"created": None, "cover": None} == {
        "target-id": calendar_id, "target-type": "calendar", "name": "Mine", "uri": URI, "mode": "growing",
        "year": 2026, "locked": False, "created": None, "cover": None}  # fmt: skip
    assert admin.delete(f"/api/calendars/{calendar_id}").status == 204
    assert admin.delete(f"/api/calendars/{calendar_id}").status == 404


def test_tracks_and_doors_of_a_calendar(calendars):
    admin, user = calendars.admin(), calendars.user()
    calendar = admin.post("/api/calendars", {"link": URI, "mode": "chapters", "year": 2026}).json
    path = f"/api/calendars/{calendar['id']}"
    assert [track["title"] for track in calendar["tracks"]] == TITLES
    assert (calendar["days"][2]["door"], calendar["days"][2]["seconds"]) == ([5, 6], 209)
    doors = [day["door"] for day in calendar["days"]]
    doors[2] = [5, 5]
    assert user.put(f"{path}/doors", {"doors": doors}).status == 403
    assert admin.put(f"{path}/doors", {"doors": doors}).json["days"][2]["door"] == [5, 5]
    assert admin.put(f"{path}/doors", {"doors": doors[:5]}).status == 400
    assert admin.put(f"{path}/doors", {"read": True}).json["days"][2]["door"] == [5, 6]  # proposed anew
    assert admin.put(f"{path}/doors", {"links": "nope"}).status == 400
    assert admin.put(f"{path}/doors", {"links": ""}).status == 400
    pasted = admin.put(f"{path}/doors", {"links": "\n".join(f"spotify:track:p{i}" for i in range(24))}).json
    assert pasted["days"][23]["door"] == [24, 24]
    calendars.control.calendar_tracks = lambda uri: []  # Spotify's page cannot be read
    assert admin.put(f"{path}/doors", {"read": True}).status == 409
    assert admin.get(path).json["tracks"][0]["uri"] == "spotify:track:p0"  # nothing is lost
    other = admin.patch(path, {"link": "spotify:album:other"}).json  # another source, other tracks
    assert (other["tracks"], other["days"][0]["door"]) == ([], None)
    assert admin.patch(path, {"name": "still here"}).json["name"] == "still here"


def test_figures_of_a_calendar(calendars):
    admin = calendars.admin()
    calendar_id = admin.post("/api/calendars", {"link": URI, "mode": "chapters", "year": 2026}).json["id"]
    path = f"/api/tags/{quote(TAG_UNMAPPED)}/calendar"
    assert admin.put(path, {"calendar_id": calendar_id, "day": 25}).status == 400
    assert admin.put(path, {"calendar_id": "1", "day": 3}).status == 404  # an album
    tag = admin.put(path, {"calendar_id": calendar_id, "day": 17}).json
    assert (tag["calendar_id"], tag["calendar_exists"], tag["day"], tag["opens"], tag["open"]) == (
        calendar_id, True, 17, "2026-12-17", False)  # fmt: skip
    assert TAG_UNMAPPED not in [t["uid"] for t in admin.get("/api/tags?unmapped=1").json]
    created = admin.post("/api/tags", {"uid": "9:9:9:9", "calendar_id": calendar_id, "day": "17"}).json
    assert (created["calendar_id"], created["day"]) == (calendar_id, 17)
    assert admin.post("/api/tags", {"uid": "9:9:9:8", "calendar_id": calendar_id, "day": 0}).status == 400
    assert admin.post("/api/tags", {"uid": "9:9:9:7", "calendar_id": calendar_id, "album_id": "1"}).status == 400
    calendar = admin.get(f"/api/calendars/{calendar_id}").json
    assert {t["uid"] for t in calendar["days"][16]["tags"]} == {TAG_UNMAPPED, "9:9:9:9"}  # two figures: allowed
    assert admin.delete(f"/api/calendars/{calendar_id}").status == 409  # it has figures
    assert admin.delete(path).json["calendar_id"] is None


def test_console(calendars, capsys, monkeypatch):
    from tinyjukebox import cli as cli_module

    monkeypatch.setattr(cli_module, "_confirm", lambda: True)
    cli = cli_module.CLI(lambda *args: None, calendars.control)
    cli.cmd_add_calendar(f"{URI} growing 2026")
    assert "added calendar" in capsys.readouterr().out
    calendar_id = calendars.control.list_calendars()[0]["id"]
    cli.cmd_set_calendar_locked(f"{calendar_id} off")
    assert "all days open" in capsys.readouterr().out
    cli.cmd_link_tag_calendar(f"{TAG_UNMAPPED} {calendar_id} 5")
    assert f"-> calendar {calendar_id}, day 5" in capsys.readouterr().out
    cli.cmd_list_calendars("")
    assert f"figures: 5: {TAG_UNMAPPED}" in capsys.readouterr().out
    cli.cmd_list_tags("")
    assert f"calendar: {calendar_id}, day 5" in capsys.readouterr().out
    cli.cmd_remove_calendar(calendar_id)
    assert "has figures" in capsys.readouterr().out
    cli.cmd_unlink_tag(TAG_UNMAPPED)
    assert f"calendar {calendar_id}, day 5" in capsys.readouterr().out
    cli.cmd_remove_calendar(calendar_id)
    assert "removed calendar" in capsys.readouterr().out


def test_a_figure_cannot_play_without_a_player(calendars):
    admin = calendars.admin()
    calendar_id = admin.post("/api/calendars", {"link": URI, "mode": "chapters", "year": 2026}).json["id"]
    admin.put(f"/api/tags/{quote(TAG_UNMAPPED)}/calendar", {"calendar_id": calendar_id, "day": 3})
    calendars.place_tag(TAG_UNMAPPED)
    assert calendars.stmoperation.get_active_state() in (StmStates.BROKEN_ALBUM, StmStates.LOCKED_DAY)


# --- the figure on the box --------------------------------------------------------------------------------------------


class Playback:
    def __init__(self, calendar, activity, figure_day):
        self.calendar, self.activity, self.day = calendar, activity, figure_day

    def start(self):
        pass

    def stop(self):
        pass

    def get_info(self):
        return {"target_id": self.calendar.target_id, "target_type": "spotify"}


@pytest.fixture
def figures(library, pubsub, rgbled, logger):
    """STMOperation with a calendar 31 (chapters) and 32 (growing), the date of the box on 10 December."""
    today = Today(day(10))
    started: list[Playback] = []

    def calendar_factory(calendar, activity, figure_day):
        playback = Playback(calendar, activity, figure_day)
        started.append(playback)
        return playback

    library.targets.add_target(dict(CALENDAR), create_id=False)
    library.targets.add_target(dict(CALENDAR, **{"target-id": "32", "mode": "growing"}), create_id=False)
    for uid, calendar_id, figure_day in (("f3", "31", 3), ("f17", "31", 17), ("g1", "32", 1), ("g2", "32", 2)):
        library.tags.add_tag(uid)
        library.tags.assign_target(uid, TargetType.calendar, calendar_id, figure_day)
    stm = STMOperation(pubsub, logger, rgbled, library.tags, library.targets, library.activities, cast(Any, None),
                       poll_interval=60, calendar_factory=calendar_factory,
                       open_days=OpenDays(None, logger, today), day_check_interval=0.05)  # fmt: skip
    stm.start()
    stm.wait_until_idle()
    yield stm, started, today, rgbled
    stm.stop()


def place(stm, pubsub, uid):
    deliver_rfid(pubsub, uid)
    stm.wait_until_idle()


def test_a_figure_of_an_open_day_plays_its_chapter(figures, pubsub, library):
    stm, started, _, _ = figures
    place(stm, pubsub, "f3")
    assert stm.get_active_state() == StmStates.PLAY_ALBUM
    assert (started[-1].calendar.target_id, started[-1].day, started[-1].activity.tag_uid) == ("31", 3, "f3")


def test_a_figure_of_a_later_day_waits_for_its_day(figures, pubsub):
    stm, started, today, rgbled = figures
    place(stm, pubsub, "f17")
    assert stm.get_active_state() == StmStates.LOCKED_DAY
    assert rgbled.last() == ("blink", Color.YELLOW)
    assert not started
    today.date = day(17)  # midnight passes while the figure lies on the box
    assert wait_for(lambda: started)
    stm.wait_until_idle()
    assert stm.get_active_state() == StmStates.PLAY_ALBUM
    assert started[-1].day == 17
    deliver_rfid(pubsub, "f17", present=False)
    stm.wait_until_idle()
    assert stm.get_active_state() == StmStates.WAIT_FOR_TAG


def test_the_figures_of_a_growing_calendar_share_one_position(figures, pubsub, library):
    stm, started, _, _ = figures
    place(stm, pubsub, "g1")
    deliver_rfid(pubsub, "g1", present=False)
    place(stm, pubsub, "g2")
    assert [p.activity for p in started[-2:]] == [library.activities.calendar_activity("32")] * 2
    assert started[-1].activity.tag_uid == "calendar:32"
    assert "g1" not in library.activities.activities


# --- how a calendar plays ---------------------------------------------------------------------------------------------


class DoorSoloist(FakeSoloist):
    """Plays tracks by their own address; ``lengths`` in seconds. At the end of a track a test says what follows.
    ``tells``: it answers ``now`` with the position."""

    def __init__(self, length=200.0, tells=True, instead=None):
        super().__init__(tracks=[])
        self.length, self.tells, self.instead = length, tells, instead or {}
        self.playing: str | None = None
        self.since = 0.0

    def _track(self, uri):
        self.emit(type="queue_changed", upcoming=[], previous=[])
        self.emit(type="track_changed", item=item(uri, self.length))
        self.seek(0)

    def seek(self, ms):
        self.since = time.time() - ms / 1000
        self.emit(type="position_sync", position={"position_ms": ms, "timestamp_ms": time.time() * 1000, "speed": 1.0})

    def ctl(self, *args):
        if args[0] == "play" and len(args) == 2:
            self.commands.append(" ".join(args))
            self.playing = self.instead.get(args[1], args[1])
            self._track(self.playing)
            self.emit(type="playback_changed", status="playing")
            return ""
        if args[0] == "seek":
            self.commands.append(" ".join(args))
            self.seek(int(args[1]))
            return ""
        return super().ctl(*args)

    def json(self, *args):
        if args[0] != "now" or not self.tells:
            return {}
        position = {"position_ms": (time.time() - self.since) * 1000, "timestamp_ms": time.time() * 1000, "speed": 1.0}
        return {"status": "playing", "item": item(self.playing), "position": position}


FOREIGN = "spotify:track:foreign"
DOOR = tuple(Track(place, uri, f"Part {place + 1}", 200.0) for place, uri in enumerate(TRACKS[33:36]))


class Door:
    """A player with the tracks of a door, and what it reported."""

    def __init__(self, logger, soloist, tracks=DOOR, start=None, seconds=0.0):
        self.engine = FakeEngine(soloist)
        self.soloist = soloist
        self.finished: list[bool] = []
        self.tracks: list[tuple[int, str | None, bool]] = []
        self.player = SpotifyPlayer(logger, URI, cast(Any, self.engine), wait=2.0, retry_delays=(0.05,))
        self.player.door = tracks
        self.player.on_finished = lambda: self.finished.append(True)
        self.player.on_track = lambda t, s, end: self.tracks.append((t.index, t.uri, end))
        self.player.start(start or Track(), seconds)
        playing(self.player)

    def plays(self):
        return self.player.position()[0].uri

    def to_the_end(self, left):
        self.soloist.seek(round((self.soloist.length - left) * 1000))


@pytest.fixture
def make_door(logger):
    doors: list[Door] = []

    def make(soloist=None, **kwargs):
        doors.append(Door(logger, soloist or DoorSoloist(), **kwargs))
        return doors[-1]

    yield make
    for door in doors:
        door.player.stop()


def test_the_tracks_of_a_door_are_started_directly(make_door):
    door = make_door()
    assert [c for c in door.soloist.commands if c.startswith(("play", "next"))] == [f"play {DOOR[0].uri}"]
    resumed = make_door(start=Track(1, DOOR[1].uri), seconds=42.0)
    assert "next" not in resumed.soloist.commands
    assert resumed.soloist.commands[-2:] == [f"play {DOOR[1].uri}", "seek 42000"]
    assert not resumed.engine.reader.muted


def test_the_box_ends_a_track_before_spotify_goes_on(make_door):
    """Soloist tells the position: the box drops the sound at the end and starts the next track by itself."""
    door = make_door()
    door.to_the_end(1.0)
    assert wait_for(lambda: door.plays() == DOOR[1].uri and not door.engine.reader.muted)
    door.to_the_end(1.0)
    assert wait_for(lambda: door.plays() == DOOR[2].uri and not door.engine.reader.muted)
    assert door.tracks == [(0, DOOR[0].uri, True), (1, DOOR[1].uri, True)]
    door.to_the_end(0.5)
    assert wait_for(lambda: door.finished)
    assert door.player.state == SpotifyState.FINISHED
    assert door.engine.reader.hushed  # its last moment is heard, what follows is not
    assert door.engine.reader.muted
    assert door.tracks[-1] == (2, DOOR[2].uri, True)
    assert door.plays() == DOOR[2].uri


def test_a_stream_that_got_stuck_is_not_cut_off(make_door):
    """The estimate of the box is at the end, but Soloist says it is not: the track plays on."""
    door = make_door()
    door.soloist.since = time.time() - 100  # where Soloist really is; the box is told nothing of it
    position = {"position_ms": 199000, "timestamp_ms": time.time() * 1000, "speed": 1.0}
    door.soloist.emit(type="position_sync", position=position)
    assert wait_for(lambda: door.player.position()[1] < 120)
    time.sleep(1.5)
    assert door.plays() == DOOR[0].uri
    assert not door.engine.reader.muted


@pytest.mark.parametrize("sign", ["foreign track", "autoplay", "paused at the end", "paused at 0:00", "idle"])
def test_what_soloist_does_at_the_end_of_a_track(make_door, sign):
    """Soloist does not tell the position: whatever it does at the end, the next track of the door starts."""
    door = make_door(DoorSoloist(tells=False))
    soloist = door.soloist
    if "paused" in sign:
        time.sleep(OWN_WINDOW + 0.2)  # before, a pause could be the answer to a command of the box
    door.to_the_end(0.5)
    if sign == "autoplay":
        soloist.emit(type="queue_changed", previous=[], upcoming=[{"uid": "a", "source": "autoplay",
                                                                   "item": item(FOREIGN)}])  # fmt: skip
    if sign in ("foreign track", "autoplay", "paused at 0:00"):  # the position of what follows may come first
        soloist.emit(
            type="position_sync", position={"position_ms": 0, "timestamp_ms": time.time() * 1000, "speed": 0.0}
        )
    if sign in ("foreign track", "autoplay"):
        soloist.emit(type="track_changed", item=item(FOREIGN))
    else:
        soloist.emit(type="playback_changed", status="idle" if sign == "idle" else "paused")
    assert wait_for(lambda: door.plays() == DOOR[1].uri)
    assert soloist.commands[-1] == f"play {DOOR[1].uri}"


def test_the_phone_does_not_leave_the_door(make_door):
    door = make_door()
    door.soloist.seek(60_000)
    door.soloist.emit(type="track_changed", item=item(FOREIGN))
    assert wait_for(lambda: door.soloist.commands[-1].startswith("seek 6"))
    assert door.plays() == DOOR[0].uri
    assert not door.finished


def test_buttons_within_a_door(make_door):
    door = make_door()
    door.player.prev()  # before the first track there is nothing
    assert wait_for(lambda: door.soloist.commands[-1] == "seek 0")
    door.player.next()
    assert wait_for(lambda: door.plays() == DOOR[1].uri)
    door.soloist.seek(50_000)
    door.player.prev()
    assert wait_for(lambda: door.soloist.commands[-1] == "seek 0")
    assert door.plays() == DOOR[1].uri
    door.player.prev()
    assert wait_for(lambda: door.plays() == DOOR[0].uri)
    door.player.next()
    door.player.next()
    assert wait_for(lambda: door.plays() == DOOR[2].uri)
    door.player.next()  # after the last track: finished, never another day
    assert wait_for(lambda: door.finished)
    assert door.tracks[-1] == (2, DOOR[2].uri, False)
    door.player.restart()
    assert wait_for(lambda: door.player.state == SpotifyState.PLAYING and door.plays() == DOOR[0].uri)


def test_back_in_a_pause_stays_paused(make_door):
    door = make_door(start=Track(1, DOOR[1].uri))
    door.player.pause()
    assert wait_for(lambda: door.player.state == SpotifyState.PAUSED)
    door.player.prev()
    assert wait_for(lambda: door.plays() == DOOR[0].uri)
    assert door.engine.reader.muted
    assert wait_for(lambda: door.soloist.commands[-1] == "pause")


def test_another_address_of_the_same_recording(make_door):
    """Spotify plays a track under another address: taken if it is as long; the position keeps the own address."""
    door = make_door(DoorSoloist(instead={DOOR[0].uri: "spotify:track:relinked"}))
    assert door.plays() == DOOR[0].uri
    door.to_the_end(0.5)
    door.soloist.emit(type="track_changed", item=item(FOREIGN))
    assert wait_for(lambda: door.plays() == DOOR[1].uri)


@pytest.mark.parametrize("sign", ["foreign", "paused"])
def test_an_entry_of_one_track_ends(logger, sign):
    """Not only doors: after the only track of an entry a foreign one or a pause at 0:00 is its end, no endless loop."""
    soloist = DoorSoloist()
    finished: list[bool] = []
    player = SpotifyPlayer(logger, FOREIGN + "x", cast(Any, FakeEngine(soloist)), wait=2.0, retry_delays=(0.05,))
    player.on_finished = lambda: finished.append(True)
    player.start(Track(), 0.0)
    try:
        playing(player)
        time.sleep(OWN_WINDOW + 0.2)  # what comes later is no answer to a command of the box
        soloist.seek(199_800)
        soloist.emit(
            type="position_sync", position={"position_ms": 0, "timestamp_ms": time.time() * 1000, "speed": 0.0}
        )
        if sign == "foreign":
            soloist.emit(type="track_changed", item=item(FOREIGN))
        else:
            soloist.emit(type="playback_changed", status="paused")
        assert wait_for(lambda: finished)
    finally:
        player.stop()


@pytest.mark.parametrize(("tracks", "expected"), [(TRACKS[:4], TRACKS[3]), (TRACKS[:3], TRACKS[2])])
def test_a_growing_calendar_goes_onward(logger, tracks, expected):
    """Finished at the third chapter: a fourth that Spotify has added plays next - without it the third again; what
    Spotify adds by itself is never taken for a chapter."""
    engine = FakeEngine(FakeSoloist(tracks=tracks, autoplay_after="spotify:track:other"))
    played = SpotifyPlayer(logger, "spotify:playlist:a", cast(Any, engine), wait=2.0, retry_delays=(0.05,))
    played.start(Track(2, TRACKS[2]), 0.0, onward=True)
    try:
        playing(played)
        assert played.position()[0].uri == expected
        assert played.position()[1] < 5
    finally:
        played.stop()


ENTRY_GROWING = dict(CALENDAR, mode="growing", uri="spotify:playlist:abc")


class OnwardPlayer(FakePlayer):
    """Notes whether it was started onward."""

    def start(self, track, seconds, onward=False):
        super().start(track, seconds)
        self.calls[-1] = ("start", track, seconds, onward)


@pytest.fixture
def make_calendar_play(logger, rgbled, pubsub):
    made = []

    def make(calendar=CALENDAR, activity=None, figure_day=3):
        player = OnwardPlayer()
        entry = TargetCalendar(dict(calendar), logger, noop)
        play: Any = PlaySpotify(logger, rgbled, entry, activity, lambda log, uri: cast(Any, player), pubsub,
                                update_schedule=60, day=figure_day)  # fmt: skip
        play.fake = player
        play.start()
        made.append(play)
        play.wait_until_idle()
        return play

    yield make
    for play in made:
        play.stop()


def activity(track_id, seconds, finished, uri, logger):
    entry = {"tag-uid": "f", "target-id": "31", "track-id": track_id, "track-time": seconds,
             "album-finished": finished, "target-type": "spotify", "track-uri": uri}  # fmt: skip
    return ActivityAlbum(entry, noop, logger)


def test_a_figure_plays_the_tracks_of_its_door(make_calendar_play, logger):
    uris = [track["uri"] for track in WITH_DOORS["tracks"]]
    play = make_calendar_play(WITH_DOORS, figure_day=3)  # day 3 has two parts
    assert [track.uri for track in play.fake.door] == uris[4:6]
    assert play.fake.calls[0] == ("start", Track(), 0.0, False)
    resumed = make_calendar_play(WITH_DOORS, activity(1, 31.0, False, uris[5], logger))
    assert resumed.fake.calls[0] == ("start", Track(1, uris[5]), 31.0, False)
    again = make_calendar_play(WITH_DOORS, activity(1, 199.0, True, uris[5], logger))
    assert again.fake.calls[0] == ("start", Track(), 0.0, False)
    for other in (activity(1, 10.0, False, uris[9], logger), activity(7, 10.0, False, uris[5], logger)):
        assert make_calendar_play(WITH_DOORS, other).fake.calls[0] == ("start", Track(), 0.0, False)
    first = make_calendar_play(WITH_DOORS, figure_day=1)
    assert [track.title for track in first.fake.door] == ["Inhaltsangabe", "Titelsong", "1. Türchen - A"]
    last = make_calendar_play(WITH_DOORS, figure_day=24)
    assert [track.title for track in last.fake.door][-2:] == ["Schlusssong", "Outro"]
    assert play.get_info()["day"] == 3


def test_a_day_without_tracks_cannot_be_played(make_calendar_play):
    with pytest.raises(RuntimeError, match="day 3"):
        make_calendar_play(CALENDAR, figure_day=3)


def test_a_finished_growing_calendar_goes_onward(make_calendar_play, logger):
    play = make_calendar_play(ENTRY_GROWING, activity(4, 200.0, True, TRACKS[4], logger))
    assert play.fake.calls[0] == ("start", Track(4, TRACKS[4]), 0.0, True)
    assert not getattr(play.fake, "door", ())
    resumed = make_calendar_play(ENTRY_GROWING, activity(4, 50.0, False, TRACKS[4], logger))
    assert resumed.fake.calls[0] == ("start", Track(4, TRACKS[4]), 50.0, False)
    assert play.get_state() == States.PLAY
