# -*- coding: utf-8 -*-
"""Инструмент «mirror»: читает brain_log.jsonl."""
TOOL_NAME = "mirror"
TOOL_ABOUT = "читает brain_log.jsonl: последние N, поиск, статистика"
from pathlib import Path
import json
LOG, MAX, TAIL_DEF = Path("data/brain_log.jsonl"), 2000, 10

def _tr(s): return s if len(s) <= MAX else s[:MAX - 20] + "..."

def _iter():
    if not LOG.is_file(): return []
    out = []
    with LOG.open("r", encoding="utf-8") as f:
        for i, raw in enumerate(f):
            raw = raw.strip()
            if not raw: continue
            try: out.append((i, json.loads(raw)))
            except json.JSONDecodeError: out.append((i, {"_broken": True}))
    return out

def _fmt(e, i):
    ts, a = e.get("timestamp", "?"), e.get("action")
    if a and isinstance(a, dict): k = "инструмент: " + str(a.get("tool", "?"))
    else:
        ans = e.get("answer", "")
        k = ("ответ: " + ans[:120]) if ans else "(пусто)"
    return "No%d * %s * %s" % (i + 1, ts, k)

def read_tail(n=TAIL_DEF):
    rows = _iter()
    return _tr("\n".join(_fmt(e, i) for i, e in rows[-n:])) if rows else "файл пуст"

def search(kw, lim=5):
    if not LOG.is_file(): return "файл не найден"
    kw, hits = kw.lower(), []
    with LOG.open("r", encoding="utf-8") as f:
        for i, raw in enumerate(f):
            if kw in raw.lower():
                line = raw.strip()
                if len(line) > 120: line = line[:117] + "..."
                hits.append("No%d: %s" % (i + 1, line))
                if len(hits) >= lim: break
    return _tr("\n".join(hits)) if hits else "совпадений по «%s» нет" % kw

def stats():
    rows = _iter()
    if not rows: return "файл пуст"
    total, broken, answers, tools = len(rows), 0, 0, {}
    first_ts = last_ts = None
    for i, e in rows:
        if e.get("_broken"): broken += 1; continue
        ts = e.get("timestamp")
        if first_ts is None: first_ts = ts
        last_ts = ts
        a = e.get("action")
        if a and isinstance(a, dict): tools[str(a.get("tool", "?"))] = tools.get(str(a.get("tool", "?")), 0) + 1
        else: answers += 1
    top = sorted(tools.items(), key=lambda kv: -kv[1])[:5]
    top_s = ", ".join("%s*%d" % (n, c) for n, c in top) if top else "-"
    return "Всего: %d (битых: %d)\nОтветов: %d\nТоп: %s\nПервая: %s\nПоследняя: %s\nРазмер: %.1f КБ" % (total, broken, answers, top_s, first_ts or "-", last_ts or "-", LOG.stat().st_size / 1024)

def run(args):
    if not isinstance(args, dict): args = {}
    t = str(args.get("text") or args.get("query") or args.get("value") or "").strip()
    if not t:
        # Если мозг вызвал mirror без аргументов (ленивая генерация), покажем сводку по умолчанию
        return stats()
    low = t.lower()
    if low.startswith("последние") or low.startswith("хвост"):
        p = low.split(); n = int(p[1]) if len(p) > 1 and p[1].isdigit() else TAIL_DEF
        return read_tail(n=min(n, 100))
    if low.startswith("первые"):
        p = low.split(); n = int(p[1]) if len(p) > 1 and p[1].isdigit() else TAIL_DEF
        rows = _iter()[:n]
        return _tr("\n".join(_fmt(e, i) for i, e in rows)) if rows else "файл пуст"
    if low.startswith("поиск") or low.startswith("найди"):
        kw = t.split(None, 1)[1] if len(t.split(None, 1)) > 1 else ""
        return search(kw=kw, lim=10) if kw else "что искать? скажи «поиск <слово>»"
    if low in ("статистика", "стата", "stats", "топ"): return stats()
    return "формат: последние N, первые N, поиск <слово>, статистика"
