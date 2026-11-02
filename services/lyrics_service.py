import os
from typing import Any

import httpx
from dotenv import load_dotenv

from services.popularity_service import PopularityService

load_dotenv()

GENIUS_API_URL = "https://api.genius.com"


class LyricsServiceError(Exception):
    """Raised when the Genius service cannot complete a request."""


class LyricsService:
    """Search Genius for songs related to a theme or keyword."""

    def __init__(self, popularity: PopularityService | None = None) -> None:
        self.access_token = os.getenv("GENIUS_API_KEY_TOKEN")

        if not self.access_token:
            # CHANGED: the old message named GENIUS_ACCESS_TOKEN, but
            # the code reads GENIUS_API_KEY_TOKEN. A wrong name in an
            # error message sends people to the wrong line of .env.
            raise LyricsServiceError(
                "GENIUS_API_KEY_TOKEN is missing from your .env file."
            )

        # CHANGED: optional. If none is given, one is created the first
        # time it is needed (see search_uncommon_songs). Searching
        # Genius alone therefore does not require a Last.fm key.
        self.popularity = popularity

    def search_songs(
        self,
        keyword: str,
        limit: int = 10,
    ) -> list[dict[str, str]]:
        """Return songs matching a search keyword (any popularity)."""

        if not keyword.strip():
            return []

        if limit < 1:
            raise ValueError("limit must be greater than zero")

        headers = {
            "Authorization": f"Bearer {self.access_token}",
        }

        params: dict[str, str | int] = {
            "q": keyword,
            "per_page": min(limit, 20),
        }

        # CHANGED: response.json() is now inside the try, and ValueError
        # is caught too. If Genius ever sends back something that is not
        # JSON, callers get a LyricsServiceError, like everywhere else.
        try:
            response = httpx.get(
                f"{GENIUS_API_URL}/search",
                headers=headers,
                params=params,
                timeout=10.0,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()

        except (httpx.HTTPError, ValueError) as error:
            raise LyricsServiceError(
                f"Genius search failed: {error}"
            ) from error

        hits = data.get("response", {}).get("hits", [])

        songs: list[dict[str, str]] = []

        for hit in hits:
            song = hit.get("result", {})
            artist = song.get("primary_artist", {})

            songs.append(
                {
                    "title": song.get("title", ""),
                    "artist": artist.get("name", ""),
                    "url": song.get("url", ""),
                }
            )

            if len(songs) >= limit:
                break

        return songs

    def search_uncommon_songs(
        self,
        keyword: str,
        limit: int = 10,
        max_candidates: int = 20,
        verbose: bool = False,
    ) -> list[dict[str, Any]]:
        """Search Genius, then keep only the uncommon songs.

        CHANGED: new method. It asks Genius for up to `max_candidates`
        songs, then hands them to PopularityService, which looks up each
        song's listener numbers on Last.fm and drops famous or unknown
        ones. Each song that survives comes back with "listeners" and
        "scrobbles" added.

        Known limit: Genius sorts by relevance, so famous songs tend to
        come first, and this reads only one page of results. We may get
        fewer than `limit` songs back.
        """

        if self.popularity is None:
            self.popularity = PopularityService()

        candidates = self.search_songs(keyword, limit=max_candidates)

        uncommon = self.popularity.filter_uncommon(
            candidates,
            verbose=verbose,
        )

        return uncommon[:limit]