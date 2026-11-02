
from services.matching_service import rank_songs


songs = [
    {
        "title": "Letting Go",
        "artist": "Artist A",
        "theme": "Accepting heartbreak and moving forward",
        "lyrics": "Learning to live without someone I once loved"
    },
    {
        "title": "Happy Days",
        "artist": "Artist B",
        "theme": "Celebrating friendship and happiness",
        "lyrics": "Dancing with friends under the sunshine"
    },
    {
        "title": "Quiet Goodbye",
        "artist": "Artist C",
        "theme": "Missing someone and dealing with loss",
        "lyrics": "I still remember the moments we shared"
    }
]


def test_rank_songs():
    user_feeling = "I miss someone, but I need to move on."

    results = rank_songs(user_feeling, songs)

    assert len(results) == 3

    scores = [
        song["similarity_score"]
        for song in results
    ]

    assert scores == sorted(scores, reverse=True)

    print("\nMoodtune song recommendations:\n")

    for song in results:
        print(f"{song['title']} - {song['artist']}")
        print(f"Similarity: {song['similarity_score']}")
        print("-" * 40)


if __name__ == "__main__":
    test_rank_songs()
