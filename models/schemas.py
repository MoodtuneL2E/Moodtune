from typing import Any
from pydantic import BaseModel, Field


class MoodRequest(BaseModel):
    """User request containing their expressed mood or feeling."""
    text: str = Field(..., min_length=1, description="What the user typed about how they are feeling.")
    limit: int = Field(default=10, ge=1, le=50, description="Max candidate tracks to evaluate.")


class SongModel(BaseModel):
    """Information about a song recommended by MoodTune."""
    title: str
    artist: str
    url: str = ""
    listeners: int | None = None
    scrobbles: int | None = None
    tags: list[str] = Field(default_factory=list)
    theme: str = ""
    text_state: str = ""
    similarity_score: float = 0.0


class PlaybackModel(BaseModel):
    """How the client should play this song."""
    source: str = Field(..., description="audius, youtube, link, or none")
    url: str = Field(default="", description="Stream URL or page URL")
    embed_url: str | None = Field(default=None, description="YouTube embed URL if source is youtube")
    page_url: str | None = Field(default=None, description="Audius track page URL if source is audius")
    title: str | None = None
    credit: str | None = Field(default=None, description="Artist or channel credit")


class RecommendationResponse(BaseModel):
    """Complete recommendation payload for the frontend."""
    session_id: str
    user_text: str
    detected_emotion: str
    confidence: float
    themes: list[str]
    song: SongModel
    playback: PlaybackModel
    alternatives_count: int


class NextSongRequest(BaseModel):
    """Request to advance to the next recommended song in the current session."""
    session_id: str


class NextSongResponse(BaseModel):
    """Response containing the next recommended song."""
    session_id: str
    song: SongModel
    playback: PlaybackModel
    remaining_alternatives: int


class FeedbackRequest(BaseModel):
    """User check-in after listening to the song."""
    session_id: str
    feeling_better: bool = Field(..., description="Whether the user feels better after listening.")
    rating: int | None = Field(default=None, ge=1, le=5, description="Optional 1-5 rating on how well the song fit.")
    post_reflection: str | None = Field(default=None, description="Optional description of how user feels now.")


class FeedbackResponse(BaseModel):
    """Analysis of the user's emotional shift and improvement."""
    session_id: str
    initial_emotion: str
    post_emotion: str | None = None
    valence_delta: int = 0
    improved: bool
    summary_message: str
    suggested_action: str


class SessionHistoryItem(BaseModel):
    """Historical session summary."""
    session_id: str
    user_text: str
    detected_emotion: str
    confidence: float
    song_title: str
    song_artist: str
    playback_source: str
    feedback_feeling_better: bool | None = None
    feedback_rating: int | None = None
    post_reflection: str | None = None
    created_at: str

