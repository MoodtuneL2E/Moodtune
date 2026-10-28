# ============================================================
# popularity_service.py
#
# Step 4 of the pipeline: remove famous songs.
#
# ONE JOB: given songs from ANY source (Genius, Last.fm, anything
# else we add later), find out how popular each one is and keep only
# the uncommon ones. The popularity rule (the two limits below) lives
# here and nowhere else, so changing it means editing one file.
#
# WHERE THE NUMBERS COME FROM: Last.fm. Its track.getInfo method
# returns listener and play counts for any title + artist, so it can
# judge songs that Genius found too. (Spotify used to give a
# popularity score, but removed it in February 2026.)
#
# INPUT:  a list of songs, each a dict with at least "title" and "artist"
# OUTPUT: a shorter list of copies of those songs, each with
#         "listeners" and "scrobbles" added
#
# DEPENDS ON: the Last.fm API and the LASTFM_API_KEY_TOKEN in .env.
# It does NOT import tag_service or lyrics_service, so other services
# can use it without creating a circle.
# ============================================================

import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

LASTFM_API_URL = "https://ws.audioscrobbler.com/2.0/"

# Last.fm's error code for "I don't know that track". We treat it as an
# ANSWER ("unknown song"), not as a failure, because it is a normal
# thing to happen for obscure or oddly spelled songs.
LASTFM_NOT_FOUND = 6


class PopularityServiceError(Exception):
    """Raised when we could not get popularity data (network, bad key...)."""


class PopularityService:
    """Decide which songs are uncommon, using Last.fm listener counts."""

    def __init__(
        self,
        max_listeners: int = 50_000,
        max_scrobbles: int = 200_000,
    ) -> None:
        # The limits are set ONCE, here. Everything that uses this
        # service gets the same definition of "uncommon".
        if max_listeners < 0 or max_scrobbles < 0:
            raise ValueError("Popularity limits cannot be negative")

        self.max_listeners = max_listeners
        self.max_scrobbles = max_scrobbles

        self.api_key = os.getenv("LASTFM_API_KEY_TOKEN")

        # A missing key is a SETUP error, so we fail loudly right away.
        if not self.api_key:
            raise PopularityServiceError(
                "LASTFM_API_KEY_TOKEN is missing from your .env file."
            )

    @staticmethod
    def _clean(text: str) -> str:
        """Replace "curly" quotes and apostrophes with plain ones.

        Genius writes I\u2019m with a curly apostrophe. Last.fm usually
        stores the same title with a plain one (I'm). When we asked
        Last.fm for the curly version, it matched a nearly empty
        duplicate entry, so a song with 42,447 listeners showed up as
        6. Famous songs then looked uncommon, with no error anywhere.

        We use \\u escapes so the file survives any editor or encoding.
        We only clean the text sent to Last.fm. The song we hand back
        keeps Genius's original spelling, so display is unchanged.
        """

        return (
            text.replace("\u2019", "'")
            .replace("\u2018", "'")
            .replace("\u201c", '"')
            .replace("\u201d", '"')
        )

    def get_stats(self, artist: str, title: str) -> dict[str, int] | None:
        """Return {"listeners": ..., "scrobbles": ...} for one song.

        Returns None when Last.fm does not know the song (or has no
        numbers for it). None means "unknown", and it is NOT the same
        as 0. Treating "no data" as "zero listeners" is the bug that
        made every song look uncommon earlier in this project.

        Raises PopularityServiceError for real failures (network
        trouble, a rejected key), because those are not answers about
        the song.
        """

        params = {
            "method": "track.getInfo",
            "api_key": self.api_key,
            "format": "json",
            "artist": self._clean(artist),
            "track": self._clean(title),
            # Asks Last.fm to fix small spelling differences between
            # Genius's version of a name and its own.
            "autocorrect": 1,
        }

        try:
            response = httpx.get(LASTFM_API_URL, params=params, timeout=10.0)
            data = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise PopularityServiceError(
                f"Last.fm request failed: {error}"
            ) from error

        # Checked BEFORE raise_for_status, in case Last.fm sends the
        # "not found" answer together with an HTTP error status.
        if data.get("error") == LASTFM_NOT_FOUND:
            return None

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise PopularityServiceError(
                f"Last.fm request failed: {error}"
            ) from error

        if "error" in data:
            raise PopularityServiceError(
                data.get("message", "Last.fm returned an error.")
            )

        # "listeners" and "playcount" sit directly inside "track", and
        # both arrive as strings such as "4254187".
        track_data = data.get("track", {})
        listeners = track_data.get("listeners")
        playcount = track_data.get("playcount")

        if listeners is None or playcount is None:
            return None

        return {"listeners": int(listeners), "scrobbles": int(playcount)}

    def is_uncommon(self, stats: dict[str, int]) -> bool:
        """True when a song is under BOTH limits.

        This makes no requests. It only judges numbers it is handed,
        so it is instant and easy to test.
        """

        return (
            stats["listeners"] <= self.max_listeners
            and stats["scrobbles"] <= self.max_scrobbles
        )

    def filter_uncommon(
        self,
        songs: list[dict[str, Any]],
        verbose: bool = False,
    ) -> list[dict[str, Any]]:
        """Keep only the uncommon songs, adding their numbers.

        A song is dropped when it is too popular, when Last.fm does not
        know it, or when the lookup failed. We never keep a song we
        could not check, because the promise of this app is "uncommon",
        and we cannot promise that about a song we could not verify.
        """

        kept: list[dict[str, Any]] = []
        too_popular = 0
        unknown = 0
        failed = 0

        for song in songs:
            artist = song.get("artist", "")
            title = song.get("title", "")

            if not artist or not title:
                unknown += 1
                continue

            try:
                stats = self.get_stats(artist, title)
            except PopularityServiceError as error:
                # One failed lookup must not stop the rest of the list.
                failed += 1
                if verbose:
                    print(f"  lookup failed: {title} - {artist}: {error}")
                continue

            if stats is None:
                unknown += 1
                if verbose:
                    print(f"  unknown to Last.fm: {title} - {artist}")
                continue

            if not self.is_uncommon(stats):
                too_popular += 1
                if verbose:
                    print(
                        f"  too popular: {title} - {artist} "
                        f"({stats['listeners']:,} listeners, "
                        f"{stats['scrobbles']:,} scrobbles)"
                    )
                continue

            # A COPY with the numbers added. We never change the list
            # that was passed in, so the caller's data stays untouched.
            kept.append({**song, **stats})

            if verbose:
                print(
                    f"  KEPT: {title} - {artist} "
                    f"({stats['listeners']:,} listeners)"
                )

        if verbose:
            print(
                f"Checked {len(songs)}: kept {len(kept)}, "
                f"too popular {too_popular}, unknown {unknown}, "
                f"failed {failed}"
            )

        return kept