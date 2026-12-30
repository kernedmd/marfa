# -*- coding: utf-8 -*-
"""house_health — рука самодиагностики: свежесть сердцебиений слуг.
Читает только статус-файлы дома (без сети). Контракт мастерской.
"""
import json
import time
from pathlib import Path

TOOL_NAME = "house_health"
TOOL_ABOUT = "сводка сердцебиений слуг дома (уши/мост/стремление/планировщик)"


def _home() -> Path:
    import sys
    for cand in (Path(__file__).resolve().parent.parent.parent,
                 Path(sys.path[0]), Path.cwd()):
        if (cand / "data").is_dir():
            return cand
    return Path.cwd()


def run(args: dict) -> str:
    data = _home() / "data"
    rows = []
    for name, rel, limit in (
            ("уши", "ears_status.json", 120),
            ("мост ушей", "voice/status.json", 120),
            ("стремление", "drive_status.json", 180),
            ("планировщик", "scheduler_status.json", 120)):
        p = data / rel
        if not p.exists():
            rows.append("%s: нет статуса" % name)
            continue
        age = time.time() - p.stat().st_mtime
        rows.append("%s: %s (%d с)" % (
            name, "жив" if age <= limit else "молчит", int(age)))
    return "Здоровье дома: " + "; ".join(rows)
