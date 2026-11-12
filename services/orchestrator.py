import logging
import uuid
from typing import Any

from models.database import advance_session_song, get_session, save_session
from services.emotion_service import detect_emotion
from services.lyrics_service import LyricsService
from services.matching_service import rank_songs
from services.playback_service import PlaybackService
from services.song_text_service import SongTextService, strip_lyrics
from services.tag_service import TagService
from services.theme_mapper_service import get_themes

logger = logging.getLogger(__name__)


class OrchestratorError(Exception):
    """Raised when the recommendation pipeline encounters an unrecoverable error."""


class MoodTuneOrchestrator:
    """
    Coordinates Stations 1 through 7 of the MoodTune pipeline:
    User feeling -> Emotion -> Themes -> Candidates -> Text Enrichment ->
    Semantic Ranking -> Playback Resolution -> Session Persistence.
    """

    def __init__(
        self,
        tag_service: TagService | None = None,
        lyrics_service: LyricsService | None = None,
        text_service: SongTextService | None = None,
        playback_service: PlaybackService | None = None,
    ) -> None:
        self.tag_service = tag_service or TagService()
        self.lyrics_service = lyrics_service or LyricsService()
        self.text_service = text_service or SongTextService()
        self.playback_service = playback_service or PlaybackService()

    def find_recommendation(
        self,
        user_feeling: str,
        candidate_limit: int = 10,
    ) -> dict[str, Any]:
        """
        Execute the full recommendation pipeline for an input user feeling.
        """
        if not user_feeling or not user_feeling.strip():
            raise ValueError("user_feeling cannot be empty.")

        # Station 1: Emotion Detection
        emotion, confidence = detect_emotion(user_feeling)

        # Station 2: Emotion -> Search Themes
        themes = get_themes(emotion)
        primary_theme = themes[0] if themes else emotion

        # Station 3 & 4: Candidate Retrieval & Popularity Filtering
        candidates: list[dict[str, Any]] = []

        try:
            candidates = self.tag_service.get_tracks_by_mood(
                mood=primary_theme,
                limit=candidate_limit,
                start_page=1,
                max_pages=3,
            )
        except Exception as exc:
            logger.warning("TagService search failed (%s); trying LyricsService.", exc)

        # Fallback to Genius search if Last.fm tags produced no songs
        if not candidates and themes:
            for theme in themes:
                try:
                    candidates = self.lyrics_service.search_uncommon_songs(
                        keyword=theme,
                        limit=candidate_limit,
                    )
                    if candidates:
                        break
                except Exception as exc:
                    logger.warning("Genius search failed for theme '%s': %s", theme, exc)

        if not candidates:
            # Safe synthetic fallback song if external APIs return zero tracks
            candidates = [
                {
                    "title": "Weightless",
                    "artist": "Marconi Union",
                    "url": "https://www.last.fm/music/Marconi+Union/_/Weightless",
                    "listeners": 45000,
                    "scrobbles": 180000,
                    "tags": [emotion, "ambient", "calm"],
                    "found_under": emotion,
                }
            ]

        # Station 5: Song Text & Lyrics Enrichment
        enriched_songs = self.text_service.add_text(candidates)

        # Station 6: Semantic Matching & Ranking
        ranked_songs = rank_songs(user_feeling, enriched_songs)

        top_song = ranked_songs[0]

        # Station 7: Playback Resolution
        playback = self.playback_service.resolve(top_song)

        # Strip full lyrics before saving and sending to client
        clean_ranked_songs = strip_lyrics(ranked_songs)
        clean_top_song = clean_ranked_songs[0]

        session_id = str(uuid.uuid4())

        # Persist session to database
        save_session(
            session_id=session_id,
            user_text=user_feeling,
            detected_emotion=emotion,
            confidence=confidence,
            themes=themes,
            ranked_songs=clean_ranked_songs,
            current_playback=playback,
        )

        return {
            "session_id": session_id,
            "user_text": user_feeling,
            "detected_emotion": emotion,
            "confidence": confidence,
            "themes": themes,
            "song": clean_top_song,
            "playback": playback,
            "alternatives_count": len(clean_ranked_songs) - 1,
        }

    def get_next_song(self, session_id: str) -> dict[str, Any]:
        """
        Advance to the next ranked song in an existing session.
        """
        session = get_session(session_id)
        if not session:
            raise OrchestratorError(f"Session '{session_id}' not found.")

        current_idx = session["current_song_index"]
        ranked_songs = session["ranked_songs"]
        next_idx = current_idx + 1

        if next_idx >= len(ranked_songs):
            raise OrchestratorError(
                "No more alternative songs available in this session."
            )

        next_song = ranked_songs[next_idx]

        # Resolve playback for the next song
        new_playback = self.playback_service.resolve(next_song)

        # Update database with new song index and playback info
        advance_session_song(
            session_id=session_id,
            new_index=next_idx,
            new_playback=new_playback,
        )

        remaining = len(ranked_songs) - (next_idx + 1)

        return {
            "session_id": session_id,
            "song": next_song,
            "playback": new_playback,
            "remaining_alternatives": remaining,
        }

