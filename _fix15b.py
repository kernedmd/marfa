# -*- coding: utf-8 -*-
"""_fix15b.py — добивка: имя-контракт step_done (якорь по def-строке).

Урок _fix15: блок _LOCK/_load/_target/_step_index_guard в tasks.py
неуникален (три функции) — режем только по якорю с def step_done
и докстрингом, они в файле одни.
"""
from pathlib import Path
import ast

отчёт = []

п = Path(r"C:\Marfa\core\tasks.py")
s = п.read_text(encoding="utf-8")

# ---------- 1) голова step_done ----------
якорь1 = (
    'def step_done(index, note="", artifact=None, task_id=None):\n'
    '    """Закрыть шаг. Пишется в файл сразу — до тяжёлого действия (раздел 7)."""\n'
    '    with _LOCK:\n'
    '        st = _load()\n'
    '        t = _target(st, task_id)\n'
    '        if t is None:\n'
    '            return {"ok": False, "reason": "активной задачи нет"}\n'
    '        idx, err = _step_index_guard(t, index)\n'
    '        if err:\n'
    '            return {"ok": False, "reason": err}\n'
)
вставка1 = (
    'def step_done(index, note="", artifact=None, task_id=None):\n'
    '    """Закрыть шаг. Пишется в файл сразу — до тяжёлого действия (раздел 7).\n'
    '\n'
    '    КРУГ 58 (достройка): имя-контракт — step_done(ИМЯ_задачи, заметка)\n'
    '    закрывает ТЕКУЩИЙ шаг и отвечает True. Путь с номером шага\n'
    '    не тронут: tasks.step и панель живут на нём.\n'
    '    """\n'
    '    with _LOCK:\n'
    '        st = _load()\n'
    '        _имя = (index.strip()\n'
    '                if isinstance(index, str) and index.strip()\n'
    '                and not index.strip().lstrip("-").isdigit() else None)\n'
    '        t = _target(st, task_id)\n'
    '        if t is None and _имя:\n'
    '            for _к58_т in st.get("tasks") or []:\n'
    '                if _имя in [str(_к58_т.get(k) or "") for k in\n'
    '                            ("goal", "id", "название", "name")]:\n'
    '                    t = _к58_т\n'
    '                    break\n'
    '        if t is None:\n'
    '            if _имя:\n'
    '                return {"ok": False,\n'
    '                        "reason": "задача с именем не нашлась: %r" % _имя}\n'
    '            return {"ok": False, "reason": "активной задачи нет"}\n'
    '        if _имя:\n'
    '            idx = next((j for j, _к58_s in enumerate(t.get("steps") or [])\n'
    '                        if _к58_s.get("status") == "current"), None)\n'
    '            if idx is None:\n'
    '                return {"ok": False,\n'
    '                        "reason": "текущего шага нет: %r" % _имя}\n'
    '        else:\n'
    '            idx, err = _step_index_guard(t, index)\n'
    '            if err:\n'
    '                return {"ok": False, "reason": err}\n'
)
# ---------- 2) хвост step_done ----------
якорь2 = (
    '        t["updated"] = _now()\n'
    '        _save(st)\n'
    '        return {"ok": True, "task": _copy(t), "progress": progress_line_of(t)}\n'
)
# встречается дважды — сужаем сверху строками step_done
якорь2_контекст = (
    '        for j in range(idx + 1, len(t["steps"])):\n'
    '            if t["steps"][j]["status"] == "pending":\n'
    '                t["steps"][j]["status"] = "current"\n'
    '                break\n'
) + якорь2
вставка2 = (
    '        for j in range(idx + 1, len(t["steps"])):\n'
    '            if t["steps"][j]["status"] == "pending":\n'
    '                t["steps"][j]["status"] = "current"\n'
    '                break\n'
    '        t["updated"] = _now()\n'
    '        _save(st)\n'
    '        if _имя:\n'
    '            # КРУГ 58 (достройка): карточка в живой диалог; имя-путь\n'
    '            # отвечает булевым True — договор оракулов\n'
    '            try:\n'
    '                from core import dialog_bridge as _к58_мост\n'
    '                _к58_им = str(t.get("goal") or t.get("id") or "")\n'
    '                _к58_шаг = ((s.get("name") if isinstance(s, dict) else None)\n'
    '                            or str(note or "") or "шаг")\n'
    '                _к58_мост.записать(\n'
    '                    "Задача «%s»: шаг «%s» готов" % (_к58_им, _к58_шаг),\n'
    '                    задача=_к58_им[:32])\n'
    '            except Exception:\n'
    '                pass\n'
    '            return True\n'
    '        return {"ok": True, "task": _copy(t), "progress": progress_line_of(t)}\n'
)

for метка, як, вст in (("step_done-голова", якорь1, вставка1),
                       ("step_done-хвост", якорь2_контекст, вставка2)):
    if вст.strip() in s:
        отчёт.append(метка + ": уже вживлено")
        continue
    n = s.count(як)
    if n != 1:
        отчёт.append("%s: ЯКОРЬ неуникален или не найден (%d) — стоп" % (метка, n))
        continue
    s = s.replace(як, вст, 1)
    отчёт.append(метка + ": вырезано к применению")

ast.parse(s)
п.with_name(п.name + ".bak15b").write_text(
    п.read_text(encoding="utf-8"), encoding="utf-8")
п.write_text(s, encoding="utf-8")
for x in отчёт:
    print(x)
print("DONE")
