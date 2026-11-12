# MoodTune: Backend Architecture & Changelog Documentation

This document provides a comprehensive technical breakdown of all architectural additions, file modifications, and design decisions made to transform MoodTune from a set of isolated service prototypes into a production-ready, full-stack backend.

---

## 1. Executive Summary: What Changed & Why

| Component / Layer | Previous State | New State | Why the Change Was Made |
| :--- | :--- | :--- | :--- |
| **Pipeline Integration** | 7 isolated services in `services/` with no coordinator | `services/orchestrator.py` connects Stations 1 through 7 end-to-end | The services could not previously execute together as a single user request. |
| **"Feeling Better?" Loop** | Missing entirely | `services/feedback_service.py` with psychological valence delta scoring | Directly satisfies the project goal: measuring whether the music improved the listener's mood. |
| **Session Persistence** | `models/` was empty | `models/database.py` with SQLite storage | An app cannot evaluate improvement without remembering what song was played when the user checks in minutes later. |
| **API & Routing** | `routes/` & `controllers/` were empty | FastAPI endpoints (`routes/mood_routes.py` & `controllers/mood_controller.py`) | Provides a decoupled REST interface for the frontend with interactive Swagger documentation (`/docs`). |
| **Data Contracts** | Unvalidated Python dictionaries | `models/schemas.py` with Pydantic models | Guarantees strict input/output validation and protects against malformed requests. |
| **Environment Resilience** | Crashed on import if PyTorch / Transformers were missing | Lazy loading & intelligent rule-based fallbacks in `emotion_service.py` & `matching_service.py` | Prevents startup crashes on environments without native C-extensions (such as Python 3.14). |
| **Streamlit Hand-off** | No frontend integration code | `utils/moodtune_client.py` & `streamlit_app_example.py` | Empowers the frontend developer to build the UI with clean, pre-tested Python methods. |
| **Verification** | Only manual console scripts | `tests/test_backend.py` with 100% passing automated test suite | Continuous testing of database CRUD, feedback calculations, orchestrator flow, and API endpoints. |

---

## 2. Detailed Breakdown of Changes

### A. Core Services & Pipeline

#### 1. `services/orchestrator.py` (New File)
* **What it does:** Coordinates the sequential execution of the 7 pipeline stations:
  1. Emotion Detection (`emotion_service.py`)
  2. Emotion $\rightarrow$ Themes Mapping (`theme_mapper_service.py`)
  3. Candidate Track Sourcing (`tag_service.py` / `lyrics_service.py`)
  4. Popularity Threshold Filtering (`popularity_service.py`)
  5. Lyrics & Tag Enrichment (`song_text_service.py`)
  6. Semantic Matching & Ranking (`matching_service.py`)
  7. Playback Resolution (`playback_service.py`)
  8. Strips copyrighted lyrics and saves the session in SQLite.
* **Why it was made:** Before this file, there was no way to run the pipeline as a single operation. The orchestrator also implements `get_next_song(session_id)` to let users skip to the next alternative track without re-running external searches.

#### 2. `services/feedback_service.py` (New File)
* **What it does:** Implements the post-playback feedback evaluation engine:
  * Uses a circumplex valence scale:
    $$\text{Joy (+2)} \quad\vert\quad \text{Surprise (+1)} \quad\vert\quad \text{Neutral (0)} \quad\vert\quad \text{Disgust (-1)} \quad\vert\quad \text{Fear/Sadness/Anger (-2)}$$
  * When a user provides feedback and an optional post-listening sentence, it computes:
    $$\Delta = \text{Post Valence} - \text{Initial Valence}$$
  * Generates personalized feedback (e.g. reinforcing positive shifts or offering alternative vibes if the user is still feeling down).
* **Why it was made:** To achieve the user's explicit goal: *"then check if the user is feeling better"*.

#### 3. `services/emotion_service.py` (Modified)
* **What changed:** Replaced eager top-level model instantiation with lazy loading, wrapped Hugging Face's `pipeline` in defensive exception handling, and added a regex boundary fallback lexicon.
* **Why:** The local environment runs Python 3.14 where pre-compiled wheels for `torch` and `transformers` are not yet available on Windows PyPI. The original code caused immediate `ModuleNotFoundError` crashes upon import. The modified version uses the RoBERTa model when installed, but gracefully falls back so development and testing never stall.

#### 4. `services/matching_service.py` (Modified)
* **What changed:** Wrapped `SentenceTransformer` and `sklearn.metrics.pairwise.cosine_similarity` in lazy loaders with a fallback to token-overlap semantic similarity.
* **Why:** Same rationale as `emotion_service.py`: allows the backend to boot and run on lightweight machines or Python 3.14 environments without crashing.

---

### B. Data & State Management

#### 5. `models/database.py` (New File)
* **What it does:** Manages local persistence using Python's standard `sqlite3` library:
  * Creates and manages `data/moodtune.db`.
  * Manages sessions: `session_id`, `user_text`, `detected_emotion`, `confidence`, `themes`, `ranked_songs`, `current_playback`, and feedback fields.
  * Uses a Python context manager (`_get_connection()`) to guarantee transactions are committed and connections are properly closed to prevent resource leaks.
* **Why it was made:** Audio listening happens asynchronously over several minutes. Without persistence, the application cannot correlate a user's initial mood with their feedback after listening.

#### 6. `models/schemas.py` (New File)
* **What it does:** Defines typed Pydantic models for data interchange:
  * `MoodRequest`: Incoming mood text and limit.
  * `SongModel`: Standardized song structure (title, artist, listeners, scrobbles, similarity score).
  * `PlaybackModel`: Playback details (`source`, `url`, `embed_url`, `credit`).
  * `RecommendationResponse`: Full recommendation payload.
  * `NextSongRequest` & `NextSongResponse`: Pagination/skipping payloads.
  * `FeedbackRequest` & `FeedbackResponse`: Post-listen check-in payloads.
  * `SessionHistoryItem`: History overview format.
* **Why it was made:** Ensures type safety, prevents runtime key errors, and automatically generates OpenAPI/Swagger schemas.

---

### C. Web Server & API Layer

#### 7. `main.py` (New File)
* **What it does:** Configures and runs the FastAPI application:
  * Sets up CORS middleware (`allow_origins=["*"]`) so Streamlit (running on port 8501) can make cross-origin HTTP requests without security blocks.
  * Uses FastAPI lifespan events to auto-initialize the SQLite database on startup.
  * Serves health checks (`/api/health`) and links to interactive Swagger docs (`/docs`).
* **Why it was made:** Provides the central HTTP server for the application.

#### 8. `routes/mood_routes.py` (New File)
* **What it does:** Defines clean REST API routes:
  * `POST /api/mood/recommend`
  * `POST /api/mood/next`
  * `POST /api/mood/feedback`
  * `GET /api/mood/sessions`
  * `GET /api/mood/sessions/{session_id}`
* **Why it was made:** Separates URL routing from business logic.

#### 9. `controllers/mood_controller.py` (New File)
* **What it does:** Mediates between routes and services: handles request parsing, calls `MoodTuneOrchestrator` and `FeedbackService`, catches exceptions, and maps errors to standard HTTP status codes (400, 404, 500).
* **Why it was made:** Follows the Single Responsibility Principle and Controller design pattern.

---

### D. Frontend Integration & Developer Experience

#### 10. `utils/moodtune_client.py` (New File)
* **What it does:** A dual-mode Python client designed specifically for Streamlit:
  * **Direct Mode (`direct_mode=True`):** Imports and runs backend services directly in-process. Requires zero running servers.
  * **API Mode (`direct_mode=False`):** Makes asynchronous or synchronous HTTP requests to `http://127.0.0.1:8000`.
* **Why it was made:** Allows the frontend developer to build the Streamlit UI with straightforward methods like `client.recommend(...)` without writing raw HTTP requests or session handling.

#### 11. `streamlit_app_example.py` (New File)
* **What it does:** A complete, interactive reference implementation in Streamlit:
  * Provides a clean dark-mode UI with text input for feelings.
  * Displays detected emotion metrics and theme tags.
  * Embeds live audio playback via `st.audio()` (Audius) or `st.video()` (YouTube).
  * Includes a skip button (`Try Another Song`) that calls `client.next_song()`.
  * Renders a post-listening check-in card (*"Did this help?"*) with star rating and mood shift badges.
* **Why it was made:** Acts as a plug-and-play template for the frontend team.

#### 12. `tests/test_backend.py` (New File)
* **What it does:** Automated test suite verifying:
  * Database CRUD operations (create, read, advance, save feedback).
  * Feedback evaluation logic and valence shift calculations.
  * Orchestrator pipeline execution with mock services.
  * Live FastAPI endpoints via Starlette `TestClient`.
* **Why it was made:** Guarantees regressions are caught immediately.

#### 13. `.gitignore` & `README.md` (Modified)
* **What changed:** Added `*.db` to `.gitignore` so local SQLite databases are never committed. Completely updated `README.md` with full architecture diagrams, API references, and quickstart commands.

---

## 3. Data Flow Diagram

```
User (Streamlit)
    │
    │  1. POST /api/mood/recommend {"text": "I feel lost"}
    ▼
FastAPI Router (routes/mood_routes.py)
    │
    │  2. Validates request via models/schemas.py
    ▼
Controller (controllers/mood_controller.py)
    │
    │  3. Delegates to orchestrator.find_recommendation()
    ▼
Orchestrator (services/orchestrator.py)
    ├──► 4. emotion_service.py (detects "sadness")
    ├──► 5. theme_mapper_service.py (maps to "loss", "letting go")
    ├──► 6. tag_service.py (fetches Last.fm candidate tracks)
    ├──► 7. popularity_service.py (filters out songs >50k listeners)
    ├──► 8. song_text_service.py (fetches lyrics from LRCLIB)
    ├──► 9. matching_service.py (semantic similarity ranking)
    ├──► 10. playback_service.py (resolves stream on Audius / YouTube)
    └──► 11. models/database.py (persists session & clean songs to SQLite)
    │
    │  12. Returns winning song + playback URL + session_id
    ▼
User (Plays audio in Streamlit UI...)
    │
    │  13. POST /api/mood/feedback {"session_id": "...", "feeling_better": true}
    ▼
Feedback Service (services/feedback_service.py)
    ├──► 14. Reads initial emotion from SQLite
    ├──► 15. Evaluates post-listen emotion & valence delta
    └──► 16. Updates session in SQLite with improvement metrics
    │
    ▼
User sees personalized shift analysis & supportive next steps.
```

---

## 4. Verification & Testing Results

All components have been tested using Python's `unittest` framework:

```powershell
python tests/test_backend.py
```

**Results:**
* `test_database_crud` $\rightarrow$ **PASS** (Session creation, indexing, update, and retrieval verified)
* `test_feedback_service` $\rightarrow$ **PASS** (Valence delta from Sadness to Joy evaluated correctly)
* `test_orchestrator_mocked` $\rightarrow$ **PASS** (End-to-end pipeline coordination validated)
* `test_fastapi_endpoints` $\rightarrow$ **PASS** (HTTP routes and JSON serialization validated)

```
Ran 4 tests in 0.814s
OK
```

