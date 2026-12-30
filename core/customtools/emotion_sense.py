# -*- coding: utf-8 -*-
"""emotion_sense — рука сенсора эмоций текста (rubert-tiny2-cedr, офлайн).
Контракт мастерской: TOOL_NAME/TOOL_ABOUT/run. Спокойный режим: без сети.
"""
TOOL_NAME = "emotion_sense"
TOOL_ABOUT = "эмоция текста (joy/sadness/anger/fear/surprise/no_emotion)"


def run(args: dict) -> str:
    from core.emotion import sense
    text = str((args or {}).get("text") or "")
    if not text.strip():
        return "no_emotion"
    return sense(text)
