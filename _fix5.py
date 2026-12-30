# -*- coding: utf-8 -*-
from pathlib import Path

# --- Патч A: diaryday не перехватывает «что было последним…» ---
p = Path(r"core\agent.py")
s = p.read_text(encoding="utf-8")
orig = s

old_a = '''            if not re.search(r"\\b(?:назад|впервые|недел\\w*|прошл\\w*|раньше|"
                             r"давно|до\\s+того)\\b", payload):
                return Reply("не разобрала дату «%s» — скажи «что было вчера» "
                             "или «что было 20 ноября»" % payload,
                             "python", "diaryday")'''

new_a = '''            # не дата — падаем в мозг, не перехватываем (как «вычисли» при
            # не-арифметике). Подсказка «скажи что было вчера» — только
            # когда Создатель ЯВНО спросил про день/дату.
            if re.search(r"\\b(?:вчера|сегодня|завтра|позавчера|числ|"
                         r"месяц|год|январ|феврал|март|апрел|ма[йя]|июн|"
                         r"июл|август|сентябр|октябр|ноябр|декабр)\\b",
                         payload):
                return Reply("не разобрала дату «%s» — скажи «что было вчера» "
                             "или «что было 20 ноября»" % payload,
                             "python", "diaryday")'''

if old_a in s:
    s = s.replace(old_a, new_a, 1)
    print("OK: патч A (diaryday → мозг) применён")
else:
    print("!! патч A: блок diaryday НЕ НАЙДЕН — проверь отступы")

if s != orig:
    p.with_suffix(".py.bak5").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("agent.py записан, бэкап: core\\agent.py.bak5")
else:
    print("agent.py НЕ изменён")

# --- Патч B: repeat_guard не судит «не разобрала дату» ---
q = Path(r"web\app.py")
t = q.read_text(encoding="utf-8")
orig_t = t

old_b = '''    history_texts = [t["text"] for t in DIALOGS.turns(session) if t["role"] == "assistant"][-5:]
    if getattr(reply, "source", "") != "fallback":'''

new_b = '''    history_texts = [
        t["text"] for t in DIALOGS.turns(session)
        if t["role"] == "assistant"
        and not str(t.get("text", "")).startswith("мозг недоступен:")
        and not str(t.get("text", "")).startswith("промпт не влез")
        and not str(t.get("text", "")).startswith("дом споткнулся")
        and not str(t.get("text", "")).startswith("не разобрала дату")
    ][-5:]
    if getattr(reply, "source", "") != "fallback":'''

if old_b in t:
    t = t.replace(old_b, new_b, 1)
    print("OK: патч B (repeat_guard фильтр) применён")
else:
    print("!! патч B: блок history_texts НЕ НАЙДЕН — проверь отступы")

if t != orig_t:
    q.with_suffix(".py.bak5").write_text(orig_t, encoding="utf-8")
    q.write_text(t, encoding="utf-8")
    print("web\\app.py записан, бэкап: web\\app.py.bak5")
else:
    print("web\\app.py НЕ изменён")