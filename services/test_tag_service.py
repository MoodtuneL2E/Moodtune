# python -m services.test_tag_service- to run this file

from services.lyrics_service import LyricsService
from services.tag_service import TagService

def main() -> None:
    lyrics_service = LyricsService()
    tag_service = TagService()

    # Search Genius for songs related to letting go.
    songs = lyrics_service.search_songs("letting go", limit=5)

    print("\nSongs found on Genius:")

    for song in songs:
        print(f"{song['title']} — {song['artist']}")
        print(song["url"])

    # Search Last.fm for less-popular melancholy tracks.
    tracks = tag_service.get_tracks_by_mood(
        mood="melancholy",
        limit=20,
        start_page=1,
        max_pages=10,
        verbose=True,
    )

    print("\nUncommon melancholy tracks:")

    for track in tracks:
        print(f"{track['title']} — {track['artist']}")
        print(f"Listeners: {track['listeners']}")
        print(f"Scrobbles: {track['scrobbles']}")
        print(f"Tags: {', '.join(track['tags'])}")


if __name__ == "__main__":
    main()
