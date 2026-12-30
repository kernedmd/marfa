# -*- coding: utf-8 -*-
"""day_summary — рука «итог дня»: ходы, настроение, сон по файлам дома.
Без сети; контракт мастерской (TOOL_NAME/TOOL_ABOUT/run).
"""
import json
import time
from pathlib import Path

TOOL_NAME = "day_summary"
TOOL_ABOUT = "короткий итог дня: ходы, настроение Создателя, сон дома"


def _home() -> Path:
    import sys
    for cand in (Path(__file__).resolve().parent.parent.parent,
                 Path(sys.path[0]), Path.cwd()):
        if (cand / "data").is_dir():
            return cand
    return Path.cwd()


def run(args: dict) -> str:
    home = _home()
    today = time.strftime("%Y-%m-%d")
    turns = 0
    for p in (home / "data" / "dialog").glob("session_*.json"):
        try:
            ts = json.loads(p.read_text(encoding="utf-8")).get("turns", [])
        except Exception:
            continue
        turns += sum(1 for t in ts
                     if str(t.get("ts", "")).startswith(today))
    mood = "неизвестно"
    try:
        from core.emotion import sense
        best, bt = None, -1.0
        for p in (home / "data" / "dialog").glob("session_*.json"):
            if p.stat().st_mtime > bt:
                best, bt = p, p.stat().st_mtime
        if best is not None:
            ts = json.loads(best.read_text(encoding="utf-8")).get("turns", [])
            last = next((t["text"] for t in reversed(ts)
                         if t.get("role") == "user"), "")
            if last.strip():
                mood = sense(last)
    except Exception:
        pass
    return "Итог дня %s: ходов %d; настроение Создателя: %s" % (
        today, turns, mood)
