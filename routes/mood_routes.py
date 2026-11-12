from fastapi import APIRouter, Depends, Query
from controllers.mood_controller import MoodController
from models.schemas import (
    FeedbackRequest,
    FeedbackResponse,
    MoodRequest,
    NextSongRequest,
    NextSongResponse,
    RecommendationResponse,
    SessionHistoryItem,
)

router = APIRouter(prefix="/api/mood", tags=["Mood & Music Discovery"])

# Dependency provider for controller
def get_controller() -> MoodController:
    return MoodController()


@router.post(
    "/recommend",
    response_model=RecommendationResponse,
    summary="Recommend a song based on user mood",
    description="Takes a description of how the user feels, detects emotion, finds uncommon matching tracks, and resolves playback.",
)
def recommend_song(
    payload: MoodRequest,
    controller: MoodController = Depends(get_controller),
) -> RecommendationResponse:
    return controller.recommend(payload)


@router.post(
    "/next",
    response_model=NextSongResponse,
    summary="Advance to next alternative song",
    description="Fetches the next ranked song for an active session if the user wants another option.",
)
def next_song(
    payload: NextSongRequest,
    controller: MoodController = Depends(get_controller),
) -> NextSongResponse:
    return controller.next_song(payload)


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    summary="Submit post-listening feedback",
    description="Evaluates if the user is feeling better, measures emotion valence change, and suggests next actions.",
)
def submit_feedback(
    payload: FeedbackRequest,
    controller: MoodController = Depends(get_controller),
) -> FeedbackResponse:
    return controller.feedback(payload)


@router.get(
    "/sessions",
    response_model=list[SessionHistoryItem],
    summary="List past mood sessions",
    description="Returns recent mood checks, recommended songs, and user feedback.",
)
def list_sessions(
    limit: int = Query(default=20, ge=1, le=100),
    controller: MoodController = Depends(get_controller),
) -> list[SessionHistoryItem]:
    return controller.get_history(limit=limit)


@router.get(
    "/sessions/{session_id}",
    summary="Get session details",
    description="Fetch complete details for a specific session.",
)
def get_session_details(
    session_id: str,
    controller: MoodController = Depends(get_controller),
):
    return controller.get_session(session_id)

