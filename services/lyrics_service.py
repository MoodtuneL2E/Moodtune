import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

GENIUS_API_URL = "https://api.genius.com"


class LyricsServiceError(Exception):
    """Raised when the Genius service cannot complete a request."""


class LyricsService:
    """Search Genius for songs related to a theme or keyword."""

    def __init__(self) -> None:
        self.access_token = os.getenv("GENIUS_API_KEY_TOKEN")

        if not self.access_token:
            raise LyricsServiceError(
                "GENIUS_ACCESS_TOKEN is missing from your .env file."
            )

    def search_songs(
        self,
        keyword: str,
        limit: int = 10,
    ) -> list[dict[str, str]]:
        """Return songs matching a search keyword."""

        if not keyword.strip():
            return []

        if limit < 1:
            raise ValueError("limit must be greater than zero")

        headers = {
            "Authorization": f"Bearer {self.access_token}",
        }

        params = {
            "q": keyword,
            "per_page": min(limit, 20),
        }

        try:
            response = httpx.get(
                f"{GENIUS_API_URL}/search",
                headers=headers,
                params=params,
                timeout=10.0,
            )
            response.raise_for_status()

        except httpx.HTTPError as error:
            raise LyricsServiceError(
                f"Genius search failed: {error}"
            ) from error

        data: dict[str, Any] = response.json()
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
