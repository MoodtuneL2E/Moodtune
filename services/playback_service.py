# ============================================================
# playback_service.py
#
# Step 6 of the pipeline: turn a song into something the screen
# can play.
#
# ONE JOB: given a song (title + artist), find the best place to
# listen to it and describe that place. It does NOT play anything.
# The play button lives in the screen (Step 9), which reads what
# this service returns.
#
# INPUT:  a song dict with "title" and "artist" (and, if we have it,
#         "url", the Last.fm or Genius page for the song)
# OUTPUT: a dict that always has a "source" key:
#
#   {"source": "audius",  "url": <audio stream>, "page_url": ..., "title": ..., "credit": <artist>}
#   {"source": "youtube", "url": <watch page>, "embed_url": <player>, "title": ..., "credit": <channel>}
#   {"source": "link",    "url": <the song's own page>}
#   {"source": "none"}
#
# THE CHAIN, tried in this order:
#   1. Audius   (free, full songs, but mostly independent artists)
#   2. YouTube  (huge catalogue, but about 100 searches a day for free)
#   3. a plain link to the song's page (needs no API at all)
#
# DEPENDS ON: Audius, YouTube, and YOUTUBE_API_KEY_TOKEN in .env.
# It imports none of our other services.
# ============================================================

import html
import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

AUDIUS_APP_NAME = "MoodTune"
AUDIUS_SEARCH_URL = "https://discoveryprovider.audius.co/v1/tracks/search"
AUDIUS_STREAM_URL = (
    "https://discoveryprovider.audius.co/v1/tracks/{track_id}/stream"
)
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"


class PlaybackServiceError(Exception):
    """Raised when a provider fails for a real reason (not 'no match')."""


def _norm(text: str) -> str:
    """Lowercase and keep only letters and digits.

    "Don't Stop (Live)" and "dont stop live" become the same string,
    so small spelling differences (and curly versus plain apostrophes)
    cannot hide a real match.
    """

    return "".join(ch for ch in text.lower() if ch.isalnum())


def _contains_either_way(a: str, b: str) -> bool:
    """True if one normalised text sits inside the other."""

    a, b = _norm(a), _norm(b)
    return bool(a) and bool(b) and (a in b or b in a)


class PlaybackService:
    """Find a playable version of a song, trying several providers."""

    KNOWN_PROVIDERS = ("audius", "youtube")

    def __init__(self, order: tuple[str, ...] = ("audius", "youtube")) -> None:
        # The order of the chain is ONE value, set here. If testing
        # shows Audius rarely has our songs, change this to
        # ("youtube", "audius") and nothing else has to change.
        for name in order:
            if name not in self.KNOWN_PROVIDERS:
                raise ValueError(f"Unknown provider: {name!r}")

        self.order = order

        self.youtube_key = os.getenv("YOUTUBE_API_KEY_TOKEN")

        # A missing key is a SETUP error, so we fail loudly right away.
        if not self.youtube_key:
            raise PlaybackServiceError(
                "YOUTUBE_API_KEY_TOKEN is missing from your .env file."
            )

        # Remembers answers for this run so the same song is never
        # searched twice. YouTube only gives about 100 searches a day,
        # so every repeat we avoid matters. (It is forgotten when the
        # program stops. A database cache can come later.)
        self._cache: dict[tuple[str, str], dict[str, Any]] = {}

    def resolve(
        self,
        song: dict[str, Any],
        verbose: bool = False,
    ) -> dict[str, Any]:
        """Return where to play this song. Always returns a dict."""

        title = song.get("title", "")
        artist = song.get("artist", "")

        # Without both, any search would be a guess. This is a mistake
        # in the calling code, so we raise instead of returning quietly.
        if not _norm(title) or not _norm(artist):
            raise ValueError("song needs a non-empty title and artist")

        key = (_norm(artist), _norm(title))
        if key in self._cache:
            if verbose:
                print("  (answered from the cache)")
            return dict(self._cache[key])

        providers = {
            "audius": self._find_on_audius,
            "youtube": self._find_on_youtube,
        }

        for name in self.order:
            try:
                result = providers[name](title, artist)
            except PlaybackServiceError as error:
                # One provider failing must not stop the chain.
                if verbose:
                    print(f"  {name}: FAILED ({error})")
                continue

            if result is None:
                if verbose:
                    print(f"  {name}: no match")
                continue

            if verbose:
                print(f"  {name}: found it")

            # Only real finds are cached. If YouTube failed today
            # (for example, quota used up), we want to try again
            # later, not remember the failure.
            self._cache[key] = result
            return dict(result)

        # Nothing playable anywhere. We still hold the song's own page.
        page = song.get("url", "")
        if page:
            if verbose:
                print("  falling back to the song's own page")
            return {"source": "link", "url": page}

        return {"source": "none"}

    def _find_on_audius(self, title: str, artist: str) -> dict[str, Any] | None:
        """Return an Audius result, or None if Audius does not have it."""

        try:
            response = httpx.get(
                AUDIUS_SEARCH_URL,
                params={
                    "query": f"{title} {artist}",
                    "app_name": AUDIUS_APP_NAME,
                    "limit": 5,
                },
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise PlaybackServiceError(
                f"Audius request failed: {error}"
            ) from error

        # An empty list must only ever mean "Audius does not have it".
        # If the reply is not the shape we expect, that is a failure.
        if "data" not in data:
            raise PlaybackServiceError("Audius reply had no 'data' field")

        for track in data["data"]:
            uploader = (track.get("user") or {}).get("name", "")
            track_id = track.get("id")

            # We skip a track only when Audius says "False" outright.
            if track.get("is_streamable") is False or not track_id:
                continue

            # BOTH title and artist must match. Matching only the title
            # would happily play a different artist's song with the
            # same name.
            if not _contains_either_way(title, track.get("title", "")):
                continue
            if not _contains_either_way(artist, uploader):
                continue

            permalink = track.get("permalink", "")
            return {
                "source": "audius",
                "url": (
                    AUDIUS_STREAM_URL.format(track_id=track_id)
                    + f"?app_name={AUDIUS_APP_NAME}"
                ),
                "page_url": f"https://audius.co{permalink}" if permalink else "",
                "title": track.get("title", ""),
                # Audius asks apps to credit the artist wherever a song
                # plays, so the screen must show this.
                "credit": uploader,
            }

        return None

    def _find_on_youtube(self, title: str, artist: str) -> dict[str, Any] | None:
        """Return a YouTube result, or None if no video matches."""

        try:
            response = httpx.get(
                YOUTUBE_SEARCH_URL,
                params={
                    "part": "snippet",
                    "q": f"{artist} {title}",
                    "type": "video",
                    "maxResults": 5,
                    "key": self.youtube_key,
                },
                timeout=10.0,
            )
            data = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise PlaybackServiceError(
                f"YouTube request failed: {error}"
            ) from error

        # YouTube explains its errors in the body (for example
        # "quota exceeded"), so we read that before the status code.
        if "error" in data:
            message = data["error"].get("message", "unknown error")
            raise PlaybackServiceError(f"YouTube error: {message}")

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise PlaybackServiceError(
                f"YouTube request failed: {error}"
            ) from error

        for item in data.get("items", []):
            video_id = (item.get("id") or {}).get("videoId")
            snippet = item.get("snippet") or {}

            # YouTube writes titles with HTML codes, for example
            # "Don&#39;t" for "Don't". unescape turns them back into
            # normal text, or a real match would be missed.
            video_title = html.unescape(snippet.get("title", ""))
            channel = html.unescape(snippet.get("channelTitle", ""))

            if not video_id:
                continue

            # The video title must CONTAIN our song title. This is what
            # rejects other videos by the same artist (a promo video, a
            # full album) that the search also returns.
            if _norm(title) not in _norm(video_title):
                continue

            # And the artist must appear in the video title or be the
            # channel that uploaded it.
            if _norm(artist) not in _norm(video_title) and (
                _norm(artist) not in _norm(channel)
            ):
                continue

            return {
                "source": "youtube",
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "embed_url": f"https://www.youtube.com/embed/{video_id}",
                "title": video_title,
                "credit": channel,
            }

        return None