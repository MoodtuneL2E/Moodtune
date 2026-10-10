
import os
import requests
from dotenv import load_dotenv

load_dotenv()

GENIUS_TOKEN = os.getenv("GENIUS_API_KEY_TOKEN")
LASTFM_API_KEY = os.getenv("LASTFM_API_KEY_TOKEN")

GENIUS_URL = "https://api.genius.com"
LASTFM_URL = "https://ws.audioscrobbler.com/2.0/"


def search_genius(song_name):
    """Search Genius for song metadata."""

    if not GENIUS_TOKEN:
        raise RuntimeError("Genius token is missing.")

    response = requests.get(
        f"{GENIUS_URL}/search",
        headers={
            "Authorization": f"Bearer {GENIUS_TOKEN}"
        },
        params={"q": song_name},
        timeout=10,
    )

    response.raise_for_status()
    data = response.json()

    hits = data.get("response", {}).get("hits", [])

    if not hits:
        return None

    song = hits[0]["result"]

    return {
        "source": "Genius",
        "title": song["title"],
        "artist": song["primary_artist"]["name"],
        "url": song["url"],
    }


def search_lastfm(song_name):
    """Find similar tracks using Last.fm."""

    if not LASTFM_API_KEY:
        raise RuntimeError("Last.fm API key is missing.")

    response = requests.get(
        LASTFM_URL,
        params={
            "method": "track.search",
            "track": song_name,
            "api_key": LASTFM_API_KEY,
            "format": "json",
            "limit": 5,
        },
        timeout=10,
    )

    response.raise_for_status()
    data = response.json()

    if "error" in data:
        raise RuntimeError(data.get("message", "Last.fm API failed"))

    tracks = data.get(
        "results", {}
    ).get("trackmatches", {}).get("track", [])

    if not tracks:
        return None

    if isinstance(tracks, dict):
        tracks = [tracks]

    return {
        "source": "Last.fm",
        "tracks": [
            {
                "title": track.get("name"),
                "artist": track.get("artist"),
                "url": track.get("url"),
            }
            for track in tracks
        ],
    }


def discover_music(song_name):
    """Try Genius first, then fall back to Last.fm."""

    try:
        result = search_genius(song_name)

        if result:
            return result

        print("Genius found no result. Trying Last.fm.")

    except (requests.RequestException, RuntimeError, ValueError) as error:
        print(f"Genius unavailable: {error}")
        print("Switching to Last.fm.")

    try:
        result = search_lastfm(song_name)

        if result:
            return result

        return {"message": "No matching music found."}

    except (requests.RequestException, RuntimeError, ValueError) as error:
        return {
            "message": "Both music services failed.",
            "error": str(error),
        }


if __name__ == "__main__":
    result = discover_music("alternative rock")
    print(result)