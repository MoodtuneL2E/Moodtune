
from typing import Any

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity


# Load the embedding model once.
model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)


def rank_songs(
    user_feeling: str,
    songs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """
    Rank songs according to semantic similarity
    between the user's feeling and each song's theme/lyrics.
    """

    if not user_feeling.strip() or not songs:
        return []

    # 1. Convert the user's description into an embedding.
    user_embedding = model.encode(
        user_feeling,
        normalize_embeddings=True
    )

    # 2. Prepare descriptions for each song.
    song_descriptions = []

    for song in songs:
        description = (
            f"Title: {song.get('title', '')}. "
            f"Artist: {song.get('artist', '')}. "
            f"Theme: {song.get('theme', '')}. "
            f"Lyrics: {song.get('lyrics', '')}"
        )

        song_descriptions.append(description)

    # 3. Convert song descriptions into embeddings.
    song_embeddings = model.encode(
        song_descriptions,
        normalize_embeddings=True
    )

    # 4. Calculate cosine similarity.
    similarities = cosine_similarity(
        user_embedding.reshape(1, -1),
        song_embeddings
    )[0]

    # 5. Attach scores to the original songs.
    ranked_songs = []

    for song, score in zip(songs, similarities):
        ranked_song = song.copy()

        ranked_song["similarity_score"] = round(
            float(score), 4
        )

        ranked_songs.append(ranked_song)

    # 6. Rank from highest similarity to lowest.
    ranked_songs.sort(
        key=lambda song: song["similarity_score"],
        reverse=True
    )

    return ranked_songs
