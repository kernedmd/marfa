# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 53 (23.12.2026)

Круг 52 поставил движок задач (core/tasks.py, data/tasks.json), уточнил
guard К1 и собрал тесты — синтаксис всех файлов чист. Оба красных круга 52
имеют одну причину: в текущем Python 3.11
(C:\\Users\\User\\AppData\\Local\\Programs\\Python\\Python311) нет модуля pytest
(после обновления системы тестовый питон поменялся).

Круг 53:
  фаза 1: база круга 52 на месте (файлы + импорт core)
  фаза 2: pytest — есть / поставить одной попыткой pip;
          если не вышло — запасной раннер tests/runner.py (без pytest)
  фаза 3: тесты круга 52 заново (test_tasks + test_home_guard_k52)
  фаза 4: батарея по всем tests/test_*.py

Запуск:   C:\\Marfa> python marfa_repair_7.py
Ставит только pytest, ничего больше. Файлы круга 52 не переписывает.
"""

import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path

# кириллица в консоли Windows
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

DOM = Path(__file__).resolve().parent          # дом = папка, где лежит скрипт
PY = sys.executable
TESTS = DOM / "tests"
LOGS = DOM / "logs"

LOG = LOGS / ("k53_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
_LINES = []
RED = []


def log(msg: str = ""):
    print(msg)
    _LINES.append(msg)


def ok(msg: str):
    log("OK  " + msg)


def bad(msg: str):
    log("!!  " + msg)
    RED.append(msg)


def flush_log():
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        LOG.write_text("\n".join(_LINES) + "\n", encoding="utf-8")
    except Exception as e:
        print("!! лог не записан: " + repr(e))


def run(cmd, timeout=300):
    """Запуск команды в доме; возвращает (код, вывод)."""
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


def tail(out: str, n: int = 4, limit: int = 400) -> str:
    if not out:
        return "без вывода"
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[-limit:]


def last_line(out: str) -> str:
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


# --------------------------------------------------------------------------
# Запасной раннер тестов без pytest. Создаётся только если pytest поставить
# не удалось. Умеет: обычные функции test_*() без аргументов и
# unittest.TestCase. Функциям с аргументами (pytest-фикстурами) честно
# говорит SKIP, не делая вид, что они прошли.
# --------------------------------------------------------------------------
RUNNER_SRC = '''# -*- coding: utf-8 -*-
# Запасной раннер тестов без pytest (круг 53).
# Запуск:  python tests/runner.py tests/test_a.py [tests/test_b.py | tests]

import importlib.util
import inspect
import io
import sys
import traceback
import unittest
from pathlib import Path

# чтобы тесты могли импортировать core.* из дома
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def load_mod(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_file(path):
    ok_n = fail_n = skip_n = 0
    notes = []
    try:
        mod = load_mod(path)
    except Exception:
        last = traceback.format_exc().strip().splitlines()[-1]
        print("!!  " + path.name + ": файл не импортируется — " + last)
        return 0, 1, 0

    # 1) unittest.TestCase
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for obj in vars(mod).values():
        if (isinstance(obj, type) and issubclass(obj, unittest.TestCase)
                and obj is not unittest.TestCase
                and obj.__module__ == mod.__name__):
            suite.addTests(loader.loadTestsFromTestCase(obj))
    if suite.countTestCases():
        res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
        ok_n += res.testsRun - len(res.failures) - len(res.errors)
        for t, tb in list(res.failures) + list(res.errors):
            fail_n += 1
            notes.append("!!  " + path.name + " :: " + str(t) + " — " + tb.strip().splitlines()[-1])

    # 2) обычные функции test_*() без аргументов
    for name in sorted(vars(mod)):
        obj = getattr(mod, name)
        if not (name.startswith("test_") and inspect.isfunction(obj)
                and obj.__module__ == mod.__name__):
            continue
        if len(inspect.signature(obj).parameters) > 0:
            skip_n += 1
            notes.append("~~  " + path.name + " :: " + name + " — SKIP: нужны аргументы (pytest-фикстуры)")
            continue
        try:
            obj()
            ok_n += 1
        except Exception:
            fail_n += 1
            last = traceback.format_exc().strip().splitlines()[-1]
            notes.append("!!  " + path.name + " :: " + name + " — " + last)

    print("--  " + path.name + ": OK " + str(ok_n) + ", FAIL " + str(fail_n) + ", SKIP " + str(skip_n))
    for ln in notes:
        print(ln)
    return ok_n, fail_n, skip_n


def main(argv):
    if len(argv) < 2:
        print("usage: python tests/runner.py <test-файл> [...] | tests")
        return 2
    targets = []
    for a in argv[1:]:
        p = Path(a)
        if p.is_dir():
            targets += sorted(p.glob("test_*.py"))
        elif p.exists():
            targets.append(p)
        else:
            print("!!  не найден: " + a)
    t_ok = t_fail = t_skip = 0
    for t in targets:
        o, f, s = run_file(t)
        t_ok += o
        t_fail += f
        t_skip += s
    print()
    print("ИТОГ РАННЕРА: OK " + str(t_ok) + ", FAIL " + str(t_fail) + ", SKIP " + str(t_skip))
    if t_fail:
        return 1
    if not targets:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
'''


def main():
    log("МАРФА — ремонт круг 53 (23.12.2026)")
    log("фазы: база 52 -> pytest -> тесты круга 52 -> батарея")
    log()
    log("дом: " + str(DOM))
    log("python: " + PY)

    # ---------- фаза 1: база круга 52 ----------
    log()
    log("-- фаза 1: база круга 52 на месте")
    for rel in ("core/tasks.py", "tests/test_tasks.py",
                "tests/test_home_guard_k52.py", "data/tasks.json"):
        if (DOM / rel).exists():
            ok(rel + " — на месте")
        else:
            bad("база 52: нет " + rel)
    rc, out = run([PY, "-c", "import core.tasks, core.config; print('импорт ок')"],
                  timeout=120)
    if rc == 0:
        ok("импорт core.tasks + core.config — ок")
    else:
        bad("импорт core: " + tail(out))

    # ---------- фаза 2: pytest ----------
    log()
    log("-- фаза 2: pytest")
    have_pytest = False
    rc, out = run([PY, "-m", "pytest", "--version"], timeout=120)
    if rc == 0:
        have_pytest = True
        ver = out.splitlines()[0].strip() if out else "pytest"
        ok("pytest уже есть — " + ver)
    else:
        log("   pytest не найден; пробую поставить (pip, одна попытка, до 5 минут)...")
        rc, out = run([PY, "-m", "pip", "install", "--disable-pip-version-check",
                       "--quiet", "pytest"], timeout=300)
        if rc == 0:
            rc2, out2 = run([PY, "-m", "pytest", "--version"], timeout=120)
            if rc2 == 0:
                have_pytest = True
                ver = out2.splitlines()[0].strip() if out2 else "pytest"
                ok("pytest установлен — " + ver)
            else:
                bad("pytest: pip прошёл, но модуль не стартует — " + tail(out2))
        else:
            bad("pytest: установка не удалась — " + tail(out))

    if not have_pytest:
        log()
        log("-- фаза 2б: запасной раннер без pytest")
        try:
            TESTS.mkdir(parents=True, exist_ok=True)
            (TESTS / "runner.py").write_text(RUNNER_SRC, encoding="utf-8")
            ok("tests/runner.py — создан")
            rc, out = run([PY, "tests/runner.py"], timeout=120)
            if rc == 2:
                ok("runner отвечает (usage) — готов к работе")
            else:
                bad("runner: странный ответ на пустой запуск (код " + str(rc) + ")")
        except Exception as e:
            bad("runner: не создан — " + repr(e))

    # ---------- фаза 3: тесты круга 52 ----------
    log()
    log("-- фаза 3: тесты круга 52")
    k52 = ["tests/test_tasks.py", "tests/test_home_guard_k52.py"]
    if have_pytest:
        rc, out = run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"] + k52,
                      timeout=600)
        label = "тесты круга 52 (pytest)"
    else:
        rc, out = run([PY, "tests/runner.py"] + k52, timeout=600)
        label = "тесты круга 52 (runner)"
    if rc == 0:
        ll = last_line(out)
        ok(label + " — прошли" + ("  [" + ll + "]" if ll else ""))
    else:
        bad(label + " — провал (код " + str(rc) + "): " + tail(out))

    # ---------- фаза 4: батарея ----------
    log()
    log("-- фаза 4: батарея")
    if have_pytest:
        rc, out = run([PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                      timeout=900)
        label = "батарея (pytest tests)"
    else:
        rc, out = run([PY, "tests/runner.py", "tests"], timeout=900)
        label = "батарея (runner tests)"
    if rc == 0:
        ll = last_line(out)
        ok(label + " — зелёная" + ("  [" + ll + "]" if ll else ""))
    else:
        bad(label + " — провал (код " + str(rc) + "): " + tail(out))

    # ---------- итог ----------
    log()
    log("лог: " + str(LOG))
    log()
    log("=" * 60)
    log("ИТОГ КРУГА 53")
    if RED:
        log("КРАСНОЕ: " + str(len(RED)) + " — смотри строки !! выше и logs/k53_repair_*.log")
        for r in RED:
            log("  !! " + r)
    else:
        log("КРАСНОЕ: 0 — красные круга 52 погашены: тесты идут, батарея зелёная")
    log("=" * 60)
    flush_log()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("!! СБОЙ КРУГА 53:")
        traceback.print_exc()
        try:
            flush_log()
            with open(LOG, "a", encoding="utf-8") as f:
                f.write("\n!! СБОЙ КРУГА 53:\n" + traceback.format_exc() + "\n")
        except Exception:
            pass
