# -*- coding: utf-8 -*-
"""КРУГ 59, фикс-пакет: фильтр repeat_guard, тесты-регрессии, триаж очереди,
досъёмка хвоста tick_work."""
import ast
import json
from pathlib import Path

HOME = Path(r"C:\Marfa")

app_p = HOME / "web" / "app.py"
s = app_p.read_text(encoding="utf-8-sig")
orig = s
old = ('        and not str(t.get("text", "")).startswith("не разобрала дату")\n'
       '    ][-5:]')
new = ('        and not str(t.get("text", "")).startswith("не разобрала дату")\n'
       '        and not str(t.get("text", "")).startswith("патч №")\n'
       '        and not str(t.get("text", "")).startswith("СТРАЖ не пустил")\n'
       '    ][-5:]')
if new in s:
    print("OK: app.py фильтр уже расширен")
elif old in s:
    s = s.replace(old, new, 1)
    ast.parse(s)
    app_p.with_suffix(".py.bak6").write_text(orig, encoding="utf-8")
    app_p.write_text(s, encoding="utf-8")
    print("OK: app.py фильтр расширен (бэкап app.py.bak6)")
else:
    print("!! app.py: шаблон не найден — пришли строки 311-322 app.py")

L = [
"# -*- coding: utf-8 -*-",
'"""КРУГ 59: «разговор одного сообщения» закрыт и заякорен тестами."""',
"from core.agent import Agent, Reply",
"",
"",
"def test_diaryday_does_not_hijack_last_thought():",
'    r = Agent()._fast("что было последним, о чём ты думала перед перезапуском?")',
'    assert r is None, "рефлекс перехватил: %r" % str(getattr(r, "text", r))[:120]',
"",
"",
"def test_diaryday_still_answers_explicit_date():",
'    r = Agent()._fast("что было вчера")',
'    assert r is not None, "diaryday потерял явную дату — перегнул в другую сторону"',
'    assert getattr(r, "source", "") == "python", getattr(r, "source", r)',
"",
"",
"def test_repeat_guard_skips_fallback(monkeypatch):",
"    import web.app as app",
"    seen = []",
"    monkeypatch.setattr(app, \"check_repeat\",",
'                        lambda *a, **k: seen.append(1) or {"is_repeat": False})',
'    app._complete_turn("тест-fb", "привет",',
'                       Reply("мозг недоступен: тьма", "fallback", ""), 0.1)',
'    assert seen == [], "fallback прошёл в repeat_guard"',
"",
"",
"def test_history_filter_strips_reflex_stubs(monkeypatch):",
"    import web.app as app",
'    sess = "тест-фильтр"',
'    for t_ in ("не разобрала дату «Х»", "патч №17 НЕ ПРИМЕНЁН: старт красный",',
'               "СТРАЖ не пустил: путь", "живой ответ"):',
'        app.DIALOGS.append(sess, "assistant", t_)',
"    seen = {}",
'    monkeypatch.setattr(app, "check_repeat",',
'                        lambda *a, **k: seen.update(history=list(a[-1]))',
'                        or {"is_repeat": False})',
'    app._complete_turn(sess, "привет", Reply("ответ", "brain", ""), 0.1)',
'    assert seen.get("history") == ["живой ответ"], seen.get("history")',
]
test_src = "\n".join(L) + "\n"
t_p = HOME / "tests" / "test_k59_dialog_regression.py"
t_p.write_text(test_src, encoding="utf-8")
ast.parse(test_src)
print("OK: tests/test_k59_dialog_regression.py записан")

q_p = HOME / "data" / "selfbuild_queue.json"
verdicts = {
    1: ("закрыто", "не дефект: телеметрия repeat_guard; после фильтра истории повторы самозакрываются"),
    2: ("закрыто", "не дефект: 23 повтора до фильтра — см. id 1"),
    3: ("закрыто", "данные, не код: chroma.sqlite3 — база памяти дома; чистка — решение Создателя (красная зона)"),
    4: ("закрыто", "не дефект: телеметрия repeat_guard"),
    5: ("закрыто", "не дефект: телеметрия repeat_guard"),
    6: ("закрыто", "не дефект: телеметрия repeat_guard"),
}
try:
    q = json.loads(q_p.read_text(encoding="utf-8-sig"))
except FileNotFoundError:
    q = []
for it in q:
    v = verdicts.get(it.get("id"))
    if it.get("статус") == "открыто" and v:
        it["статус"], it["вердикт"] = v[0], v[1]
if q:
    q_p.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    print("OK: очередь разобрана — %d находок" % len(q))
else:
    print("!! очередь не найдена")

sb_p = HOME / "core" / "selfbuild.py"
ls = sb_p.read_text(encoding="utf-8").splitlines()
out = "\n".join("%d: %s" % (i, l) for i, l in enumerate(ls[735:900], 736))
(HOME / "diag_k59_tail.txt").write_text(out, encoding="utf-8")
print("OK: diag_k59_tail.txt записан (selfbuild.py:736-900)")
print("DONE")
