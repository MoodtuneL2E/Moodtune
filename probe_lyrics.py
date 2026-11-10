import httpx
from services.tag_service import TagService

def norm(t):
    return "".join(c for c in t.lower() if c.isalnum())

def either(a, b):
    a, b = norm(a), norm(b)
    return bool(a) and bool(b) and (a in b or b in a)

songs = TagService().get_tracks_by_mood("melancholy", limit=10, start_page=20, max_pages=1)
counts = {"lyrics": 0, "instrumental": 0, "unknown": 0}

for s in songs:
    r = httpx.get("https://lrclib.net/api/search",
                  params={"track_name": s["title"], "artist_name": s["artist"]},
                  headers={"User-Agent": "MoodTune learning project"}, timeout=10)
    r.raise_for_status()
    same = [x for x in r.json()
            if either(s["title"], x.get("trackName", "")) and either(s["artist"], x.get("artistName", ""))]
    with_text = [x for x in same if x.get("plainLyrics")]
    if with_text:
        state, note = "lyrics", f"{len(with_text[0]['plainLyrics'])} characters"
    elif any(x.get("instrumental") for x in same):
        state, note = "instrumental", ""
    else:
        state, note = "unknown", ""
    counts[state] += 1
    print(f"{state:12} {s['title']} - {s['artist']} {note}")

print(counts)
