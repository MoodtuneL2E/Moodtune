import logging
from typing import Any

from fastapi import HTTPException
from models.database import get_session, list_sessions
from models.schemas import (
    FeedbackRequest,
    FeedbackResponse,
    MoodRequest,
    NextSongRequest,
    NextSongResponse,
    PlaybackModel,
    RecommendationResponse,
    SessionHistoryItem,
    SongModel,
)
from services.feedback_service import FeedbackService, FeedbackServiceError
from services.orchestrator import MoodTuneOrchestrator, OrchestratorError

logger = logging.getLogger(__name__)


class MoodController:
    """Controller managing HTTP interactions for MoodTune."""

    def __init__(self, orchestrator: MoodTuneOrchestrator | None = None) -> None:
        self.orchestrator = orchestrator or MoodTuneOrchestrator()
        self.feedback_service = FeedbackService()

    def recommend(self, payload: MoodRequest) -> RecommendationResponse:
        """Process user mood and return the primary song recommendation."""
        try:
            result = self.orchestrator.find_recommendation(
                user_feeling=payload.text,
                candidate_limit=payload.limit,
            )

            song_data = result["song"]
            playback_data = result["playback"]

            return RecommendationResponse(
                session_id=result["session_id"],
                user_text=result["user_text"],
                detected_emotion=result["detected_emotion"],
                confidence=result["confidence"],
                themes=result["themes"],
                song=SongModel(**song_data),
                playback=PlaybackModel(**playback_data),
                alternatives_count=result["alternatives_count"],
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            logger.exception("Failed to generate recommendation: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=f"Error generating recommendation: {exc}",
            )

    def next_song(self, payload: NextSongRequest) -> NextSongResponse:
        """Skip to the next recommended song in the current session."""
        try:
            result = self.orchestrator.get_next_song(session_id=payload.session_id)
            return NextSongResponse(
                session_id=result["session_id"],
                song=SongModel(**result["song"]),
                playback=PlaybackModel(**result["playback"]),
                remaining_alternatives=result["remaining_alternatives"],
            )
        except OrchestratorError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            logger.exception("Failed to advance song: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=f"Error advancing song: {exc}",
            )

    def feedback(self, payload: FeedbackRequest) -> FeedbackResponse:
        """Record post-listening feedback and return mood shift analysis."""
        try:
            result = self.feedback_service.process_feedback(
                session_id=payload.session_id,
                feeling_better=payload.feeling_better,
                rating=payload.rating,
                post_reflection=payload.post_reflection,
            )
            return FeedbackResponse(**result)
        except FeedbackServiceError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            logger.exception("Failed to record feedback: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=f"Error processing feedback: {exc}",
            )

    def get_session(self, session_id: str) -> dict[str, Any]:
        """Fetch details of a single session."""
        session = get_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session '{session_id}' not found.",
            )
        return session

    def get_history(self, limit: int = 50) -> list[SessionHistoryItem]:
        """Fetch history of recent sessions."""
        rows = list_sessions(limit=limit)
        return [SessionHistoryItem(**r) for r in rows]

