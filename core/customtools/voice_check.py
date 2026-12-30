# -*- coding: utf-8 -*-
"""voice_check — рука голосового отпечатка (ECAPA): свой/чужой по wav.
Контракт мастерской: TOOL_NAME/TOOL_ABOUT/run. Без сети; эталон — data/voice_ref.npy.
"""
TOOL_NAME = "voice_check"
TOOL_ABOUT = "проверка wav на голос Создателя (ECAPA-отпечаток, свой/чужой)"


def run(args: dict) -> str:
    from pathlib import Path
    from core import voice_id
    wav = str((args or {}).get("wav") or (args or {}).get("path") or "")
    if not wav or not Path(wav).is_file():
        return "нет wav-файла для проверки"
    if not voice_id._REF_PATH.exists():
        return "эталон не записан — скажи «запиши мой голос»"
    v = voice_id.VoiceIdentifier()
    sim = v.verify(wav)
    return "голос: %s (близость %.2f)" % (
        "Создатель" if v.is_creator(wav) else "гость", sim)
