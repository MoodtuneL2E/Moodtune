
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

_model = None
_sentence_transformers_available = True


def _get_embedding_model():
    """Lazily load SentenceTransformer on first use."""
    global _model, _sentence_transformers_available
    if _model is None and _sentence_transformers_available:
        try:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        except Exception as exc:
            _sentence_transformers_available = False
            logger.warning(
                "Could not load SentenceTransformer (%s). "
                "Falling back to token-overlap semantic similarity ranking.",
                exc,
            )
    return _model


def _tokenize(text: str) -> set[str]:
    """Extract lowercase words with length > 2."""
    words = re.findall(r"\w+", text.lower())
    stop_words = {
        "the", "and", "is", "in", "to", "of", "a", "an", "it", "with", "for",
        "on", "at", "by", "this", "that", "my", "me", "i", "you", "we", "they",
    }
    return {w for w in words if len(w) > 2 and w not in stop_words}


def _fallback_rank_songs(
    user_feeling: str,
    songs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Lightweight token-overlap similarity fallback when sentence-transformers is missing."""
    user_tokens = _tokenize(user_feeling)
    ranked_songs = []

    for song in songs:
        ranked_song = song.copy()
        description = (
            f"{song.get('title', '')} {song.get('artist', '')} "
            f"{song.get('theme', '')} {song.get('lyrics', '')}"
        )
        song_tokens = _tokenize(description)

        if not user_tokens or not song_tokens:
            score = 0.1
        else:
            intersection = user_tokens.intersection(song_tokens)
            union = user_tokens.union(song_tokens)
            score = len(intersection) / len(union) if union else 0.0

        ranked_song["similarity_score"] = round(float(score), 4)
        ranked_songs.append(ranked_song)

    ranked_songs.sort(key=lambda s: s["similarity_score"], reverse=True)
    return ranked_songs


def rank_songs(
    user_feeling: str,
    songs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Rank songs according to semantic similarity
    between the user's feeling and each song's theme/lyrics.
    """
    if not user_feeling.strip() or not songs:
        return []

    model = _get_embedding_model()

    if model is not None:
        try:
            from sklearn.metrics.pairwise import cosine_similarity

            # 1. Convert user's description into an embedding
            user_embedding = model.encode(user_feeling, normalize_embeddings=True)

            # 2. Prepare song descriptions
            song_descriptions = [
                f"Title: {song.get('title', '')}. "
                f"Artist: {song.get('artist', '')}. "
                f"Theme: {song.get('theme', '')}. "
                f"Lyrics: {song.get('lyrics', '')}"
                for song in songs
            ]

            # 3. Convert song descriptions into embeddings
            song_embeddings = model.encode(song_descriptions, normalize_embeddings=True)

            # 4. Calculate cosine similarity
            similarities = cosine_similarity(
                user_embedding.reshape(1, -1),
                song_embeddings,
            )[0]

            ranked_songs = []
            for song, score in zip(songs, similarities):
                ranked_song = song.copy()
                ranked_song["similarity_score"] = round(float(score), 4)
                ranked_songs.append(ranked_song)

            ranked_songs.sort(key=lambda s: s["similarity_score"], reverse=True)
            return ranked_songs

        except Exception as exc:
            logger.warning("Embedding ranking failed (%s); using fallback.", exc)

    return _fallback_rank_songs(user_feeling, songs)

