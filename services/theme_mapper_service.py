# ============================================================
# theme_mapper_service.py
#
# Station 2 of the pipeline. Takes the emotion label that Station 1
# (emotion_service.py) produced, and turns it into a list of concrete,
# searchable themes — actual words we can later search Genius/Last.fm
# with. "sadness" alone isn't something you can search a lyrics
# database for; "quiet grief" is.
#
# This is deliberately NOT machine learning — it's a plain lookup
# table. We're starting simple on purpose: get the pipeline working
# end to end first, improve individual pieces later.
# ============================================================

import json
import os
# `json` lets us read the .json file into a Python dictionary.
# `os` helps us build a file path that works regardless of which
# folder the script is run FROM, not just the project root.

_MAP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "emotion_theme_map.json"
)
# Builds the full path to data/emotion_theme_map.json, relative to
# THIS file's own location — not relative to wherever you happen to
# run the script from. This avoids a common bug where code works when
# run from one folder but breaks when run from another.

with open(_MAP_PATH, "r", encoding="utf-8") as f:
    _EMOTION_THEME_MAP = json.load(f)
# Loads the JSON file ONCE, when this module is first imported —
# same pattern as the model loading in emotion_service.py. We don't
# want to re-read the file from disk every single time the function
# below is called.


def get_themes(emotion_label: str):
    """
    Takes an emotion label (e.g. "sadness") and returns a list of
    searchable themes (e.g. ["loss", "letting go", "quiet grief"]).

    If the emotion isn't in our map for some reason, we fall back to
    "neutral" rather than crashing or returning an empty list — this
    matches the failure-handling rule from the docs: never let a
    missing case silently break the pipeline.
    """
    return _EMOTION_THEME_MAP.get(emotion_label, _EMOTION_THEME_MAP["neutral"])