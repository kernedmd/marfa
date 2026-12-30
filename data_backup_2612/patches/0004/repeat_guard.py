# -*- coding: utf-8 -*-
"""core/repeat_guard.py — Самодиагностика против зацикливания (R4)."""
import string


def check_repeat(session, new_text, history):
    if not new_text or not history:
        return {"is_repeat": False, "ratio": 0.0, "level": None, "similar_to": None}

    def normalize(text):
        text = text.lower()
        text = text.translate(str.maketrans('', '', string.punctuation))
        text = ' '.join(text.split())
        return text

    new_normalized = normalize(new_text)
    recent_history = history[-5:]
    normalized_history = [normalize(h) for h in recent_history]

    for h in normalized_history:
        if new_normalized == h:
            return {"is_repeat": True, "level": "exact", "ratio": 1.0, "similar_to": h}

    new_words = set(new_normalized.split())
    for h in normalized_history:
        h_words = set(h.split())
        union = new_words | h_words
        if not union:
            continue
        jaccard = len(new_words & h_words) / len(union)
        if jaccard > 0.7:
            return {"is_repeat": True, "level": "semantic", "ratio": round(jaccard, 3), "similar_to": h}

    return {"is_repeat": False, "ratio": 0.0, "level": None, "similar_to": None}


def repeat_reply(text, history):
    assistant_history = [h for h in history if h['role'] == 'assistant']
    if len(assistant_history) < 5:
        return text

    return "я уже отвечала на это, но могу углубить ответ — уточни, что именно интересно"
