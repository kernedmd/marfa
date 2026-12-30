# -*- coding: utf-8 -*-
"""Живой смоук-прогон Путь 3 (круг 49): фразы приёмки ТЗ через
try_intercept + execute в tmp-доме. Без pytest — как живой ход."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import config, interceptor  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="marfa_p3_"))
tmp_data = tmp / "data"
tmp_data.mkdir(parents=True)

config.HOME_DIR = tmp
config.DATA_DIR = tmp_data
config.JOURNAL_DIR = tmp / "journal"
config.INTERCEPTOR_MAP_FILE = tmp_data / "interceptor_map.json"
config.ROUTER_JOURNAL_FILE = config.JOURNAL_DIR / "router.jsonl"

# карта Создателя — как приедет на дом
config.INTERCEPTOR_MAP_FILE.write_text(json.dumps({
    "сделай снимок": {"tool": "screenshot", "args": {}},
}, ensure_ascii=False), encoding="utf-8")

print("=== ПУТЬ 3: живой смоук (фразы приёмки ТЗ) ===")
cases = [
    "перепиши screenshot.py",          # repair, не скриншот
    "подними уши",                     # restart ears
    "покажи config.py",                # read_file
    "почему core/agent.py не работает",  # analyze_file
    "привет, Марфа",                   # (None, None) — в мозг
    "Сделай снимок",                   # карта — старая кнопка
]
for phrase in cases:
    tool, args = interceptor.try_intercept(phrase)
    print("  %-38r -> %-18s %s" % (phrase, tool, args))

print()
print("=== execute: ремонт без требования — честный вопрос ===")
print(" ", interceptor.execute("repair", {"file": "core/x.py"})[:90], "...")

print("=== execute: карта-имя без инструмента — честный отказ ===")
print(" ", interceptor.execute("screenshot", {})[:80], "...")

print()
print("=== журнал маршрутизатора (риск-митигация №2 ТЗ) ===")
for line in config.ROUTER_JOURNAL_FILE.read_text(encoding="utf-8").splitlines():
    rec = json.loads(line)
    print("  %s | %-7s | %s" % (rec["intent"], rec["tool"], rec["text"][:36]))
print()
print("СМОУК ЦЕЛ: решение — код, разговор — в мозг, след — в журнале.")
