
import json
import os

HISTORY_FILE = "interview_history.json"

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as file:
            return json.load(file)
    return []

def save_interview(role, language, score):
    history = load_history()

    history.append({
        "role": role,
        "language": language,
        "score": score
    })

    with open(HISTORY_FILE, "w") as file:
        json.dump(history, file, indent=4)
