#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""МАРФА — ремонт круг 52 (23.12.2026). Deep (архитектор) + Илья (Создатель).

ЧТО ЧИНЮ
  1. Батарея красная — и ДО, и ПОСЛЕ гаснут на импорте conftest, до тестов.
     Причина: guard К1 аудита-5 («MARFA_HOME внутри системной папки — граница
     дома не бывает чужой») не отличает СВОЙ тест-дом батареи
     (%TEMP%\\marfa_dev_NNN, «свежий») от чужих системных папок.
     Уточнение К1 (канон круга 52): Temp\\marfa_dev_* — маркированный
     марфинский участок во временной зоне, разрешаем; чужие папки
     (Windows, Program Files, ProgramData) — запрет в силе.
  2. Ядро ТЗ «ЖИВОЙ ДИАЛОГ, ЗАДАЧИ И ОТВЕТЫ» (docs/ТЗ_ДИАЛОГ_И_ЗАДАЧИ_v1.md):
     движок задач core/tasks.py — data/tasks.json (атомарная запись), одна
     активная задача на сессию, отчёт по R11, черновики-инбокс (лимит 5),
     пауза-чекпоинт, бюджет 320 токенов (снапшот = 3 поля, прогресс = 1 строка).
     Тесты: tests/test_tasks.py, tests/test_home_guard_k52.py.

ДИСЦИПЛИНА
  — правки по якорям; якорь не найден — честный пропуск, ничего не ломаю;
  — каждый изменённый файл копируется в backups/k52_<время>/;
  — повторный запуск безопасен (маркеры _marfa_test_home и [k52]);
  — в конце: синтаксис, тесты круга в свежем тест-доме, полная батарея;
  — лог: logs/k52_repair_*.log.

ЗАПУСК (Windows)
    python marfa_repair_6.py             # сделать и проверить
    python marfa_repair_6.py --dry-run   # только показать, ничего не писать
    python marfa_repair_6.py --battery   # плюс родной скрипт батареи, если найдётся
    python marfa_repair_6.py --home C:\\Marfa
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

K52 = "[k52]"
GUARD_KEY = "внутри системной папки"   # якорь сообщения К1 аудита-5

RESULTS = []
LOG = []


def say(msg=""):
    print(str(msg), flush=True)


def result(tag, ok, note="-"):
    RESULTS.append((str(tag), bool(ok), str(note)))
    say("%s %s — %s" % ("OK " if ok else "!!", tag, note))


def keep(text):
    LOG.append(str(text))


def _paren_balance(line):
    """Баланс скобок в строке, не глядя внутрь строковых литералов и комментариев."""
    s = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)
    s = re.sub(r"'(?:[^'\\]|\\.)*'", "''", s)
    s = re.sub(r"#.*$", "", s)
    return s.count("(") - s.count(")")


def find_house(args):
    cands = []
    if args.home:
        cands.append(Path(args.home))
    env = os.environ.get("MARFA_HOME")
    if env:
        cands.append(Path(env))
    try:
        cands.append(Path(__file__).resolve().parent)
    except Exception:
        pass
    cands.append(Path.cwd())
    cands.append(Path("C:/Marfa"))
    for c in cands:
        try:
            if (c / "core" / "config.py").exists():
                return c.resolve()
        except Exception:
            continue
    return None


def backup(house, rel):
    src = house / rel
    if not src.exists():
        return None
    bdir = house / "backups" / ("k52_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    bdir.mkdir(parents=True, exist_ok=True)
    base = rel.replace("/", "_").replace("\\", "_")
    dst = bdir / base
    n = 1
    while dst.exists():
        dst = bdir / ("%s.%d" % (base, n))
        n += 1
    shutil.copy2(str(src), str(dst))
    return dst


def syntax_ok(name, text):
    try:
        compile(text, name, "exec")
        return True, ""
    except SyntaxError as e:
        return False, "строка %s: %s" % (getattr(e, "lineno", "?"), getattr(e, "msg", e))
    except Exception as e:
        return False, str(e)


def _child_env(extra=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if extra:
        env.update(extra)
    return env


def run_child(cmd, cwd, extra_env=None, timeout=900):
    try:
        r = subprocess.run(cmd, cwd=str(cwd), env=_child_env(extra_env),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 1, "не уложился в отведённое время: %s" % (cmd,)
    except Exception as e:
        return 1, "не смог запустить %s: %s" % (cmd, e)


# ------------------------------------------------------------ исходники круга

SRC_TASKS = r'''# -*- coding: utf-8 -*-
"""Марфа — движок задач. Круг 52, ядро ТЗ «Живой диалог, задачи и ответы» (v1).

Задача живёт между ходами: цель, статус, шаги, артефакты, отчёт (ТЗ, 3.2).
Файл — <дом>/data/tasks.json, только разрешённая зона data/. Запись атомарная
(tmp + replace), состояние пишется СРАЗУ при каждом изменении — до тяжёлого
действия вызывающего, чтобы обрыв хода не терял задачу (ТЗ, раздел 7).

Правила дома, зашитые в движке:
  * не больше одной активной задачи; новая отменяет старую с отчётом (3.2);
  * терминальный статус — всегда с отчётом (3.4); «готово» без артефактов —
    провал с честной причиной (R11: обещание без действия — баг);
  * черновики («надо бы…», 4.7) — отдельный инбокс, лимит 5;
  * пауза хранит чекпоинт: текущий шаг и заметка; после рестарта панели —
    продолжение с текущего шага, не с нуля (4.8);
  * бюджет токенов (320): snapshot_for_context() — 3 поля,
    progress_line() — одна строка (раздел 7).

Все публичные методы возвращают словари, готовые к JSON: {"ok": ...}.
Диспетчер (круг 53) зовёт их и вешает прогресс в эфир.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

try:
    from core import config as _config   # дом сам знает свою границу
except Exception:                        # автономный запуск вне дома
    _config = None

TASKS_FILE = None      # None -> <дом>/data/tasks.json; тесты подменяют путь

_LOCK = threading.RLock()

ACTIVE = ("new", "in_work", "waiting_input", "paused")
TERMINAL = ("done", "failed", "cancelled")
DRAFT_LIMIT = 5
VERSION = 1


def _home_dir():
    if _config is not None:
        return Path(_config.HOME_DIR)
    return Path(os.environ.get("MARFA_HOME", ".")).resolve()


def _tasks_file():
    if TASKS_FILE is not None:
        return Path(TASKS_FILE)
    return _home_dir() / "data" / "tasks.json"


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _empty_state():
    return {"version": VERSION, "tasks": [], "drafts": [], "updated": _now()}


def _load():
    path = _tasks_file()
    if not path.exists():
        return _empty_state()
    try:
        with open(path, "r", encoding="utf-8") as f:
            st = json.load(f)
    except Exception as e:
        # битый файл не теряем молча — откладываем рядом и начинаем пустой
        stamp = _now().replace(":", "-")
        try:
            path.rename(path.with_name(path.name + ".corrupt-" + stamp))
        except Exception:
            pass
        st = _empty_state()
        st["note"] = ("старый tasks.json был битым, отложен в .corrupt-" + stamp
                      + " (" + str(e) + ")")
        return st
    if not isinstance(st, dict):
        return _empty_state()
    st.setdefault("tasks", [])
    st.setdefault("drafts", [])
    st.setdefault("version", VERSION)
    return st


def _save(state):
    path = _tasks_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    state["updated"] = _now()
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    for _ in range(6):
        try:
            os.replace(str(tmp), str(path))
            return
        except PermissionError:
            time.sleep(0.05)   # Windows: файл мог быть открыт читателем
    os.replace(str(tmp), str(path))   # не вышло — пусть ошибка будет честной


def _new_id(state, prefix):
    day = datetime.now().strftime("%Y%m%d")
    n = 1
    for t in list(state["tasks"]) + list(state["drafts"]):
        tid = str(t.get("id", ""))
        if tid.startswith(prefix + "-" + day + "-"):
            try:
                n = max(n, int(tid.rsplit("-", 1)[-1]) + 1)
            except ValueError:
                pass
    return "%s-%s-%03d" % (prefix, day, n)


def _norm_steps(steps):
    out = []
    for s in (steps or []):
        if isinstance(s, dict):
            name = str(s.get("name") or s.get("step") or "шаг").strip()
        else:
            name = str(s).strip()
        out.append({"name": name or "шаг", "status": "pending", "note": ""})
    return out


def _find_active(state):
    for t in state["tasks"]:
        if t.get("status") in ACTIVE:
            return t
    return None


def _by_id(state, tid):
    for t in state["tasks"]:
        if t.get("id") == tid:
            return t
    return None


def _find_draft(state, did):
    for d in state["drafts"]:
        if d.get("id") == did:
            return d
    return None


def _copy(obj):
    return json.loads(json.dumps(obj, ensure_ascii=False))


def _report(task, status, summary):
    rep = {
        "task": task.get("id"),
        "status": status,
        "artifacts": list(task.get("artifacts") or []),
        "summary": str(summary or "").strip(),
    }
    task["status"] = status
    task["report"] = rep
    task["updated"] = _now()
    return rep


def _target(state, task_id):
    if task_id:
        return _by_id(state, task_id)
    return _find_active(state)


# --------------------------------------------------------------- публичное --

def ensure_file():
    """Создать data/tasks.json, если его ещё нет. Возвращает {"ok": ...}."""
    with _LOCK:
        path = _tasks_file()
        if path.exists():
            return {"ok": True, "path": str(path), "created": False}
        _save(_empty_state())
        return {"ok": True, "path": str(path), "created": True}


def state():
    with _LOCK:
        return _copy(_load())


def active():
    with _LOCK:
        t = _find_active(_load())
        return _copy(t) if t else None


def get(task_id):
    with _LOCK:
        t = _by_id(_load(), task_id)
        return _copy(t) if t else None


def start(goal, steps, parent_msg=None):
    """Взять задачу в работу. Активная была — отменяется с отчётом (3.2)."""
    with _LOCK:
        st = _load()
        cancelled = None
        old = _find_active(st)
        if old is not None:
            cancelled = _report(old, "cancelled",
                                "Вытеснена новой задачей: " + str(goal or "")[:80])
        t = {
            "id": _new_id(st, "t"),
            "goal": str(goal or "").strip(),
            "status": "in_work",
            "steps": _norm_steps(steps),
            "artifacts": [],
            "report": None,
            "parent_msg": parent_msg,
            "created": _now(),
            "updated": _now(),
            "pause_note": None,
        }
        if t["steps"]:
            t["steps"][0]["status"] = "current"
        st["tasks"].append(t)
        _save(st)
        out = {"ok": True, "task": _copy(t)}
        if cancelled:
            out["cancelled_previous"] = cancelled
        return out


def continue_active():
    """«Продолжи задачу»: активная + её текущий шаг. Пауза/ожидание снимаются."""
    with _LOCK:
        st = _load()
        t = _find_active(st)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        was = t["status"]
        if was in ("paused", "waiting_input"):
            t["status"] = "in_work"
            t["updated"] = _now()
            _save(st)
        idx = None
        for i, s in enumerate(t["steps"]):
            if s["status"] == "current":
                idx = i
                break
        if idx is None:
            for i, s in enumerate(t["steps"]):
                if s["status"] == "failed":
                    idx = i
                    break
        ready = bool(t["steps"]) and idx is None and all(
            s["status"] == "done" for s in t["steps"])
        return {
            "ok": True,
            "task": _copy(t),
            "step_index": idx,
            "step": _copy(t["steps"][idx]) if idx is not None else None,
            "resumed_from": was,
            "ready_to_report": ready,
        }


def _step_index_guard(t, index):
    try:
        idx = int(index)
    except (TypeError, ValueError):
        return None, "индекс шага не число: %r" % (index,)
    if not (0 <= idx < len(t["steps"])):
        return None, "нет шага %s (всего %s)" % (idx, len(t["steps"]))
    return idx, None


def step_done(index, note="", artifact=None, task_id=None):
    """Закрыть шаг. Пишется в файл сразу — до тяжёлого действия (раздел 7)."""
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        idx, err = _step_index_guard(t, index)
        if err:
            return {"ok": False, "reason": err}
        s = t["steps"][idx]
        s["status"] = "done"
        s["note"] = str(note or "")[:200]
        if artifact:
            t["artifacts"].append(str(artifact))
        for j in range(idx + 1, len(t["steps"])):
            if t["steps"][j]["status"] == "pending":
                t["steps"][j]["status"] = "current"
                break
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t), "progress": progress_line_of(t)}


def step_failed(index, reason="", task_id=None):
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        idx, err = _step_index_guard(t, index)
        if err:
            return {"ok": False, "reason": err}
        s = t["steps"][idx]
        s["status"] = "failed"
        s["note"] = str(reason or "")[:200]
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t), "progress": progress_line_of(t)}


def retry_step(index, task_id=None):
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        idx, err = _step_index_guard(t, index)
        if err:
            return {"ok": False, "reason": err}
        t["steps"][idx]["status"] = "current"
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t)}


def add_artifact(path, task_id=None):
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        t["artifacts"].append(str(path))
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t)}


def finish(summary, status="done", task_id=None):
    """Закрыть задачу отчётом (3.4). Без артефактов «готово» не бывает (R11)."""
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        if t["status"] in TERMINAL:
            return {"ok": False, "reason": "задача уже закрыта: " + str(t["status"]),
                    "task": _copy(t)}
        status = status if status in ("done", "failed") else "done"
        summary = str(summary or "").strip()
        if status == "done" and not t.get("artifacts"):
            status = "failed"
            summary = ("Отчёт без артефакта — провал, не «готово» (R11). "
                       "Честная причина: ни один артефакт не сохранён. " + summary).strip()
        rep = _report(t, status, summary)
        _save(st)
        return {"ok": True, "report": rep, "task": _copy(t)}


def fail(reason="", task_id=None):
    return finish(reason or "провал без названной причины", status="failed",
                  task_id=task_id)


def cancel(reason="", task_id=None):
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        if t["status"] in TERMINAL:
            return {"ok": False, "reason": "задача уже закрыта: " + str(t["status"]),
                    "task": _copy(t)}
        rep = _report(t, "cancelled", str(reason or "отменена пользователем"))
        _save(st)
        return {"ok": True, "report": rep, "task": _copy(t)}


def pause(note="", task_id=None):
    """Пауза с чекпоинтом: шаг и заметка остаются, рестарт не страшен (4.8)."""
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        if t["status"] in TERMINAL:
            return {"ok": False, "reason": "задача закрыта, пауза не нужна"}
        t["pause_note"] = str(note or "")[:200]
        t["status"] = "paused"
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t), "checkpoint": checkpoint_of(t)}


def wait_input(question="", task_id=None):
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        if t["status"] in TERMINAL:
            return {"ok": False, "reason": "задача закрыта"}
        t["pause_note"] = str(question or "")[:200]
        t["status"] = "waiting_input"
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t)}


def resume(task_id=None):
    with _LOCK:
        st = _load()
        t = _target(st, task_id)
        if t is None:
            return {"ok": False, "reason": "активной задачи нет"}
        if t["status"] in TERMINAL:
            return {"ok": False, "reason": "задача закрыта: " + str(t["status"])}
        t["status"] = "in_work"
        t["updated"] = _now()
        _save(st)
        return {"ok": True, "task": _copy(t), "checkpoint": checkpoint_of(t)}


def checkpoint_of(task):
    idx = None
    for i, s in enumerate(task["steps"]):
        if s["status"] in ("current", "failed"):
            idx = i
            break
    return {
        "step_index": idx,
        "steps": [s["status"] for s in task.get("steps", [])],
        "note": task.get("pause_note"),
    }


def draft(goal, parent_msg=None):
    """«Надо бы…» — черновик в инбокс, не в работу (4.7). Лимит инбокса — 5."""
    with _LOCK:
        st = _load()
        if len(st["drafts"]) >= DRAFT_LIMIT:
            return {"ok": False,
                    "reason": "инбокс черновиков полон (%d), сначала разбери: %s" % (
                        DRAFT_LIMIT, ", ".join(str(d.get("id")) for d in st["drafts"]))}
        d = {
            "id": _new_id(st, "d"),
            "goal": str(goal or "").strip(),
            "status": "draft",
            "steps": [],
            "artifacts": [],
            "report": None,
            "parent_msg": parent_msg,
            "created": _now(),
            "updated": _now(),
            "pause_note": None,
        }
        st["drafts"].append(d)
        _save(st)
        return {"ok": True, "draft": _copy(d), "inbox": len(st["drafts"])}


def drafts():
    with _LOCK:
        return [_copy(d) for d in _load()["drafts"]]


def take_draft(draft_id, steps=None):
    """«Взять в работу?» — да: черновик покидает инбокс и становится задачей."""
    with _LOCK:
        st = _load()
        d = _find_draft(st, draft_id)
        if d is None:
            return {"ok": False, "reason": "черновика нет: " + str(draft_id)}
        st["drafts"].remove(d)
        _save(st)   # черновик ушёл из инбокса ещё до старта — обрыв не потеряет
        res = start(d["goal"], steps or ["сделать"], parent_msg=d.get("parent_msg"))
        if res.get("ok"):
            st2 = _load()
            t = _by_id(st2, res["task"]["id"])
            if t is not None:
                t["from_draft"] = draft_id
                _save(st2)
                res["task"] = _copy(t)
        return res


def drop_draft(draft_id):
    with _LOCK:
        st = _load()
        d = _find_draft(st, draft_id)
        if d is None:
            return {"ok": False, "reason": "черновика нет: " + str(draft_id)}
        st["drafts"].remove(d)
        _save(st)
        return {"ok": True, "dropped": draft_id}


def progress_line_of(task):
    """Одна строка о задаче — для эфира и контекста (бюджет, раздел 7)."""
    if not task:
        return ""
    n = len(task["steps"])
    if not n:
        return "задача %s: шагов нет" % task["id"]
    done = sum(1 for s in task["steps"] if s["status"] == "done")
    cur = None
    for s in task["steps"]:
        if s["status"] == "current":
            cur = s["name"]
            break
    for s in task["steps"]:
        if s["status"] == "failed":
            cur = s["name"] + " (провален)"
            break
    if cur:
        return "задача %s: шаг %d/%d — %s" % (task["id"], done + 1, n, cur)
    return "задача %s: шаги %d/%d, жду отчёта" % (task["id"], done, n)


def progress_line():
    with _LOCK:
        return progress_line_of(_find_active(_load()))


def snapshot_for_context():
    """Контексту мозга — ровно 3 поля: задача, цель, шаг (бюджет 320)."""
    with _LOCK:
        t = _find_active(_load())
        if t is None:
            return {}
        idx = None
        for i, s in enumerate(t["steps"]):
            if s["status"] in ("current", "failed"):
                idx = i
                break
        if idx is not None:
            step = "%d/%d %s" % (idx + 1, len(t["steps"]), t["steps"][idx]["name"])
        elif t["steps"] and all(s["status"] == "done" for s in t["steps"]):
            step = "шаги закрыты, нужен отчёт"
        else:
            step = ""
        return {"task": t["id"], "goal": t["goal"], "step": step}


def stale_minutes():
    """Сколько минут активная задача без движения — для авто-напоминания (4.3)."""
    with _LOCK:
        t = _find_active(_load())
        if t is None:
            return None
        try:
            updated = datetime.fromisoformat(str(t.get("updated")))
            return (datetime.now() - updated).total_seconds() / 60.0
        except Exception:
            return None
'''

SRC_TEST_TASKS = r'''# -*- coding: utf-8 -*-
"""Круг 52 — тесты движка задач (ТЗ «Живой диалог, задачи и ответы», 3.2 и 3.4).

Проверяют каноны: файл в data/, запись сразу, одна активная задача,
отчёт всегда, R11, черновики, чекпоинт, бюджет контекста.
"""
import json

import pytest

from core import tasks


@pytest.fixture
def store(tmp_path, monkeypatch):
    f = tmp_path / "tasks.json"
    monkeypatch.setattr(tasks, "TASKS_FILE", str(f))
    return f


def test_file_lives_in_data_zone(monkeypatch):
    monkeypatch.setattr(tasks, "TASKS_FILE", None)
    p = tasks._tasks_file()
    assert p.name == "tasks.json"
    assert "data" in [part.lower() for part in p.parts]


def test_start_sets_first_step_current_and_saves(store):
    res = tasks.start("проверить глаза и камеру", ["health", "camera", "отчёт"])
    assert res["ok"]
    t = res["task"]
    assert t["status"] == "in_work"
    assert t["steps"][0]["status"] == "current"
    assert t["steps"][1]["status"] == "pending"
    assert store.exists()          # запись — сразу, до тяжёлых действий
    on_disk = json.loads(store.read_text(encoding="utf-8"))
    assert on_disk["tasks"][0]["id"] == t["id"]


def test_new_task_cancels_previous_with_report(store):
    a = tasks.start("задача А", ["шаг"])["task"]
    b = tasks.start("задача Б", ["шаг"])["task"]
    a2 = tasks.get(a["id"])
    assert a2["status"] == "cancelled"
    assert a2["report"]["status"] == "cancelled"
    assert "Вытеснена" in a2["report"]["summary"]
    assert tasks.active()["id"] == b["id"]


def test_continue_resumes_from_current_step_not_from_scratch(store):
    tasks.start("проверить глаза и камеру", ["health", "camera", "отчёт"])
    tasks.step_done(0, note="health ок")
    res = tasks.continue_active()
    assert res["ok"]
    assert res["step_index"] == 1
    assert res["step"]["name"] == "camera"
    assert res["task"]["steps"][0]["status"] == "done"


def test_pause_resume_checkpoint_survives_restart(store):
    tasks.start("проверить глаза и камеру", ["health", "camera", "отчёт"])
    tasks.step_done(0)
    r = tasks.pause("жду подтверждения")
    assert r["ok"] and r["task"]["status"] == "paused"
    # «рестарт панели» — это просто новый вызов: файл и есть память
    r2 = tasks.resume()
    assert r2["ok"]
    assert r2["checkpoint"]["step_index"] == 1
    res = tasks.continue_active()
    assert res["step_index"] == 1        # с чекпоинта, не с нуля


def test_finish_done_without_artifacts_is_failed_r11(store):
    tasks.start("проверить камеру", ["camera"])
    r = tasks.finish("готово")
    assert r["report"]["status"] == "failed"
    assert "R11" in r["report"]["summary"]
    assert tasks.active() is None


def test_finish_done_with_artifact(store):
    tasks.start("проверить камеру", ["camera"])
    tasks.step_done(0, artifact="logs/camera_check.log")
    r = tasks.finish("камера отвечает")
    assert r["report"]["status"] == "done"
    assert r["report"]["artifacts"] == ["logs/camera_check.log"]


def test_cancel_gives_report(store):
    tasks.start("что-то", ["шаг"])
    r = tasks.cancel("не надо")
    assert r["ok"]
    assert r["report"]["status"] == "cancelled"
    assert tasks.active() is None


def test_draft_inbox_limit_five(store):
    for i in range(5):
        assert tasks.draft("надо бы №%d" % i)["ok"]
    r6 = tasks.draft("шестой")
    assert not r6["ok"]
    assert "инбокс" in r6["reason"]
    assert len(tasks.drafts()) == 5
    did = tasks.drafts()[0]["id"]
    r = tasks.take_draft(did, steps=["сделать"])
    assert r["ok"] and r["task"]["status"] == "in_work"
    assert len(tasks.drafts()) == 4


def test_progress_line_single_line_snapshot_three_fields(store):
    tasks.start("проверить камеру", ["health", "camera", "отчёт"])
    line = tasks.progress_line()
    assert line and "\n" not in line
    snap = tasks.snapshot_for_context()
    assert len(snap) == 3
    assert set(snap.keys()) == {"task", "goal", "step"}


def test_atomic_write_leaves_no_tmp(store):
    tasks.start("а", ["шаг"])
    tasks.step_done(0)
    tasks.pause("тише")
    leftovers = [p.name for p in store.parent.iterdir() if p.name.endswith(".tmp")]
    assert leftovers == []


def test_step_failed_and_retry(store):
    tasks.start("проверить", ["health", "camera"])
    r = tasks.step_failed(0, reason="глаза не отвечают")
    assert r["task"]["steps"][0]["status"] == "failed"
    assert "глаза" in r["task"]["steps"][0]["note"]
    r2 = tasks.retry_step(0)
    assert r2["task"]["steps"][0]["status"] == "current"


def test_stale_minutes_defined(store):
    tasks.start("висим", ["шаг"])
    m = tasks.stale_minutes()
    assert m is not None and m >= 0
'''

SRC_TEST_GUARD = r'''# -*- coding: utf-8 -*-
"""Круг 52 — уточнение К1 аудита-5: свой тест-дом разрешён, чужие — нет.

Батарея держит свежий тест-дом во временной зоне (marfa_dev_NNN) — это
маркированный марфинский участок. Чужие системные папки домом быть не могут.
"""
import os
import tempfile

from core import config


def test_own_test_home_in_temp_allowed():
    raw = os.path.join(tempfile.gettempdir(), "marfa_dev_100")
    assert config._marfa_test_home(raw) is True


def test_temp_root_itself_is_not_a_home():
    assert config._marfa_test_home(tempfile.gettempdir()) is False


def test_alien_folder_in_temp_rejected():
    raw = os.path.join(tempfile.gettempdir(), "someone_else")
    assert config._marfa_test_home(raw) is False


def test_system_folder_rejected():
    root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or "C:\\Windows"
    assert config._marfa_test_home(os.path.join(root, "System32")) is False


def test_marfa_dev_outside_temp_rejected():
    root = os.environ.get("SystemRoot") or "C:\\Windows"
    assert config._marfa_test_home(os.path.join(root, "marfa_dev_1")) is False
'''

HELPER_SRC = r'''def _marfa_test_home(raw):
    """[k52] Уточнение К1 аудита-5 (круг 52): свой тест-дом — разрешён.

    Батарея по канону держит свежий тест-дом во временной зоне — папка
    marfa_dev_NNN. Это маркированный марфинский участок, не чужая системная
    папка. Чужие (Windows, Program Files, ProgramData) — по-прежнему под
    запретом: граница дома не бывает чужой.
    """
    try:
        import os as _os
        import tempfile as _tf
        from pathlib import Path as _Path
        p = _Path(str(raw)).resolve()
        if not p.name.startswith("marfa_dev"):
            return False
        tmp = _Path(_tf.gettempdir()).resolve()
        if p == tmp:
            return False

        def _under(a, b):
            try:
                a.relative_to(b)
                return True
            except ValueError:
                return False

        if _under(p, tmp):
            return True
        return any(part.lower() in ("temp", "tmp") for part in p.parts[:-1])
    except Exception:
        return False
'''

NEW_FILES = (
    ("core/tasks.py", "SRC_TASKS"),
    ("tests/test_tasks.py", "SRC_TEST_TASKS"),
    ("tests/test_home_guard_k52.py", "SRC_TEST_GUARD"),
)


# -------------------------------------------------------------------- фазы --

def patch_config(house, dry):
    r"""Уточнение К1 аудита-5: свой тест-дом батареи (Temp\marfa_dev_*) — разрешён."""
    cfg = house / "core" / "config.py"
    if not cfg.exists():
        result("core/config.py: уточнение К1", False, "файла нет")
        return False
    try:
        text = cfg.read_text(encoding="utf-8-sig")
    except Exception as e:
        result("core/config.py: уточнение К1", False, "не читается: %s" % e)
        return False
    if "_marfa_test_home" in text:
        result("core/config.py: уточнение К1", True, "уже применено (маркер _marfa_test_home)")
        return True

    lines = text.splitlines()
    di = None
    for i, ln in enumerate(lines):
        if ln.startswith("def _resolve_home("):
            di = i
            break
    if di is None:
        result("core/config.py: уточнение К1", False,
               "якорь «def _resolve_home(» не найден — правку не делаю; пришли мне config.py")
        return False

    mparam = re.search(r"def _resolve_home\(\s*([A-Za-z_]\w*)", lines[di])
    if mparam:
        param = mparam.group(1)
        flag = ("    _k52_test = _marfa_test_home(%s)  # %s круг 52: тест-дом батареи — свой"
                % (param, K52))
    else:
        if not re.search(r"(?m)^\s*import os\b", text):
            result("core/config.py: уточнение К1", False,
                   "сигнатуру _resolve_home не понял и os не импортирован — правку не делаю")
            return False
        flag = ('    _k52_test = _marfa_test_home(os.environ.get("MARFA_HOME") or "")  # %s круг 52'
                % K52)

    # конец тела _resolve_home = первый следующий top-level оператор
    k = di + 1
    while k < len(lines):
        s = lines[k]
        if s.strip() and not s[0].isspace():
            break
        k += 1
    body = lines[di + 1:k]

    ri = None
    for i, ln in enumerate(body):
        window = "\n".join(body[i:i + 4])
        if "raise" in ln and (GUARD_KEY in window or "К1" in window or "_K1" in window):
            ri = i
            break
    if ri is None:
        result("core/config.py: уточнение К1", False,
               "в _resolve_home не найден raise К1 — правку не делаю; пришли мне config.py")
        return False

    block = [body[ri]]
    bal = _paren_balance(body[ri])
    j = ri
    while bal > 0 and j + 1 < len(body) and (j - ri) < 12:
        j += 1
        block.append(body[j])
        bal += _paren_balance(body[j])
    if bal != 0:
        result("core/config.py: уточнение К1", False,
               "границы raise-блока не понял — правку не делаю")
        return False

    indent = re.match(r"\s*", body[ri]).group(0)
    cond = ("%sif not _k52_test:  # %s круг 52: свой тест-дом (Temp\\marfa_dev_*) — мимо guard"
            % (indent, K52))
    new_body = ([flag] + body[:ri] + [cond]
                + ["    " + b for b in block] + body[j + 1:])

    # хелпер ставим перед def (или перед его декораторами)
    hi = di
    while hi > 0 and lines[hi - 1].strip().startswith("@"):
        hi -= 1
    new_lines = (lines[:hi] + HELPER_SRC.splitlines() + ["", ""]
                 + lines[hi:di + 1] + new_body + lines[k:])
    new_text = "\n".join(new_lines) + "\n"

    ok, msg = syntax_ok("core/config.py", new_text)
    if not ok:
        result("core/config.py: уточнение К1", False,
               "правка не компилируется (%s) — не пишу, оригинал цел" % msg)
        return False

    if dry:
        result("core/config.py: уточнение К1", True,
               "правка подготовлена: _marfa_test_home + обход guard для Temp\\marfa_dev_* (--dry-run)")
        keep("=== config.py: подготовленная правка (dry) ===\n" + new_text)
        return True

    backup(house, "core/config.py")
    cfg.write_text(new_text, encoding="utf-8")
    keep("=== config.py: уточнение К1 применено ===\n" + new_text)
    result("core/config.py: уточнение К1", True,
           "guard К1 пропускает свой тест-дом (Temp\\marfa_dev_*); чужие папки — по-прежнему нет")
    return True


def write_source(house, rel, src, dry, marker):
    p = house / rel
    if p.exists():
        try:
            text = p.read_text(encoding="utf-8-sig")
        except Exception as e:
            result(rel, False, "не читается: %s" % e)
            return False
        if marker in text or K52 in text:
            result(rel, True, "уже на месте (маркер круга 52)")
            return True
        ok, msg = syntax_ok(rel, src)
        if not ok:
            result(rel, False, "новый текст не компилируется: %s — не пишу" % msg)
            return False
        if not dry:
            backup(house, rel)
            p.write_text(src, encoding="utf-8")
        result(rel, True, "обновлён, старая копия в backups/")
        return True
    ok, msg = syntax_ok(rel, src)
    if not ok:
        result(rel, False, "текст не компилируется: %s — не пишу" % msg)
        return False
    if not dry:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src, encoding="utf-8")
    result(rel, True, "создан" if not dry else "будет создан (--dry-run)")
    return True


def init_tasks_file(house, dry):
    if dry:
        result("data/tasks.json", True, "пропущено: --dry-run")
        return True
    env = {"MARFA_HOME": str(house), "PYTHONPATH": str(house)}
    code, out = run_child([sys.executable, "-c",
                           "from core import tasks; import json; "
                           "print(json.dumps(tasks.ensure_file(), ensure_ascii=False))"],
                          house, env, timeout=120)
    keep("=== data/tasks.json ===\n%s" % out)
    note = "-"
    for ln in out.strip().splitlines():
        if ln.startswith("{"):
            try:
                note = json.loads(ln).get("path", ln)
            except Exception:
                note = ln
            break
    if note == "-":
        note = "\n".join(out.strip().splitlines()[-2:]) or "-"
    result("data/tasks.json", code == 0, note)
    return code == 0


def syntax_phase(house, dry):
    ok_all = True
    jobs = [("core/config.py", None)]
    for rel, const in NEW_FILES:
        jobs.append((rel, globals()[const]))
    for rel, fallback in jobs:
        p = house / rel
        if p.exists():
            try:
                text = p.read_text(encoding="utf-8-sig")
            except Exception as e:
                result("синтаксис " + rel, False, "не читается: %s" % e)
                ok_all = False
                continue
        elif fallback is not None:
            text = fallback
        else:
            result("синтаксис " + rel, False, "файла нет")
            ok_all = False
            continue
        ok, msg = syntax_ok(rel, text)
        result("синтаксис " + rel, ok, msg or "чист")
        ok_all = ok_all and ok
    return ok_all


def self_test(house, dry):
    """Тесты круга 52 в свежем тест-доме — заодно проверка уточнения К1."""
    if dry:
        result("тесты круга 52", True, "пропущены: --dry-run")
        return True
    tmp = Path(tempfile.gettempdir()) / ("marfa_dev_k52_%d" % int(time.time()))
    tmp.mkdir(parents=True, exist_ok=True)
    env = {"MARFA_HOME": str(tmp), "PYTHONPATH": str(house)}
    code, out = run_child([sys.executable, "-m", "pytest",
                           "tests/test_tasks.py", "tests/test_home_guard_k52.py", "-q"],
                          house, env, timeout=600)
    keep("=== тесты круга 52 (тест-дом %s) ===\n%s" % (tmp.name, out))
    tail = "\n".join(out.strip().splitlines()[-4:]) or "-"
    result("тесты круга 52 (%s)" % tmp.name, code == 0, tail)
    return code == 0


def full_battery(house, dry):
    """Полная батарея: pytest tests в свежем тест-доме, как делает родная."""
    if dry:
        result("батарея (pytest tests)", True, "пропущена: --dry-run")
        return True
    tmp = Path(tempfile.gettempdir()) / ("marfa_dev_k52full_%d" % int(time.time()))
    tmp.mkdir(parents=True, exist_ok=True)
    env = {"MARFA_HOME": str(tmp), "PYTHONPATH": str(house)}
    code, out = run_child([sys.executable, "-m", "pytest", "tests", "-q"],
                          house, env, timeout=900)
    keep("=== батарея: pytest tests (тест-дом %s) ===\n%s" % (tmp.name, out))
    tail = "\n".join(out.strip().splitlines()[-6:]) or "-"
    result("батарея (pytest tests)", code == 0, tail)
    return code == 0


def find_battery_script(house):
    found = []
    for d in (house, house / "tools", house / "scripts"):
        if not d.is_dir():
            continue
        for p in d.iterdir():
            n = p.name.lower()
            if p.is_file() and ("battery" in n or "батарея" in n) \
                    and p.suffix.lower() in (".py", ".cmd", ".bat"):
                found.append(p)
    return found[0] if found else None


def battery_script_phase(house):
    """Родной скрипт батареи — только по флагу --battery."""
    b = find_battery_script(house)
    if b is None:
        say("-- родной скрипт батареи не нашёлся (это не ошибка)")
        return None
    if b.suffix.lower() == ".py":
        cmd = [sys.executable, str(b)]
    else:
        cmd = ["cmd", "/c", str(b)]
    code, out = run_child(cmd, house, None, timeout=1200)
    keep("=== родная батарея (%s) ===\n%s" % (b.name, out))
    tail = "\n".join(out.strip().splitlines()[-6:]) or "-"
    result("родная батарея (%s)" % b.name, code == 0, tail)
    return code == 0


def write_log(house, dry):
    if dry:
        return None
    try:
        ldir = house / "logs"
        ldir.mkdir(parents=True, exist_ok=True)
        p = ldir / ("k52_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
        lines = ["МАРФА — ремонт круг 52 — %s" % datetime.now().isoformat(timespec="seconds"),
                 ""]
        for tag, ok, note in RESULTS:
            lines.append("%s %s — %s" % ("OK " if ok else "!!", tag, note))
        lines.append("")
        lines.extend(LOG)
        p.write_text("\n".join(lines), encoding="utf-8")
        say("лог: %s" % p)
    except Exception as e:
        say("лог не записался: %s" % e)
    return None


def main():
    ap = argparse.ArgumentParser(description="МАРФА — ремонт круг 52")
    ap.add_argument("--home", help="путь к дому (по умолчанию: MARFA_HOME, рядом со скриптом, C:\\Marfa)")
    ap.add_argument("--dry-run", action="store_true", help="только показать, ничего не менять")
    ap.add_argument("--battery", action="store_true",
                    help="после ремонта запустить родной скрипт батареи, если найдётся")
    args = ap.parse_args()

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    say("МАРФА — ремонт круг 52 (23.12.2026)")
    say("фазы: уточнение К1 -> движок задач -> data/tasks.json -> синтаксис -> тесты -> батарея")
    if args.dry_run:
        say("режим: --dry-run (ничего не пишу)")
    say("")

    house = find_house(args)
    if house is None:
        say("!! дом не найден: нет core/config.py ни в MARFA_HOME, ни рядом со скриптом, ни в C:\\Marfa")
        say("   укажи руками: python marfa_repair_6.py --home C:\\Marfa")
        return 2
    say("дом: %s" % house)
    say("")

    patch_config(house, args.dry_run)
    write_source(house, "core/tasks.py", SRC_TASKS, args.dry_run, "движок задач")
    write_source(house, "tests/test_tasks.py", SRC_TEST_TASKS, args.dry_run, "тесты движка задач")
    write_source(house, "tests/test_home_guard_k52.py", SRC_TEST_GUARD, args.dry_run,
                 "уточнение К1 аудита-5")
    init_tasks_file(house, args.dry_run)
    syntax_phase(house, args.dry_run)
    self_test(house, args.dry_run)
    full_battery(house, args.dry_run)
    if args.battery and not args.dry_run:
        battery_script_phase(house)

    write_log(house, args.dry_run)

    say("")
    say("=" * 60)
    say("ИТОГ КРУГА 52")
    if args.dry_run:
        say("сухой прогон: правки подготовлены, ничего не записано")
        say("запусти без --dry-run, чтобы применить")
        say("=" * 60)
        return 0
    bad = [(tag, note) for tag, ok, note in RESULTS if not ok]
    if not bad:
        say("БАТАРЕЯ: ЗЕЛЁНАЯ — всё зелёное, круг 52 закрыт")
        rc = 0
    else:
        say("КРАСНОЕ: %d — смотри строки !! выше и logs/k52_repair_*.log" % len(bad))
        for tag, note in bad:
            say("  !! %s — %s" % (tag, note))
        rc = 1
    say("=" * 60)
    return rc


if __name__ == "__main__":
    sys.exit(main())
