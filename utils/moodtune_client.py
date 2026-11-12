from typing import Any
import httpx
from services.orchestrator import MoodTuneOrchestrator
from services.feedback_service import FeedbackService


class MoodTuneClient:
    """
    Client helper designed specifically for Streamlit or frontend developers.
    
    Can operate in two modes:
      1. API Mode: Sends HTTP requests to a running MoodTune FastAPI server (default).
      2. Direct Mode: Calls internal Python services directly without an HTTP server.
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        direct_mode: bool = False,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.direct_mode = direct_mode

        if direct_mode:
            self._orchestrator = MoodTuneOrchestrator()
            self._feedback_service = FeedbackService()
        else:
            self._client = httpx.Client(base_url=self.base_url, timeout=30.0)

    def recommend(self, text: str, limit: int = 10) -> dict[str, Any]:
        """Submit user mood and get song recommendation and playback."""
        if self.direct_mode:
            return self._orchestrator.find_recommendation(text, candidate_limit=limit)

        response = self._client.post(
            "/api/mood/recommend",
            json={"text": text, "limit": limit},
        )
        response.raise_for_status()
        return response.json()

    def next_song(self, session_id: str) -> dict[str, Any]:
        """Advance to the next alternative song in the session."""
        if self.direct_mode:
            return self._orchestrator.get_next_song(session_id)

        response = self._client.post(
            "/api/mood/next",
            json={"session_id": session_id},
        )
        response.raise_for_status()
        return response.json()

    def send_feedback(
        self,
        session_id: str,
        feeling_better: bool,
        rating: int | None = None,
        post_reflection: str | None = None,
    ) -> dict[str, Any]:
        """Submit post-listening feedback to evaluate emotional improvement."""
        if self.direct_mode:
            return self._feedback_service.process_feedback(
                session_id=session_id,
                feeling_better=feeling_better,
                rating=rating,
                post_reflection=post_reflection,
            )

        response = self._client.post(
            "/api/mood/feedback",
            json={
                "session_id": session_id,
                "feeling_better": feeling_better,
                "rating": rating,
                "post_reflection": post_reflection,
            },
        )
        response.raise_for_status()
        return response.json()

    def get_history(self, limit: int = 20) -> list[dict[str, Any]]:
        """Get past session history."""
        if self.direct_mode:
            from models.database import list_sessions
            return list_sessions(limit)

        response = self._client.get("/api/mood/sessions", params={"limit": limit})
        response.raise_for_status()
        return response.json()

