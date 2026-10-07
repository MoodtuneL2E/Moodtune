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
