import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.theme_mapper_service import get_themes

for emotion in ["sadness", "fear", "joy", "anger", "something_unexpected"]:
    print(f"{emotion} → {get_themes(emotion)}")