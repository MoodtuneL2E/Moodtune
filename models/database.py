from contextlib import contextmanager
import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Generator

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "moodtune.db",
)


@contextmanager
def _get_connection() -> Generator[sqlite3.Connection, None, None]:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()



def init_db() -> None:
    """Initialize the SQLite database schema if it doesn't already exist."""
    with _get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_text TEXT NOT NULL,
                detected_emotion TEXT NOT NULL,
                confidence REAL NOT NULL,
                themes_json TEXT NOT NULL,
                current_song_index INTEGER DEFAULT 0,
                ranked_songs_json TEXT NOT NULL,
                current_playback_json TEXT NOT NULL,
                feedback_feeling_better INTEGER,
                feedback_rating INTEGER,
                post_reflection TEXT,
                post_emotion TEXT,
                valence_delta INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_session(
    session_id: str,
    user_text: str,
    detected_emotion: str,
    confidence: float,
    themes: list[str],
    ranked_songs: list[dict[str, Any]],
    current_playback: dict[str, Any],
) -> None:
    """Save a newly created recommendation session."""
    now = datetime.now(timezone.utc).isoformat()
    with _get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO sessions (
                session_id, user_text, detected_emotion, confidence,
                themes_json, current_song_index, ranked_songs_json,
                current_playback_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                user_text,
                detected_emotion,
                confidence,
                json.dumps(themes),
                0,
                json.dumps(ranked_songs),
                json.dumps(current_playback),
                now,
                now,
            ),
        )
        conn.commit()


def get_session(session_id: str) -> dict[str, Any] | None:
    """Retrieve a session by its unique ID."""
    with _get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()
        if not row:
            return None

        data = dict(row)
        data["themes"] = json.loads(data["themes_json"])
        data["ranked_songs"] = json.loads(data["ranked_songs_json"])
        data["current_playback"] = json.loads(data["current_playback_json"])
        return data


def advance_session_song(
    session_id: str,
    new_index: int,
    new_playback: dict[str, Any],
) -> None:
    """Update a session to point to the next alternative song and its resolved playback."""
    now = datetime.now(timezone.utc).isoformat()
    with _get_connection() as conn:
        conn.execute(
            """
            UPDATE sessions
            SET current_song_index = ?,
                current_playback_json = ?,
                updated_at = ?
            WHERE session_id = ?
            """,
            (new_index, json.dumps(new_playback), now, session_id),
        )
        conn.commit()


def save_feedback(
    session_id: str,
    feeling_better: bool,
    rating: int | None,
    post_reflection: str | None,
    post_emotion: str | None,
    valence_delta: int,
) -> bool:
    """Record user feedback and emotional shift for a session."""
    now = datetime.now(timezone.utc).isoformat()
    with _get_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE sessions
            SET feedback_feeling_better = ?,
                feedback_rating = ?,
                post_reflection = ?,
                post_emotion = ?,
                valence_delta = ?,
                updated_at = ?
            WHERE session_id = ?
            """,
            (
                1 if feeling_better else 0,
                rating,
                post_reflection,
                post_emotion,
                valence_delta,
                now,
                session_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0


def list_sessions(limit: int = 50) -> list[dict[str, Any]]:
    """Retrieve recent sessions for history and analytics."""
    with _get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT session_id, user_text, detected_emotion, confidence,
                   current_song_index, ranked_songs_json, current_playback_json,
                   feedback_feeling_better, feedback_rating, post_reflection,
                   created_at
            FROM sessions
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = cursor.fetchall()
        result = []
        for r in rows:
            ranked = json.loads(r["ranked_songs_json"])
            idx = r["current_song_index"]
            song = ranked[idx] if idx < len(ranked) else (ranked[0] if ranked else {})
            playback = json.loads(r["current_playback_json"])

            result.append(
                {
                    "session_id": r["session_id"],
                    "user_text": r["user_text"],
                    "detected_emotion": r["detected_emotion"],
                    "confidence": r["confidence"],
                    "song_title": song.get("title", "Unknown"),
                    "song_artist": song.get("artist", "Unknown"),
                    "playback_source": playback.get("source", "none"),
                    "feedback_feeling_better": (
                        bool(r["feedback_feeling_better"])
                        if r["feedback_feeling_better"] is not None
                        else None
                    ),
                    "feedback_rating": r["feedback_rating"],
                    "post_reflection": r["post_reflection"],
                    "created_at": r["created_at"],
                }
            )
        return result
