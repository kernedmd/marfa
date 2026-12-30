# -*- coding: utf-8 -*-
r"""
МАРФА — аудит библиотек дома (третий заход ремонта).

Положите файл в C:\Marfa, рядом со start_marfa.py, и запустите ТЕМ ЖЕ
питоном, которым стартует дом (у вас это venv):

    C:\Marfa\venv\Scripts\python.exe C:\Marfa\marfa_repair3.py

Что делает:
  Шаг 1 — сканирует все .py-файлы дома (кроме venv) и собирает,
           какие модули им нужны: домашние, стандартные, сторонние;
  Шаг 2 — сверяет сторонние с ЭТИМ интерпретатором и печатает
           недостающие одной пачкой с готовой строкой pip;
  Шаг 3 — хвост свежего лога дома (вдруг там след мозга);
  с флагом --fix ещё и ставит недостающее сам:

    C:\Marfa\venv\Scripts\python.exe C:\Marfa\marfa_repair3.py --fix

Зачем: обновление пересобрало venv и растеряло пакеты (сначала
пропал requests, теперь flask — панель умерла на импорте). Аудит
ловит ВСЁ недостающее за один раз, а не по одной беде на обновление.

Ничего в доме не переписывает. Незнакомые имена передаёт pip как есть;
если в списке окажется необязательная зависимость (та, что в коде за
try/except) — её можно не ставить.

Коды выхода: 0 — всё на месте (или --fix всё поставил); 1 — есть
недостающее (или установка не удалась).
"""

import ast
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
LINE = "=" * 62

SKIP_DIRS = {"venv", ".venv", "env", "__pycache__", ".git", "node_modules",
             "site-packages", "dist", "build", ".idea", ".vscode",
             ".pytest_cache", ".mypy_cache", ".ruff_cache"}
LOG_MAX_BYTES = 4 * 1024 * 1024
LOG_TAIL_LINES = 20
EXAMPLE_FILES = 2

# Имя импорта -> имя пакета в pip (где они различаются)
IMPORT_TO_PIP = {
    "cv2": "opencv-python",
    "PIL": "pillow",
    "yaml": "pyyaml",
    "dateutil": "python-dateutil",
    "bs4": "beautifulsoup4",
    "serial": "pyserial",
    "win32api": "pywin32",
    "win32com": "pywin32",
    "pythoncom": "pywin32",
    "pywintypes": "pywin32",
    "sklearn": "scikit-learn",
    "skimage": "scikit-image",
    "whisper": "openai-whisper",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "Crypto": "pycryptodome",
    "nacl": "pynacl",
    "jwt": "pyjwt",
    "websocket": "websocket-client",
}

STDLIB_FALLBACK = {
    "os", "sys", "json", "time", "datetime", "pathlib", "typing", "logging",
    "threading", "subprocess", "socket", "urllib", "http", "abc", "collections",
    "functools", "itertools", "re", "math", "random", "shutil", "tempfile",
    "traceback", "unittest", "argparse", "configparser", "csv", "hashlib",
    "uuid", "queue", "signal", "struct", "textwrap", "io", "contextlib",
    "dataclasses", "enum", "warnings", "weakref", "gc", "platform",
    "importlib", "inspect", "string", "copy", "glob", "pickle", "base64",
    "sqlite3", "ctypes", "winreg", "winsound", "msvcrt", "winerror",
}


def step(msg):
    print("  " + msg)


def read_decoded(path):
    data = path.read_bytes()
    for enc in ("utf-8", "cp1251", "cp866"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def house_modules():
    """Верхние модули самого дома: корневые .py и папки с питоном внутри."""
    names = set()
    for p in HOME.iterdir():
        if p.is_file() and p.suffix == ".py":
            names.add(p.stem)
        elif p.is_dir() and p.name.lower() not in SKIP_DIRS:
            for f in p.rglob("*.py"):
                names.add(p.name)
                break
    return names


def iter_imports(path):
    """Даёт верхние имена импортов файла. Relative-импорты — дом, их skip."""
    try:
        tree = ast.parse(read_decoded(path), filename=str(path))
    except Exception:
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                continue
            if node.module:
                yield node.module.split(".")[0]


def find_spec_ok(name):
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def freshest_log():
    best, best_mtime = None, 0.0
    for root, dirs, files in os.walk(HOME):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for name in files:
            if not name.lower().endswith(".log"):
                continue
            p = Path(root) / name
            try:
                if p.stat().st_size > LOG_MAX_BYTES:
                    continue
                m = p.stat().st_mtime
            except OSError:
                continue
            if m > best_mtime:
                best, best_mtime = p, m
    return best


def main(argv):
    do_fix = "--fix" in argv
    print(LINE)
    print("МАРФА — аудит библиотек дома (третий заход ремонта)")
    print(LINE)
    step("Дом: {}".format(HOME))
    step("Интерпретатор: {}".format(sys.executable))
    print(LINE)

    stdlib = set(getattr(sys, "stdlib_module_names", ())) | STDLIB_FALLBACK
    internal = house_modules()

    py_files = []
    for root, dirs, files in os.walk(HOME):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for name in files:
            if name.endswith(".py"):
                py_files.append(Path(root) / name)

    third_party = {}   # имя импорта -> список файлов
    n_home = n_std = 0
    for f in py_files:
        for name in iter_imports(f):
            if name in internal:
                n_home += 1
            elif name in stdlib or name == "__future__":
                n_std += 1
            else:
                third_party.setdefault(name, []).append(f)

    print("Шаг 1. Сканирую дом")
    step("просмотрено py-файлов: {}".format(len(py_files)))
    if len(internal) > 8:
        shown = ", ".join(sorted(internal)[:8]) + ", ..."
    else:
        shown = ", ".join(sorted(internal)) or "—"
    step("домашних модулей: {} ({})".format(len(internal), shown))
    step("импортов домашних: {}, стандартных: {}, сторонних: {}".format(
        n_home, n_std, sum(len(v) for v in third_party.values())))
    print(LINE)

    print("Шаг 2. Чего не хватает в этом питоне")
    missing = {}
    present = []
    for name in sorted(third_party):
        if find_spec_ok(name):
            present.append(name)
        else:
            missing[name] = third_party[name]
    step("уже стоит: {} (из {} сторонних)".format(
        len(present), len(third_party)))
    exit_code = 0
    if missing:
        pip_names = sorted(
            {IMPORT_TO_PIP.get(n, n) for n in missing}
        )
        for name in sorted(missing, key=lambda n: -len(missing[n])):
            files = missing[name]
            sample = ", ".join(
                str(f.relative_to(HOME)) for f in files[:EXAMPLE_FILES]
            )
            step("{} — нужен в {} файл(ах): {}".format(
                name, len(files), sample))
        step("готовая строка (незнакомые pip-имена — как есть):")
        print("      {} -m pip install {}".format(
            sys.executable, " ".join(pip_names)))
        if do_fix:
            step("ставлю (--fix)…")
            cmd = [sys.executable, "-m", "pip", "install"] + pip_names
            try:
                subprocess.check_call(cmd)
            except Exception as exc:
                step("установка не удалась: {}".format(exc))
                return 1
            still = [n for n in sorted(missing) if not find_spec_ok(n)]
            step("после установки не хватает: {}".
                 format(", ".join(still) if still else "ничего"))
            if still:
                exit_code = 1
        else:
            step("или запустите меня же с --fix — поставлю сам.")
            exit_code = 1
    else:
        step("ВСЁ на месте — дырок среди сторонних нет.")
    print(LINE)

    print("Шаг 3. Хвост свежего лога дома (вдруг там след мозга)")
    log = freshest_log()
    if log is None:
        step("логов в доме не нашёл")
    else:
        step("{} — последние {} строк:".format(log.name, LOG_TAIL_LINES))
        try:
            tail = read_decoded(log).splitlines()[-LOG_TAIL_LINES:]
            for ln in tail:
                print("      " + ln)
        except OSError as exc:
            step("не читается: {}".format(exc))
    print(LINE)

    print("Итог:")
    if missing and not do_fix:
        step("1) поставьте недостающее строкой выше (или запустите с --fix);")
        step("2) стартуйте дом start_marfa.py — панель и глаза должны ожить;")
        step("3) если мозг снова НЕ ожил за 120 с — посмотрите консоль мозга:")
        step("   окно закрылось сразу? Пришлите мне её текст до строки ошибки —")
        step("   так узнаем, какого флага не хватает сборке сервера.")
    elif missing and do_fix:
        step("недостающее поставлено; стартуйте дом start_marfa.py;")
        step("если мозг снова НЕ ожил — пришлите текст консоли мозга.")
    else:
        step("библиотеки дома целы; если мозг всё равно мёртв —")
        step("пришлите текст консоли мозга (или хвост лога из шага 3).")
    step("архитектору: обновление пересобирает venv и теряет пакеты —")
    step("после пересборки оно обязано выполнять pip install -r requirements.txt,")
    step("а flask и найденное аудитом надо вписать в requirements.txt.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
