# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 57 «ОПЕРАЦИЯ №1: ВЖИВЛЕНИЕ САМОСТРОЙКИ» (23.12.2026)

Что делает:
  Вживляет контур самостройки (фундамент круга 55) в живой дом.
  Три малых разреза, каждый со своей бронёй:

    1. core/selfbuild.py  — контур цикла: observe_house() + tick()
       (наблюдение -> отчёт/урок/дневник; лимиты, тихий час и стоп-слово
       уже живут там с круга 55 — tick() их честно слушается)
    2. core/drive.py one_tick  — тихий вызов selfbuild.tick():
       даже если самостройка сломается, дом не умирает (try/except)
    3. core/agent.py handle    — слух на «Стоп самостройка» /
       «Старт самостройка» (имя параметра читаю из настоящего кода,
       вслепую не подставляю)

  Якоря разрезов беру из ast на месте: точки вставки, отступы и имя
  параметра подстраиваются под настоящий дом. Первый цикл — ЩАДЯЩИЙ:
  наблюдение и отчёты, дом сам себя не правит. Внедрение включит
  слово Создателя (флаг «щадящий_режим» в data/selfbuild_state.json).

Фазы:
  1. база жива            — импорт библиотек, API самостройки на месте
  2. предоперационный     — якоря, маркеры, коллизии имён;
                            всё зелёное -> ОПЕРАЦИЯ РАЗРЕШЕНА
  3. броня                — бэкапы оперируемых файлов в data/patches/0001/
  4. операция             — разрезы; после каждого синтаксис-контроль,
                            сломался -> мгновенный возврат из бэкапа
  5. тесты                — 26 старых + новые тесты tick() + батарея
  6. автоОткат (Ф75)      — батарея покраснела -> возврат всего из бэкапа
  7. урок + ИТОГ

Запуск:
  python marfa_repair_11.py               (дом C:\\Marfa)
  python marfa_repair_11.py D:\\TestDom    (репетиция на копии дома)

Живые службы (панель, эфир, мозг) не трогаю: правки оживут после
следующего перезапуска дома. Повторный прогон безвреден: маркеры
не дают вживить дважды. Выход: rc=0 — всё зелёное, rc=1 — красное.
"""
import ast
import json
import os
import shutil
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
KRUG = "57"
DATA_PATCHES = "data/patches/0001"

GREEN = 0
RED = 0
_LOG = None
EDITED_NOW = []      # что реально правила в этом прогоне (для автоОтката)
ROLLED_BACK = False


# ---------------- консоль и лог ----------------

def open_log():
    global _LOG
    d = HOUSE / "logs"
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("k" + KRUG + "_repair_" + time.strftime("%Y%m%d_%H%M%S") + ".log")
    _LOG = open(p, "w", encoding="utf-8")
    return p


def say(s=""):
    print(s)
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


# ---------------- чтение и запись файлов дома ----------------

def read_src(rel, strict=True):
    """Читает файл дома: BOM и концы строк помнит, ничего не портит."""
    p = HOUSE / rel
    if not p.exists():
        return None
    raw = p.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text = raw.decode("utf-8-sig", errors="strict" if strict else "replace")
    except UnicodeDecodeError as e:
        return {"error": "не читается как utf-8: " + str(e)}
    crlf = "\r\n" in text
    norm = text.replace("\r\n", "\n")
    return {"bom": bom, "crlf": crlf, "norm": norm, "lines": norm.split("\n")}


def write_src(rel, lines, bom, crlf):
    eol = "\r\n" if crlf else "\n"
    data = eol.join(lines)
    raw = data.encode("utf-8-sig" if bom else "utf-8")
    (HOUSE / rel).write_bytes(raw)


def syntax_ok(norm):
    try:
        ast.parse(norm)
        return True, ""
    except SyntaxError as e:
        return False, str(e)


def find_defs(tree, name):
    """Все функции/методы с таким именем (def и async def)."""
    return [n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name == name]


def first_text_param(node):
    """Первый «текстовый» параметр: после self, если он есть."""
    args = list(getattr(node.args, "posonlyargs", [])) + list(node.args.args)
    names = [a.arg for a in args]
    if not names:
        return None
    if names[0] == "self":
        return names[1] if len(names) > 1 else None
    return names[0]


def plan_top_insert(node):
    """Куда вставлять блок в начало тела: после докстринга, если он есть."""
    body0 = node.body[0]
    if (isinstance(body0, ast.Expr) and isinstance(body0.value, ast.Constant)
            and isinstance(body0.value.value, str)):
        idx = body0.end_lineno
        after = "после докстринга (строка " + str(body0.end_lineno) + ")"
    else:
        idx = body0.lineno - 1
        after = "перед строкой " + str(body0.lineno)
    return idx, " " * body0.col_offset, after


def plan_end_insert(node):
    """Куда вставлять блок в конец тела: перед финальным return."""
    last = node.body[-1]
    if isinstance(last, ast.Return):
        idx = last.lineno - 1
        after = "перед return (строка " + str(last.lineno) + ")"
    else:
        idx = last.end_lineno
        after = "в конец тела (после строки " + str(last.end_lineno) + ")"
    return idx, " " * node.body[0].col_offset, after


def one_liner(node):
    """Тело функции в одну строку с def — туда не вживляюсь."""
    return node.body[0].lineno <= node.lineno


# ---------------- маркеры и вживляемые блоки ----------------

M_ENGINE = "# >>> самостройка: контур цикла (круг 57)"
M_TICK = "# >>> самостройка: тик (круг 57)"
M_WORD = "# >>> самостройка: стоп/старт-слово (круг 57)"

ENGINE_BLOCK = '''# >>> самостройка: контур цикла (круг 57)


def observe_house(data_dir=None):
    """Наблюдение: короткая сводка здоровья дома. Только чтение."""
    found = []
    try:
        found.append("core/: " + str(len(list((HOME / "core").glob("*.py")))) + " py")
    except Exception:
        pass
    try:
        found.append("tests/: " + str(len(list((HOME / "tests").glob("test_*.py")))) + " тестов")
    except Exception:
        pass
    try:
        h = HOME / "data" / "history.json"
        if h.exists():
            found.append("history.json: " + str(h.stat().st_size) + " байт")
    except Exception:
        pass
    found.append("открытых недугов: " + str(len(open_weak_spots(data_dir))))
    return found


def tick(data_dir=None, logs_dir=None, now=None):
    """Один цикл самостройки (вживлён кругом 57). Возвращает (статус, текст).

    Щадящий режим (по умолчанию): наблюдаю, пишу отчёт/урок/дневник,
    дом не правлю — внедрение ждёт слова Создателя (флаг
    «щадящий_режим»: false в data/selfbuild_state.json). Отказы
    (перерыв, тихий час) возвращаю тихо: тик дома зовёт часто,
    лог не спамлю.
    """
    now = now or datetime.now()
    ok, why = can_start(now, data_dir=data_dir)
    if not ok:
        return "отказ", why
    spot = claim_top_weak_spot(data_dir)
    if spot:
        goal = ("недуг №" + str(spot.get("id", "?")) + ": "
                + str(spot.get("слабое_место", "")))
    else:
        goal = "щадящее наблюдение дома"
    ok2, why2 = begin_cycle(goal, "data/weak_spots.json", now=now,
                            data_dir=data_dir, logs_dir=logs_dir)
    if not ok2:
        return "отказ", why2
    found = observe_house(data_dir)
    st = load_state(data_dir)
    gentle = st.get("щадящий_режим", True)
    if gentle:
        done = ["внедрение отложено: щадящий режим — жду слова Создателя"]
        worked = "наблюдение без вмешательства"
    else:
        done = ["полный контур (песочница + броня) приедет следующим кругом"]
        worked = "переход в рабочий режим"
    lesson = "самостройка: " + goal + " — " + worked
    if spot:
        lesson += "; недуг остаётся открытым до настоящего внедрения"
    rep = finish_cycle(goal, found, done, worked, lesson,
                       artifacts=[], data_dir=data_dir, logs_dir=logs_dir)
    return "цикл", rep
# <<< самостройка: контур цикла (круг 57)'''


def tick_block(ind):
    return [
        ind + M_TICK,
        ind + "try:",
        ind + "    from core import selfbuild",
        ind + "    selfbuild.tick()",
        ind + "except Exception:",
        ind + "    pass",
        ind + "# <<< самостройка: тик (круг 57)",
    ]


def word_block(ind, param):
    return [
        ind + M_WORD,
        ind + "try:",
        ind + "    from core import selfbuild as _sb",
        ind + "    if _sb.is_stop_command(" + param + "):",
        ind + "        _sb.set_stopped(True)",
        ind + "        _sb.diary_line(\"услышала «Стоп самостройка» — выключаю самостройку\")",
        ind + "    elif _sb.is_start_command(" + param + "):",
        ind + "        _sb.set_stopped(False)",
        ind + "        _sb.diary_line(\"услышала «Старт самостройка» — включаю самостройку\")",
        ind + "except Exception:",
        ind + "    pass",
        ind + "# <<< самостройка: стоп/старт-слово (круг 57)",
    ]


TESTS_FILE = "tests/test_selfbuild_tick.py"
TESTS_BLOCK = '''# -*- coding: utf-8 -*-
"""Тесты контура самостройки (круг 57): tick() и щадящий режим.

Без фикстур: временные дома через tempfile, время — явное (now=...),
чтобы лимиты, перерыв и тихий час проверялись честно и одинаково.
"""
import json
import tempfile
from datetime import datetime
from pathlib import Path

from core import selfbuild


def _tick(data, root, when):
    return selfbuild.tick(data_dir=data, logs_dir=root / "logs", now=when)


def test_tick_first_cycle_writes_artifacts():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        status, text = _tick(data, root, datetime(2026, 12, 24, 12, 0))
        assert status == "цикл", text
        reports = list((data / "reports").glob("selfbuild_*.json"))
        assert reports, "отчёт-артефакт не написан"
        rep = json.loads(reports[0].read_text(encoding="utf-8-sig"))
        assert rep["цель"] == "щадящее наблюдение дома"
        assert (root / "journal" / "lessons.json").exists(), "урок не написан"
        assert (root / "logs" / "selfbuild.jsonl").exists(), "лог не написан"
        assert list((data / "diary").glob("*.md")), "дневник не написан"


def test_tick_gentle_mode_defers_implant():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        _tick(data, root, datetime(2026, 12, 24, 12, 0))
        rep_file = list((data / "reports").glob("selfbuild_*.json"))[0]
        rep = json.loads(rep_file.read_text(encoding="utf-8-sig"))
        assert any("отложено" in str(x) for x in rep["что_сделала"]), rep["что_сделала"]


def test_tick_respects_cooldown():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        s1, _ = _tick(data, root, datetime(2026, 12, 24, 8, 0))
        s2, why2 = _tick(data, root, datetime(2026, 12, 24, 8, 5))
        assert s1 == "цикл"
        assert s2 == "отказ" and "перерыв" in why2, why2


def test_tick_daily_limit_three():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        times = [datetime(2026, 12, 24, 8, 0), datetime(2026, 12, 24, 10, 30),
                 datetime(2026, 12, 24, 13, 0), datetime(2026, 12, 24, 15, 30)]
        statuses = [_tick(data, root, t)[0] for t in times]
        assert statuses == ["цикл", "цикл", "цикл", "отказ"], statuses


def test_tick_quiet_hour():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        status, why = _tick(data, root, datetime(2026, 12, 24, 2, 0))
        assert status == "отказ" and "тихий час" in why, why


def test_tick_stop_word_silences():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        selfbuild.set_stopped(True, data_dir=data)
        status, why = _tick(data, root, datetime(2026, 12, 24, 12, 0))
        assert status == "отказ" and "стоп-слово" in why, why


def test_tick_takes_top_weak_spot():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir()
        selfbuild.add_weak_spot("шаткая ступень", "для проверки выбора",
                                priority=5, data_dir=data)
        status, text = _tick(data, root, datetime(2026, 12, 24, 12, 0))
        assert status == "цикл", text
        rep_file = list((data / "reports").glob("selfbuild_*.json"))[0]
        rep = json.loads(rep_file.read_text(encoding="utf-8-sig"))
        assert rep["цель"] == "недуг №1: шаткая ступень", rep["цель"]
'''


# ---------------- фазы ----------------

def phase1():
    info("фаза 1: база жива")
    sys.path.insert(0, str(HOUSE))
    for m in ("core.selfbuild", "core.tasks", "core.dialogue_ext"):
        try:
            __import__(m)
            ok("импорт " + m)
        except Exception as e:
            bad("импорт " + m + " — " + type(e).__name__ + ": " + str(e))
    api_need = ("can_start", "begin_cycle", "finish_cycle", "load_state",
                "claim_top_weak_spot", "open_weak_spots", "diary_line",
                "set_stopped", "is_stop_command", "is_start_command")
    try:
        import core.selfbuild as sb
        no = [n for n in api_need if not hasattr(sb, n)]
        if no:
            bad("API самостройки без " + ", ".join(no) + " — фундамент круга 55 жив?")
        else:
            ok("API самостройки: все " + str(len(api_need)) + " функций на месте")
    except Exception as e:
        bad("API самостройки не проверить — " + type(e).__name__ + ": " + str(e))
    tj = HOUSE / "data" / "tasks.json"
    if tj.exists():
        try:
            json.loads(tj.read_text(encoding="utf-8-sig"))
            ok("data/tasks.json читается")
        except Exception as e:
            bad("data/tasks.json — " + str(e))
    else:
        bad("data/tasks.json не найден")


def phase2():
    """Предоперационный контроль. Возвращает список планов разрезов."""
    info("фаза 2: предоперационный контроль (якоря, маркеры, коллизии)")
    plans = []
    already = 0

    # --- разрез 1: контур цикла в selfbuild.py ---
    src = read_src("core/selfbuild.py")
    if src is None:
        bad("core/selfbuild.py не найден — фундамент круга 55 пропал")
    elif "error" in src:
        bad("core/selfbuild.py — " + src["error"])
    else:
        good, err = syntax_ok(src["norm"])
        if not good:
            bad("core/selfbuild.py не парсится — " + err)
        elif M_ENGINE in src["norm"]:
            ok("контур цикла уже вживлён (маркер на месте) — не вставляю дважды")
            already += 1
        else:
            tree = ast.parse(src["norm"])
            names = {n.name for n in ast.walk(tree)
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            clash = names & {"tick", "observe_house"}
            has_dt = any(
                (isinstance(n, ast.Import)
                 and any(a.name == "datetime" for a in n.names))
                or (isinstance(n, ast.ImportFrom)
                    and (n.module or "") == "datetime")
                for n in ast.walk(tree))
            if clash:
                bad("в selfbuild.py уже есть " + ", ".join(sorted(clash))
                    + " — коллизия, не вживляю вслепую")
            elif not has_dt:
                bad("selfbuild.py не импортирует datetime — контур не соберу")
            else:
                ok("якорь: конец selfbuild.py (дописываю контур цикла)")
                plans.append({"rel": "core/selfbuild.py", "kind": "engine",
                              "src": src, "block": None})

    # --- разрез 2: тик в drive.one_tick ---
    src = read_src("core/drive.py")
    if src is None:
        bad("core/drive.py не найден")
    elif "error" in src:
        bad("core/drive.py — " + src["error"])
    else:
        good, err = syntax_ok(src["norm"])
        if not good:
            bad("core/drive.py не парсится — " + err)
        elif M_TICK in src["norm"]:
            ok("тик в drive.one_tick уже вживлён — не вставляю дважды")
            already += 1
        else:
            nodes = find_defs(ast.parse(src["norm"]), "one_tick")
            if not nodes:
                bad("core/drive.py :: one_tick не найдена — операцию с тиком отменяю")
            elif one_liner(nodes[0]):
                bad("drive.one_tick — тело в одну строку, туда не вживляюсь")
            else:
                idx, ind, after = plan_end_insert(nodes[0])
                ok("якорь: drive.one_tick, вставляю " + after)
                plans.append({"rel": "core/drive.py", "kind": "tick",
                              "src": src, "block": tick_block(ind), "idx": idx})

    # --- разрез 3: слух на стоп/старт-слово в agent.handle ---
    src = read_src("core/agent.py")
    if src is None:
        bad("core/agent.py не найден")
    elif "error" in src:
        bad("core/agent.py — " + src["error"])
    else:
        good, err = syntax_ok(src["norm"])
        if not good:
            bad("core/agent.py не парсится — " + err)
        elif M_WORD in src["norm"]:
            ok("стоп/старт-слово в agent.handle уже вживлено — не вставляю дважды")
            already += 1
        else:
            nodes = find_defs(ast.parse(src["norm"]), "handle")
            if not nodes:
                bad("core/agent.py :: handle не найдена — слух не вживляю")
            elif one_liner(nodes[0]):
                bad("agent.handle — тело в одну строку, туда не вживляюсь")
            else:
                param = first_text_param(nodes[0])
                if not param:
                    bad("agent.handle без текстового параметра — слух не вживляю")
                else:
                    idx, ind, after = plan_top_insert(nodes[0])
                    ok("якорь: agent.handle, вставляю " + after
                       + "; параметр текста: «" + param + "»")
                    plans.append({"rel": "core/agent.py", "kind": "word",
                                  "src": src, "block": word_block(ind, param),
                                  "idx": idx})

    if plans:
        say("--  ОПЕРАЦИЯ РАЗРЕШЕНА: разрезов — " + str(len(plans))
            + (", уже стоит — " + str(already) if already else ""))
    elif already == 3:
        say("--  ВСЁ УЖЕ СТОИТ: повторный прогон — проверяю только здоровье")
    else:
        bad("ОПЕРАЦИЯ ОТМЕНЕНА: живых якорей нет — дом не трогаю")
    return plans


def backup_rel(rel):
    """Бэкап файла в data/patches/0001/ (имя без папок, с датой)."""
    d = HOUSE / DATA_PATCHES
    d.mkdir(parents=True, exist_ok=True)
    flat = rel.replace("/", "__")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = d / (flat + ".до_операции_" + stamp)
    shutil.copy2(HOUSE / rel, dst)
    return dst


def phase3(plans):
    info("фаза 3: броня — бэкапы перед каждым разрезом")
    if not plans:
        say("    нечего бронировать: разрезов в этом прогоне нет")
        return
    manifest = {"круг": int(KRUG), "дата": time.strftime("%Y-%m-%d %H:%M:%S"),
                "файлы": []}
    for p in plans:
        dst = backup_rel(p["rel"])
        p["backup"] = dst
        manifest["файлы"].append({"файл": p["rel"], "бэкап": dst.name})
        ok("бэкап: " + p["rel"] + " -> " + DATA_PATCHES + "/" + dst.name)
    mp = HOUSE / DATA_PATCHES / "manifest.json"
    old = []
    if mp.exists():
        try:
            old = json.loads(mp.read_text(encoding="utf-8-sig"))
        except Exception:
            old = []
    if isinstance(old, list):
        old.append(manifest)
    else:
        old = [old, manifest]
    mp.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    ok("манифест брони: " + DATA_PATCHES + "/manifest.json")


def show_snippet(rel, block, cap=6):
    say("--  вживляю в " + rel + " (" + str(len(block)) + " строк), начало блока:")
    for line in block[:cap]:
        say("    " + line.strip())


def phase4(plans):
    info("фаза 4: операция (разрезы с синтаксис-контролем)")
    global EDITED_NOW
    if not plans:
        say("    разрезов нет — операция пропущена")
        return
    for p in plans:
        src = p["src"]
        lines = list(src["lines"])
        if p["kind"] == "engine":
            block = ENGINE_BLOCK.split("\n")
            while lines and lines[-1] == "":
                lines.pop()
            sep = ["", ""] if lines else []
            new_lines = lines + sep + block + [""]
            show_snippet(p["rel"], [ENGINE_BLOCK.split("\n")[0],
                                    "def observe_house(data_dir=None):",
                                    "def tick(data_dir=None, logs_dir=None, now=None):"])
        else:
            block = p["block"]
            idx = p["idx"]
            new_lines = lines[:idx] + block + lines[idx:]
            show_snippet(p["rel"], block)
        good, err = syntax_ok("\n".join(new_lines))
        if not good:
            bad(p["rel"] + " — после вставки не парсится (" + err
                + "); откат этого файла из бэкапа")
            shutil.copy2(p["backup"], HOUSE / p["rel"])
            continue
        write_src(p["rel"], new_lines, src["bom"], src["crlf"])
        EDITED_NOW.append(p)
        ok(p["rel"] + " — вживлено, синтаксис чист (BOM "
           + ("сохранён" if src["bom"] else "не было") + ", концы строк "
           + ("CRLF" if src["crlf"] else "LF") + ")")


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
        return None, last
    if "No module named pytest" in out:
        bad("pytest не найден — его ставил круг 53; проверь python/PATH")
        return None, last
    if rc == 0:
        ok(title.split(":")[0].strip() + " — " + last)
        return rc, last
    if "no tests ran" in out:
        bad(title.split(":")[0].strip() + " — тесты не нашла: " + last)
        return rc, last
    bad(title.split(":")[0].strip() + " — есть падения:")
    shown = 0
    for line in out.splitlines():
        if ("FAILED" in line or "ERROR" in line.upper()) and line.strip():
            say("    " + line.strip())
            shown += 1
            if shown >= fail_cap:
                say("    … далее в логе тестов")
                break
    return rc, last


def create_tests_file():
    p = HOUSE / TESTS_FILE
    src = read_src("core/selfbuild.py", strict=False)
    tick_alive = src is not None and "error" not in src and "def tick(" in src["norm"]
    if not tick_alive:
        say("    новые тесты не создаю: tick() не вживлён — проверять нечего")
        return
    if p.exists():
        ok(TESTS_FILE + " уже стоит — не трогаю")
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(TESTS_BLOCK, encoding="utf-8")
    good, err = syntax_ok(TESTS_BLOCK)
    n = len([l for l in TESTS_BLOCK.splitlines() if l.startswith("def test_")])
    if good:
        ok(TESTS_FILE + " — создан (" + str(n) + " тестов контура, без фикстур)")
    else:
        bad(TESTS_FILE + " — синтаксис: " + err)


def phase5():
    info("фаза 5: тесты — 26 старых + новые контура + батарея")
    create_tests_file()
    lib_rc, lib_last = _report_pytest(
        "тесты библиотек: самостройка (старые + новые)",
        ["tests/test_selfbuild.py", TESTS_FILE], 300, 8)
    say()
    bat_rc, bat_last = _report_pytest(
        "батарея — весь дом (pytest tests/)", ["tests"], 1200, 12)
    return lib_rc, lib_last, bat_rc, bat_last


def phase6(bat_rc, bat_last):
    global ROLLED_BACK
    info("фаза 6: автоОткат-контроль (Ф75)")
    if bat_rc is None:
        say("    батарея не дошла до конца — откат не запускаю, решай по выводу выше")
        return
    if bat_rc == 0:
        ok("батарея зелёная — откат не нужен")
        return
    if not EDITED_NOW:
        say("    в этом прогоне я ничего не правил — красное не от меня, откат не нужен")
        return
    bad("батарея покраснела после операции (" + str(bat_last)
        + ") — ВОЗВРАЩАЮ ВСЁ ИЗ БЭКАПА")
    for p in EDITED_NOW:
        shutil.copy2(p["backup"], HOUSE / p["rel"])
        say("    восстановлен: " + p["rel"])
    tp = HOUSE / TESTS_FILE
    if tp.exists():
        trash = HOUSE / "_trash" / (time.strftime("%Y-%m-%d") + "_k" + KRUG + "_откат")
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tp), str(trash / "test_selfbuild_tick.py"))
        say("    новые тесты ушли в _trash (tick() больше нет — тестам нечего проверять)")
    ROLLED_BACK = True
    rc2, last2 = _report_pytest("батарея после отката", ["tests"], 1200, 12)
    if rc2 == 0:
        ok("дом восстановлен, батарея снова зелёная")
    else:
        bad("после отката батарея всё ещё красная (" + str(last2)
            + ") — красное, похоже, старое, не от операции; пришли мне вывод")


def phase7(plans):
    info("фаза 7: урок и итог")
    lesson = None
    try:
        import core.selfbuild as sb
        if ROLLED_BACK:
            text = ("круг 57: автоОткат спас дом — батарея покраснела после "
                    "вживления; якоря и разрезы перепроверить, не давить")
        elif EDITED_NOW:
            text = ("круг 57: вживление с якорями ast (концы строк и BOM помню), "
                    "броня в data/patches/0001, первый цикл щадящий — "
                    "внедрение только после слова Создателя")
        elif plans:
            text = "круг 57: операция отменена — якоря не сошлись, вслепую не режу"
        else:
            text = "круг 57: всё уже стояло — проверила здоровье и ушла"
        sb.write_lesson("круг", text)
        lesson = text
        ok("урок записан в journal/lessons.json")
    except Exception as e:
        bad("урок не записан — " + type(e).__name__ + ": " + str(e))
    say()
    say("-- ИТОГ круга 57:")
    say("    зелёных строк: " + str(GREEN) + ", красных: " + str(RED))
    engine_src = read_src("core/selfbuild.py", strict=False)
    tick_alive = (engine_src is not None and "error" not in engine_src
                  and "def tick(" in engine_src["norm"])
    if ROLLED_BACK:
        say("    операция: ОТКАЧЕНО, дом как был (бэкапы в " + DATA_PATCHES + ")")
    elif EDITED_NOW:
        say("    операция: ВЖИВЛЕНО — " + str(len(EDITED_NOW)) + " файла(ов): "
            + ", ".join(p["rel"] for p in EDITED_NOW))
        if tick_alive:
            say("    самостройка оживает после перезапуска дома (start_marfa.py)")
            say("    первый цикл можно позвать руками, не дожидаясь перезапуска:")
            say("        python -c \"from core import selfbuild; print(selfbuild.tick())\"")
            say("    стоп-слово: «Стоп самостройка», включение: «Старт самостройка»")
            say("    первый цикл — щадящий (наблюдение, отчёт); полный контур —")
            say("    флаг «щадящий_режим»: false в data/selfbuild_state.json или словом мне")
        else:
            say("    контур цикла не вживлён (см. фазу 2) — тик будет тихим пустышком,")
            say("    дом не пострадает; причину устраним следующим кругом")
    elif plans:
        say("    операция: ОТМЕНЕНА (якоря не сошлись) — дом не тронут")
    else:
        say("    операция: уже стояло, новых разрезов не было")
    if lesson:
        say("    урок: " + lesson[:100] + ("…" if len(lesson) > 100 else ""))
    say("    следующий шаг: круг 58 — ТЗ «Живой диалог» (номера и ответ-на),")
    say("    если Создатель скажет — сниму щадящий режим и обучу контур песочнице")


def main():
    if not HOUSE.exists():
        print("!!  дом не найден: " + str(HOUSE))
        return 1
    log_path = open_log()
    say("МАРФА — ремонт круг 57 «Операция №1: вживление самостройки» (23.12.2026)")
    say("фазы: база -> контроль -> броня -> операция -> тесты -> автоОткат -> урок")
    say("дом: " + str(HOUSE))
    say("python: " + sys.executable)
    say("лог: logs/" + log_path.name)
    say("живые службы не трогаю; правки оживут после перезапуска дома")
    say()
    plans = []
    lib = bat = None
    lib_last = bat_last = "?"
    steps = (("база", phase1), ("контроль", phase2), ("броня", phase3),
             ("операция", phase4), ("тесты", phase5))
    for name, fn in steps:
        try:
            if name == "контроль":
                plans = fn()
            elif name in ("броня", "операция"):
                fn(plans)
            elif name == "тесты":
                lib, lib_last, bat, bat_last = fn()
            else:
                fn()
        except Exception as e:
            bad("фаза «" + name + "» — падение: " + type(e).__name__ + ": " + str(e))
        say()
    try:
        phase6(bat, bat_last)
    except Exception as e:
        bad("фаза «автоОткат» — падение: " + type(e).__name__ + ": " + str(e))
    say()
    try:
        phase7(plans)
    except Exception as e:
        bad("фаза «урок и итог» — падение: " + type(e).__name__ + ": " + str(e))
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
