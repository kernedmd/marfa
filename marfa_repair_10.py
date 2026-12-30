# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 56 «ОСМОТР ПЕРЕД ОПЕРАЦИЕЙ» (23.12.2026)

Зачем этот круг:
  Фундамент самостройки (круг 55) зелёный, карта дома снята. Но для операции
  (круг 57) нужны ТЕЛА функций: agent.handle, drive.one_tick и остальные цели.
  Вслепую дом не оперирую — сначала полный осмотр. Этот круг только ЧИТАЕТ дом.

Фазы:
  1. база жива         — импорт библиотек, data на месте
  2. осмотр тел        — BOM-карта, тела целей (консоль, укороченно),
                          API самостройки, структура данных; ПОЛНЫЕ тела
                          всех целей — в лог (медицинская карта дома)
  3. контракт круга 57 — все 16 целей операции на месте?
  4. тесты библиотек   — самостройка + диалог (pytest)
  5. батарея           — весь дом (pytest tests/)

Запуск:
  python marfa_repair_10.py               (дом C:\\Marfa)
  python marfa_repair_10.py D:\\TestDom    (осмотреть копию дома, не трогая живой)

Записи в дом нет, кроме своего лога logs/k56_repair_*.log (и обычного кэша
тестов, как в кругах 53-55). Выход: rc=0 — всё зелёное, rc=1 — есть красное.
"""
import ast
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOUSE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(r"C:\Marfa")

GREEN = 0
RED = 0
_LOG = None


# ---------------- консоль и лог ----------------

def open_log():
    global _LOG
    d = HOUSE / "logs"
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("k56_repair_" + time.strftime("%Y%m%d_%H%M%S") + ".log")
    _LOG = open(p, "w", encoding="utf-8")
    return p


def say(s=""):
    print(s)
    if _LOG is not None:
        _LOG.write(s + "\n")
        _LOG.flush()


def log_only(s=""):
    if _LOG is not None:
        _LOG.write(s + "\n")
        _LOG.flush()


def ok(t):
    global GREEN
    GREEN += 1
    say("OK  " + t)


def bad(t):
    global RED
    RED += 1
    say("!!  " + t)


def info(t):
    say("--  " + t)


def plural(n, one, few, many):
    n = abs(n) % 100
    if 11 <= n <= 14:
        return many
    d = n % 10
    if d == 1:
        return one
    if 2 <= d <= 4:
        return few
    return many


# ---------------- чтение и карта функций ----------------

_CACHE = {}


def _render_args(a):
    parts = []
    positional = list(getattr(a, "posonlyargs", [])) + list(a.args)
    ndef = len(a.defaults)
    for i, x in enumerate(positional):
        di = i - (len(positional) - ndef)
        if di >= 0:
            try:
                dv = ast.unparse(a.defaults[di])
            except Exception:
                dv = "..."
            parts.append(x.arg + "=" + dv)
        else:
            parts.append(x.arg)
    if a.vararg:
        parts.append("*" + a.vararg.arg)
    for x, d in zip(a.kwonlyargs, a.kw_defaults):
        if d is not None:
            try:
                dv = ast.unparse(d)
            except Exception:
                dv = "..."
            parts.append(x.arg + "=" + dv)
        else:
            parts.append(x.arg)
    if a.kwarg:
        parts.append("**" + a.kwarg.arg)
    return ", ".join(parts)


def load(rel):
    """Читает файл дома BOM-безопасно и строит карту функций. Только чтение."""
    if rel in _CACHE:
        return _CACHE[rel]
    res = {"ok": False}
    p = HOUSE / rel
    if p.exists():
        try:
            raw = p.read_bytes()
        except OSError as e:
            _CACHE[rel] = res
            return res
        res["ok"] = True
        res["bom"] = raw.startswith(b"\xef\xbb\xbf")
        src = raw.decode("utf-8-sig", errors="replace")
        res["lines"] = src.splitlines()
        try:
            tree = ast.parse(src)
            res["tree"] = tree
            fmap = {}

            def walk(node, prefix):
                for ch in ast.iter_child_nodes(node):
                    if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        start = min([d.lineno for d in ch.decorator_list] + [ch.lineno])
                        argc = (len(getattr(ch.args, "posonlyargs", []))
                                + len(ch.args.args) + len(ch.args.kwonlyargs))
                        sig = ("async " if isinstance(ch, ast.AsyncFunctionDef) else "") \
                            + "def " + prefix + ch.name + "(" + _render_args(ch.args) + ")"
                        fmap[prefix + ch.name] = (start, ch.end_lineno, sig, argc)
                    elif isinstance(ch, ast.ClassDef):
                        walk(ch, ch.name + ".")

            walk(tree, "")
            res["fmap"] = fmap
        except SyntaxError as e:
            res["tree"] = None
            res["fmap"] = {}
            res["err"] = str(e)
    _CACHE[rel] = res
    return res


def find_func(d, name):
    fmap = d.get("fmap") or {}
    if name in fmap:
        return name, fmap[name]
    for k in fmap:
        if k.endswith("." + name):
            return k, fmap[k]
    return None, None


# ---------------- вывод: тела, сигнатуры, константы ----------------

def dump_body(rel, name, cap):
    d = load(rel)
    if not d["ok"]:
        bad(rel + " :: " + name + " — файла нет или не читается")
        return
    if "err" in d:
        bad(rel + " :: " + name + " — файл не парсится: " + d["err"])
        return
    key, hit = find_func(d, name)
    if hit is None:
        bad(rel + " :: " + name + " — функция не найдена")
        return
    s, e, sig, argc = hit
    lines = d["lines"]
    n = e - s + 1
    say("--  " + rel + " :: " + sig + "    [строки " + str(s) + "-" + str(e) + ", " + str(n) + " строк]")
    for i in range(s, min(e, s + cap - 1) + 1):
        say(str(i) + ": " + lines[i - 1])
    if n > cap:
        say("    … ещё " + str(n - cap) + " "
            + plural(n - cap, "строка", "строки", "строк") + " — полностью в логе")


def dump_sigs(rel, cap=12):
    d = load(rel)
    if not d["ok"]:
        bad(rel + " — файла нет или не читается")
        return
    if "err" in d:
        bad(rel + " — не парсится: " + d["err"])
        return
    fmap = d["fmap"]
    say("--  " + rel + ": " + str(len(fmap)) + " "
        + plural(len(fmap), "функция", "функции", "функций") + "/методов, сигнатуры:")
    keys = sorted(fmap, key=lambda x: fmap[x][0])
    for i, k in enumerate(keys):
        if i >= cap:
            say("    … ещё " + str(len(fmap) - cap) + " — в логе")
            break
        s, e, sig, argc = fmap[k]
        say("    " + sig + "    [строка " + str(s) + "]")


def dump_consts(rel, cap=25):
    d = load(rel)
    if not d["ok"]:
        bad(rel + " — файла нет или не читается")
        return
    if "err" in d:
        bad(rel + " — не парсится: " + d["err"])
        return
    tree = d["tree"]
    said = 0
    say("--  " + rel + ": константы (верхний уровень):")
    for node in tree.body:
        if said >= cap:
            say("    … далее — в логе")
            break
        if isinstance(node, ast.Assign):
            tgt, val = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            tgt, val = node.target, node.value
        else:
            continue
        try:
            ast.literal_eval(val)
        except Exception:
            continue
        try:
            name = ast.unparse(tgt)
            value = ast.unparse(val)
        except Exception:
            continue
        if len(value) > 90:
            value = value[:87] + "..."
        say("    " + name + " = " + value)
        said += 1
    if said == 0:
        say("    (литеральных констант не нашла)")


LOG_FILES = [
    "core/agent.py", "core/drive.py", "core/tasks.py", "core/progress.py",
    "core/selfbuild.py", "core/dialogue_ext.py", "core/schedule.py",
    "core/creator_gate.py", "core/repeat_guard.py", "core/identity.py",
    "web/app.py", "evolution/lessons.py", "evolution/journal.py",
    "start_marfa.py", "marfa_status.py", "Doctor/marfa_selfheal.py",
]


def log_full(rel, cap=400):
    """Полное тело каждой функции файла — только в лог."""
    d = load(rel)
    log_only("")
    if not d["ok"]:
        log_only("===== " + rel + ": файла нет или не читается =====")
        return 0
    fmap = d.get("fmap") or {}
    log_only("===== " + rel + " — ПОЛНЫЕ ТЕЛА (" + str(len(fmap)) + " "
             + plural(len(fmap), "функция", "функции", "функций") + "/методов) =====")
    if "err" in d:
        log_only("!! не парсится: " + d["err"])
        return 0
    lines = d["lines"]
    for k in sorted(fmap, key=lambda x: fmap[x][0]):
        s, e, sig, argc = fmap[k]
        log_only("")
        log_only("----- " + rel + " :: " + sig + "  [строки " + str(s) + "-" + str(e) + "] -----")
        n = e - s + 1
        for i in range(s, min(e, s + cap - 1) + 1):
            log_only(str(i) + ": " + lines[i - 1])
        if n > cap:
            log_only("… ещё " + str(n - cap) + " "
                     + plural(n - cap, "строка", "строки", "строк"))
    tree = d.get("tree")
    if tree is not None:
        log_only("")
        log_only("----- " + rel + ": константы (полностью) -----")
        for node in tree.body:
            if isinstance(node, ast.Assign):
                tgt, val = node.targets[0], node.value
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                tgt, val = node.target, node.value
            else:
                continue
            try:
                ast.literal_eval(val)
            except Exception:
                continue
            try:
                log_only(ast.unparse(tgt) + " = " + ast.unparse(val))
            except Exception:
                pass
    return len(fmap)


def peek_json(rel, cap_entries=2, cap_keys=14, cap_val=70, list_key=None):
    p = HOUSE / rel
    if not p.exists():
        say("--  " + rel + ": нет файла")
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as e:
        bad(rel + " — не парсится: " + str(e))
        return
    entries = []
    if isinstance(data, list):
        say("--  " + rel + ": список, " + str(len(data)) + " "
            + plural(len(data), "запись", "записи", "записей") + "; первые "
            + str(min(cap_entries, len(data))) + ":")
        entries = data[:cap_entries]
    elif isinstance(data, dict):
        keys = list(data.keys())
        tail = " …" if len(keys) > 12 else ""
        say("--  " + rel + ": словарь, ключи: "
            + ", ".join(str(k) for k in keys[:12]) + tail)
        src = None
        if list_key and isinstance(data.get(list_key), list) and data[list_key]:
            src = list_key
        else:
            for k in keys:
                v = data.get(k)
                if isinstance(v, list) and v:
                    src = k
                    break
        if src is None:
            return
        say("    (список в ключе «" + str(src) + "»: " + str(len(data[src])) + " "
            + plural(len(data[src]), "запись", "записи", "записей")
            + "; первые " + str(cap_entries) + ":)")
        entries = data[src][:cap_entries]
    else:
        say("--  " + rel + ": " + type(data).__name__)
        return
    for ent in entries:
        if isinstance(ent, dict):
            for k, v in list(ent.items())[:cap_keys]:
                sv = str(v).replace("\r", " ").replace("\n", " ")
                if len(sv) > cap_val:
                    sv = sv[:cap_val - 1] + "…"
                say("    " + str(k) + " = " + sv)
            say("    ───")
        else:
            say("    " + str(ent)[:cap_val])


# ---------------- фазы ----------------

def phase1():
    info("фаза 1: база жива")
    sys.path.insert(0, str(HOUSE))
    for m in ("core.tasks", "core.config", "core.dialogue_ext",
              "core.progress", "core.selfbuild"):
        try:
            __import__(m)
            ok("импорт " + m)
        except Exception as e:
            bad("импорт " + m + " — " + type(e).__name__ + ": " + str(e))
    tj = HOUSE / "data" / "tasks.json"
    if tj.exists():
        try:
            json.loads(tj.read_text(encoding="utf-8-sig"))
            ok("data/tasks.json читается")
        except Exception as e:
            bad("data/tasks.json — " + str(e))
    else:
        bad("data/tasks.json не найден")
    dat = HOUSE / "data"
    if dat.exists():
        names = sorted(p.name for p in dat.glob("*.json"))
        tail = " (+" + str(len(names) - 20) + " ещё)" if len(names) > 20 else ""
        info("data/*.json: " + ", ".join(names[:20]) + tail)
    else:
        bad("папки data/ нет")


BODIES = [
    ("core/agent.py", "handle", 50),
    ("core/agent.py", "_dispatch", 50),
    ("core/drive.py", "one_tick", 30),
    ("core/drive.py", "serve", 30),
    ("core/tasks.py", "start", 20),
    ("core/tasks.py", "step_done", 20),
    ("core/tasks.py", "finish", 20),
]


def phase2():
    info("фаза 2: осмотр тел (цели круга 57; дом только читаю)")
    say()
    say("    BOM-карта файлов будущей операции:")
    for rel in ("core/agent.py", "core/drive.py", "core/tasks.py", "core/progress.py"):
        d = load(rel)
        if not d["ok"]:
            bad(rel + " — файла нет или не читается")
        else:
            mark = "ЕСТЬ — круг 57 сохранит его" if d["bom"] else "нет"
            say("    " + rel + ": BOM " + mark)
    say()
    for rel, name, cap in BODIES:
        dump_body(rel, name, cap)
        say()
    info("API самостройки (круг 55) — как её звать из круга 57:")
    dump_consts("core/selfbuild.py", cap=15)
    dump_sigs("core/selfbuild.py", cap=30)
    say()
    dump_sigs("core/dialogue_ext.py", cap=12)
    dump_sigs("core/progress.py", cap=8)
    dump_sigs("web/app.py", cap=12)
    say()
    dump_consts("core/config.py", cap=25)
    say()
    info("данные дома (структура; значения укорочены до 70 знаков):")
    peek_json("data/history.json")
    peek_json("data/tasks.json", cap_entries=1)
    peek_json("journal/lessons.json", cap_entries=1, list_key="lessons")
    if not (HOUSE / "data" / "history.json").exists():
        dat = HOUSE / "data"
        if dat.exists():
            cand = [p.name for p in dat.glob("*.json")
                    if re.search(r"истор|диалог|dialog|message|chat|сообщ", p.name, re.I)]
            for nm in cand[:2]:
                peek_json("data/" + nm)
    say()
    info("полная медицинская карта — в лог (все тела, все константы):")
    total = 0
    for rel in LOG_FILES:
        d = load(rel)
        if d["ok"] and "err" not in d:
            total += log_full(rel)
            say("—  " + rel + ": " + str(len(d["fmap"])) + " "
                + plural(len(d["fmap"]), "функция", "функции", "функций")
                + " — полные тела в логе")
        elif d["ok"]:
            say("—  " + rel + ": НЕ ПАРСИТСЯ (" + d["err"] + ") — в логе отметка")
            log_full(rel)
        else:
            say("—  " + rel + ": нет файла")
            log_full(rel)
    ok("осмотр: " + str(total) + " "
       + plural(total, "полное тело", "полных тела", "полных тел")
       + " в логе; главное — выше в консоли")


TARGETS = [
    ("core/agent.py", "handle", "живой поток сообщений — сюда стоп-слово и номера диалога"),
    ("core/agent.py", "_dispatch", "маршрут сообщений — контекст и задачи"),
    ("core/drive.py", "one_tick", "тик дома — сюда вживлю тик самостройки"),
    ("core/drive.py", "serve", "главный цикл дома"),
    ("core/tasks.py", "start", "задачи: старт — привязка к сообщениям"),
    ("core/tasks.py", "step_done", "задачи: шаг готов"),
    ("core/tasks.py", "finish", "задачи: финиш — уроки и отчёты"),
    ("core/progress.py", "subscribe", "прогресс: подписка — мост в историю"),
    ("core/progress.py", "begin", "прогресс: начало"),
    ("core/progress.py", "stage", "прогресс: этап"),
    ("core/progress.py", "finish", "прогресс: финиш"),
    ("core/creator_gate.py", "check", "врата Создателя (красная зона)"),
    ("core/repeat_guard.py", "check_repeat", "страж повторов"),
    ("core/schedule.py", "default_jobs", "расписание — каденция самостройки"),
    ("core/schedule.py", "tick", "тик расписания"),
    ("core/identity.py", "manifest_slim", "манифест личности — контекст диалога"),
]


def phase3():
    info("фаза 3: контракт круга 57 — все цели операции на месте?")
    n = 0
    for rel, name, why in TARGETS:
        d = load(rel)
        if not d["ok"]:
            bad(rel + " :: " + name + " — файла нет (" + why + ")")
            continue
        if "err" in d:
            bad(rel + " :: " + name + " — не парсится")
            continue
        key, hit = find_func(d, name)
        if hit is None:
            bad(rel + " :: " + name + " — не найдена (" + why + ")")
            continue
        s, e, sig, argc = hit
        ok(rel + " :: " + key + " (" + str(argc) + " арг) — " + why)
        n += 1
    if n == len(TARGETS):
        say("--  контракт: " + str(n) + "/" + str(len(TARGETS))
            + " целей на месте — операция круга 57 РАЗРЕШЕНА")
    else:
        bad("контракт: только " + str(n) + "/" + str(len(TARGETS))
            + " — план круга 57 поправлю по карте")


def _pytest(args, timeout_s):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=line"] + args,
                           cwd=str(HOUSE), capture_output=True, encoding="utf-8",
                           errors="replace", env=env, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return None, "", "не уложилась в " + str(timeout_s // 60) + " минут"
    except Exception as e:
        return None, "", type(e).__name__ + ": " + str(e)
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    last = ""
    for line in reversed(out.splitlines()):
        if line.strip():
            last = line.strip()
            break
    return r.returncode, out, last


def _report_pytest(title, args, timeout_s, fail_cap):
    info(title)
    rc, out, last = _pytest(args, timeout_s)
    if rc is None:
        bad(title.split(":")[0].strip() + " — " + last)
        return "?"
    if "No module named pytest" in out:
        bad("pytest не найден — его ставил круг 53; проверь python/PATH")
        return "?"
    if rc == 0:
        ok(title.split(":")[0].strip() + " — " + last)
        return last
    if "no tests ran" in out:
        bad(title.split(":")[0].strip() + " — тесты не нашла: " + last)
        return last
    bad(title.split(":")[0].strip() + " — есть падения:")
    shown = 0
    for line in out.splitlines():
        if ("FAILED" in line or "ERROR" in line.upper()) and line.strip():
            say("    " + line.strip())
            shown += 1
            if shown >= fail_cap:
                say("    … далее в логе тестов")
                break
    return last


def phase4():
    return _report_pytest("фаза 4: тесты библиотек (самостройка + диалог) — pytest",
                          ["tests/test_selfbuild.py", "tests/test_dialogue_ext.py"],
                          300, 8)


def phase5():
    return _report_pytest("фаза 5: батарея — весь дом (pytest tests/)",
                          ["tests"], 1200, 12)


def summary(log_path, lib, bat):
    say("-- ИТОГ круга 56:")
    say("    зелёных строк: " + str(GREEN) + ", красных: " + str(RED))
    say("    тесты библиотек: " + str(lib))
    say("    батарея: " + str(bat))
    say("    полная карта тел: logs/" + log_path.name)
    say("    следующий шаг: Создатель присылает мне вывод фаз 2-3,")
    say("    я собираю круг 57 «Операция №1» — вживление самостройки")


def main():
    if not HOUSE.exists():
        print("!!  дом не найден: " + str(HOUSE))
        return 1
    log_path = open_log()
    say("МАРФА — ремонт круг 56 «Осмотр перед операцией» (23.12.2026)")
    say("фазы: база -> осмотр тел -> контракт круга 57 -> тесты библиотек -> батарея")
    say("дом: " + str(HOUSE))
    say("python: " + sys.executable)
    say("лог: logs/" + log_path.name)
    say("круг только читает дом (запись — мой лог и обычный кэш тестов)")
    say()
    res = {}
    for name, fn in (("база", phase1), ("осмотр", phase2), ("контракт", phase3),
                     ("тесты библиотек", phase4), ("батарея", phase5)):
        try:
            res[name] = fn()
        except Exception as e:
            bad("фаза «" + name + "» — падение: " + type(e).__name__ + ": " + str(e))
            res[name] = "падение"
        say()
    summary(log_path, res.get("тесты библиотек", "?"), res.get("батарея", "?"))
    return 1 if RED else 0


if __name__ == "__main__":
    _rc = 1
    try:
        _rc = main()
    except Exception as _e:
        bad("круг упал целиком: " + type(_e).__name__ + ": " + str(_e))
        _rc = 1
    finally:
        if _LOG is not None:
            _LOG.close()
    sys.exit(_rc)
