
import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

LASTFM_API_URL = "https://ws.audioscrobbler.com/2.0/"


class TagServiceError(Exception):
    """Raised when a Last.fm request fails."""


class TagService:
    """Discover mood-related music and filter less-popular tracks."""

    def __init__(self) -> None:
        self.api_key = os.getenv("LASTFM_API_KEY_TOKEN")

        if not self.api_key:
            raise TagServiceError(
                "LASTFM_API_KEY is missing from your .env file."
            )

    def _request(self, method: str, **params: Any) -> dict[str, Any]:
        """Send a request to Last.fm and return its JSON response."""

        request_params = {
            "method": method,
            "api_key": self.api_key,
            "format": "json",
            **params,
        }

        try:
            response = httpx.get(
                LASTFM_API_URL,
                params=request_params,
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()

        except (httpx.HTTPError, ValueError) as error:
            raise TagServiceError(
                f"Last.fm request failed: {error}"
            ) from error

        if "error" in data:
            raise TagServiceError(
                data.get("message", "Last.fm returned an error.")
            )

        return data

    def get_track_tags(
        self,
        artist: str,
        track: str,
    ) -> list[str]:
        """Return tags associated with a particular track."""

        data = self._request(
            "track.getTopTags",
            artist=artist,
            track=track,
        )

        tags = data.get("toptags", {}).get("tag", [])

        return [
            tag["name"]
            for tag in tags
            if tag.get("name")
        ]

    def _get_track_stats(
        self,
        artist: str,
        track: str,
    ) -> dict[str, int]:
        """Return listener and scrobble counts for one track."""

        data = self._request(
            "track.getInfo",
            artist=artist,
            track=track,
        )

        stats = data.get("track", {}).get("stats", {})

        return {
            "listeners": int(stats.get("listeners", 0)),
            "scrobbles": int(stats.get("playcount", 0)),
        }

    @staticmethod
    def _extract_track_identity(item: dict[str, Any]) -> tuple[str, str] | None:
        """Return the artist and title for a track item if valid."""

        artist_data = item.get("artist", {})
        artist = (
            artist_data.get("name", "")
            if isinstance(artist_data, dict)
            else artist_data
        )
        title = item.get("name", "")

        if not artist or not title:
            return None

        return artist, title

    def _meets_popularity_limits(
        self,
        artist: str,
        title: str,
        max_listeners: int,
        max_scrobbles: int,
    ) -> bool:
        """Return True when a track remains below the popularity thresholds."""

        stats = self._get_track_stats(artist, title)

        return (
            stats["listeners"] <= max_listeners
            and stats["scrobbles"] <= max_scrobbles
        )

    def _has_mood_tag(self, artist: str, title: str, mood: str) -> bool:
        """Return True when the track includes the requested mood tag."""

        tags = self.get_track_tags(artist, title)
        normalized_tags = {tag.casefold() for tag in tags}

        return mood.casefold() in normalized_tags

    def get_tracks_by_mood(
        self,
        mood: str,
        limit: int = 20,
        max_listeners: int = 50_000,
        max_scrobbles: int = 200_000,
    ) -> list[dict[str, Any]]:
        """Find mood-tagged tracks and retain less-popular ones."""

        if not mood.strip():
            return []

        if limit < 1:
            raise ValueError("limit must be greater than zero")

        if max_listeners < 0 or max_scrobbles < 0:
            raise ValueError("Popularity thresholds cannot be negative")

        data = self._request(
            "tag.getTopTracks",
            tag=mood,
            limit=min(limit, 100),
        )

        tracks = data.get("tracks", {}).get("track", [])
        uncommon_tracks: list[dict[str, Any]] = []

        for item in tracks:
            track_identity = self._extract_track_identity(item)
            if track_identity is None:
                continue

            artist, title = track_identity
            if not self._meets_popularity_limits(
                artist,
                title,
                max_listeners,
                max_scrobbles,
            ):
                continue

            if not self._has_mood_tag(artist, title, mood):
                continue

            stats = self._get_track_stats(artist, title)
            tags = self.get_track_tags(artist, title)

            uncommon_tracks.append(
                {
                    "title": title,
                    "artist": artist,
                    "url": item.get("url", ""),
                    "listeners": stats["listeners"],
                    "scrobbles": stats["scrobbles"],
                    "tags": tags,
                }
            )

            if len(uncommon_tracks) >= limit:
                break

        return uncommon_tracks
