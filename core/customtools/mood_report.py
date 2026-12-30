# -*- coding: utf-8 -*-
"""mood_report — отчёт о настроении Создателя (сенсор эмоций текста).
Оформлен по контракту мастерской (круг 74): TOOL_NAME/TOOL_ABOUT/run.
Дизайн отчёта — Марфа (патч 0022); форму инструмента довёл архитектор.
"""
import json
from pathlib import Path

TOOL_NAME = "mood_report"
TOOL_ABOUT = "строка о текущем настроении Создателя по его последней реплике"


def _home() -> Path:
    import sys
    for cand in (Path(__file__).resolve().parent.parent.parent,
                 Path(sys.path[0]), Path.cwd()):
        if (cand / "data" / "dialog").is_dir():
            return cand
    return Path.cwd()


def _last_creator_text() -> str:
    root = _home()
    best, bt = None, -1.0
    for p in (root / "data" / "dialog").glob("session_*.json"):
        if p.stat().st_mtime > bt:
            best, bt = p, p.stat().st_mtime
    if best is None:
        return ""
    turns = json.loads(best.read_text(encoding="utf-8")).get("turns", [])
    return next((t["text"] for t in reversed(turns)
                 if t.get("role") == "user"), "")


def run(args: dict) -> str:
    from core.emotion import sense
    text = str((args or {}).get("text") or "") or _last_creator_text()
    if not text.strip():
        return "Настроение Создателя: неизвестно (нет реплики)"
    return "Настроение Создателя: %s" % sense(text)
