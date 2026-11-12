import logging
import re
from typing import Any, cast

logger = logging.getLogger(__name__)

_classifier = None
_transformers_available = True

# Fallback lexicon for when transformers/torch cannot be loaded (e.g. Python 3.14 compatibility)
_EMOTION_KEYWORDS = {
    "joy": [
        "happy", "glad", "excited", "light", "joy", "content", "great", "wonderful",
        "smile", "grateful", "good", "alive", "calm", "calmed", "peace", "peaceful",
        "better", "relaxed", "relieved", "hope", "hopeful",
    ],
    "sadness": [
        "sad", "tired", "depressed", "loss", "grief", "heartbroken", "lonely", "hurt",
        "empty", "hopeless", "down", "cry", "crying", "miserable", "sorrow",
    ],
    "fear": [
        "afraid", "scared", "anxious", "anxiety", "worried", "panic", "nervous",
        "dread", "uncertain", "frightened", "terrified", "racing thoughts",
    ],
    "anger": [
        "angry", "mad", "furious", "scream", "hate", "rage", "irritated", "annoyed",
        "frustrated", "unfair", "injustice", "burnout", "burning out",
    ],
    "disgust": [
        "disgusted", "betrayed", "revolted", "sick of", "gross", "bitter", "toxic",
    ],
    "surprise": [
        "surprised", "shocked", "unexpected", "astonished", "sudden", "stunned",
    ],
}


def _get_classifier():
    """Lazily load the transformers pipeline on first use."""
    global _classifier, _transformers_available
    if _classifier is None and _transformers_available:
        try:
            from transformers import pipeline
            _classifier = pipeline(
                "text-classification",
                model="j-hartmann/emotion-english-distilroberta-base",
                top_k=1,
            )
        except Exception as exc:
            _transformers_available = False
            logger.warning(
                "Could not load Hugging Face transformer model (%s). "
                "Falling back to rule-based emotion detection.",
                exc,
            )
    return _classifier


def _fallback_detect_emotion(text: str) -> tuple[str, float]:
    """Lightweight rule-based fallback when transformer dependencies are missing."""
    text_lower = text.lower()
    scores: dict[str, int] = {emotion: 0 for emotion in _EMOTION_KEYWORDS}

    for emotion, keywords in _EMOTION_KEYWORDS.items():
        for kw in keywords:
            # Use regex for multi-word or single-word boundary matching
            pattern = r"\b" + re.escape(kw) + r"\b"
            if re.search(pattern, text_lower):
                scores[emotion] += 1

    best_emotion, highest_count = max(scores.items(), key=lambda item: item[1])
    if highest_count > 0:
        confidence = min(0.60 + (highest_count * 0.10), 0.95)
        return best_emotion, round(confidence, 2)

    return "neutral", 0.70



def detect_emotion(text: str) -> tuple[str, float]:
    """Detect emotion and confidence score from input text."""
    if not text or not text.strip():
        return "neutral", 1.0

    classifier = _get_classifier()
    if classifier is not None:
        try:
            output = cast(Any, classifier(text))
            result = output[0][0]
            return result["label"], float(result["score"])
        except Exception as exc:
            logger.warning("Transformer inference failed (%s); using fallback.", exc)

    return _fallback_detect_emotion(text)



