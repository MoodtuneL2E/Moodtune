# ============================================================
# song_text_service.py
#
# The step between the finders and the matcher.
#
# WHY IT EXISTS: matching_service compares the user's words with
# text about each song, but the finders only give it a title and an
# artist, which says almost nothing about mood. In our experiment,
# the right song scored 0.50 when it had meaningful text, and the
# best real song scored 0.17 with only its title and artist.
#
# ONE JOB: for each song, collect the best text we can and say HOW
# GOOD that text is. It adds three fields to a COPY of each song:
#
#   "lyrics"      the lyrics, or "" if we have none
#   "theme"       tags and the mood the song was found under, or ""
#   "text_state"  one of:
#       "lyrics"        LRCLIB answered and has the lyrics
#       "instrumental"  LRCLIB answered and says there are none
#       "unknown"       LRCLIB answered, but has no matching song
#       "unavailable"   the lookup itself FAILED (network, bad reply)
#   "lyrics_chars"  how long the lyrics are (useful when judging
#                   how much signal a song really gives)
#
# "unknown" and "unavailable" are kept apart on purpose. One means
# "we asked and it is not there", the other means "we could not ask".
# Mixing them up is the same mistake as treating missing data as 0.
#
# SOURCE: LRCLIB, a free community lyrics database. No key needed.
# Because the community fills it in, its data is not always tidy
# (duplicates, and an "instrumental" flag that is sometimes wrong).
# So we trust actual lyrics text over the flag.
#
# COPYRIGHT: lyrics are copyrighted. They are held in memory ONLY to
# score songs. They are never printed, stored or logged here, and
# strip_lyrics() (below) removes them before songs go to the screen.
#
# DEPENDS ON: LRCLIB only. It imports none of our other services.
# ============================================================

from typing import Any

import httpx

LRCLIB_SEARCH_URL = "https://lrclib.net/api/search"

# LRCLIB asks apps to say who they are.
USER_AGENT = "MoodTune learning project"


class SongTextServiceError(Exception):
    """Raised when LRCLIB could not be asked, or sent a bad reply."""


def _norm(text: str) -> str:
    """Lowercase and keep only letters and digits."""

    return "".join(ch for ch in text.lower() if ch.isalnum())


def _either(a: str, b: str) -> bool:
    """True if one normalised text sits inside the other."""

    a, b = _norm(a), _norm(b)
    return bool(a) and bool(b) and (a in b or b in a)


def strip_lyrics(songs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return copies of the songs WITHOUT their lyrics.

    Call this before songs go to the screen or into any response, log
    or file. rank_songs copies every field of a song, so without this
    step the lyrics would travel all the way to the user.
    """

    return [
        {key: value for key, value in song.items() if key != "lyrics"}
        for song in songs
    ]


class SongTextService:
    """Add lyrics, theme and a text_state to songs."""

    def __init__(self) -> None:
        # Remembers answers for this run, so the same song is never
        # looked up twice. LRCLIB is a free community service, so we
        # avoid asking it for the same thing again.
        self._cache: dict[tuple[str, str], tuple[str, str]] = {}

    def add_text(
        self,
        songs: list[dict[str, Any]],
        verbose: bool = False,
    ) -> list[dict[str, Any]]:
        """Return copies of the songs with text fields added."""

        enriched: list[dict[str, Any]] = []

        for song in songs:
            title = song.get("title", "")
            artist = song.get("artist", "")

            if not _norm(title) or not _norm(artist):
                # Without both we cannot search. Nothing was asked, so
                # "unknown" is the honest label.
                state, lyrics = "unknown", ""
            else:
                try:
                    state, lyrics = self._lookup(title, artist)
                except SongTextServiceError as error:
                    # One failed lookup must not stop the whole list.
                    state, lyrics = "unavailable", ""
                    if verbose:
                        print(f"  lookup failed: {title} - {artist}: {error}")

            if verbose:
                # Only the state and a length are printed, never lyrics.
                print(
                    f"  {state:12} {title} - {artist} "
                    f"({len(lyrics)} characters)"
                )

            enriched.append(
                {
                    **song,
                    "lyrics": lyrics,
                    "lyrics_chars": len(lyrics),
                    "theme": self._build_theme(song),
                    "text_state": state,
                }
            )

        return enriched

    @staticmethod
    def _build_theme(song: dict[str, Any]) -> str:
        """Join the song's tags and the mood it was found under.

        For a song with no lyrics (an instrumental), this may be the
        only text we have. It can be an empty string, and that is a
        real answer: "we know nothing about this song's mood".
        """

        parts = [str(tag) for tag in (song.get("tags") or [])]

        mood = song.get("found_under")
        if mood and str(mood).casefold() not in {p.casefold() for p in parts}:
            parts.append(str(mood))

        return ", ".join(parts)

    def _lookup(self, title: str, artist: str) -> tuple[str, str]:
        """Ask LRCLIB. Return (state, lyrics)."""

        key = (_norm(artist), _norm(title))
        if key in self._cache:
            return self._cache[key]

        try:
            response = httpx.get(
                LRCLIB_SEARCH_URL,
                params={"track_name": title, "artist_name": artist},
                headers={"User-Agent": USER_AGENT},
                timeout=10.0,
            )
            response.raise_for_status()
            results = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise SongTextServiceError(
                f"LRCLIB request failed: {error}"
            ) from error

        # A normal answer is a LIST of songs. Anything else (for
        # example an error message) is a failure, not "no songs".
        if not isinstance(results, list):
            raise SongTextServiceError("LRCLIB reply was not a list")

        # Keep only results that are really our song: BOTH the title
        # and the artist must match.
        matches = [
            item
            for item in results
            if _either(title, item.get("trackName", ""))
            and _either(artist, item.get("artistName", ""))
        ]

        # LRCLIB often holds several copies, and some titles carry
        # extras such as "(Official Music Video)". Exact titles first.
        matches.sort(
            key=lambda item: _norm(item.get("trackName", "")) != _norm(title)
        )

        outcome = ("unknown", "")

        for item in matches:
            text = (item.get("plainLyrics") or "").strip()
            if text:
                outcome = ("lyrics", text)
                break
        else:
            # No lyrics anywhere. We only call a song instrumental
            # when LRCLIB says so. Silence alone means "unknown".
            if any(item.get("instrumental") for item in matches):
                outcome = ("instrumental", "")

        # Only real answers are cached. A failure raised above, so
        # it never reaches this line and will be retried next time.
        self._cache[key] = outcome
        return outcome
    