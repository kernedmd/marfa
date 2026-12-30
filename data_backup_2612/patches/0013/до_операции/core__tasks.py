# -*- coding: utf-8 -*-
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
        # КРУГ 58 (ТЗ «Живой диалог»): ход задачи — в живой диалог (мост)
        try:
            from core import dialog_bridge as _k58_db
            _k58_db.записать("задача «%s» начата (%d шагов)" % (
                str(goal), len(t.get("шаги") or [])),
                задача=str(goal))
        except Exception:
            pass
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


# >>> задачи: ЖИВОЕ ДВИЖЕНИЕ (КРУГ59) — «решает, а не ждёт» >>>
# Жалоба Создателя: Марфа отвечает одним сообщением и ждёт чего-то.
# Теперь деловая просьба Создателя становится задачей со шагами, и
# расписание Ф75 (job «tasks-step», каждые 3 минуты) двигает её по
# одному шагу: шаг делает мозг, заметка ложится в задачу, прогресс —
# в живой диалог, финиш — с итогом. Одна активная задача за раз;
# лимит шагов в день; ночью дом спит — задачи ждут утра (как вопросы
# и полка). Мозг молчит — задача честно ждёт его, без выдумок.

import datetime as _dt
import json as _json
import os as _os
import re as _re

_ДЕЛОВЫЕ = _re.compile(
    r"(?:^|\s)(сделай|сделайте|начни|начните|выполни|выполните|почини|"
    r"почините|проверь|проверьте|разбери|разберите|наладь|напиши|напишите|"
    r"собери|приготовь|организуй|запусти|запустите|обнови|обновите|найди|"
    r"найдите|составь|спланируй|поручаю)(?:\s|$)", _re.IGNORECASE)
_ШАГИ_ПО_УМОЛЧАНИЮ = ("понять суть и собрать факты",
                      "найти решение и подготовить варианты",
                      "проверить решение и наметить результат",
                      "сформулировать итог для Создателя")
_МАКС_ШАГОВ_В_ДЕНЬ = 40
_ПОПЫТКИ_МОЗГА = 3


def _контроль_путь():
    return _ФАЙЛ.parent / "tasks_k59_state.json"


def _контроль():
    try:
        данные = _json.loads(_контроль_путь().read_text(encoding="utf-8-sig"))
    except Exception:
        данные = {}
    return данные if isinstance(данные, dict) else {}


def _контроль_записать(данные):
    try:
        п = _контроль_путь()
        п.parent.mkdir(parents=True, exist_ok=True)
        тмп = п.with_suffix(".tmp")
        тмп.write_text(_json.dumps(данные, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        _os.replace(тмп, п)
    except Exception:
        pass


def _сказать(текст, задача=None):
    """Доклад задач в самый живой диалог; сессий нет — тихо мимо."""
    try:
        from core.dialog import DialogStore
        папка = _ФАЙЛ.parent / "dialog"
        магазин = DialogStore(data_dir=папка)
        лучший, время = None, -1.0
        for п in магазин.dir.glob("session_*.json"):
            т = п.stat().st_mtime
            if т > время:
                лучший, время = п.stem[len("session_"):], т
        if not лучший:
            return False
        мета = {"src": "задачи"}
        if задача:
            мета["задача"] = str(задача)[:32]
        магазин.append(лучший, "assistant", str(текст)[:800], мета)
        return True
    except Exception:
        return False


def _мост_жив():
    """Мост круга 58 (dialog_bridge) уже докладывает шаги — не дублирую."""
    try:
        import core.dialog_bridge as м
        return callable(getattr(м, "записать", None))
    except Exception:
        return False


def активная():
    """Активная задача: шаги есть, не все готовы, не отменена."""
    for з in _прочитать()["задачи"]:
        if not isinstance(з, dict) or з.get("статус") == "отменена":
            continue
        шаги = з.get("шаги") or []
        готово = з.get("готово") or []
        if шаги and any(ш not in готово for ш in шаги):
            return з
    return None


def _шаг_индекс(з):
    """(номер первого неготового шага, всего шагов), 1-based."""
    шаги = з.get("шаги") or []
    готово = з.get("готово") or []
    for i, ш in enumerate(шаги, 1):
        if ш not in готово:
            return i, len(шаги)
    return len(шаги), len(шаги)


def _заметить(название, шаг, заметка):
    данные = _прочитать()
    for з in данные["задачи"]:
        if з.get("название") == название:
            з.setdefault("заметки", {})[str(шаг)] = str(заметка)[:600]
            _записать(данные)
            return True
    return False


def _итог_задачи(з):
    """Первая фраза последней заметки — честный итог работы."""
    заметки = з.get("заметки") or {}
    последний = ""
    for ш in (з.get("шаги") or []):
        if ш in заметки:
            последний = заметки[ш]
    фраза = ""
    for ч in последний.replace("!", ".").split("."):
        ч = ч.strip()
        if ч:
            фраза = ч
            break
    return (фраза[:200] or "шаги закрыты, итог в заметках задачи")


def _тихий_старт(название, шаги):
    """Завести задачу БЕЗ прогресс-записи в диалог.

    Для страж-мостика (on_repeat): его вызывает панель СЕРЕДИ хода,
    до записи user/assistant-ходов — мост круга 58 не должен писать
    прогресс в сессию в этот момент (сдвинет сквозную нумерацию
    круга 58). Ответ Марфы сам сообщает о задаче — прогресс-ход
    здесь лишний; шаги задачи доложатся своим чередом.
    """
    данные = _прочитать()
    задача = {"название": str(название), "шаги": list(шаги or []),
              "готово": []}
    данные["задачи"].append(задача)
    _записать(данные)
    return задача


def maybe_take_request(текст):
    """Деловая просьба Создателя -> задача со шагами; нет — None.

    Одна активная задача за раз: пока дом работает над просьбой, новые
    просьбы мозг обсуждает словами — очередь за спиной у Создателя не
    плодим. Вопросы (со «?») задачей не становятся: вопрос — это разговор.
    """
    т = str(текст or "").strip()
    if len(т) < 10 or т.endswith("?") or not _ДЕЛОВЫЕ.search(т):
        return None
    if активная() is not None:
        return None
    название = т[:120]
    з = start(название, list(_ШАГИ_ПО_УМОЛЧАНИЮ))
    подсказка = (
        "\n\n[Дом: просьба принята в работу как задача «%s» — подтверди "
        "одним предложением и отвечай по сути; работаю по шагам и докладываю "
        "о каждом.]" % название[:60])
    return {"prompt": т + подсказка, "название": название, "задача": з}


def on_repeat(ответ_марфы):
    """Страж поймал повтор её ответа — не отмахнуться, а взять в работу.

    Возвращает живую формулировку для Создателя (задача заведена) или
    None (уже работаю над чем-то / тема уже в очереди — страж ответит
    своей формулировкой).
    """
    if активная() is not None:
        return None
    тема = str(ответ_марфы or "").strip().split("\n")[0][:80]
    if not тема:
        return None
    название = "разобрать иначе: " + тема
    for з in _прочитать()["задачи"]:
        if з.get("название") == название and з.get("статус") != "отменена":
            return None
    _тихий_старт(название, ["разобрать вопрос заново и найти новый угол",
                            "сформулировать Создателю другой, более полезный ответ"])
    return ("Кажется, я повторяюсь. Подняла это в задачу — разберу иначе и "
            "вернусь с новым разбором, а не той же фразой.")


def cancel_active(причина=""):
    """Стоп-слово Создателя: активная задача закрывается с докладом."""
    з = активная()
    if з is None:
        return "Активной задачи нет — останавливать нечего."
    данные = _прочитать()
    for з2 in данные["задачи"]:
        if з2.get("название") == з.get("название"):
            з2["статус"] = "отменена"
            з2["итог"] = ("отменена Создателем"
                          + (": " + str(причина) if причина else ""))
            _записать(данные)
            break
    _сказать("Задача «%s» остановлена по слову Создателя."
             % str(з.get("название", ""))[:60],
             задача=з.get("название"))
    return ("Задача «%s» остановлена. Скажи новую просьбу — начну заново."
            % str(з.get("название", ""))[:60])


def step(now=None):
    """КРУГ 59: один шаг активной задачи (расписание, каждые 3 минуты).

    Мозг жив — шаг делает он: короткий рабочий промпт, заметка в
    задачу, прогресс в живой диалог. Мозг молчит — задача честно ждёт:
    после трёх тихих шагов подряд один доклад Создателю (без спама).
    Финиш — итог из заметок, задача закрыта, доклад в диалог.
    """
    now = now or _dt.datetime.now()
    try:
        from core import sleep as _сон
        if _сон.is_asleep():
            return "дом спит — задачи подождут утра"
    except Exception:
        pass
    конт = _контроль()
    день = now.strftime("%Y-%m-%d")
    if конт.get("день") != день:
        конт = {"день": день, "шагов": 0, "тихих": 0}
    if (конт.get("шагов") or 0) >= _МАКС_ШАГОВ_В_ДЕНЬ:
        return "лимит шагов на день — завтра продолжу"
    з = активная()
    if з is None:
        return "нет активной задачи"
    i, всего = _шаг_индекс(з)
    шаг = (з.get("шаги") or [])[i - 1]
    заметка = ""
    try:
        from core.brain import BrainClient
        клиент = BrainClient()
        if not клиент.health():
            raise RuntimeError("мозг молчит")
        заметка = str(клиент.chat(
            [{"role": "system",
              "content": "Ты — Марфа, домашний организм. Рабочий ход: "
                         "делай шаг задачи коротко и по делу."},
             {"role": "user",
              "content": ("Ты работаешь над задачей «%s» (шаг %d из %d). "
                          "Шаг: «%s». Сделай этот шаг и ответь двумя-тремя "
                          "предложениями: что конкретно сделала и что из "
                          "этого вышло. Без вступлений."
                          % (str(з.get("название", ""))[:80], i, всего, шаг))}],
            gen_tokens=200)).strip()[:600]
        конт["тихих"] = 0
    except Exception as причина:
        конт["тихих"] = (конт.get("тихих") or 0) + 1
        if конт["тихих"] >= _ПОПЫТКИ_МОЗГА:
            _сказать("Мозг молчит — задача «%s» ждёт его, чтобы двинуться "
                     "дальше." % str(з.get("название", ""))[:60],
                     задача=з.get("название"))
            конт["тихих"] = 0
        _контроль_записать(конт)
        return "шаг ждёт мозг: %s" % причина
    step_done(з.get("название"), шаг)
    _заметить(з.get("название"), шаг, заметка)
    конт["шагов"] = (конт.get("шагов") or 0) + 1
    _контроль_записать(конт)
    данные = _прочитать()
    з3 = None
    for зз in данные["задачи"]:
        if зз.get("название") == з.get("название"):
            з3 = зз
            break
    if з3 is not None:
        шаги = з3.get("шаги") or []
        готово = з3.get("готово") or []
        if шаги and all(ш in готово for ш in шаги):
            итог = _итог_задачи(з3)
            finish(з.get("название"), итог=итог)
            if not _мост_жив():
                _сказать("Задача «%s» выполнена. Итог: %s"
                         % (str(з.get("название", ""))[:60], итог),
                         задача=з.get("название"))
            return "задача выполнена: %s" % итог
    if not _мост_жив():
        фраза = ""
        for ч in заметка.replace("!", ".").split("."):
            ч = ч.strip()
            if ч:
                фраза = ч
                break
        _сказать("Задача «%s»: шаг %d/%d — %s"
                 % (str(з.get("название", ""))[:60], i, всего,
                    (фраза[:160] or "сделан")),
                 задача=з.get("название"))
    return "шаг %d/%d закрыт" % (i, всего)
# <<< задачи: ЖИВОЕ ДВИЖЕНИЕ (круг 59)


# >>> КРУГ65: ПРОТИВОЯДИЕ «ОЖИВЛЕНИЕ» — мёртвым именам хвоста 59 даю тело >>>
# Хвост круга 59 звал _прочитать()/_записать()/_ФАЙЛ — имена в живом
# движке никогда не определялись: AttributeError ронял панель задач
# при каждом заходе (жалоба Создателя круга 64-65). Круг 65 даёт им
# живое тело-переводчик: родной движок (state/tasks/goal) -> язык
# круга 59 («задачи»/«название»/«шаги»/«готово»). Любой орган любого
# круга, позвав эти имена, теперь получает честные данные.
from pathlib import Path as _К65_Путь

_К65_ЖИВЫЕ = ("new", "in_work", "waiting_input", "paused")


def _к65_карточки(ст):
    """Родной движок -> карточки на языке круга 59."""
    карточки = []
    for т in ((ст or {}).get("tasks") or []):
        if not isinstance(т, dict):
            continue
        шаги = [str(s.get("name") or "") for s in (т.get("steps") or [])
                if isinstance(s, dict)]
        готово = [str(s.get("name") or "") for s in (т.get("steps") or [])
                  if isinstance(s, dict) and s.get("status") == "done"]
        карточки.append({"название": str(т.get("goal") or т.get("id") or "?"),
                         "шаги": шаги, "готово": готово,
                         "статус": str(т.get("status") or "")})
    return карточки


def _прочитать():
    """КРУГ65: живое тело для имени хвоста круга 59.

    Возвращает словарь РОДНОГО движка (tasks) плюс ключ «задачи» —
    карточки на языке круга 59. Старые панели и хвосты больше не
    падают AttributeError — имя ожило."""
    ст = state() or {}
    out = dict(ст)
    out.setdefault("tasks", ст.get("tasks") or [])
    out["задачи"] = _к65_карточки(ст)
    return out


def _записать(данные):
    """КРУГ65: парное имя записи хвоста 59 — пишу через родную дверь.

    Чужой словарь без ключа «tasks» не пишу — честный отказ (память
    дома свята: чего не понял, тем не рулю)."""
    _живая_запись = globals().get("_save")
    if callable(_живая_запись) and isinstance(данные, dict) \
            and isinstance(данные.get("tasks"), list):
        return _живая_запись(данные)
    return False


if "_ФАЙЛ" not in globals():
    try:
        _ФАЙЛ = _tasks_file()
    except Exception:
        _ФАЙЛ = _К65_Путь("data") / "tasks.json"


if "открытые" not in globals():
    def открытые():
        """КРУГ65: открытые задачи — карточками панели (круг 60/65).

        Говорит на словаре панели: название/шаги/готово — читает их
        из родного движка (goal + steps[{name,status,note}])."""
        out = []
        try:
            ст = state()
        except Exception:
            return out
        for т in ((ст or {}).get("tasks") or []):
            if not isinstance(т, dict) or \
                    str(т.get("status") or "") not in _К65_ЖИВЫЕ:
                continue
            шаги = [str(s.get("name") or "") for s in (т.get("steps") or [])
                    if isinstance(s, dict)]
            готово = [str(s.get("name") or "") for s in (т.get("steps") or [])
                      if isinstance(s, dict) and s.get("status") == "done"]
            out.append({"название": str(т.get("goal") or т.get("id") or "?"),
                        "шаги": шаги, "готово": готово})
        return out
# <<< КРУГ65: ПРОТИВОЯДИЕ «ОЖИВЛЕНИЕ» <<<

# >>> КРУГ65: РОДНЫЕ ОРГАНЫ КРУГА 60 — поверх отравленного хвоста 59 >>>
# Хвост круга 59 говорил на языке песочницы и падал на мёртвом имени; круг 65 возвращает
# органы круга 60 дословно из здорового движка (поздние определения побеждают).
import datetime as _dt60
import json as _json60
import os as _os60
import re as _re60

_К60_ДЕЛОВЫЕ = _re60.compile(
    r"(?:^|\s)(сделай|сделайте|начни|начните|выполни|выполните|почини|"
    r"почините|проверь|проверьте|разбери|разберите|наладь|напиши|напишите|"
    r"собери|приготовь|организуй|запусти|запустите|обнови|обновите|найди|"
    r"найдите|составь|спланируй|поручаю)(?:\s|$)", _re60.IGNORECASE)
_К60_ШАГИ = ("понять суть и собрать факты",
             "найти решение и подготовить варианты",
             "проверить решение и наметить результат",
             "сформулировать итог для Создателя")
_К60_МАКС_ШАГОВ = 40
_К60_ПОПЫТКИ = 3


def _к60_контроль_путь():
    """Счётчик шагов за день — рядом с задачами, в разрешённой зоне."""
    return _tasks_file().parent / "tasks_k60_state.json"


def _к60_контроль():
    try:
        данные = _json60.loads(_к60_контроль_путь().read_text(
            encoding="utf-8-sig"))
    except Exception:
        данные = {}
    return данные if isinstance(данные, dict) else {}


def _к60_контроль_записать(данные):
    try:
        п = _к60_контроль_путь()
        п.parent.mkdir(parents=True, exist_ok=True)
        тмп = п.with_suffix(".tmp")
        тмп.write_text(_json60.dumps(данные, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        _os60.replace(тмп, п)
    except Exception:
        pass


def _к60_прогресс(текст, задача=None):
    """Доклад задачи — живой ⟳-карточкой через мост круга 58.
    Сбой моста не рвёт работу: задача важнее отчёта о ней."""
    try:
        from core import dialog_bridge as _к60_мост
        return bool(_к60_мост.записать(текст, задача=задача))
    except Exception:
        return False


def _мост_жив():
    """Мост круга 58 жив? (имя круга 59 — тесты зовут)"""
    try:
        import core.dialog_bridge as м
        return callable(getattr(м, "записать", None))
    except Exception:
        return False


def _к60_тихий_мост():
    """Заглушить мост на один ход (тихий старт) — вернуть функцию отката.
    Панель зовёт on_repeat СЕРЕДИ хода: карточка «задача начата» не
    должна писать прогресс до ходов user/assistant — сквозная нумерация
    круга 58 не должна сдвигаться."""
    try:
        import core.dialog_bridge as _к60_мост
        старый = _к60_мост.записать
        _к60_мост.записать = lambda *a, **kw: True

        def _вернуть():
            try:
                _к60_мост.записать = старый
            except Exception:
                pass
        return _вернуть
    except Exception:
        return lambda: None


def активная():
    """Активная задача — родным движком (копия словаря или None).
    Имя оставлено кругом 59: его зовут агент, панель и тесты."""
    return active()


def открытые():
    """Открытые задачи — карточками панели (кнопка «Задачи», круг 58).
    Говорит на словаре панели: название/шаги/готово — но читает их
    из родного движка (goal + steps[{name,status,note}])."""
    out = []
    try:
        ст = state()
    except Exception:
        return out
    for т in (ст.get("tasks") or []):
        if т.get("status") not in ACTIVE:
            continue
        шаги = [str(s.get("name") or "") for s in (т.get("steps") or [])]
        готово = [str(s.get("name") or "") for s in (т.get("steps") or [])
                  if s.get("status") == "done"]
        out.append({"название": str(т.get("goal") or т.get("id") or "?"),
                    "шаги": шаги, "готово": готово})
    return out


def maybe_take_request(текст):
    """Деловая просьба Создателя -> задача со шагами; нет — None.

    Одна активная задача за раз: пока дом работает над просьбой, новые
    просьбы мозг обсуждает словами. Вопросы (со «?») задачей не
    становятся: вопрос — это разговор. Стартует родным start() — движок
    сам хранит одну активную и пишет файл сразу (обрыв не теряет).
    """
    т = str(текст or "").strip()
    if len(т) < 10 or т.endswith("?") or not _К60_ДЕЛОВЫЕ.search(т):
        return None
    if активная() is not None:
        return None
    цель = т[:120]
    рез = start(цель, list(_К60_ШАГИ), parent_msg=т)
    if not (рез or {}).get("ok"):
        return None
    подсказка = ("\n\n[Дом: просьба принята в работу как задача «%s» — "
                 "подтверди одним предложением и отвечай по сути; работаю "
                 "по шагам и докладываю о каждом.]"
                 % цель[:60])
    return {"prompt": т + подсказка, "название": цель, "задача": рез}


def on_repeat(ответ_марфы):
    """Страж поймал повтор её ответа — не отмахнуться, а взять в работу.

    Возвращает живую формулировку для Создателя (задача заведена) или
    None (уже работаю над чем-то / тема уже разбиралась — тогда страж
    ответит своей формулировкой). Старт тихий: мост молчит этим ходом.
    """
    if активная() is not None:
        return None
    тема = str(ответ_марфы or "").strip().split("\n")[0][:80]
    if not тема:
        return None
    цель = "разобрать иначе: " + тема
    try:
        for т in state().get("tasks") or []:
            if т.get("goal") == цель and т.get("status") != "cancelled":
                return None
    except Exception:
        pass
    вернуть_мост = _к60_тихий_мост()
    try:
        рез = start(цель, ["разобрать вопрос заново и найти новый угол",
                           "сформулировать Создателю другой, более полезный "
                           "ответ"])
    finally:
        вернуть_мост()
    if not (рез or {}).get("ok"):
        return None
    return ("Кажется, я повторяюсь. Подняла это в задачу — разберу иначе "
            "и вернусь с новым разбором, а не той же фразой.")


def cancel_active(причина=""):
    """Стоп-слово Создателя: активная задача закрывается с докладом.
    Родной cancel() пишет честный отчёт в задачу (движок круга 52)."""
    т = активная()
    if т is None:
        return "Активной задачи нет — останавливать нечего."
    рез = cancel(str(причина or "слово Создателя"), task_id=т.get("id"))
    if not (рез or {}).get("ok"):
        return ("Задачу остановить не вышло: %s"
                % ((рез or {}).get("reason") or "непонятный отказ движка"))
    цель = str(т.get("goal") or "")[:60]
    _к60_прогресс("Задача «%s» остановлена по слову Создателя." % цель,
                  задача=цель)
    return ("Задача «%s» остановлена. Скажи новую просьбу — начну заново."
            % цель)


def _к60_текущий_шаг(т):
    """(индекс текущего шага 0-based, имя) или (None, None)."""
    for i, s in enumerate(т.get("steps") or []):
        if s.get("status") in ("current", "failed"):
            return i, str(s.get("name") or "")
    return None, None


def _к60_итог_из_шагов(т):
    """Первая фраза первой непустой заметки — честный итог работы."""
    for s in (т.get("steps") or []):
        з = str(s.get("note") or "").strip()
        if not з:
            continue
        for ч in з.replace("!", ".").split("."):
            ч = ч.strip()
            if ч:
                return ч[:200]
    return "шаги закрыты, итог в заметках задачи"


def _к60_финиш(т):
    """Честный финиш: артефакт-отчёт на диск (R11), потом finish().
    Мост круга 58 внутри finish сам доложит «закрыта» — не дублирую."""
    цель = str(т.get("goal") or т.get("id") or "")[:80]
    итог = _к60_итог_из_шагов(т)
    try:
        папка = _tasks_file().parent / "tasks_reports"
        папка.mkdir(parents=True, exist_ok=True)
        файл = папка / ("%s.md" % (т.get("id") or "задача"))
        строки = ["# Задача: %s" % цель, ""]
        for н, s in enumerate(т.get("steps") or [], 1):
            строки.append("%d. %s — %s" % (н, s.get("name"), s.get("status")))
            if s.get("note"):
                строки.append("   заметка: %s" % str(s["note"])[:300])
        строки += ["", "Итог: %s" % итог]
        файл.write_text("\n".join(строки), encoding="utf-8")
        add_artifact(str(файл), task_id=т.get("id"))
    except Exception:
        pass    # артефакт не вышел — finish честно скажет «провал» (R11)
    рез = finish(итог, status="done", task_id=т.get("id"))
    т2 = (рез or {}).get("task") or {}
    if (рез or {}).get("ok") and т2.get("status") == "done":
        return "задача выполнена: %s" % итог
    return ("задача закрыта провалом (R11 — «готово» без артефакта не "
            "бывает): %s" % итог)


def step(now=None):
    """КРУГ 60/65: один шаг активной задачи (расписание «tasks-step»).

    Мозг жив — шаг делает он: короткий рабочий промпт, заметка в
    задачу (note шага), прогресс — живой ⟳-карточкой (у родного
    step_done моста нет — круг 58 не дошил, докладываю сам). Мозг
    молчит — задача честно ждёт: после трёх тихих шагов подряд один
    доклад Создателю (без спама). Финиш — артефакт-отчёт + итог.
    """
    now = now or _dt60.datetime.now()
    try:
        from core import sleep as _к60_сон
        if _к60_сон.is_asleep(now):
            return "дом спит — задачи подождут утра"
    except Exception:
        pass
    конт = _к60_контроль()
    день = now.strftime("%Y-%m-%d")
    if конт.get("день") != день:
        конт = {"день": день, "шагов": 0, "тихих": 0}
    if (конт.get("шагов") or 0) >= _К60_МАКС_ШАГОВ:
        return "лимит шагов на день — завтра продолжу"
    т = активная()
    if т is None:
        return "нет активной задачи"
    цель = str(т.get("goal") or т.get("id") or "")[:80]
    i, имя_шага = _к60_текущий_шаг(т)
    всего = len(т.get("steps") or [])
    if i is None:
        return _к60_финиш(т)      # шагов не осталось — время отчёта
    заметка = ""
    try:
        from core.brain import BrainClient
        клиент = BrainClient()
        if not клиент.health():
            raise RuntimeError("мозг молчит")
        заметка = str(клиент.chat(
            [{"role": "system",
              "content": "Ты — Марфа, домашний организм. Рабочий ход: "
                         "делай шаг задачи коротко и по делу."},
             {"role": "user",
              "content": ("Ты работаешь над задачей «%s» (шаг %d из %d). "
                          "Шаг: «%s». Сделай этот шаг и ответь двумя-тремя "
                          "предложениями: что конкретно сделала и что из "
                          "этого вышло. Без вступлений."
                          % (цель, i + 1, всего, имя_шага))}],
            gen_tokens=200)).strip()[:600]
        конт["тихих"] = 0
    except Exception as причина:
        конт["тихих"] = (конт.get("тихих") or 0) + 1
        if конт["тихих"] >= _К60_ПОПЫТКИ:
            _к60_прогресс("Мозг молчит — задача «%s» ждёт его, чтобы "
                          "двинуться дальше." % цель, задача=цель)
            конт["тихих"] = 0
        _к60_контроль_записать(конт)
        return "шаг ждёт мозг: %s" % причина
    рез = step_done(i, note=заметка[:200], task_id=т.get("id"))
    if not (рез or {}).get("ok"):
        _к60_контроль_записать(конт)
        return "шаг не закрылся: %s" % ((рез or {}).get("reason") or "?")
    конт["шагов"] = (конт.get("шагов") or 0) + 1
    _к60_контроль_записать(конт)
    фраза = ""
    for ч in заметка.replace("!", ".").split("."):
        ч = ч.strip()
        if ч:
            фраза = ч
            break
    _к60_прогресс("Задача «%s»: шаг %d/%d — %s"
                  % (цель, i + 1, всего, (фраза[:160] or "сделан")),
                  задача=цель)
    т2 = (рез.get("task") or {})
    шаги2 = т2.get("steps") or []
    if шаги2 and all(s.get("status") == "done" for s in шаги2):
        return _к60_финиш(т2)
    return "шаг %d/%d закрыт" % (i + 1, всего)
# <<< КРУГ65: РОДНЫЕ ОРГАНЫ КРУГА 60 (восстановлены кругом 65) <<<
