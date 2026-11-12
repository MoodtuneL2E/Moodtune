import logging
from typing import Any

from models.database import get_session, save_feedback
from services.emotion_service import detect_emotion

logger = logging.getLogger(__name__)

# Psychological emotion valence mapping (standard circumplex affect model)
VALENCE_MAP: dict[str, int] = {
    "joy": 2,
    "surprise": 1,
    "neutral": 0,
    "disgust": -1,
    "fear": -2,
    "sadness": -2,
    "anger": -2,
}


class FeedbackServiceError(Exception):
    """Raised when feedback processing cannot be completed."""


class FeedbackService:
    """Evaluates whether the user is feeling better after listening."""

    @staticmethod
    def process_feedback(
        session_id: str,
        feeling_better: bool,
        rating: int | None = None,
        post_reflection: str | None = None,
    ) -> dict[str, Any]:
        """
        Evaluate post-listening emotional change, update session record,
        and generate tailored next-step guidance.
        """
        session = get_session(session_id)
        if not session:
            raise FeedbackServiceError(f"Session '{session_id}' not found.")

        initial_emotion = session["detected_emotion"]
        initial_valence = VALENCE_MAP.get(initial_emotion, 0)

        post_emotion: str | None = None
        valence_delta = 0

        if post_reflection and post_reflection.strip():
            detected_post, _ = detect_emotion(post_reflection.strip())
            post_emotion = detected_post
            post_valence = VALENCE_MAP.get(post_emotion, 0)
            valence_delta = post_valence - initial_valence

        # Overall improvement considers both direct user answer and textual valence shift
        improved = feeling_better or (valence_delta > 0)

        # Contextual summary & suggested actions
        if improved:
            summary_message = (
                "Glad to hear the song helped shift your headspace. "
                "Music can be a powerful emotional anchor."
            )
            suggested_action = (
                "Save this track to your favorites or take a quiet moment to reflect."
            )
        else:
            if initial_emotion in ("sadness", "fear", "anger"):
                summary_message = (
                    "It's completely normal to still feel heavy. Emotional processing "
                    "takes time, and sometimes a song only marks the beginning."
                )
                suggested_action = (
                    "Would you like to try the next recommended song, or explore a more uplifting vibe?"
                )
            else:
                summary_message = (
                    "Thanks for checking in. We didn't quite hit the mark this time."
                )
                suggested_action = (
                    "Try skipping to the next song in this session or describe your feeling with more detail."
                )

        save_feedback(
            session_id=session_id,
            feeling_better=feeling_better,
            rating=rating,
            post_reflection=post_reflection,
            post_emotion=post_emotion,
            valence_delta=valence_delta,
        )

        return {
            "session_id": session_id,
            "initial_emotion": initial_emotion,
            "post_emotion": post_emotion,
            "valence_delta": valence_delta,
            "improved": improved,
            "summary_message": summary_message,
            "suggested_action": suggested_action,
        }

