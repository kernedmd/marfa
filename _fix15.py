# -*- coding: utf-8 -*-
"""_fix15.py — достройка круга 58 и снятие ретрая с безаргументных органов.

Патчи:
  1) core/tasks.py :: step_done — имя-контракт: step_done(ИМЯ, заметка)
     закрывает ТЕКУЩИЙ шаг, отдаёт True и пишет мост-карточку
     «шаг «…» готов». Путь с номером шага не тронут (tasks.step живёт
     на нём).
  2) core/tasks.py :: стежок-переводчик finish — имя -> задача,
     отчёт -> отчёт, после успеха мост-карточка «…закрыта…». Родной
     finish не тронут.
  3) core/tasks.py :: start — мост писал «0 шагов» (ключ «шаги» вместо
     «steps») — честная цифра.
  4) core/agent.py :: круг 66 не ретраит безаргументные органы
     (_NO_ARG_TOOLS): их честный отказ — финальный ответ, а не повод
     для второго вызова мозга.

Каждый патч: проверка уникального якоря, ast.parse результата,
бэкап .bak15 рядом с файлом.
"""
from pathlib import Path
import ast

отчёт = []


def патч(путь, якорь, вставка, метка, бэкап=".bak15"):
    п = Path(путь)
    s = п.read_text(encoding="utf-8")
    if вставка.strip() in s:
        отчёт.append(метка + ": уже вживлено")
        return
    if s.count(якорь) != 1:
        отчёт.append("%s: ЯКОРЬ неуникален или не найден (%d) — пропускаю"
                     % (метка, s.count(якорь)))
        return
    s2 = s.replace(якорь, вставка, 1)
    ast.parse(s2)
    п.with_name(п.name + бэкап).write_text(s, encoding="utf-8")
    п.write_text(s2, encoding="utf-8")
    отчёт.append(метка + ": вживлено, бэкап " + бэкап)


# ---------- 1) step_done: имя-контракт (голова) ----------
патч(
    r"C:\Marfa\core\tasks.py",
    '        st = _load()\n'
    '        t = _target(st, task_id)\n'
    '        if t is None:\n'
    '            return {"ok": False, "reason": "активной задачи нет"}\n'
    '        idx, err = _step_index_guard(t, index)\n'
    '        if err:\n'
    '            return {"ok": False, "reason": err}\n',
    '        st = _load()\n'
    '        # КРУГ 58 (достройка): имя-контракт. Оракулы и панель зовут\n'
    '        # step_done(ИМЯ_задачи, заметка) — закрываем ТЕКУЩИЙ шаг.\n'
    '        # Путь с номером шага не тронут: tasks.step живёт на нём.\n'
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
    '                return {"ok": False, "reason": err}\n',
    "step_done-голова",
)

# ---------- 2) step_done: мост-карточка и True (хвост) ----------
патч(
    r"C:\Marfa\core\tasks.py",
    '        t["updated"] = _now()\n'
    '        _save(st)\n'
    '        return {"ok": True, "task": _copy(t), "progress": progress_line_of(t)}\n',
    '        t["updated"] = _now()\n'
    '        _save(st)\n'
    '        if _имя:\n'
    '            # КРУГ 58 (достройка): прогресс-карточка в живой диалог;\n'
    '            # имя-путь отвечает булевым True — договор оракулов\n'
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
    '        return {"ok": True, "task": _copy(t), "progress": progress_line_of(t)}\n',
    "step_done-хвост",
)

# ---------- 3) start: честное число шагов ----------
патч(
    r"C:\Marfa\core\tasks.py",
    'len(t.get("шаги") or []))',
    'len(t.get("steps") or []))',
    "start-число-шагов",
)

# ---------- 4) стежок-переводчик finish (в конец модуля) ----------
п = Path(r"C:\Marfa\core\tasks.py")
s = п.read_text(encoding="utf-8")
if 'КРУГ 58 (достройка): имя-контракт для finish' in s:
    отчёт.append("finish-стежок: уже вживлён")
else:
    стежок = '''

# ===== КРУГ 58 (достройка): имя-контракт для finish =====
# ТЗ «Живой диалог»: оракулы и панель зовут finish(ИМЯ, отчёт); родной
# движок ждёт (report, task_id). Стежок переводит: имя -> задача,
# отчёт -> отчёт; после успеха — мост-карточка «…закрыта…». Родной
# finish не тронут; чужие вызовы (report=…, task_id=…) едут как были.
_к58_родной_finish = finish


def _к58_finish(*аргументы, **именованные):
    _им = ""
    if аргументы and isinstance(аргументы[0], str):
        _им = аргументы[0].strip()
    if (_им and not _им.lstrip("-").isdigit()
            and not именованные.get("task_id")):
        try:
            with _LOCK:
                _цель = None
                for _т in (_load().get("tasks") or []):
                    if _им in [str(_т.get(k) or "") for k in
                               ("goal", "id", "название", "name")]:
                        _цель = _т
                        break
        except Exception:
            _цель = None
        if _цель is not None:
            _отчёт = (аргументы[1] if len(аргументы) > 1
                      else именованные.pop("report", ""))
            именованные.pop("task_id", None)
            try:
                _рез = _к58_родной_finish(_отчёт,
                                          task_id=_цель.get("id"))
            except TypeError:
                _рез = _к58_родной_finish(report=_отчёт,
                                          task_id=_цель.get("id"))
            try:
                if (_рез or {}).get("ok"):
                    from core import dialog_bridge as _к58_мост
                    _к58_мост.записать(
                        "Задача «%s» закрыта: %s"
                        % (_им, str(_отчёт or "")[:120]),
                        задача=_им[:32])
            except Exception:
                pass
            return _рез
    return _к58_родной_finish(имя, *аргументы, **именованные)


finish = _к58_finish
'''
    s2 = s + стежок
    ast.parse(s2)
    п.with_name(п.name + ".bak15").write_text(s, encoding="utf-8")
    п.write_text(s2, encoding="utf-8")
    отчёт.append("finish-стежок: вживлён в конец tasks.py, бэкап .bak15")

# ---------- 5) agent.py: круг 66 мимо безаргументных органов ----------
патч(
    r"C:\Marfa\core\agent.py",
    '                if _attempt == 1 and _action_failed(acted.text):\n',
    '                # КРУГ 58+66 (триаж 27.12): безаргументный орган\n'
    '                # (_NO_ARG_TOOLS: camera, self_heal, screenshot,\n'
    '                # restart_ears, find_ears_script) зовётся с пустым\n'
    '                # args по природе — его честный отказ ФИНАЛЬНЫЙ ответ,\n'
    '                # ретрай не нужен: мозг уже всё сказал одним вызовом\n'
    '                if _attempt == 1 and _action_failed(acted.text) \\\n'
    '                        and str((decision.get("action") or {}).get("tool")\n'
    '                                or "") not in _NO_ARG_TOOLS:\n',
    "круг66-мимо-органов",
)

for x in отчёт:
    print(x)
print("DONE")
