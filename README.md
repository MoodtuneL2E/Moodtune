# MoodTune

An app that has a conversation with you, figures out how you're feeling, and recommends a song that genuinely fits — not a popular song, but something lesser-known with real depth to it.

---

## What I've built so far

I built the first piece of our app — the part that figures out how someone is feeling based on what they type.

Instead of building our own AI model from scratch, which would take way too much data and time, I used a free, pretrained model from Hugging Face called `j-hartmann/emotion-english-distilroberta-base`. Someone already trained it on about 20,000 examples of text labeled with emotions, so it already knows how to read emotional tone in English text — I just plugged it into our app.

I wrote one function, `detect_emotion(text)`, that takes in any sentence and returns two things: the emotion it detects (like sadness, anger, joy, or fear), and a confidence score for how sure it is.

I tested it on a few different sentences — a sad one, an anxious one, a happy one, and an angry one — and it got all four right, with high confidence (90%+ on most). So this piece is working and ready to be used by the next part of the app.

I also built a second small piece right after it: something that takes the emotion we just detected (like "sadness") and turns it into a few actual search words (like "loss" or "letting go"). We need this because you can't search for songs using just the word "sad" — you need real themes to search with. This piece is done and tested too.

---

## How the project is organized (the folders and files)

To keep things organized as the app grows, every part of it lives in its own folder, based on what that part's job is — this is the same kind of structure used in proper backend projects, just adapted to Python. Here's what each folder is for, and what's actually inside each one right now:

```
moodtune/
├── services/        ← the actual "thinking" logic of the app lives here
├── routes/          ← will define the app's web addresses (e.g. /conversation/start) — empty for now
├── controllers/     ← will handle incoming requests and send back responses — empty for now
├── models/          ← will define the shape of our data (e.g. what a "song" record looks like) — empty for now
├── middlewares/      ← will handle things like errors across the whole app — empty for now
├── utils/             ← small reusable helper functions — empty for now
├── config/            ← app settings, including safely loading our API keys — not built yet
├── data/               ← static reference data the app needs
├── tests/               ← scripts we run by hand to check each piece actually works
└── requirements.txt      ← the exact list of external tools/libraries the project needs
```

**What's actually inside `services/` right now:**
- `emotion_service.py` — the emotion-detection piece explained above
- `theme_mapper_service.py` — the piece that turns an emotion into search words

**What's inside `data/` right now:**
- `emotion_theme_map.json` — a simple lookup file listing which search words go with each emotion

**What's inside `tests/` right now:**
- `manual_emotion_test.py` — the script I used to check `emotion_service.py` actually works
- `manual_theme_test.py` — the script I used to check `theme_mapper_service.py` actually works

Everything else (`routes/`, `controllers/`, `models/`, `middlewares/`, `utils/`, `config/`) is still empty on purpose — we're building this one working piece at a time, in a planned order, instead of creating a bunch of files before we actually need them. Those folders will fill up as we reach the steps that need them.

---

## What's next

The next piece is finding actual candidate songs using the search words we now generate. This needs two free API keys (from Genius and Last.fm) before any code for it can run — that setup is the next thing to do.

---

## Running the project on your own computer

```bash
python -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
python tests/manual_emotion_test.py
python tests/manual_theme_test.py
```
# notes on lyrics_service
Music Discovery API Integration

A Python service that integrates the **Genius API** and **Last.fm API** to retrieve music information. It tries Genius first for song metadata and falls back to Last.fm if Genius is unavailable or returns no matching result.

> **Important:** These providers do different jobs. Genius can return song metadata and a link to a song page; this implementation does not retrieve full lyrics. Last.fm can search tracks and can also provide music discovery features such as similar tracks, artists, and tags. A Last.fm track search is not a direct substitute for lyrics.

## Contents

- [Project goals](#project-goals)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Requirements](#requirements)
- [1. Get API credentials](#1-get-api-credentials)
- [2. Set up the project](#2-set-up-the-project)
- [3. Configure environment variables](#3-configure-environment-variables)
- [4. Install dependencies](#4-install-dependencies)
- [5. Run the service](#5-run-the-service)
- [6. Test each API](#6-test-each-api)
- [7. Test the fallback logic](#7-test-the-fallback-logic)
- [Code walkthrough](#code-walkthrough)
- [Error handling and limitations](#error-handling-and-limitations)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Possible improvements](#possible-improvements)

## Project goals

This project demonstrates how to:

1. Call external REST APIs from Python.
2. Keep API credentials outside source code.
3. handle HTTP failures and invalid API responses.
4. Try a second provider when the first provider fails.
5. Test fallback behavior without causing a real provider outage.
6. Return music data in a predictable Python dictionary.

## How it works

```text
User / application
        |
        v
 discover_music(song_name)
        |
        v
 Try Genius search
        |
        +-- Matching result --> Return Genius song metadata
        |
        +-- No result / eligible failure
                     |
                     v
              Try Last.fm search
                     |
                     +-- Matching tracks --> Return Last.fm tracks
                     |
                     +-- No result / failure --> Return a message
```

The current fallback triggers when Genius returns no result or raises a handled request, configuration, or response error. It does **not** switch providers for every possible Python exception.

## Project structure

```text
music-discovery/
├── music_service.py
├── test_music_service.py
├── .env                 # Local credentials; do not commit
├── .gitignore
└── README.md
```

The test file is optional until you create it in the testing section.

## Requirements

- Python 3.10 or later is recommended.
- Internet access.
- A Genius API access token.
- A Last.fm API key.
- `requests` for HTTP requests.
- `python-dotenv` for loading environment variables from `.env`.

## 1. Get API credentials

### Genius

1. Visit the [Genius developer page](https://genius.com/api-clients).
2. Sign in and create an API client if the service offers registration to your account.
3. Copy the access token and keep it private.

Official site: https://genius.com/api-clients

### Last.fm

1. Visit [Last.fm API account creation](https://www.last.fm/api/account/create).
2. Register an application.
3. Copy the API key.

Official documentation: https://www.last.fm/api

Never put real credentials in source code, screenshots, public issues, or Git commits.

## 2. Set up the project

Open a terminal in your project directory.

Create a directory if needed:

```bash
mkdir music-discovery
cd music-discovery
```

Create and activate a virtual environment.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use Command Prompt instead:

```bat
.venv\Scripts\activate.bat
```

Or use the environment's Python executable directly without activating it:

```powershell
.\.venv\Scripts\python.exe -m pip install requests python-dotenv
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

A virtual environment isolates this project's packages from other Python projects.

## 3. Configure environment variables

Create a file named `.env` in the project root:

```dotenv
GENIUS_ACCESS_TOKEN=put_your_genius_token_here
LASTFM_API_KEY=put_your_lastfm_key_here
```

Replace the placeholder values with your real credentials. Do not include extra quotes unless your value requires them.

Create a `.gitignore` file in the same directory:

```gitignore
.env
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
```

This helps prevent secrets and generated files from being committed. Confirm `.env` is ignored before pushing to GitHub.

## 4. Install dependencies

With the virtual environment activated, run:

```bash
python -m pip install requests python-dotenv
```

Check that imports work:

```bash
python -c "import requests, dotenv; print('Dependencies installed successfully')"
```

## 5. Run the service

Save the implementation in `music_service.py`. The main entry point can call:

```python
if __name__ == "__main__":
    result = discover_music("Nirvana Smells Like Teen Spirit")
    print(result)
```

Run the script:

```bash
python music_service.py
```

On Windows, if `python` is not recognized, try:

```powershell
py music_service.py
```

### Example output

A successful Genius result will resemble:

```python
{
    "source": "Genius",
    "title": "Example Song",
    "artist": "Example Artist",
    "url": "https://genius.com/..."
}
```

If Genius is unavailable and Last.fm finds tracks, the result will resemble:

```python
{
    "source": "Last.fm",
    "tracks": [
        {
            "title": "Example Track",
            "artist": "Example Artist",
            "url": "https://www.last.fm/..."
        }
    ]
}
```

Actual results depend on the providers' responses. Do not expect these example titles to appear in a real search.

## 6. Test each API

To verify each provider independently, temporarily use this main block in `music_service.py`:

```python
if __name__ == "__main__":
    print("Testing Genius API...")

    try:
        print(search_genius("Nirvana Smells Like Teen Spirit"))
    except Exception as error:
        print(f"Genius test failed: {error}")

    print("\\nTesting Last.fm API...")

    try:
        print(search_lastfm("Nirvana Smells Like Teen Spirit"))
    except Exception as error:
        print(f"Last.fm test failed: {error}")
```

Run:

```bash
python music_service.py
```

This checks whether both credentials and API calls work. Restore the normal main block after testing if you want to test the combined fallback flow.

## 7. Test the fallback logic

Create `test_music_service.py`:

```python
from unittest.mock import patch
import music_service


def test_fallback_to_lastfm():
    with patch(
        "music_service.search_genius",
        side_effect=RuntimeError("Simulated Genius outage"),
    ), patch(
        "music_service.search_lastfm",
        return_value={
            "source": "Last.fm",
            "tracks": [
                {"title": "Test Track", "artist": "Test Artist"}
            ],
        },
    ):
        result = music_service.discover_music("alternative rock")

    assert result["source"] == "Last.fm"
    assert result["tracks"][0]["title"] == "Test Track"
    print("PASS: Fallback works correctly.")


if __name__ == "__main__":
    test_fallback_to_lastfm()
```

Run:

```bash
python test_music_service.py
```

Expected output:

```text
Genius unavailable: Simulated Genius outage
Switching to Last.fm.
PASS: Fallback works correctly.
```

This test uses mocks: it replaces the Genius and Last.fm calls with controlled responses. It tests the fallback logic without relying on real credentials or intentionally exhausting API limits.

## Code walkthrough

### 1. Imports and configuration

```python
import os
import requests
from dotenv import load_dotenv

load_dotenv()
```

- `os` reads environment variables.
- `requests` makes HTTP requests.
- `load_dotenv()` loads values from `.env` into the process environment.

The keys are then loaded using `os.getenv()`. If a key is missing, the service reports a configuration error when that provider is called.

### 2. `search_genius(song_name)`

This function:

1. Checks that the Genius token exists.
2. Sends a `GET` request to Genius's `/search` endpoint.
3. Sends the token in the `Authorization: Bearer ...` header.
4. Uses `song_name` as the search query.
5. Calls `raise_for_status()` to raise an exception for unsuccessful HTTP status codes.
6. Parses the JSON response and extracts the first search result.
7. Returns a dictionary with the provider name, song title, artist, and Genius page URL.

It returns `None` if no results are found. It does not scrape the Genius page or return the full lyrics.

### 3. `search_lastfm(song_name)`

This function:

1. Checks that the Last.fm API key exists.
2. Calls Last.fm's `track.search` method.
3. Requests JSON output and limits the result count.
4. Checks for a Last.fm API-level error in the returned JSON.
5. Extracts matching tracks and returns a normalized dictionary.

Last.fm can return one track as a dictionary or multiple tracks as a list, so the implementation normalizes a single dictionary into a list.

### 4. `discover_music(song_name)`

This is the orchestration function:

1. Calls Genius first.
2. Returns the Genius result if one is found.
3. Tries Last.fm if Genius returns no match or a handled error occurs.
4. Returns Last.fm results if available.
5. Returns a failure message if neither provider can provide a result.

Keeping provider calls in separate functions makes the code easier to test and maintain.

## Error handling and limitations

- `requests.RequestException` covers HTTP and network-related request failures.
- `RuntimeError` is used for missing credentials or provider-level errors raised by this implementation.
- `ValueError` can catch certain JSON parsing problems.
- HTTP 401/403, rate limits, quota exhaustion, and server errors may require different handling in a production system.
- A missing result is not the same as an outage; the fallback is attempted in either case.
- This implementation does not automatically retry transient failures with backoff.
- It does not guarantee that two services provide equivalent data.
- A fallback API key does not guarantee more quota, and provider usage policies still apply.
- Do not use this code to bypass provider restrictions or rate limits.

## Security

- Keep `.env` out of Git.
- Do not print API tokens in logs.
- Store production secrets in your deployment platform's secret manager or environment configuration.
- If a key is exposed, revoke or rotate it through the provider.
- Keep API requests on the backend; do not expose private tokens in browser JavaScript or a public mobile client.
- Check provider terms and licensing before displaying or storing music data, especially lyrics.

## Troubleshooting

| Problem | What to check |
|---|---|
| `ModuleNotFoundError: No module named 'requests'` | Install packages in the active environment using `python -m pip install requests python-dotenv`. |
| `ModuleNotFoundError: No module named 'dotenv'` | Install `python-dotenv`; the import name is `dotenv`. |
| Genius token is missing | Confirm `.env` is in the current project directory and the variable is exactly `GENIUS_ACCESS_TOKEN`. |
| Last.fm API key is missing | Confirm the variable is exactly `LASTFM_API_KEY`. |
| HTTP 401 or 403 | Check the credential, permissions, and provider account setup. |
| HTTP 429 or rate limit | Check usage limits and retry later according to provider policy. |
| Empty search results | Try a more specific track title or artist name. |
| `Both music services failed` | Check internet access, both credentials, and the printed error details. |
| `.env` appears on GitHub | Remove it from tracking, rotate exposed keys, and add `.env` to `.gitignore`. |

## Possible improvements

For a more production-ready version, consider:

1. Add unit tests for successful Genius results, empty results, HTTP failures, and Last.fm failures.
2. Add bounded retries with exponential backoff for transient errors, respecting provider limits.
3. Add structured logging instead of using `print()`.
4. Add a timeout and response schema validation to every request.
5. Define typed response models so callers receive consistent data.
6. Add caching to reduce duplicate API requests.
7. Add a separate Last.fm `track.getSimilar` or artist/tag discovery function for recommendations.
8. Keep API-provider adapters separate from emotion detection and recommendation logic.
9. Add monitoring and metrics for provider success rates and fallback frequency.
10. Use a stable public interface such as `MusicProvider` if more providers are added.

## References

- Genius API clients: https://genius.com/api-clients
- Genius API wrapper reference: https://lyricsgenius.readthedocs.io/en/stable/reference/public_api.html
- Last.fm API documentation: https://www.last.fm/api
- Last.fm API account creation: https://www.last.fm/api/account/create
- Requests documentation: https://requests.readthedocs.io/
- python-dotenv documentation: https://saurabh-kumar.com/python-dotenv/

---

**Status:** Starter implementation and manual/mock testing guide. Before deploying, verify current provider permissions, rate limits, terms, and the exact API response formats for your account.
