import os
import sys
import unittest
import uuid
from unittest.mock import MagicMock, patch

# Ensure root directory is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.database import (
    advance_session_song,
    get_session,
    init_db,
    list_sessions,
    save_feedback,
    save_session,
)
from services.feedback_service import FeedbackService
from services.orchestrator import MoodTuneOrchestrator
from fastapi.testclient import TestClient
from main import app


class TestBackend(unittest.TestCase):
    def setUp(self):
        init_db()

    def test_database_crud(self):
        session_id = f"test-session-{uuid.uuid4()}"
        user_text = "I feel lonely and sad."
        emotion = "sadness"
        confidence = 0.85
        themes = ["loss", "letting go"]
        ranked_songs = [
            {"title": "Song 1", "artist": "Artist 1", "url": "http://song1.com"},
            {"title": "Song 2", "artist": "Artist 2", "url": "http://song2.com"},
        ]
        playback = {"source": "audius", "url": "http://stream.audius.co/1"}

        save_session(
            session_id=session_id,
            user_text=user_text,
            detected_emotion=emotion,
            confidence=confidence,
            themes=themes,
            ranked_songs=ranked_songs,
            current_playback=playback,
        )

        session = get_session(session_id)
        self.assertIsNotNone(session)
        self.assertEqual(session["user_text"], user_text)
        self.assertEqual(session["detected_emotion"], emotion)
        self.assertEqual(len(session["ranked_songs"]), 2)
        self.assertEqual(session["current_song_index"], 0)

        # Test advance
        new_playback = {"source": "youtube", "url": "http://youtube.com/watch?v=2"}
        advance_session_song(session_id, 1, new_playback)

        updated_session = get_session(session_id)
        self.assertEqual(updated_session["current_song_index"], 1)
        self.assertEqual(updated_session["current_playback"]["source"], "youtube")

        # Test feedback
        success = save_feedback(
            session_id=session_id,
            feeling_better=True,
            rating=5,
            post_reflection="Feeling much lighter now",
            post_emotion="joy",
            valence_delta=4,
        )
        self.assertTrue(success)

        final_session = get_session(session_id)
        self.assertEqual(final_session["feedback_feeling_better"], 1)
        self.assertEqual(final_session["feedback_rating"], 5)
        self.assertEqual(final_session["post_emotion"], "joy")
        self.assertEqual(final_session["valence_delta"], 4)

        # Test list_sessions
        all_sessions = list_sessions(limit=10)
        self.assertTrue(any(s["session_id"] == session_id for s in all_sessions))

    def test_feedback_service(self):
        session_id = f"test-feedback-{uuid.uuid4()}"
        save_session(
            session_id=session_id,
            user_text="I'm so exhausted and sad",
            detected_emotion="sadness",
            confidence=0.88,
            themes=["loss", "grief"],
            ranked_songs=[{"title": "Quiet", "artist": "Band"}],
            current_playback={"source": "audius", "url": "http://audius.co/quiet"},
        )

        res = FeedbackService.process_feedback(
            session_id=session_id,
            feeling_better=True,
            rating=4,
            post_reflection="This song calmed me down and made me smile.",
        )

        self.assertTrue(res["improved"])
        self.assertEqual(res["initial_emotion"], "sadness")
        self.assertEqual(res["post_emotion"], "joy")
        self.assertGreater(res["valence_delta"], 0)
        self.assertIn("summary_message", res)

    def test_orchestrator_mocked(self):
        # Create orchestrator with mock dependencies to test pipeline orchestration
        mock_tag_service = MagicMock()
        mock_tag_service.get_tracks_by_mood.return_value = [
            {
                "title": "Echoes of Silence",
                "artist": "Indie Band",
                "url": "http://last.fm/track",
                "listeners": 12000,
                "scrobbles": 40000,
                "tags": ["melancholy"],
                "found_under": "loss",
            }
        ]

        mock_playback_service = MagicMock()
        mock_playback_service.resolve.return_value = {
            "source": "audius",
            "url": "http://audius.stream.co/123",
            "title": "Echoes of Silence",
            "credit": "Indie Band",
        }

        orchestrator = MoodTuneOrchestrator(
            tag_service=mock_tag_service,
            playback_service=mock_playback_service,
        )

        res = orchestrator.find_recommendation("I feel really down today")
        self.assertIn("session_id", res)
        self.assertEqual(res["detected_emotion"], "sadness")
        self.assertEqual(res["song"]["title"], "Echoes of Silence")
        self.assertEqual(res["playback"]["source"], "audius")

        session_id = res["session_id"]
        stored = get_session(session_id)
        self.assertIsNotNone(stored)
        self.assertEqual(stored["detected_emotion"], "sadness")

    def test_fastapi_endpoints(self):
        client = TestClient(app)
        
        # Test health check
        health_resp = client.get("/api/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.json(), {"status": "healthy"})

        # Test root documentation link
        root_resp = client.get("/")
        self.assertEqual(root_resp.status_code, 200)
        self.assertIn("service", root_resp.json())

        # Test sessions listing
        sessions_resp = client.get("/api/mood/sessions")
        self.assertEqual(sessions_resp.status_code, 200)
        self.assertIsInstance(sessions_resp.json(), list)



if __name__ == "__main__":
    unittest.main()

