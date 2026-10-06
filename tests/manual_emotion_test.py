import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.emotion_service import detect_emotion

samples = [
    "I've just felt really tired lately, like nothing excites me anymore.",
    "I can't stop thinking about everything that could go wrong tomorrow.",
    "Honestly things have been going pretty well, I feel light.",
    "I'm so angry I could scream, nothing is going my way.",
]

for s in samples:
    label, score = detect_emotion(s)
    print(f"{s}\n  → {label} ({score:.2f})\n")