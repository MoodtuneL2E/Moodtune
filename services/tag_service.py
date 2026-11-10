import os
from typing import Any

import httpx
from dotenv import load_dotenv

# CHANGED: tag_service no longer judges popularity itself. It asks
# PopularityService, so every source follows the SAME rule.
from services.popularity_service import (
    PopularityService,
    PopularityServiceError,
)

load_dotenv()

LASTFM_API_URL = "https://ws.audioscrobbler.com/2.0/"

# How many songs we ask Last.fm for on each page of the ranking.
# A "page" is just a slice of the ranking: page 1 is ranks 1-50,
# page 2 is ranks 51-100, and so on.
PAGE_SIZE = 50


class TagServiceError(Exception):
    """Raised when a Last.fm request fails."""


class TagService:
    """Find songs that listeners tagged with a mood.

    This class FINDS songs. Whether a song is uncommon is decided by
    PopularityService, which owns the listener and scrobble limits.
    """

    def __init__(self, popularity: PopularityService | None = None) -> None:
        self.api_key = os.getenv("LASTFM_API_KEY_TOKEN")

        if not self.api_key:
            raise TagServiceError(
                "LASTFM_API_KEY_TOKEN is missing from your .env file."
            )

        # CHANGED: the popularity service is handed in, or created here
        # if none was given. Passing one in lets a test (or a later,
        # stricter setting) swap the rule without editing this file.
        self.popularity = (
            popularity if popularity is not None else PopularityService()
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

    # CHANGED: _get_track_stats and _is_uncommon used to live here. They
    # are gone. This file kept its own copy of the popularity logic, and
    # that copy had drifted from PopularityService: it turned missing
    # data into 0 and ignored curly apostrophes. Now there is one copy.

    def get_tracks_by_mood(
        self,
        mood: str,
        limit: int = 20,
        start_page: int = 1,
        max_pages: int = 10,
        verbose: bool = False,
    ) -> list[dict[str, Any]]:
        """Find mood-tagged tracks and keep only the uncommon ones.

        `limit` is how many uncommon songs we WANT back. We read the
        ranking page by page, starting at `start_page`, until we have
        that many or we have read `max_pages` pages.

        What counts as "uncommon" is NOT decided here. It is decided by
        the PopularityService this class was given.
        """

        if not mood.strip():
            return []

        if limit < 1:
            raise ValueError("limit must be greater than zero")

        if start_page < 1 or max_pages < 1:
            raise ValueError("start_page and max_pages must be at least 1")

        uncommon_tracks: list[dict[str, Any]] = []
        page = start_page
        last_page = start_page + max_pages - 1

        # The loop stops for one of three reasons, so it can never run
        # forever:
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

                # One song that cannot be looked up must not crash a long
                # run that checks hundreds of songs. We skip that song.
                try:
                    # CHANGED: ask PopularityService instead of doing
                    # the lookup here.
                    stats = self.popularity.get_stats(artist, title)

                    # None means "Last.fm does not know this song". We
                    # cannot promise it is uncommon, so we drop it.
                    if stats is None:
                        if verbose:
                            print(f"  unknown to Last.fm: {title} - {artist}")
                        continue

                    # Cheap check first: if the song is too popular we
                    # stop here and save the request for its tags.
                    if not self.popularity.is_uncommon(stats):
                        if verbose:
                            print(
                                f"  too popular: {title} - {artist} "
                                f"({stats['listeners']:,} listeners, "
                                f"{stats['scrobbles']:,} scrobbles)"
                            )
                        continue

                    tags = self.get_track_tags(artist, title)

                except (PopularityServiceError, TagServiceError) as error:
                    if verbose:
                        print(f"  skipped {title} - {artist}: {error}")
                    continue

                # There is no "does it have the mood tag?" re-check. The
                # song came from tag.getTopTracks for this mood, so
                # Last.fm already says it has the tag. Very obscure
                # songs often have an empty tag list, and an empty list
                # means "no data", not "wrong mood".

                if verbose:
                    print(
                        f"  KEPT: {title} - {artist} "
                        f"({stats['listeners']:,} listeners)"
                    )

                uncommon_tracks.append(
                    {
                        "title": title,
                        "artist": artist,
                        "url": item.get("url", ""),
                        "listeners": stats["listeners"],
                        "scrobbles": stats["scrobbles"],
                        "tags": tags,
                        "found_under": mood,
                    }
                )

                if len(uncommon_tracks) >= limit:
                    break

            page += 1

        return uncommon_tracks