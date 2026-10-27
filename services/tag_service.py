import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

LASTFM_API_URL = "https://ws.audioscrobbler.com/2.0/"

# How many songs we ask Last.fm for on each page of the ranking.
# A "page" is just a slice of the ranking: page 1 is ranks 1-50,
# page 2 is ranks 51-100, and so on.
PAGE_SIZE = 50


class TagServiceError(Exception):
    """Raised when a Last.fm request fails."""


class TagService:
    """Discover mood-related music and filter less-popular tracks."""

    def __init__(self) -> None:
        self.api_key = os.getenv("LASTFM_API_KEY_TOKEN")

        if not self.api_key:
            raise TagServiceError(
                "LASTFM_API_KEY_TOKEN is missing from your .env file."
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

        # Last.fm puts "listeners" and "playcount" directly inside the
        # "track" object (there is no "stats" section), and both numbers
        # arrive as strings, so int() turns them into real numbers.
        track_data = data.get("track", {})

        return {
            "listeners": int(track_data.get("listeners", 0)),
            "scrobbles": int(track_data.get("playcount", 0)),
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

    # CHANGED: the old versions of these two helpers fetched their own
    # data from Last.fm. That meant the same song was looked up two or
    # three times. Now the loop fetches stats and tags ONCE per song, and
    # these helpers only judge the data they are handed. They make no
    # requests, so they are fast and easy to test.
    @staticmethod
    def _is_uncommon(
        stats: dict[str, int],
        max_listeners: int,
        max_scrobbles: int,
    ) -> bool:
        """Return True when a track is below both popularity limits."""

        return (
            stats["listeners"] <= max_listeners
            and stats["scrobbles"] <= max_scrobbles
        )

    @staticmethod
    def _has_mood_tag(tags: list[str], mood: str) -> bool:
        """Return True when the mood appears among a track's tags."""

        return mood.casefold() in {tag.casefold() for tag in tags}

    def get_tracks_by_mood(
        self,
        mood: str,
        limit: int = 20,
        max_listeners: int = 50_000,
        max_scrobbles: int = 200_000,
        start_page: int = 1,
        max_pages: int = 10,
        verbose: bool = False,
    ) -> list[dict[str, Any]]:
        """Find mood-tagged tracks and retain less-popular ones.

        `limit` is how many uncommon songs we WANT back. We read the
        ranking page by page, starting at `start_page`, until we have
        that many or we have read `max_pages` pages.
        """

        if not mood.strip():
            return []

        if limit < 1:
            raise ValueError("limit must be greater than zero")

        if max_listeners < 0 or max_scrobbles < 0:
            raise ValueError("Popularity thresholds cannot be negative")

        if start_page < 1 or max_pages < 1:
            raise ValueError("start_page and max_pages must be at least 1")

        uncommon_tracks: list[dict[str, Any]] = []
        page = start_page
        last_page = start_page + max_pages - 1

        # CHANGED: this loop is the main fix. Before, we read only the
        # top of the ranking (the famous songs), filtered them, and often
        # ended up with nothing. Now we keep going down the ranking, page
        # by page, until we have enough uncommon songs.
        #
        # The loop has three ways to stop, so it can never run forever:
        #   1. we found enough songs (len(...) >= limit)
        #   2. we read the maximum number of pages (page > last_page)
        #   3. Last.fm has no more songs to give (an empty page)
        while page <= last_page and len(uncommon_tracks) < limit:
            data = self._request(
                "tag.getTopTracks",
                tag=mood,
                limit=PAGE_SIZE,
                page=page,
            )

            tracks = data.get("tracks", {}).get("track", [])

            # Last.fm sometimes sends a single result as a dict instead
            # of a list. Wrapping it keeps the loop below simple.
            if isinstance(tracks, dict):
                tracks = [tracks]

            if not tracks:
                break  # stop reason 3: we have gone past the end

            if verbose:
                print(f"Page {page}: checking {len(tracks)} songs")

            for item in tracks:
                track_identity = self._extract_track_identity(item)
                if track_identity is None:
                    continue

                artist, title = track_identity

                # CHANGED: one song that Last.fm cannot look up (for
                # example "Track not found") must not crash a long run
                # that checks hundreds of songs. We skip that one song.
                try:
                    stats = self._get_track_stats(artist, title)

                    # Cheap check first: if the song is too popular we
                    # stop here and save the request for its tags.
                    if not self._is_uncommon(
                        stats, max_listeners, max_scrobbles
                    ):
                        if verbose:
                            print(
                                f"  too popular: {title} - {artist} "
                                f"({stats['listeners']:,} listeners)"
                            )
                        continue

                    tags = self.get_track_tags(artist, title)

                except TagServiceError as error:
                    if verbose:
                        print(f"  skipped {title} - {artist}: {error}")
                    continue

                if not self._has_mood_tag(tags, mood):
                    continue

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

            page += 1

        return uncommon_tracks