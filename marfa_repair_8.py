# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 54 (23.12.2026)

Круг 53 закрыл красные круга 52 (pytest / запасной раннер), батарея зелёная.
Дальше по ТЗ «ЖИВОЙ ДИАЛОГ, ЗАДАЧИ И ОТВЕТЫ НА СООБЩЕНИЯ»: номера сообщений,
reply-to, прогресс-события в истории.

Круг 54 = разведка + фундамент:
  фаза 1: база жива — core импортируется, data/tasks.json читается
  фаза 2: разведка дома — карта модулей (панель/эфир/диалог/диспетчер/
          прогресс/личность), сигнатуры функций, данные в data/,
          константы конфига. ТОЛЬКО чтение и ast-разбор: ни один модуль
          дома не запускается (панель и эфир не поднимутся второй раз).
  фаза 3: фундамент — core/dialogue_ext.py: чистые помощники ТЗ
          (нумерация, reply-to с проверкой родителя, прогресс-событие,
          цитата, ветка) + tests/test_dialogue_ext.py
  фаза 4: синтаксис новых файлов
  фаза 5: тесты круга 54 + батарея (pytest, иначе раннер из круга 53)

Существующие модули не трогает. Повторный запуск перезапишет файлы
круга 54 их же содержимым — это безопасно.

Запуск:  C:\\Marfa> python marfa_repair_8.py
После:   пришли МАРФЕ вывод фазы 2 (карту дома) — по нему круг 55
         вживит номера и reply-to в живой Диалог.
"""

import ast
import json
import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path


_k71_in_guard = False


def _k71_log_suspicion(_verdict):
    """К71 «СВОБОДА»: телеметрия стража — что он ХОТЕЛ бы зарубить.
    Улики Создателю, не отказ Марфе: до мозга блокировать нельзя
    (текста ответа ещё нет), дубль готового текста ловит закон
    после мозга. Ротация: последние 200 подозрений.
    """
    import json as _json, os as _os, time as _time
    _p = _os.path.join(r"C:\\Marfa", "data", "repeat_guard_stats.json")
    _e = []
    try:
        with open(_p, "r", encoding="utf-8") as _f:
            _d = _json.load(_f)
        if isinstance(_d, list):
            _e = _d
    except Exception:
        _e = []
    _e.append({"ts": _time.strftime("%Y-%m-%d %H:%M:%S"),
               "krug": "71-SVOBODA",
               "would_block": True,
               "verdict": str(_verdict)[:400]})
    _e = _e[-200:]
    _t = _p + ".tmp"
    try:
        with open(_t, "w", encoding="utf-8") as _f:
            _json.dump(_e, _f, ensure_ascii=False, indent=1)
        _os.replace(_t, _p)
    except Exception:
        pass




try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

DOM = Path(__file__).resolve().parent
PY = sys.executable
TESTS = DOM / "tests"
LOGS = DOM / "logs"

LOG = LOGS / ("k54_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
_LINES = []
RED = []


def log(msg=""):
    print(msg)
    _LINES.append(msg)


def log_only(msg):
    """Только в файл лога (полная карта), без консоли."""
    _LINES.append(msg)


def ok(msg):
    log("OK  " + msg)


def bad(msg):
    log("!!  " + msg)
    RED.append(msg)


def flush_log():
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        LOG.write_text("\n".join(_LINES) + "\n", encoding="utf-8")
    except Exception as e:
        print("!! лог не записан: " + repr(e))


def run(cmd, timeout=300):
    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        p = subprocess.run(cmd, cwd=str(DOM), env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "таймаут: команда не успела за " + str(timeout) + " с"
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode, out


def tail(out, n=4, limit=400):
    if not out:
        return "без вывода"
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[-limit:]


def last_line(out):
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


# --------------------------------------------------------------------------
# Разведка
# --------------------------------------------------------------------------
SKIP_PARTS = ("__pycache__", "venv", ".venv", "site-packages",
              "backups", "marfa_dev_", "logs", "data", "docs")

MARKERS = (
    ("панель", ("5001", "flask")),
    ("эфир", ("8083",)),
    ("диалог", ("диалог", "dialog", "история", "history")),
    ("диспетчер", ("диспетчер", "dispatcher", "задач")),
    ("прогресс", ("progress", "прогресс")),
    ("личность", ("манифест", "manifest", "личность")),
)


def py_map():
    """Все .py дома без tests/ремонтных/мусора: (путь, строк, текст|None)."""
    out = []
    for p in sorted(DOM.rglob("*.py")):
        rel = p.relative_to(DOM)
        if rel.parts and rel.parts[0] == "tests":
            continue
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        if p.name.startswith("marfa_repair") or p.name == "runner.py":
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            txt = None
        lines = (txt.count("\n") + 1) if txt is not None else -1
        out.append((p, lines, txt))
        if len(out) >= 150:
            break
    return out


def signatures(path):
    """Функции/классы модуля через ast — модуль НЕ запускается."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as e:
        return None, repr(e)[:80]

    def args_of(a):
        return ", ".join(x.arg for x in a.args)

    items = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            items.append("def " + node.name + "(" + args_of(node.args) + ")")
        elif isinstance(node, ast.ClassDef):
            items.append("class " + node.name)
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    items.append("  def " + sub.name + "(" + args_of(sub.args) + ")")
    return items, None


def config_consts(path):
    """Константы core/config.py (только литералы, без запуска)."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return []
    out = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        try:
            val = ast.literal_eval(node.value)
        except Exception:
            continue
        if isinstance(val, (str, int, float, bool)) or val is None:
            for t in node.targets:
                if isinstance(t, ast.Name):
                    s = repr(val)
                    out.append(t.id + " = " + (s if len(s) <= 70 else s[:67] + "..."))
    return out


def recon(*args, **kwargs):
    # КРУГ 71 «СВОБОДА» (26.12.2026): страж больше не рубит на подлёте.
    # ТЗ Создателя: блокировать ТОЛЬКО дубликат ТЕКСТА ответа; запись
    # нового урока в тот же файл — ШТАТНАЯ работа, не повтор. До
    # мозга текста ответа ещё НЕТ — сравнивать нечего: до мозга страж
    # молчит. Дубль готового текста ловит закон ПОСЛЕ мозга. Подозрение
    # бывшего рефлекса — телеметрия, не чат.
    global _k71_in_guard
    if _k71_in_guard:
        return None
    _k71_in_guard = True
    _sus = None
    try:
        _sus = recon_k71_observer(*args, **kwargs)
    except Exception:
        _sus = None
    finally:
        _k71_in_guard = False
    if _sus:
        try:
            _k71_log_suspicion(_sus)
        except Exception:
            pass
    return None


def recon_k71_observer():  # К71: наблюдатель (круг 71 «СВОБОДА», было: recon)
    log()
    log("-- фаза 2: разведка дома (только чтение, ни один модуль не запускается)")
    files = py_map()
    if not files:
        bad("в доме не нашлось ни одного .py вне tests — карта пуста")
        return
    n_tests = len(list(TESTS.glob("test_*.py"))) if TESTS.exists() else 0
    ok("python-файлов: " + str(len(files)) + " (без tests), тестов: " + str(n_tests))

    roles_found = set()
    for path, lines, txt in files:
        log_only("")
        log_only("-- " + str(path.relative_to(DOM)) + " (" + str(lines) + " строк)")
        sigs, err = signatures(path)
        if err:
            log_only("   !! разбор не удался: " + err)
            log("--  ВНИМАНИЕ: " + path.name + " не парсится (смотри лог) — " + err)
            sigs = []
        for s in sigs:
            log_only("   " + s)
        if txt is None:
            continue
        low = txt.lower()
        name_low = path.name.lower()
        matched = [role for role, keys in MARKERS
                   if any(k in low or k in name_low for k in keys)]
        hits = []
        for role, keys in MARKERS:
            if role in matched:
                hits += [k for k in keys if k in low or k in name_low]
        if not matched:
            continue
        for r in matched:
            roles_found.add(r)
        sig_line = "; ".join(sigs[:8])
        extra = ("  +" + str(len(sigs) - 8) + " ещё (в логе)") if len(sigs) > 8 else ""
        log("--  " + "/".join(matched) + " <- " + path.name +
            " (маркеры: " + ", ".join(hits) + "; " + str(lines) + " строк)")
        if sig_line:
            log("    " + sig_line + extra)

    for role, _ in MARKERS:
        if role not in roles_found:
            log("--  " + role + ": по маркерам не найдена — полный список файлов в логе")

    # данные
    data = DOM / "data"
    log("--  данные (data/*.json):")
    if not data.exists():
        bad("нет папки data — а круг 52 её создавал")
    else:
        found_any = False
        for p in sorted(data.glob("*.json")):
            found_any = True
            try:
                obj = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            except Exception as e:
                log("    " + p.name + " — не читается: " + repr(e)[:60])
                continue
            if isinstance(obj, dict):
                log("    " + p.name + " — dict, ключи: " + ", ".join(list(obj)[:12]))
            elif isinstance(obj, list):
                lastk = ""
                if obj and isinstance(obj[-1], dict):
                    lastk = "; последний: " + ", ".join(list(obj[-1])[:12])
                log("    " + p.name + " — list, " + str(len(obj)) + " шт." + lastk)
            else:
                log("    " + p.name + " — " + type(obj).__name__)
        if not found_any:
            log("    (пусто)")

    # конфиг
    cfg = DOM / "core" / "config.py"
    if cfg.exists():
        consts = config_consts(cfg)
        log("--  конфиг core/config.py, константы:")
        for c in consts[:10]:
            log("    " + c)
        if len(consts) > 10:
            for c in consts[10:]:
                log_only("    " + c)
            log("    ..." + str(len(consts) - 10) + " ещё (в логе)")
    else:
        log("--  core/config.py не найден")

    # кто на что ссылается
    for label, needles in (
            ("упоминают tasks.json", ("tasks.json",)),
            ("повтор-гард (repeat_guard/повтор)", ("repeat_guard", "повтор"))):
        names = [p.name for p, _l, t in files if t and any(n in t.lower() for n in needles)]
        log("--  " + label + ": " + (", ".join(names) if names else "никто"))


# --------------------------------------------------------------------------
# Фундамент: core/dialogue_ext.py + тесты (ТЗ: номера, reply-to, прогресс)
# --------------------------------------------------------------------------
DIALOGUE_EXT_SRC = '''# -*- coding: utf-8 -*-
"""МАРФА — помощники живого диалога (ТЗ, круг 54).

Чистые функции над историей-списком словарей; хранение остаётся за Диалогом.
Контракт сообщения (ключи русские, как весь дом):
  номер: int          — 1, 2, 3...; next_number даёт следующий
  тип: "сообщение" | "прогресс"
  автор: "создатель" | "марфа"
  текст: str
  родитель: int|None  — номер сообщения, на которое отвечаем (reply-to)
  задача: str|None    — привязка прогресс-события к задаче
  время: "ГГГГ-ММ-ДД ЧЧ:ММ:СС"
"""

from datetime import datetime

NUMBER_KEY = "номер"
TYPE_KEY = "тип"
PARENT_KEY = "родитель"
TASK_KEY = "задача"
TEXT_KEY = "текст"
TYPE_MESSAGE = "сообщение"
TYPE_PROGRESS = "прогресс"


def _num(m, key):
    """Номер сообщения или None (строчные цифры тоже принимает)."""
    v = m.get(key) if isinstance(m, dict) else None
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v)
    return None


def next_number(messages, key=NUMBER_KEY):
    """Следующий номер: max+1. Пустая история -> 1."""
    mx = 0
    for m in messages or []:
        n = _num(m, key)
        if n and n > mx:
            mx = n
    return mx + 1


def find_message(messages, number, key=NUMBER_KEY):
    """Найти сообщение по номеру или None."""
    for m in messages or []:
        if _num(m, key) == number:
            return m
    return None


def validate_reply(messages, parent, key=NUMBER_KEY):
    """Ответ можно дать только на существующее сообщение."""
    if parent is None:
        return True
    return find_message(messages, parent, key) is not None


def make_message(text, author, messages=None, parent=None,
                 mtype=TYPE_MESSAGE, task=None, key=NUMBER_KEY):
    """Новое сообщение с номером; родитель проверяется по истории."""
    messages = messages or []
    if parent is not None and not validate_reply(messages, parent, key):
        raise KeyError("сообщения №" + str(parent) + " нет — ответить нельзя")
    return {
        NUMBER_KEY: next_number(messages, key),
        TYPE_KEY: mtype,
        "автор": author,
        TEXT_KEY: text,
        PARENT_KEY: parent,
        TASK_KEY: task,
        "время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def make_progress(text, task=None, parent=None, messages=None, key=NUMBER_KEY):
    """Прогресс-событие: тип=прогресс, привязка к задаче и родителю."""
    return make_message(text, "марфа", messages=messages, parent=parent,
                        mtype=TYPE_PROGRESS, task=task, key=key)


def quote(message, width=40):
    """Строка-цитата для рендера ответа: » №12: начало текста…"""
    txt = " ".join(str(message.get(TEXT_KEY, "")).split())
    if len(txt) > width:
        txt = txt[:width - 1] + "…"
    return "» №" + str(message.get(NUMBER_KEY, "?")) + ": " + txt


def thread_tail(messages, parent, key=NUMBER_KEY):
    """Ветка: сообщение-родитель и все прямые ответы на него, по номерам."""
    root = find_message(messages, parent, key)
    if root is None:
        return []
    root_n = _num(root, key)
    out = [root]
    for m in messages or []:
        n = _num(m, key)
        if (isinstance(m, dict) and m.get(PARENT_KEY) == parent
                and n is not None and n != root_n):
            out.append(m)
    out.sort(key=lambda m: (_num(m, key) or 0))
    return out
'''

TEST_SRC = '''# -*- coding: utf-8 -*-
# Тесты круга 54: помощники диалога (номера, reply-to, прогресс, ветка).
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import dialogue_ext as de


def test_next_empty():
    assert de.next_number([]) == 1
    assert de.next_number(None) == 1


def test_next_sequential():
    assert de.next_number([{"номер": 1}, {"номер": 2}]) == 3


def test_next_gap():
    assert de.next_number([{"номер": 1}, {"номер": 5}]) == 6


def test_next_digits_string():
    assert de.next_number([{"номер": "7"}]) == 8


def test_next_ignores_non_numbers():
    junk = [{"текст": "нет номера"}, {"номер": True}, 42, "просто строка"]
    assert de.next_number(junk) == 1


def test_make_minimal():
    m = de.make_message("привет", "создатель")
    assert m["номер"] == 1
    assert m["тип"] == "сообщение"
    assert m["автор"] == "создатель"
    assert m["родитель"] is None
    assert m["задача"] is None
    assert m["время"]


def test_make_with_history():
    hist = [{"номер": 1}, {"номер": 2}]
    m = de.make_message("ответ", "марфа", messages=hist, parent=1)
    assert m["номер"] == 3
    assert m["родитель"] == 1


def test_reply_missing_raises():
    raised = False
    try:
        de.make_message("x", "марфа", messages=[{"номер": 1}], parent=99)
    except KeyError:
        raised = True
    assert raised


def test_progress_shape():
    hist = [{"номер": 1, "тип": "сообщение"}]
    p = de.make_progress("шаг 1: камера", task="t1", parent=1, messages=hist)
    assert p["номер"] == 2
    assert p["тип"] == "прогресс"
    assert p["автор"] == "марфа"
    assert p["задача"] == "t1"
    assert p["родитель"] == 1


def test_find_message():
    hist = [{"номер": 1}, {"номер": 2}]
    assert de.find_message(hist, 2)["номер"] == 2
    assert de.find_message(hist, 5) is None


def test_validate_reply():
    hist = [{"номер": 1}, {"номер": 2}]
    assert de.validate_reply(hist, 1)
    assert de.validate_reply(hist, None)
    assert not de.validate_reply(hist, 9)


def test_quote_truncate():
    m = {"номер": 12, "текст": "глаза   не отвечают\\nуже долго"}
    q = de.quote(m, width=10)
    assert q.startswith("» №12:")
    assert q.endswith("…")
    assert len(q) < 25


def test_quote_short():
    m = {"номер": 3, "текст": "камера ок"}
    q = de.quote(m)
    assert q == "» №3: камера ок"


def test_thread_tail():
    hist = [
        {"номер": 1, "текст": "корень"},
        {"номер": 2, "родитель": 1},
        {"номер": 3},
        {"номер": 4, "родитель": 1},
        {"номер": 5, "родитель": 2},
    ]
    tail = de.thread_tail(hist, 1)
    assert [m["номер"] for m in tail] == [1, 2, 4]


def test_thread_missing():
    assert de.thread_tail([{"номер": 1}], 9) == []
'''


def write_foundation():
    log()
    log("-- фаза 3: фундамент — помощники диалога по ТЗ")
    try:
        core_dir = DOM / "core"
        core_dir.mkdir(parents=True, exist_ok=True)
        init = core_dir / "__init__.py"
        if not init.exists():
            init.write_text("", encoding="utf-8")
            ok("core/__init__.py — создан (не было)")
        (core_dir / "dialogue_ext.py").write_text(DIALOGUE_EXT_SRC, encoding="utf-8")
        ok("core/dialogue_ext.py — создан (номера, reply-to, прогресс, цитата, ветка)")
        TESTS.mkdir(parents=True, exist_ok=True)
        (TESTS / "test_dialogue_ext.py").write_text(TEST_SRC, encoding="utf-8")
        ok("tests/test_dialogue_ext.py — создан (15 тестов, без фикстур)")
    except Exception as e:
        bad("фундамент не записан: " + repr(e))


def main():
    log("МАРФА — ремонт круг 54 (23.12.2026)")
    log("фазы: база -> разведка -> фундамент -> синтаксис -> тесты -> батарея")
    log()
    log("дом: " + str(DOM))
    log("python: " + PY)

    # ---------- фаза 1: база жива ----------
    log()
    log("-- фаза 1: база жива")
    rc, out = run([PY, "-c", "import core.tasks, core.config; print('импорт ок')"],
                  timeout=120)
    if rc == 0:
        ok("импорт core.tasks + core.config — ок")
    else:
        bad("импорт core: " + tail(out))
    tj = DOM / "data" / "tasks.json"
    if tj.exists():
        try:
            obj = json.loads(tj.read_text(encoding="utf-8", errors="replace"))
            if isinstance(obj, dict):
                ok("data/tasks.json читается — ключи: " + ", ".join(list(obj)[:10]))
            else:
                bad("data/tasks.json — не dict, а " + type(obj).__name__)
        except Exception as e:
            bad("data/tasks.json не читается: " + repr(e)[:80])
    else:
        bad("нет data/tasks.json — круг 52 его создавал")

    # ---------- фаза 2: разведка ----------
    recon()

    # ---------- фаза 3: фундамент ----------
    write_foundation()

    # ---------- фаза 4: синтаксис ----------
    log()
    log("-- фаза 4: синтаксис новых файлов")
    for rel in ("core/dialogue_ext.py", "tests/test_dialogue_ext.py"):
        rc, out = run([PY, "-m", "py_compile", rel], timeout=120)
        if rc == 0:
            ok("синтаксис " + rel + " — чист")
        else:
            bad("синтаксис " + rel + ": " + tail(out))

    # ---------- фаза 5: тесты + батарея ----------
    have_pytest = run([PY, "-m", "pytest", "--version"], timeout=120)[0] == 0
    runner = TESTS / "runner.py"
    if have_pytest:
        how = "pytest"
    elif runner.exists():
        how = "runner"
    else:
        how = None
        bad("ни pytest, ни tests/runner.py — сначала прогони marfa_repair_7.py")

    if how:
        log()
        log("-- фаза 5: тесты круга 54 + батарея (" + how + ")")
        if how == "pytest":
            rc, out = run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           "tests/test_dialogue_ext.py"], timeout=600)
        else:
            rc, out = run([PY, "tests/runner.py", "tests/test_dialogue_ext.py"],
                          timeout=600)
        if rc == 0:
            ok("тесты круга 54 — прошли" + ("  [" + last_line(out) + "]" if last_line(out) else ""))
        else:
            bad("тесты круга 54 — провал: " + tail(out))

        if how == "pytest":
            rc, out = run([PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                          timeout=900)
        else:
            rc, out = run([PY, "tests/runner.py", "tests"], timeout=900)
        if rc == 0:
            ok("батарея — зелёная" + ("  [" + last_line(out) + "]" if last_line(out) else ""))
        else:
            bad("батарея — провал: " + tail(out))

    # ---------- итог ----------
    log()
    log("лог: " + str(LOG))
    log()
    log("=" * 60)
    log("ИТОГ КРУГА 54")
    if RED:
        log("КРАСНОЕ: " + str(len(RED)) + " — смотри строки !! выше и logs/k54_repair_*.log")
        for r in RED:
            log("  !! " + r)
    else:
        log("КРАСНОЕ: 0 — фундамент диалога стоит, батарея зелёная")
        log("ДАЛЬШЕ: пришли вывод фазы 2 (карту дома) — по ней круг 55")
        log("вживит номера и reply-to в живой Диалог и прогресс в историю")
    log("=" * 60)
    flush_log()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("!! СБОЙ КРУГА 54:")
        traceback.print_exc()
        try:
            flush_log()
            with open(LOG, "a", encoding="utf-8") as f:
                f.write("\n!! СБОЙ КРУГА 54:\n" + traceback.format_exc() + "\n")
        except Exception:
            pass
