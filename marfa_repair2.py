# -*- coding: utf-8 -*-
r"""
МАРФА — осмотр служб дома (второй заход ремонта).

Положите файл в C:\Marfa, рядом со start_marfa.py, и запустите ТЕМ ЖЕ
питоном, которым стартует дом (у вас это venv), ПОКА ДОМ ЗАПУЩЕН
или сразу после старта:

    C:\Marfa\venv\Scripts\python.exe C:\Marfa\marfa_repair2.py

Что показывает:
  Шаг 1 — кто из служб жив по портам: мозг 8082, глаза 8083, панель 5001;
  Шаг 2 — что внутри кнопки scripts\92_brain_fix.bat (печатает её текст,
           сама кнопку не нажимает);
  Шаг 3 — хвосты логов мозг и панель, чтобы не ловить консоли руками;
  Шаг 4 — каких библиотек сборки сервера не хватает в этом питоне
           (flask, fastapi, uvicorn и компания), с готовой строкой pip.

Ничего не чинит и не запускает: только смотрит и печатает.
Пришлите мне ВЕСЬ вывод — по нему скажу точечную правку.

Коды выхода: 0 — все три службы живы; 2 — кто-то мёртв, смотрите итог.
Служебная ручка отладки: MARFA_PROBE_LIBS=lib1,lib2 — свой список
библиотек для шага 4 (для тестов, дома не нужна).
"""

import importlib.util
import os
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(__file__).resolve().parent
LINE = "=" * 62

SERVICES = [
    ("мозг", 8082),
    ("глаза", 8083),
    ("панель", 5001),
]

SERVER_LIBS = [
    "flask", "fastapi", "uvicorn", "aiohttp",
    "bottle", "websockets", "pydantic", "starlette",
]

SKIP_DIRS = {"venv", ".venv", "__pycache__", ".git",
             "node_modules", "site-packages"}
BAT_NAME = "92_brain_fix.bat"
LOG_TAIL_LINES = 25
LOG_MAX_BYTES = 4 * 1024 * 1024
BAT_LINE_LIMIT = 40

BRAIN_WORDS = ("мозг", "brain")
PANEL_WORDS = ("панел", "panel")


def step(msg):
    print("  " + msg)


def mtime_safe(p):
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def read_decoded(path):
    """Читает файл, пробуя utf-8, потом cp1251 и cp866 (виндовые логи)."""
    data = path.read_bytes()
    for enc in ("utf-8", "cp1251", "cp866"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def probe_port(port):
    """Возвращает (жив_ли_порт, пояснение)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1.5):
            pass
    except OSError:
        return False, None
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:{}/".format(port), timeout=3
        ) as resp:
            return True, "HTTP {}".format(resp.status)
    except urllib.error.HTTPError as exc:
        return True, "HTTP {} (сервер на месте, корень не отдаёт)".format(exc.code)
    except Exception as exc:
        return True, "порт открыт, HTTP не ответил ({})".format(type(exc).__name__)


def find_logs():
    hits = []
    for root, dirs, files in os.walk(HOME):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for name in files:
            low = name.lower()
            if not (low.endswith(".log") or (low.endswith(".txt") and "log" in low)):
                continue
            p = Path(root) / name
            try:
                if p.stat().st_size > LOG_MAX_BYTES:
                    continue
            except OSError:
                continue
            hits.append(p)
    hits.sort(key=mtime_safe, reverse=True)
    return hits


def pick_log(logs, words, exclude):
    for p in logs:
        low = str(p).lower().replace("\\", "/")
        if any(w in low for w in words) and not any(w in low for w in exclude):
            return p
    return None


def find_bat():
    direct = HOME / "scripts" / BAT_NAME
    if direct.exists():
        return direct
    for root, dirs, files in os.walk(HOME):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        if BAT_NAME in files:
            return Path(root) / BAT_NAME
    return None


def probe_libs():
    raw = os.environ.get("MARFA_PROBE_LIBS")
    libs = [x.strip() for x in raw.split(",") if x.strip()] if raw else SERVER_LIBS
    missing = []
    for lib in libs:
        try:
            found = importlib.util.find_spec(lib) is not None
        except Exception:
            found = False
        if found:
            step("{}: есть".format(lib))
        else:
            step("{}: НЕТ".format(lib))
            missing.append(lib)
    return missing


def show_log(label, path):
    step("{} — последние {} строк {}:".format(label, LOG_TAIL_LINES, path.name))
    try:
        lines = read_decoded(path).splitlines()[-LOG_TAIL_LINES:]
    except OSError as exc:
        step("  не читается: {}".format(exc))
        return False
    for ln in lines:
        print("      " + ln)
    return True


def main():
    print(LINE)
    print("МАРФА — осмотр служб дома (второй заход ремонта)")
    print(LINE)
    step("Дом: {}".format(HOME))
    step("Интерпретатор: {}".format(sys.executable))
    print(LINE)

    print("Шаг 1. Кто из служб жив (порты на 127.0.0.1)")
    dead = []
    for name, port in SERVICES:
        ok, note = probe_port(port)
        if ok:
            step("{} {}: жив ({})".format(name, port, note))
        else:
            step("{} {}: НЕ жив (порт закрыт)".format(name, port))
            dead.append(name)
    print(LINE)

    print("Шаг 2. Кнопка мозга scripts\\{}".format(BAT_NAME))
    bat = find_bat()
    if bat is None:
        step("такой кнопки в доме не нашёл")
    else:
        step("кнопка на месте: {}".format(bat))
        try:
            bat_lines = read_decoded(bat).splitlines()[:BAT_LINE_LIMIT]
            for ln in bat_lines:
                print("      " + ln)
        except OSError as exc:
            step("не читается: {}".format(exc))
    print(LINE)

    print("Шаг 3. Хвосты логов (мозг и панель)")
    logs = find_logs()
    if not logs:
        step("логов в доме не нашёл")
    else:
        shown = False
        for label, words, excl in (
            ("МОЗГ", BRAIN_WORDS, PANEL_WORDS),
            ("ПАНЕЛЬ", PANEL_WORDS, BRAIN_WORDS),
        ):
            p = pick_log(logs, words, excl)
            if p is not None:
                shown = show_log(label, p) or shown
        if not shown:
            p = logs[0]
            step("отдельных логов мозг/панель не нашёл — свежий лог дома:")
            show_log("СВЕЖИЙ", p)
        step("(всего логов в доме: {}, самый свежий: {})".format(len(logs), logs[0].name))
    print(LINE)

    print("Шаг 4. Библиотеки сборки сервера в этом питоне")
    missing = probe_libs()
    if missing:
        step("не хватает — поставить строкой:")
        print("      {} -m pip install {}".format(sys.executable, " ".join(missing)))
    else:
        step("все на месте (из списка осмотра)")
    print(LINE)

    print("Итог:")
    if "мозг" in dead:
        step("мозг мёртв — первым делом нажмите кнопку scripts\\{}:".format(BAT_NAME))
        step("сам старт дома подсказывает её: она чинит и поднимает мозг.")
    if "панель" in dead:
        step("панель мёртва — если после кнопки не ожила, пришлите мне хвост")
        step("лога ПАНЕЛЬ из шага 3 (или текст её консоли).")
    if not dead:
        step("все три службы живы — дом в сборе, чат на http://127.0.0.1:5001")
    step("пришлите мне ВЕСЬ этот вывод — по нему дам точечную правку.")
    return 0 if not dead else 2


if __name__ == "__main__":
    sys.exit(main())
