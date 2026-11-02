from typing import Any, cast

from transformers import pipeline


classifier = pipeline(
    "text-classification",
    model="j-hartmann/emotion-english-distilroberta-base",
    top_k=1
)


def detect_emotion(text: str) -> tuple[str, float]:
    output = cast(Any, classifier(text))

    result = output[0][0]

    return result["label"], float(result["score"])


