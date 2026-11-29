"""Schema of the targets json file."""

from typing import Any

__all__ = ["schema"]

_COMMON: dict[str, Any] = {
    "target-id": {"description": "same as the key of this entry", "type": "string"},
    "created": {"description": "timestamp when this entry has been added", "type": "string"},
}

schema: dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "additionalProperties": {
        "oneOf": [
            {
                "description": "album",
                "type": "object",
                "required": ["target-id", "target-type", "album-folder", "playlist", "created"],
                "additionalProperties": False,
                "properties": {
                    **_COMMON,
                    "target-type": {"description": "type of the target", "type": "string", "enum": ["album"]},
                    "album-folder": {
                        "description": "folder of the album (relative to albums-folder) with the mp3 files and the "
                        "playlist",
                        "type": "string",
                    },
                    "playlist": {"description": "m3u playlist in the album folder", "type": "string"},
                    "title": {
                        "description": "title of the album - without it the title comes from the tracks or the folder",
                        "type": "string",
                    },
                    "cover": {
                        "description": "cover of the album: name of an image in the images folder - without it the "
                        "album shows an image of its folder or of its tracks",
                        "type": "string",
                    },
                },
            },
            {
                "description": "internet radio station",
                "type": "object",
                "required": ["target-id", "target-type", "name", "url", "created"],
                "additionalProperties": False,
                "properties": {
                    **_COMMON,
                    "target-type": {"description": "type of the target", "type": "string", "enum": ["radio"]},
                    "name": {"description": "name of the station", "type": "string"},
                    "url": {
                        "description": "http(s) url of the stream or of an m3u/pls playlist with the stream",
                        "type": "string",
                    },
                    "cover": {
                        "description": "cover of the station: name of an image in the images folder",
                        "type": "string",
                    },
                },
            },
            {
                "description": "entry of Spotify: an album, playlist, track, episode, podcast, audiobook or artist",
                "type": "object",
                "required": ["target-id", "target-type", "name", "uri", "created"],
                "additionalProperties": False,
                "properties": {
                    **_COMMON,
                    "target-type": {"description": "type of the target", "type": "string", "enum": ["spotify"]},
                    "name": {"description": "name of the entry", "type": "string"},
                    "uri": {
                        "description": "address that Spotify plays: spotify:<kind>:<id>",
                        "type": "string",
                        "pattern": "^spotify:(album|playlist|track|episode|show|audiobook|artist):[A-Za-z0-9]{1,64}$",
                    },
                    "cover": {
                        "description": "cover of the entry: name of an image in the images folder",
                        "type": "string",
                    },
                },
            },
            {
                "description": "advent calendar of Spotify: its figures are tags linked with their day",
                "type": "object",
                "required": ["target-id", "target-type", "name", "uri", "mode", "year", "locked", "created"],
                "additionalProperties": False,
                "properties": {
                    **_COMMON,
                    "target-type": {"description": "type of the target", "type": "string", "enum": ["calendar"]},
                    "name": {"description": "name of the calendar", "type": "string"},
                    "uri": {
                        "description": "album or playlist of Spotify with the chapters: spotify:<kind>:<id>",
                        "type": "string",
                        "pattern": "^spotify:(album|playlist):[A-Za-z0-9]{1,64}$",
                    },
                    "mode": {
                        "description": "chapters: all are there, day n plays the tracks of its door; growing: Spotify "
                        "adds one every day, the figures share one position",
                        "type": "string",
                        "enum": ["chapters", "growing"],
                    },
                    "year": {"description": "year of the December of the calendar", "type": "integer"},
                    "locked": {"description": "day n plays only from n December on", "type": "boolean"},
                    "tracks": {
                        "description": "the tracks of the source (chapters)",
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["uri"],
                            "additionalProperties": False,
                            "properties": {
                                "uri": {
                                    "description": "address of the track",
                                    "type": "string",
                                    "pattern": "^spotify:(track|episode):[A-Za-z0-9]{1,64}$",
                                },
                                "title": {"description": "title of the track", "type": "string"},
                                "seconds": {"description": "its length, 0 if not known", "type": "number"},
                            },
                        },
                    },
                    "doors": {
                        "description": "first and last track of each of the 24 days, counted from 1 (null: none)",
                        "type": "array",
                        "minItems": 24,
                        "maxItems": 24,
                        "items": {
                            "oneOf": [
                                {"type": "null"},
                                {
                                    "type": "array",
                                    "minItems": 2,
                                    "maxItems": 2,
                                    "items": {"type": "integer", "minimum": 1},
                                },
                            ]
                        },
                    },
                    "cover": {
                        "description": "cover of the calendar: name of an image in the images folder",
                        "type": "string",
                    },
                },
            },
        ]
    },
}
