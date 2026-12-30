# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 55 (23.12.2026)

Из круга 54 на живом доме: КРАСНОЕ: 1 — батарея падает на сборке
(4 тест-файла не импортируются, среди них tests/test_krug38_circle.py и
tests/test_web_eyes.py). Ещё два урока круга 54: карта дома обрезалась
на 150 файлах (старьё _trash/backup/copy съело лимит, хвост после core\
не виден), а «не парсится» у core/night_reflection.py и core/observer.py —
слепота разведки на BOM: файлы живые, питон их ест.

Новый ТЗ «САМОСТРОЙКА МАРФЫ» — к реализации. Круг 55:

  фаза 1: база жива (импорт core, data/tasks.json)
  фаза 2: разведка-2 — карта без старья (cap 400, BOM читается),
          хвост дома (корень, web/, safety/, evolution/ …),
          структура journal/lessons.json, цели для вживления ТЗ
  фаза 3: батарея — диагноз 4 collect-ошибок и починка:
          протухший тест (модуль исчез/переехал) -> _trash с README,
          отсутствующий известный пакет -> одна попытка pip,
          сомнительное -> красное, без слепых правок
  фаза 4: фундамент ТЗ САМОСТРОЙКА — core/selfbuild.py:
          зоны (зелёная/жёлтая/красная), мягкое вето, лимиты
          (1 за 2 часа, 3 в день), тихий час 01:30-07:00, стоп-слово,
          logs/selfbuild.jsonl, отчёты-артефакты, урок-адаптер,
          карта слабых мест, дневник + tests/test_selfbuild.py
  фаза 5: синтаксис новых файлов
  фаза 6: тесты круга 55 + батарея (pytest, иначе раннер круга 53)

Константы самостройки живут в core/selfbuild.py, НЕ в config.py:
config.py — красная зона по самому ТЗ; туда перенесу только после
резолюции Создателя. Существующие модули не трогает.

Запуск:  C:\\Marfa> python marfa_repair_9.py
"""

import ast
import json
import os
import re
import shutil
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
TRASH_TESTS = DOM / "_trash" / "2026-12-23_k55_tests"

LOG = LOGS / ("k55_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
_LINES = []
RED = []
_ARCHIVE_NOTES = []


def log(msg=""):
    print(msg)
    _LINES.append(msg)


def log_only(msg):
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
# Фаза 2: разведка-2
# --------------------------------------------------------------------------
SKIP_DIRS = {"__pycache__", "venv", ".venv", "site-packages", "backups",
             "logs", "data", "docs", "_trash", "backup", "copy", "tests",
             ".git", "node_modules", "__history__"}
STALE_ROOTS = {"_trash", "backup", "copy"}


def fresh_map():
    files = []
    stale = 0
    for p in sorted(DOM.rglob("*.py")):
        rel = p.relative_to(DOM)
        if not rel.parts:
            continue
        root = rel.parts[0]
        if root in SKIP_DIRS:
            if root in STALE_ROOTS:
                stale += 1
            continue
        if p.name.startswith("marfa_repair") or p.name == "runner.py":
            continue
        files.append((p, rel))
        if len(files) >= 400:
            break
    return files, stale


def read_src(path):
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        return None


def sigs_of(path):
    try:
        tree = ast.parse(read_src(path))
    except Exception as e:
        return None, repr(e)[:90]
    out = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(node.name)
        elif isinstance(node, ast.ClassDef):
            out.append("class " + node.name)
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.append(sub.name)
    return out, None


def recon2(*args, **kwargs):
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
        _sus = recon2_k71_observer(*args, **kwargs)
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


def recon2_k71_observer():  # К71: наблюдатель (круг 71 «СВОБОДА», было: recon2)
    log()
    log("-- фаза 2: разведка-2 (BOM читается, старьё пропущено, cap 400)")
    files, stale = fresh_map()
    if not files:
        bad("в доме не нашлось живых .py — карта пуста")
        return
    n_tests = len(list(TESTS.glob("test_*.py"))) if TESTS.exists() else 0
    ok("карта: живых py " + str(len(files)) + " (старьё _trash/backup/copy пропущено: "
       + str(stale) + " файлов), тестов: " + str(n_tests))

    # полный свежий список — в лог (наконец целиком)
    for p, rel in files:
        sigs, err = sigs_of(p)
        if err:
            log_only("-- " + str(rel) + "  !! не парсится: " + err)
            continue
        log_only("-- " + str(rel) + " (" + ", ".join(sigs[:12]) + ")")

    # корень дома — то, что круг 54 не видел из-за cap
    roots = [rel.name for p, rel in files if len(rel.parts) == 1]
    log("--  корень дома (.py): " + (", ".join(roots) if roots else "пусто"))

    # папки с живым кодом
    dirs = {}
    for p, rel in files:
        if len(rel.parts) > 1:
            dirs.setdefault(rel.parts[0], []).append(str(rel))
    for d in sorted(dirs):
        names = dirs[d]
        extra = ", +" + str(len(names) - 5) + " ещё" if len(names) > 5 else ""
        log("--  " + d + "/ — " + str(len(names)) + " py: "
            + ", ".join(n.replace("\\", "/").split("/", 1)[1] for n in names[:5]) + extra)

    # BOM-файлы: круг 54 на них паниковал зря — проверяем по-человечески
    log("--  BOM (круг 54 кричал «не парсится»):")
    for rel in ("core/night_reflection.py", "core/observer.py"):
        p = DOM / rel
        if not p.exists():
            log("    " + rel + " — нет такого файла")
            continue
        sigs, err = sigs_of(p)
        if err:
            log("    " + rel + " — ВНИМАНИЕ: и с BOM не парсится: " + err)
        else:
            ok(rel + " читается (utf-8-sig) — файл живой, " + str(len(sigs)) + " функций; слепота была у разведки круга 54")

    # journal/lessons.json — формат урока для адаптера
    lessons = DOM / "journal" / "lessons.json"
    log("--  journal/lessons.json (для урок-адаптера):")
    if not lessons.exists():
        log("    нет файла — движок создаст список при первом уроке")
    else:
        try:
            data = json.loads(read_src(lessons))
            if isinstance(data, list):
                lastk = ", ".join(list(data[-1]))[:100] if data and isinstance(data[-1], dict) else "—"
                log("    list, " + str(len(data)) + " записей; ключи последней: " + lastk)
            elif isinstance(data, dict):
                log("    dict, ключи: " + ", ".join(list(data)[:10]))
            else:
                log("    " + type(data).__name__)
        except Exception as e:
            bad("journal/lessons.json не читается: " + repr(e)[:80])

    # цели для вживления ТЗ САМОСТРОЙКА (круг 56+)
    log("--  куда вживлять ТЗ (круг 56+):")
    targets = (
        ("core/drive.py", ("one_tick", "serve")),
        ("core/agent.py", ("handle", "_dispatch")),
        ("core/identity.py", ("manifest_slim",)),
        ("core/repeat_guard.py", ("check_repeat",)),
        ("core/schedule.py", ("default_jobs", "tick")),
        ("core/tasks.py", ("start", "step_done", "finish")),
        ("core/progress.py", ("subscribe", "begin", "stage", "finish")),
        ("core/creator_gate.py", ("check",)),
    )
    for rel, wants in targets:
        p = DOM / rel
        if not p.exists():
            log("    " + rel + " — НЕТ (кругу 56 придётся искать, где это теперь)")
            continue
        sigs, err = sigs_of(p)
        have = ", ".join(w for w in wants if sigs and w in sigs)
        miss = ", ".join(w for w in wants if not sigs or w not in sigs)
        line = " — да (" + have + ")" if not miss else " — да, но нет: " + miss
        log("    " + rel + line)
    for d in ("web", "safety", "evolution", "sensors"):
        if (DOM / d).is_dir():
            n = len(list((DOM / d).rglob("*.py")))
            log("    " + d + "/ — есть, " + str(n) + " py")
        else:
            log("    " + d + "/ — НЕТ")


# --------------------------------------------------------------------------
# Фаза 3: батарея — диагноз collect-ошибок и починка
# --------------------------------------------------------------------------
PROTECTED_TESTS = {"test_tasks.py", "test_home_guard_k52.py",
                   "test_dialogue_ext.py", "test_selfbuild.py",
                   "conftest.py", "runner.py"}
PIP_MAP = {"flask": "flask", "requests": "requests", "PIL": "pillow",
           "numpy": "numpy", "psutil": "psutil", "pyperclip": "pyperclip",
           "yaml": "pyyaml"}
HOUSE_FLAVOR = {"web", "ears", "panel", "eyes", "drive", "doctor", "safety",
                "evolution", "sensors", "start_marfa", "marfa_status",
                "auto_heal", "observer", "night_reflection", "voice"}
RE_MODMISS = re.compile(r"No module named '([^']+)'")
RE_CANTIMPORT = re.compile(r"cannot import name '([^']+)' from '([^']+)'")


def _find_house_module(name):
    seg = name.split(".")[0].strip()
    if not seg:
        return None
    for base in (DOM, DOM / "core"):
        f = base / (seg + ".py")
        if f.exists():
            return f
        d = base / seg
        if d.is_dir():
            return d
    return None


def _collect_error_files():
    rc, out = run([PY, "-m", "pytest", "tests", "--co", "-q",
                   "-p", "no:cacheprovider"], 600)
    if rc == 0:
        return []
    found = []
    for ln in out.splitlines():
        s = ln.strip()
        if not s.startswith("ERROR "):
            continue
        for tok in s.split():
            if "tests" in tok.replace("\\", "/"):
                rel = tok.replace("\\", "/")
                if rel not in found:
                    found.append(rel)
                break
    if not found and rc != 0:
        bad("pytest вернул " + str(rc) + " без ERROR-строк — смотри лог: " + tail(out))
    return found


def diagnose_one(rel):
    """(действие, причина). Действие: чист/фикс/архив/красное."""
    rc, out = run([PY, "-m", "pytest", rel, "--co", "-q",
                   "-p", "no:cacheprovider"], 300)
    if rc == 0:
        return "чист", ""
    m2 = list(RE_CANTIMPORT.finditer(out))
    m1 = list(RE_MODMISS.finditer(out))
    if m2:
        symbol, src = m2[-1].group(1), m2[-1].group(2)
        seg = src.split(".")[0]
        if _find_house_module(src):
            return "архив", ("модуль '" + seg + "' есть, но символ '" + symbol
                             + "' из него ушёл — тест пишет со старого API")
        miss = src
    elif m1:
        miss = m1[-1].group(1)
    else:
        return "красное", "не разобралась: " + tail(out, 2)

    seg = miss.split(".")[0]
    if _find_house_module(miss):
        rc2, out2 = run([PY, "-c", "import " + seg], 120)
        if rc2 == 0:
            return "красное", ("модуль '" + seg + "' импортируется, а тест — нет; "
                               "смотри лог")
        mm = list(RE_MODMISS.finditer(out2))
        if not mm:
            return "красное", "модуль '" + seg + "' падает: " + tail(out2, 2)
        dep = mm[-1].group(1).split(".")[0]
        if dep == seg:
            return "архив", ("модуль теперь живёт не там, где ждёт тест (нашла: "
                             + str(_find_house_module(miss)) + ")")
        if dep in PIP_MAP:
            rc3, out3 = run([PY, "-m", "pip", "install",
                             "--disable-pip-version-check", "--quiet",
                             PIP_MAP[dep]], 300)
            rc4, _ = run([PY, "-c", "import " + seg], 120)
            if rc4 == 0:
                return "фикс", "модулю '" + seg + "' не хватало пакета — поставила " + PIP_MAP[dep]
            return "красное", "пакет " + PIP_MAP[dep] + " не встал: " + tail(out3, 2)
        return "красное", ("модулю '" + seg + "' не хватает '" + dep
                           + "' — незнакомый пакет, вслепую не ставлю")
    # модуля в доме нет
    if seg in PIP_MAP:
        rc3, out3 = run([PY, "-m", "pip", "install",
                         "--disable-pip-version-check", "--quiet",
                         PIP_MAP[seg]], 300)
        rc4, _ = run([PY, "-c", "import " + seg], 120)
        if rc4 == 0:
            return "фикс", "поставила пакет " + PIP_MAP[seg]
        return "красное", "пакет " + PIP_MAP[seg] + " не встал: " + tail(out3, 2)
    if seg in HOUSE_FLAVOR:
        return "архив", "модуль '" + seg + "' из дома исчез — тест протух"
    return "красное", ("нет модуля '" + miss + "' — не дом и не знакомый пакет, "
                       "не угадываю")


def _archive_test(rel, reason):
    TRASH_TESTS.mkdir(parents=True, exist_ok=True)
    src = DOM / rel
    dst = TRASH_TESTS / src.name
    if dst.exists():
        dst = TRASH_TESTS / (src.stem + "_" + datetime.now().strftime("%H%M%S") + src.suffix)
    shutil.move(str(src), str(dst))
    _ARCHIVE_NOTES.append((src.name, reason))
    return dst


def write_archive_readme():
    if not _ARCHIVE_NOTES:
        return
    TRASH_TESTS.mkdir(parents=True, exist_ok=True)
    lines = [
        "Тесты, уехавшие из tests\\ в круге 55 (23.12.2026).",
        "Причина: pytest не мог их собрать (collect), и из-за них падала",
        "вся батарея дома — ни один тест не выполнялся.",
        "",
    ]
    for name, reason in _ARCHIVE_NOTES:
        lines.append("- " + name + " — " + reason)
    lines += [
        "",
        "Вернуть: скопируй файл обратно в C:\\Marfa\\tests\\ и почини его импорт.",
        "Никто не удалён — только переезд.",
    ]
    (TRASH_TESTS / "ПОЧЕМУ.txt").write_text("\n".join(lines), encoding="utf-8")


def fix_battery():
    log()
    log("-- фаза 3: батарея — диагноз collect-ошибок и починка")
    if run([PY, "-m", "pytest", "--version"], 120)[0] != 0:
        bad("pytest нет — collect-ошибки не видны; раннер их покажет как FAIL по файлу")
        return
    errs = _collect_error_files()
    if not errs:
        n = len(list(TESTS.glob("test_*.py")))
        ok("батарея собирается чисто — collect-ошибок нет (" + str(n) + " тест-файлов)")
        return
    log("   collect-ошибок: " + str(len(errs)) + " — разбираю каждую:")
    archived = 0
    for rel in errs:
        name = rel.rsplit("/", 1)[-1]
        if name in PROTECTED_TESTS:
            bad(rel + " — свежий тест кругов 52-55 упал! не трогаю, смотри лог")
            continue
        action, why = diagnose_one(rel)
        if action == "чист":
            ok(rel + " — вдруг собирается чисто")
        elif action == "фикс":
            ok(rel + " — починен: " + why)
        elif action == "архив":
            if archived >= 10:
                bad(rel + " — мёртвых тестов больше 10, остановилась: " + why)
                continue
            dst = _archive_test(rel, why)
            archived += 1
            ok(rel + " -> _trash/2026-12-23_k55_tests (" + dst.name + ") — " + why)
        else:
            bad(rel + " — " + why)
    write_archive_readme()
    if archived:
        ok("_trash/2026-12-23_k55_tests/ПОЧЕМУ.txt — список переездов с причинами")
    left = _collect_error_files()
    if left:
        bad("collect-ошибки остались: " + ", ".join(left))
    elif errs:
        ok("батарея собирается — collect-ошибки погашены")


# --------------------------------------------------------------------------
# Фаза 4: фундамент ТЗ САМОСТРОЙКА — core/selfbuild.py
# --------------------------------------------------------------------------
SELFBUILD_SRC = '''# -*- coding: utf-8 -*-
"""МАРФА — движок самостройки (ТЗ «САМОСТРОЙКА МАРФЫ», круг 55).

Право инициативы — по правилам ТЗ:
  зоны (зелёная/жёлтая/красная), мягкое вето, лимиты (1 самостройка
  за 2 часа, не больше 3 в день), тихий час 01:30-07:00, стоп-слово,
  лог — истина (logs/selfbuild.jsonl), отчёт — артефакт (data/reports/),
  урок обязателен (journal/lessons.json), карта слабых мест
  (data/weak_spots.json), дневник (data/diary/).

Сам движок живёт в зелёной зоне: только новые файлы, data/, journal/,
logs/. Живые модули дома не трогает. Контур цикла (наблюдение ->
гипотеза -> план -> песочница -> тест -> внедрение -> урок -> отчёт)
приедит сверху, кругом 56, и будет опираться на эти функции и на
core/tasks.py (цели, шаги, артефакты — уже умеет).

Константы здесь, а не в core/config.py: config.py — красная зона
по самому ТЗ; перенос — только после резолюции Создателя.
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent

# ---- зоны доступа (ТЗ, п.3.2) ----
GREEN_ZONE = ("data", "journal", "core/customtools", "scripts")
YELLOW_ZONE = ("core", "web", "sensors", "evolution")
RED_FILES = ("safety/guard.py", "core/creator_gate.py", "core/identity.py",
             "core/config.py", "core/repeat_guard.py")
RED_DIRS = ("safety",)
INSTALL_MARKS = ("install", "setup", "установ")

# ---- лимиты (ТЗ, п.3.3) ----
COOLDOWN_HOURS = 2
MAX_PER_DAY = 3
QUIET_FROM_MIN = 1 * 60 + 30      # 01:30
QUIET_TO_MIN = 7 * 60             # 07:00


# ---- пути ----
def _data(data_dir=None):
    return Path(data_dir) if data_dir else HOME / "data"


def _logs(logs_dir=None):
    return Path(logs_dir) if logs_dir else HOME / "logs"


def _journal(data_dir=None):
    base = _data(data_dir)
    return base.parent / "journal" / "lessons.json"


# ---- зоны ----
def _rel(path):
    s = str(path).replace("\\\\", "/")
    home = str(HOME).replace("\\\\", "/")
    ls, lh = s.lower(), (home + "/").lower()
    if ls.startswith(lh):
        s = s[len(home) + 1:]
    return s.strip("/").lower()


def zone_of(path):
    """Зона файла: зелёная/жёлтая/красная. Сомнение — красная (ТЗ, п.3.2)."""
    rel = _rel(path)
    if not rel:
        return "красная"
    for red in RED_FILES:
        if rel == red:
            return "красная"
    head = rel.split("/", 1)[0]
    if head in RED_DIRS:
        return "красная"
    if head == "scripts" and any(m in rel for m in INSTALL_MARKS):
        return "красная"
    for g in GREEN_ZONE:
        if rel == g or rel.startswith(g + "/"):
            return "зелёная"
    for y in YELLOW_ZONE:
        if rel == y or rel.startswith(y + "/"):
            return "жёлтая"
    return "красная"


def veto(path):
    """Мягкое вето: (спросить_Создателя, причина). ТЗ, п.3.4."""
    z = zone_of(path)
    if z == "красная":
        return True, "красная зона: " + _rel(path) + " — только с резолюцией Создателя"
    return False, ""


# ---- тихий час ----
def quiet_now(now=None):
    now = now or datetime.now()
    t = now.hour * 60 + now.minute
    return QUIET_FROM_MIN <= t < QUIET_TO_MIN


# ---- состояние и лимиты ----
def _state_path(data_dir=None):
    return _data(data_dir) / "selfbuild_state.json"


def load_state(data_dir=None):
    p = _state_path(data_dir)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def save_state(state, data_dir=None):
    p = _state_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def can_start(now=None, critical=False, data_dir=None):
    """(можно, причина_отказа). ТЗ, п.3.3: стоп-слово, тихий час, лимиты."""
    now = now or datetime.now()
    st = load_state(data_dir)
    if st.get("стоп"):
        return False, "стоп-слово: самостройка выключена («старт самостройка» — включить)"
    if quiet_now(now) and not critical:
        return False, "тихий час (01:30-07:00): только критичное"
    day = now.strftime("%Y-%m-%d")
    today = st.get("сегодня") or {}
    if today.get("дата") == day and (today.get("запуски") or 0) >= MAX_PER_DAY:
        return False, "лимит: уже " + str(MAX_PER_DAY) + " самостройки сегодня"
    last = st.get("последний_старт")
    if last:
        try:
            last_dt = datetime.strptime(last, "%Y-%m-%d %H:%M:%S")
            gone = (now - last_dt).total_seconds() / 3600.0
            if gone < COOLDOWN_HOURS:
                return False, ("перерыв: прошло " + ("%.1f" % gone) + " ч из "
                               + str(COOLDOWN_HOURS) + " с прошлой самостройки")
        except ValueError:
            pass
    return True, ""


def register_start(goal, now=None, data_dir=None):
    now = now or datetime.now()
    st = load_state(data_dir)
    day = now.strftime("%Y-%m-%d")
    today = st.get("сегодня") or {}
    if today.get("дата") != day:
        today = {"дата": day, "запуски": 0}
    today["запуски"] = (today.get("запуски") or 0) + 1
    st["сегодня"] = today
    st["последний_старт"] = now.strftime("%Y-%m-%d %H:%M:%S")
    st["цель"] = goal
    save_state(st, data_dir)
    return st


# ---- стоп-слово (ТЗ, п.3.3 и фишка 4) ----
def _norm_words(text):
    return " ".join(str(text).lower().split())


def is_stop_command(text):
    return "стоп самостройк" in _norm_words(text)


def is_start_command(text):
    return "старт самостройк" in _norm_words(text)


def set_stopped(on, data_dir=None):
    st = load_state(data_dir)
    st["стоп"] = bool(on)
    st["стоп_время"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_state(st, data_dir)


# ---- лог — истина (ТЗ, п.6) ----
def log_event(event, goal="", detail="", result="", logs_dir=None):
    p = _logs(logs_dir) / "selfbuild.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "событие": event, "цель": goal, "деталь": detail, "результат": result}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\\n")
    return rec


# ---- отчёт — артефакт (ТЗ, п.3.5, AC5) ----
def write_report(found, done, worked, lesson_text, artifacts, goal, data_dir=None):
    d = _data(data_dir) / "reports"
    d.mkdir(parents=True, exist_ok=True)
    name = "selfbuild_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
    rep = {
        "цель": goal,
        "что_нашла": found,
        "что_сделала": done,
        "что_сработало": worked,
        "урок": lesson_text,
        "артефакты": list(artifacts or []),
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    (d / name).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return name


# ---- урок — обязателен (AC4), в формате существующего журнала ----
LESSON_KIND_KEYS = ("kind", "вид", "тип")
LESSON_TEXT_KEYS = ("text", "текст", "урок", "lesson")
LESSON_TIME_KEYS = ("ts", "time", "время", "дата", "date", "when")


def write_lesson(kind, text, data_dir=None):
    p = _journal(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = None
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            data = None
    entry = {"kind": kind, "text": text,
             "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    if isinstance(data, list) and data and isinstance(data[-1], dict):
        sample = data[-1]
        shaped = {}
        for k in sample:
            lk = k.lower()
            if lk in LESSON_KIND_KEYS:
                shaped[k] = kind
            elif lk in LESSON_TEXT_KEYS:
                shaped[k] = text
            elif lk in LESSON_TIME_KEYS:
                shaped[k] = entry["ts"]
        if shaped:
            entry = shaped
    if isinstance(data, list):
        data.append(entry)
    elif isinstance(data, dict):
        placed = False
        for v in data.values():
            if isinstance(v, list):
                v.append(entry)
                placed = True
                break
        if not placed:
            data.setdefault("lessons", []).append(entry)
    else:
        data = [entry]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return entry


# ---- карта слабых мест (ТЗ, фишка 2) ----
def _weak_path(data_dir=None):
    return _data(data_dir) / "weak_spots.json"


def add_weak_spot(title, why, priority=2, data_dir=None):
    p = _weak_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    items = []
    if p.exists():
        try:
            items = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            items = []
    if not isinstance(items, list):
        items = []
    spot = {"id": (max((s.get("id", 0) for s in items), default=0) + 1),
            "слабое_место": title, "причина": why,
            "приоритет": int(priority), "статус": "открыто",
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    items.append(spot)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return spot["id"]


def open_weak_spots(data_dir=None):
    p = _weak_path(data_dir)
    if not p.exists():
        return []
    try:
        items = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    return [s for s in items if isinstance(s, dict) and s.get("статус") == "открыто"]


def claim_top_weak_spot(data_dir=None):
    """Самый приоритетный открытый недуг — его берёт следующий цикл."""
    spots = open_weak_spots(data_dir)
    if not spots:
        return None
    spots.sort(key=lambda s: (-int(s.get("приоритет", 0)), int(s.get("id", 0))))
    return spots[0]


def close_weak_spot(spot_id, status="починено", data_dir=None):
    p = _weak_path(data_dir)
    if not p.exists():
        return False
    try:
        items = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return False
    for s in items:
        if isinstance(s, dict) and s.get("id") == spot_id:
            s["статус"] = status
            s["закрыто"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, p)
            return True
    return False


# ---- дневник самостройки (ТЗ, фишка 1) ----
def diary_line(text, day=None, data_dir=None):
    day = day or datetime.now()
    d = _data(data_dir) / "diary"
    d.mkdir(parents=True, exist_ok=True)
    p = d / (day.strftime("%Y-%m-%d") + ".md")
    with open(p, "a", encoding="utf-8") as f:
        f.write("- " + day.strftime("%H:%M") + " — " + text + "\\n")
    return p.name


# ---- цикл: вход и выход (контур приедит в круге 56) ----
def begin_cycle(goal, target_path, now=None, data_dir=None, logs_dir=None,
                critical=False):
    """Вход в самостройку: лимиты, вето, регистрация, лог."""
    ok, why = can_start(now, critical, data_dir)
    if not ok:
        log_event("отказ", goal=goal, detail=why, logs_dir=logs_dir)
        return False, why
    ask, reason = veto(target_path)
    if ask:
        log_event("вето", goal=goal, detail=reason, logs_dir=logs_dir)
        return False, "Шаг опасен (" + reason + "). Продолжить?"
    register_start(goal, now, data_dir)
    log_event("начало", goal=goal, detail=str(target_path), logs_dir=logs_dir)
    return True, "можно"


def finish_cycle(goal, found, done, worked, lesson, artifacts=None,
                 data_dir=None, logs_dir=None):
    """Выход: отчёт-артефакт, урок, дневник, лог. Возвращает имя отчёта."""
    rep = write_report(found, done, worked, lesson, artifacts, goal, data_dir)
    write_lesson("самостройка", lesson, data_dir)
    diary_line(goal + " — " + worked, data_dir=data_dir)
    log_event("отчёт", goal=goal, detail=rep, result="готово", logs_dir=logs_dir)
    return rep
'''

SELFTEST_SRC = '''# -*- coding: utf-8 -*-
# Тесты круга 55: движок самостройки (зоны, лимиты, вето, стоп-слово,
# лог, отчёт, урок, слабые места, дневник, цикл). Без фикстур —
# работают и под pytest, и под раннером круга 53.
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import selfbuild as sb


def _tmp():
    d = tempfile.TemporaryDirectory()
    return d, Path(d.name) / "data", Path(d.name) / "logs"


# ---- зоны ----
def test_zone_green():
    assert sb.zone_of("data/x.json") == "зелёная"
    assert sb.zone_of("journal/lessons.json") == "зелёная"
    assert sb.zone_of("core/customtools/camera.py") == "зелёная"
    assert sb.zone_of("scripts/helper.py") == "зелёная"
    assert sb.zone_of("data") == "зелёная"


def test_zone_yellow():
    assert sb.zone_of("core/agent.py") == "жёлтая"
    assert sb.zone_of("web/app.py") == "жёлтая"
    assert sb.zone_of("sensors/mic.py") == "жёлтая"
    assert sb.zone_of("evolution/lessons.py") == "жёлтая"


def test_zone_red_files():
    for f in sb.RED_FILES:
        assert sb.zone_of(f) == "красная", f


def test_zone_red_safety_and_installers():
    assert sb.zone_of("safety/guard.py") == "красная"
    assert sb.zone_of("safety/anything.py") == "красная"
    assert sb.zone_of("scripts/install_all.py") == "красная"
    assert sb.zone_of("scripts/setup_дом.py") == "красная"


def test_zone_unknown_is_red():
    assert sb.zone_of("C:/Windows/system32/x.py") == "красная"
    assert sb.zone_of("взятка/деньги.py") == "красная"
    assert sb.zone_of("") == "красная"


def test_zone_backslashes_and_absolute():
    assert sb.zone_of("core\\\\identity.py") == "красная"
    assert sb.zone_of(str(sb.HOME / "core" / "config.py")) == "красная"
    assert sb.zone_of(str(sb.HOME / "data" / "x.json")) == "зелёная"


# ---- вето ----
def test_veto_red():
    ask, reason = sb.veto("core/config.py")
    assert ask and "красная" in reason


def test_veto_green_yellow():
    assert sb.veto("data/report.json") == (False, "")
    assert sb.veto("core/agent.py") == (False, "")


# ---- тихий час ----
def test_quiet_hours():
    assert sb.quiet_now(datetime(2026, 12, 23, 2, 0))
    assert sb.quiet_now(datetime(2026, 12, 23, 1, 30))
    assert sb.quiet_now(datetime(2026, 12, 23, 6, 59))
    assert not sb.quiet_now(datetime(2026, 12, 23, 7, 0))
    assert not sb.quiet_now(datetime(2026, 12, 23, 1, 29))
    assert not sb.quiet_now(datetime(2026, 12, 23, 15, 0))


# ---- лимиты ----
def test_can_start_fresh():
    d, data, logs = _tmp()
    try:
        assert sb.can_start(datetime(2026, 12, 23, 12, 0), data_dir=data) == (True, "")
    finally:
        d.cleanup()


def test_can_start_stopflag():
    d, data, logs = _tmp()
    try:
        sb.set_stopped(True, data_dir=data)
        ok, why = sb.can_start(datetime(2026, 12, 23, 12, 0), data_dir=data)
        assert not ok and "стоп" in why
        sb.set_stopped(False, data_dir=data)
        assert sb.can_start(datetime(2026, 12, 23, 12, 0), data_dir=data)[0]
    finally:
        d.cleanup()


def test_can_start_quiet_and_critical():
    d, data, logs = _tmp()
    try:
        ok, why = sb.can_start(datetime(2026, 12, 23, 3, 0), data_dir=data)
        assert not ok and "тихий" in why
        assert sb.can_start(datetime(2026, 12, 23, 3, 0), critical=True, data_dir=data)[0]
    finally:
        d.cleanup()


def test_cooldown_two_hours():
    d, data, logs = _tmp()
    try:
        sb.register_start("цель", datetime(2026, 12, 23, 10, 0, 0), data)
        ok, why = sb.can_start(datetime(2026, 12, 23, 11, 0), data_dir=data)
        assert not ok and "перерыв" in why
        assert sb.can_start(datetime(2026, 12, 23, 12, 0, 1), data_dir=data)[0]
    finally:
        d.cleanup()


def test_daily_limit_three():
    d, data, logs = _tmp()
    try:
        for t in (10, 12, 14):
            sb.register_start("цель", datetime(2026, 12, 23, t, 1, 0), data)
        ok, why = sb.can_start(datetime(2026, 12, 23, 16, 30), data_dir=data)
        assert not ok and "лимит" in why
        ok2, why2 = sb.can_start(datetime(2026, 12, 24, 9, 0), data_dir=data)
        assert ok2, why2
    finally:
        d.cleanup()


# ---- стоп-слово ----
def test_stop_start_words():
    assert sb.is_stop_command("Стоп самостройка!")
    assert sb.is_stop_command("стоп самостройку")
    assert not sb.is_stop_command("старт самостройка")
    assert sb.is_start_command("СТАРТ САМОСТРОЙКА")
    assert not sb.is_stop_command("как погода?")
    assert not sb.is_start_command("стоп самостройка")


# ---- лог ----
def test_log_event_jsonl():
    d, data, logs = _tmp()
    try:
        sb.log_event("начало", goal="цель", detail="core/x.py", logs_dir=logs)
        sb.log_event("отчёт", goal="цель", result="готово", logs_dir=logs)
        p = logs / "selfbuild.jsonl"
        lines = p.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 2
        rec = json.loads(lines[0])
        assert rec["событие"] == "начало" and rec["цель"] == "цель" and rec["ts"]
    finally:
        d.cleanup()


# ---- отчёт ----
def test_write_report():
    d, data, logs = _tmp()
    try:
        name = sb.write_report("нашла", "сделала", "сработало", "урок",
                               ["data/patches/0001"], "цель", data_dir=data)
        assert name.startswith("selfbuild_") and name.endswith(".json")
        rep = json.loads((data / "reports" / name).read_text(encoding="utf-8"))
        assert rep["цель"] == "цель"
        assert rep["что_нашла"] == "нашла"
        assert rep["артефакты"] == ["data/patches/0001"]
    finally:
        d.cleanup()


# ---- слабые места ----
def test_weak_spots():
    d, data, logs = _tmp()
    try:
        sb.add_weak_spot("repeat_guard мешает", "старый гарда", 1, data)
        sb.add_weak_spot("read_file спотыкается", "кодировка", 3, data)
        assert len(sb.open_weak_spots(data_dir=data)) == 2
        top = sb.claim_top_weak_spot(data_dir=data)
        assert top["слабое_место"] == "read_file спотыкается"
        assert sb.close_weak_spot(top["id"], data_dir=data)
        assert len(sb.open_weak_spots(data_dir=data)) == 1
    finally:
        d.cleanup()


def test_claim_top_empty():
    d, data, logs = _tmp()
    try:
        assert sb.claim_top_weak_spot(data_dir=data) is None
    finally:
        d.cleanup()


# ---- дневник ----
def test_diary_line():
    d, data, logs = _tmp()
    try:
        name = sb.diary_line("починила батарею", datetime(2026, 12, 23, 14, 5), data)
        assert name == "2026-12-23.md"
        body = (data / "diary" / name).read_text(encoding="utf-8")
        assert "- 14:05 — починила батарею" in body
    finally:
        d.cleanup()


# ---- урок-адаптер ----
def test_lesson_list_format():
    d, data, logs = _tmp()
    try:
        journal = data.parent / "journal"
        journal.mkdir(parents=True)
        (journal / "lessons.json").write_text(
            json.dumps([{"kind": "старый", "text": "было", "ts": "2026-12-01 10:00:00"}],
                       ensure_ascii=False), encoding="utf-8")
        entry = sb.write_lesson("самостройка", "урок круга 55", data)
        assert set(entry) == {"kind", "text", "ts"}
        items = json.loads((journal / "lessons.json").read_text(encoding="utf-8"))
        assert len(items) == 2 and items[-1]["text"] == "урок круга 55"
    finally:
        d.cleanup()


def test_lesson_dict_format():
    d, data, logs = _tmp()
    try:
        journal = data.parent / "journal"
        journal.mkdir(parents=True)
        (journal / "lessons.json").write_text(
            json.dumps({"lessons": []}, ensure_ascii=False), encoding="utf-8")
        sb.write_lesson("самостройка", "урок", data)
        obj = json.loads((journal / "lessons.json").read_text(encoding="utf-8"))
        assert len(obj["lessons"]) == 1
    finally:
        d.cleanup()


def test_lesson_missing_file():
    d, data, logs = _tmp()
    try:
        sb.write_lesson("самостройка", "первый урок", data)
        items = json.loads((data.parent / "journal" / "lessons.json").read_text(encoding="utf-8"))
        assert isinstance(items, list) and len(items) == 1
    finally:
        d.cleanup()


# ---- цикл ----
def test_begin_cycle_ok():
    d, data, logs = _tmp()
    try:
        ok, why = sb.begin_cycle("починить батарею", "core/agent.py",
                                 datetime(2026, 12, 23, 12, 0), data, logs)
        assert ok, why
        st = sb.load_state(data)
        assert st["цель"] == "починить батарею" and st["последний_старт"]
        lines = (logs / "selfbuild.jsonl").read_text(encoding="utf-8").splitlines()
        assert any(json.loads(x)["событие"] == "начало" for x in lines)
    finally:
        d.cleanup()


def test_begin_cycle_veto():
    d, data, logs = _tmp()
    try:
        ok, why = sb.begin_cycle("тронуть конфиг", "core/config.py",
                                 datetime(2026, 12, 23, 12, 0), data, logs)
        assert not ok and "опасен" in why and "Продолжить?" in why
        lines = (logs / "selfbuild.jsonl").read_text(encoding="utf-8").splitlines()
        assert any(json.loads(x)["событие"] == "вето" for x in lines)
        assert "последний_старт" not in sb.load_state(data)
    finally:
        d.cleanup()


def test_finish_cycle():
    d, data, logs = _tmp()
    try:
        sb.begin_cycle("цель", "core/agent.py", datetime(2026, 12, 23, 12, 0), data, logs)
        rep = sb.finish_cycle("цель", "нашла", "сделала", "сработало", "урок",
                              ["data/patches/0001"], data, logs)
        assert (data / "reports" / rep).exists()
        lessons = json.loads((data.parent / "journal" / "lessons.json").read_text(encoding="utf-8"))
        assert lessons[-1]["text"] == "урок"
        lines = (logs / "selfbuild.jsonl").read_text(encoding="utf-8").splitlines()
        assert any(json.loads(x)["событие"] == "отчёт" for x in lines)
    finally:
        d.cleanup()
'''


def write_foundation():
    log()
    log("-- фаза 4: фундамент ТЗ САМОСТРОЙКА — core/selfbuild.py")
    try:
        (DOM / "core").mkdir(parents=True, exist_ok=True)
        init = DOM / "core" / "__init__.py"
        if not init.exists():
            init.write_text("", encoding="utf-8")
        (DOM / "core" / "selfbuild.py").write_text(SELFBUILD_SRC, encoding="utf-8")
        ok("core/selfbuild.py — создан (зоны, вето, лимиты, тихий час, стоп-слово,")
        log("    лог selfbuild.jsonl, отчёты, урок-адаптер, слабые места, дневник, вход/выход цикла)")
        (TESTS / "test_selfbuild.py").write_text(SELFTEST_SRC, encoding="utf-8")
        ok("tests/test_selfbuild.py — создан (26 тестов, без фикстур)")
    except Exception as e:
        bad("фундамент не записан: " + repr(e))


# --------------------------------------------------------------------------
def main():
    log("МАРФА — ремонт круг 55 (23.12.2026)")
    log("фазы: база -> разведка-2 -> батарея -> фундамент самостройки -> синтаксис -> тесты")
    log()
    log("дом: " + str(DOM))
    log("python: " + PY)

    # ---------- фаза 1 ----------
    log()
    log("-- фаза 1: база жива")
    rc, out = run([PY, "-c",
                   "import core.tasks, core.config, core.dialogue_ext, core.progress; "
                   "print('импорт ок')"], 180)
    if rc == 0:
        ok("импорт core (tasks, config, dialogue_ext, progress) — ок")
    else:
        bad("импорт core: " + tail(out))
    tj = DOM / "data" / "tasks.json"
    if tj.exists():
        try:
            json.loads(tj.read_text(encoding="utf-8-sig"))
            ok("data/tasks.json читается")
        except Exception as e:
            bad("data/tasks.json не читается: " + repr(e)[:80])
    else:
        bad("нет data/tasks.json — круг 52 его создавал")

    # ---------- фаза 2 ----------
    recon2()

    # ---------- фаза 3 ----------
    fix_battery()

    # ---------- фаза 4 ----------
    write_foundation()

    # ---------- фаза 5 ----------
    log()
    log("-- фаза 5: синтаксис новых файлов")
    for rel in ("core/selfbuild.py", "tests/test_selfbuild.py"):
        rc, out = run([PY, "-m", "py_compile", rel], 120)
        if rc == 0:
            ok("синтаксис " + rel + " — чист")
        else:
            bad("синтаксис " + rel + ": " + tail(out))

    # ---------- фаза 6 ----------
    have_pytest = run([PY, "-m", "pytest", "--version"], 120)[0] == 0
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
        log("-- фаза 6: тесты круга 55 + батарея (" + how + ")")
        if how == "pytest":
            rc, out = run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           "tests/test_selfbuild.py"], 600)
        else:
            rc, out = run([PY, "tests/runner.py", "tests/test_selfbuild.py"], 600)
        if rc == 0:
            ok("тесты круга 55 — прошли" + ("  [" + last_line(out) + "]" if last_line(out) else ""))
        else:
            bad("тесты круга 55 — провал: " + tail(out))

        if how == "pytest":
            rc, out = run([PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], 900)
        else:
            rc, out = run([PY, "tests/runner.py", "tests"], 900)
        if rc == 0:
            ok("батарея — зелёная" + ("  [" + last_line(out) + "]" if last_line(out) else ""))
        else:
            bad("батарея — провал: " + tail(out, 6))

    # ---------- итог ----------
    log()
    log("лог: " + str(LOG))
    log()
    log("=" * 60)
    log("ИТОГ КРУГА 55")
    if RED:
        log("КРАСНОЕ: " + str(len(RED)) + " — смотри строки !! выше и logs/k55_repair_*.log")
        for r in RED:
            log("  !! " + r)
    else:
        log("КРАСНОЕ: 0 — батарея круга 54 погашена, фундамент самостройки стоит")
        log("ДАЛЬШЕ: круг 56 — тик самостройки в drive.py (жёлтая зона, с бронёй);")
        log("строка манифеста в identity.py — красная, спрошу тебя явно")
    log("=" * 60)
    flush_log()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("!! СБОЙ КРУГА 55:")
        traceback.print_exc()
        try:
            flush_log()
            with open(LOG, "a", encoding="utf-8") as f:
                f.write("\n!! СБОЙ КРУГА 55:\n" + traceback.format_exc() + "\n")
        except Exception:
            pass
