# 🎵 MoodTune

> **Music that resonates with how you truly feel.**  
> Tell MoodTune how you're feeling. The app detects your emotion, discovers lesser-known, meaningful songs that match your mood, streams the audio directly in-app, and checks back in to see if you're feeling better.

---

## Table of Contents

- [Overview](#overview)
- [How It Works](#how-it-works)
  - [The 7-Station Music Pipeline](#the-7-station-music-pipeline)
  - [The Feedback & Mood-Shift Engine](#the-feedback--mood-shift-engine)
- [Project Architecture](#project-architecture)
- [API Reference](#api-reference)
- [Streamlit Frontend Integration](#streamlit-frontend-integration)
- [Getting Started](#getting-started)
  - [1. Prerequisites & API Keys](#1-prerequisites--api-keys)
  - [2. Installation](#2-installation)
  - [3. Configure Environment Variables](#3-configure-environment-variables)
  - [4. Running the Backend](#4-running-the-backend)
  - [5. Running the Streamlit App](#5-running-the-streamlit-app)
- [Testing](#testing)
- [License](#license)

---

## Overview

Most music recommendation algorithms optimize for popularity and virality, pushing chart-toppers that rarely resonate with specific, complex emotional states.

**MoodTune** is built on a different philosophy:
1. **Emotional Understanding:** Reads nuance and sentiment from natural text descriptions.
2. **Uncommon Music Discovery:** Explicitly filters out mainstream hits to surface hidden gems with depth ($<50\text{k}$ Last.fm listeners).
3. **In-App Playback:** Resolves streaming audio (via Audius) or video embeds (via YouTube) directly in the UI.
4. **Emotional Feedback Loop:** Measures user valence change before and after listening to evaluate whether the recommendation actually helped.

---

## How It Works

### The 7-Station Music Pipeline

When a user submits what's on their mind (e.g., *"I've been feeling exhausted and a bit lonely lately"*), the **Orchestrator** (`services/orchestrator.py`) passes the feeling through 7 sequential stations:

```
[ User Feeling ]
       │
       ▼
1. Emotion Detection ────► Detects primary emotion & confidence (RoBERTa / Lexicon fallback)
       │
       ▼
2. Theme Mapping ────────► Translates emotion into concrete search themes ("loss", "letting go")
       │
       ▼
3. Candidate Sourcing ───► Last.fm mood tags (primary) or Genius keyword search (fallback)
       │
       ▼
4. Popularity Filter ────► Discards mainstream hits (keeps listeners ≤ 50k, scrobbles ≤ 200k)
       │
       ▼
5. Song Text & Lyrics ───► Fetches lyrics from LRCLIB and attaches mood tags; strips full lyrics before output
       │
       ▼
6. Semantic Matching ────► Cosine similarity ranking between user's sentence and song theme/lyrics
       │
       ▼
7. Playback Resolution ──► Resolves playable stream: Audius (free stream) ➔ YouTube (embed) ➔ Web link
       │
       ▼
[ In-App Player + Session Saved to SQLite ]
```

### The Feedback & Mood-Shift Engine

After the user listens to the song, MoodTune prompts a quick check-in:
- **Direct Check:** *"Are you feeling any better?"* (Yes / Same / No) + 1–5 star vibe fit.
- **Reflection:** Optional sentence describing their updated feeling (e.g., *"I feel a bit calmer now"*).
- **Valence Delta Scoring:**
  Emotions are mapped along a psychological valence spectrum:
  $$\text{Joy (+2)} \quad\vert\quad \text{Surprise (+1)} \quad\vert\quad \text{Neutral (0)} \quad\vert\quad \text{Disgust (-1)} \quad\vert\quad \text{Fear/Sadness/Anger (-2)}$$
  The service computes $\Delta = \text{Post Valence} - \text{Initial Valence}$.
- **Adaptive Guidance:** If the user feels better, it reinforces their positive shift. If they still feel down, it offers alternative tracks or suggests shifting into an uplifting vibe.

---

## Project Architecture

```text
Moodtune/
├── controllers/
│   └── mood_controller.py       # Bridges HTTP requests, validation, and services
├── routes/
│   └── mood_routes.py           # FastAPI endpoints (/recommend, /next, /feedback, /sessions)
├── models/
│   ├── schemas.py               # Pydantic data contracts (MoodRequest, SongModel, etc.)
│   └── database.py              # SQLite session persistence & feedback storage
├── services/
│   ├── emotion_service.py       # Station 1: Emotion classification (RoBERTa + fallback)
│   ├── theme_mapper_service.py  # Station 2: Emotion -> Theme keywords
│   ├── lyrics_service.py        # Station 3: Genius API search
│   ├── tag_service.py           # Station 3: Last.fm mood-tagged discovery
│   ├── popularity_service.py    # Station 4: Popularity filtering
│   ├── song_text_service.py     # Station 5: LRCLIB lyrics enrichment & text state
│   ├── matching_service.py      # Station 6: Semantic similarity ranking
│   ├── playback_service.py      # Station 7: Audius stream & YouTube embed resolver
│   ├── orchestrator.py          # Central coordinator linking Stations 1 through 7
│   └── feedback_service.py      # Emotion delta & psychological valence calculator
├── utils/
│   └── moodtune_client.py       # Python SDK for Streamlit (API Mode & Direct Mode)
├── data/
│   └── emotion_theme_map.json   # Static mapping of emotion labels to searchable themes
├── tests/
│   ├── test_backend.py          # Automated test suite (DB, feedback, orchestrator, API)
│   ├── manual_emotion_test.py   # Emotion detection test script
│   └── manual_theme_test.py     # Theme mapping test script
├── main.py                      # FastAPI application server entrypoint
├── streamlit_app_example.py     # Reference frontend UI in Streamlit
├── requirements.txt             # Project dependencies
└── .env                         # API keys & configuration (not committed)
```

---

## API Reference

The backend runs on **FastAPI** with CORS enabled. Interactive OpenAPI Swagger documentation is available at `http://127.0.0.1:8000/docs`.

### 1. `POST /api/mood/recommend`
Submit a mood description and receive a recommended song with in-app playback details.
* **Request:**
  ```json
  {
    "text": "I feel overwhelmed and lonely lately",
    "limit": 10
  }
  ```
* **Response:**
  ```json
  {
    "session_id": "7c82fb65-4f32-475a-bb48-d3c509b533cb",
    "user_text": "I feel overwhelmed and lonely lately",
    "detected_emotion": "sadness",
    "confidence": 0.85,
    "themes": ["loss", "letting go", "quiet grief"],
    "song": {
      "title": "Quiet Storm",
      "artist": "The Rare Persons",
      "listeners": 14200,
      "scrobbles": 42000,
      "similarity_score": 0.34
    },
    "playback": {
      "source": "audius",
      "url": "https://discoveryprovider.audius.co/v1/tracks/.../stream?app_name=MoodTune",
      "credit": "The Rare Persons"
    },
    "alternatives_count": 9
  }
  ```

### 2. `POST /api/mood/next`
Skip to the next alternative candidate track saved in the active session.
* **Request:** `{"session_id": "7c82fb65-4f32-475a-bb48-d3c509b533cb"}`
* **Response:** New `song` details, updated `playback`, and remaining alternatives count.

### 3. `POST /api/mood/feedback`
Submit post-listening feedback to evaluate emotional change.
* **Request:**
  ```json
  {
    "session_id": "7c82fb65-4f32-475a-bb48-d3c509b533cb",
    "feeling_better": true,
    "rating": 5,
    "post_reflection": "I feel much calmer and relaxed after listening."
  }
  ```
* **Response:**
  ```json
  {
    "session_id": "7c82fb65-4f32-475a-bb48-d3c509b533cb",
    "initial_emotion": "sadness",
    "post_emotion": "joy",
    "valence_delta": 4,
    "improved": true,
    "summary_message": "Glad to hear the song helped shift your headspace.",
    "suggested_action": "Save this track to your favorites or take a quiet moment to reflect."
  }
  ```

### 4. `GET /api/mood/sessions`
Returns recent sessions with their initial moods, recommended songs, and feedback results.

---

## Streamlit Frontend Integration

For teams building the UI with **Streamlit**, use `utils/moodtune_client.py`. It abstracts all backend calls:

```python
import streamlit as st
from utils.moodtune_client import MoodTuneClient

# Direct Mode (runs within Streamlit) or API Mode (calls FastAPI at http://localhost:8000)
client = MoodTuneClient(direct_mode=True)

# 1. Get recommendation
res = client.recommend("I feel anxious about tomorrow")
st.write(f"Playing: {res['song']['title']} by {res['song']['artist']}")

# 2. Play audio in-app
if res['playback']['source'] == 'audius':
    st.audio(res['playback']['url'])
elif res['playback']['source'] == 'youtube':
    st.video(res['playback']['url'])

# 3. Check in
feedback = client.send_feedback(
    session_id=res['session_id'],
    feeling_better=True,
    rating=5,
    post_reflection="Feeling much lighter"
)
st.success(feedback['summary_message'])
```

Run the complete included reference UI:
```powershell
streamlit run streamlit_app_example.py
```

---

## Getting Started

### 1. Prerequisites & API Keys
MoodTune integrates with free public music APIs:
* **Last.fm API Key:** [Create an account on Last.fm](https://www.last.fm/api/account/create) to get an API key.
* **Genius API Token:** [Create an API client on Genius](https://genius.com/api-clients) and grab an access token.
* **YouTube Data API Key:** [Google Cloud Console](https://console.cloud.google.com/) $\rightarrow$ Enable YouTube Data API v3 $\rightarrow$ Create Credentials.
* **Audius & LRCLIB:** Open community APIs that require **no API key**.

### 2. Installation
Clone the repository and install requirements:
```powershell
git clone <repo-url>
cd Moodtune

# Optional: create a virtual environment (Python 3.11 or 3.12 recommended)
python -m venv venv
.\venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 3. Configure Environment Variables
Create a `.env` file in the project root:
```dotenv
GENIUS_API_KEY_TOKEN=your_genius_token_here
LASTFM_API_KEY_TOKEN=your_lastfm_api_key_here
YOUTUBE_API_KEY_TOKEN=your_youtube_api_key_here
```

### 4. Running the Backend
Start the FastAPI server:
```powershell
python main.py
```
* The server boots at: `http://127.0.0.1:8000`
* Interactive API docs: `http://127.0.0.1:8000/docs`

### 5. Running the Streamlit App
In a separate terminal:
```powershell
streamlit run streamlit_app_example.py
```

---

## Testing

Run the automated backend test suite:
```powershell
python tests/test_backend.py
```
Tests cover:
* SQLite database initialization, storage, updates, and indexing
* Valence delta scoring and feedback evaluation
* Pipeline orchestration (mocked and live)
* Live FastAPI HTTP endpoints via `TestClient`

---

## License

MIT License. Designed for learning, research, and non-commercial music discovery.
