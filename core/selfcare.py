# -*- coding: utf-8 -*-
r"""core/selfcare.py — АПТЕЧКА ДОМА: Марфа ставит модули сама (22.11;
круг 39 — аудит 426-440 Создателя, день-19).

Живой прогон станции (доклад Создателя): «ПОчему ты сам не установишь?» —
а потом руками был запущен pip из C:\Users\User, который ответил
«Requirement already satisfied … python311\lib\site-packages» — и Марфа
всё равно не увидела cv2. Два корня одной беды:

1. ГОЛЫЙ pip НА WINDOWS — ЧУЖОЙ PIP. `pip` без пути берётся из PATH и
   принадлежит СИСТЕМНОМУ Python, а дом живёт в venv (C:\Marfa\venv).
   Единственно верный путь — pip СВОЕГО интерпретатора:
   sys.executable -m pip. Это и делает аптечка.

2. КОД ЕЗДИТ GIT'ОМ, ЗАВИСИМОСТИ — НЕТ. sync_and_test подтягивал
   коммиты, но requirements.txt не исполнялся. Лечение вторым концом —
   sync_and_test.py ставит зависимости вместе с кодом.

ГРАНИЦЫ АПТЕЧКИ (безопасность; круг 39 — whitelist имён НЕ граница
содержимого, аудит 426-427):
- WHITELIST: только модули из config.APTEKA_PINNED (единый источник
  круга 39: cv2/mss/PIL/sounddevice/pyautogui + pyperclip/psutil,
  чьи обещания «аптечка поставит сама» раньше были ложью — Ф184);
  «поставь <что угодно из интернета>» — не команда аптечке;
- только pip, только PyPI-пакеты по имени, без URL, без shell=True:
  список аргументов, а не строка;
- --isolated: pip НЕ видит ни PIP_* окружения (INDEX_URL,
  EXTRA_INDEX_URL, TRUSTED_HOST, TARGET, PREFIX), ни pip.conf —
  источник и цель установки не подменить снаружи;
- --only-binary=:all: sdist невозможен ВООБЩЕ, на любой глубине
  дерева зависимостей — setup.py/build-backend чужого пакета не
  исполняется с правами процесса дома (компрометация upstream больше
  не равна исполнению кода в доме);
- свой интерпретатор — ПО ФАКТУ (аудит 429), а не надеждой: если дом
  запущен не из venv дома — честный отказ, аптечка не лечит систему;
- замок: два параллельных «проверь камеру» — один pip в один venv
  (аудит 430), таймаут убивает ДЕРЕВО — внуки pip не переживают
  «не смогла» (433);
- истина установки — ИМПОРТ ПОСЛЕ pip, а не код возврата; диагноз
  ТРЁХЗНАЧНЫЙ (аудит 431): absent / broken / shadowed — «модуля нет»,
  «модуль падает», «модуль-самозванец в корне дома перекрывает пакет»
  лечатся по-разному, прежде все три назывались «нет»;
- каждая установка — запись в журнал стража (аудит 434).

Швы для тестов: _module_status / _run_pip / interpreter_is_ours —
tests/test_selfcare.py и test_krug39_circle.py подменяют их, реальный
pip в тестах не живёт.
"""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
import sysconfig
import threading
import time
from pathlib import Path

from core import config

INSTALL_TIMEOUT_SEC = config.APTEKA_TIMEOUT_SEC   # opencv+numpy — десятки МБ

_install_lock = threading.Lock()          # один pip за раз (аудит 430)


def _pin(import_name: str) -> tuple:
    """(pip-пакет, пиннинг|None[, sha256|None]) из config.APTEKA_PINNED.
    Незнакомое имя — (имя, None): ensure_module откажет ДО pip."""
    rec = config.APTEKA_PINNED.get(import_name)
    return tuple(rec) if rec else (import_name, None)


def interpreter_is_ours() -> bool:
    """Интерпретатор процесса — из venv ДОМА (аудит 429): аптечка,
    запущенная системным питоном, ставила бы в систему — ровно та
    беда, ради которой модуль написан. Шов для тестов."""
    try:
        return Path(sys.executable).resolve().is_relative_to(
            Path(config.HOME_DIR).resolve())
    except Exception:
        return False


def module_status(import_name: str) -> tuple:
    """Трёхзначный диагноз (аудит 431): (статус, версия|None,
    ошибка|путь|None). Статусы: ok / absent / broken / shadowed.
    Прежде module_version глотал любые исключения: битый cv2 (DLL,
    зависимости) выглядел «отсутствующим» — аптечка переустанавливала
    стоящее и советовала ставить руками. Shadowed: cv2.py в корне
    дома (созданный run_python) стоит в sys.path раньше site-packages
    — ensure_module докладывала «поставила, версия ?», камера мертва.
    Шов для тестов."""
    try:
        mod = importlib.import_module(import_name)
    except ImportError as e:
        # ImportError про САМО имя — модуля нет; про чужое имя
        # (не хватает зависимости) — модуль есть, но болен
        if import_name in str(e):
            return "absent", None, None
        return "broken", None, "%s: %s" % (type(e).__name__, e)
    except Exception as e:                # модуль есть, но падает при подъёме
        return "broken", None, "%s: %s" % (type(e).__name__, e)
    ver = str(getattr(mod, "__version__", "")).strip() or "?"
    f = getattr(mod, "__file__", None)
    if f:
        try:
            purelib = Path(sysconfig.get_paths()["purelib"]).resolve()
            if not Path(f).resolve().is_relative_to(purelib):
                return "shadowed", ver, str(f)
        except Exception:
            pass
    return "ok", ver, None


def module_version(import_name: str):
    """Совместимый шов (was: единственная проверка): версия модуля
    или None. Новые потребители зовут module_status — три диагноза."""
    status, ver, _ = module_status(import_name)
    return ver if status == "ok" else None


def _kill_tree(proc: subprocess.Popen) -> None:
    """Убийство дерева pip (симметрично repair/hands/customtools):
    таймаут убивает и ВНУКОВ — сборка/компилятор не продолжают качать
    и ставить после «не смогла» (аудит 433)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, timeout=10)
        else:
            try:
                os.killpg(os.getpgid(proc.pid), 9)
            except (OSError, PermissionError):
                proc.kill()
    except Exception:
        pass


def _run_pip(cmd: list, timeout: float) -> tuple:
    """Исполнить pip СВОЕГО интерпретатора (шов для тестов).

    Список аргументов без shell — никакой интерполяции текста Создателя
    или мозга в командную строку. Возвращает (код, вывод). Таймаут —
    НЕ диагноз (аудит 439: «сеть, наверное, спит» — гадание; виноват
    мог быть компилятор, диск, антивирус): честный текст факта —
    «не дождалась, установку остановила»."""
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace",
                             start_new_session=(os.name != "nt"))
        try:
            out, _ = p.communicate(timeout=timeout)
            return p.returncode, (out or "")
        except subprocess.TimeoutExpired:
            _kill_tree(p)
            p.communicate()
            return 124, ("не дождалась установки за %d с — установку "
                         "остановила; виной мог быть и не только канал: "
                         "скажи «проверь модуль %s» ещё раз"
                         % (int(timeout), cmd[-1].split("==")[0]))
    except Exception as e:
        return 2, repr(e)


def _pip_flags() -> list:
    """Граница содержимого (аудит 426-427): --isolated гасит PIP_*
    окружение И pip.conf (источник и цель не подменить), --no-cache-dir
    не оставляет скачанного, --only-binary=:all: запрещает sdist —
    setup.py чужого пакета не исполняется в доме ни на каком уровне
    дерева зависимостей."""
    return ["--no-input", "--disable-pip-version-check", "--isolated",
            "--no-cache-dir", "--only-binary=:all:"]


def pip_command(import_name: str) -> list:
    r"""Команда установки ИМЕННО В ОКРУЖЕНИЕ ДОМА (границы — _pip_flags).

    sys.executable — интерпретатор, в котором живёт этот процесс:
    на станции это C:\Marfa\venv\Scripts\python.exe. Пиннинг: когда
    Создатель пришлёт pip freeze станции, версия вписывается в
    config.APTEKA_PINNED — и команда начнёт ставить ровно её (можно и
    sha256 третьим элементом — добавится --require-hashes --no-deps)."""
    pkg, pin = _pin(import_name)[:2]
    spec = ("%s==%s" % (pkg, pin)) if pin else pkg
    cmd = [sys.executable, "-m", "pip", "install"] + _pip_flags()
    rec = _pin(import_name)
    if len(rec) > 2 and rec[2]:
        cmd += ["--require-hashes", "--no-deps",
                "%s==%s--hash=sha256:%s" % (pkg, pin, rec[2])]
    else:
        cmd.append(spec)
    return cmd


def manual_command(import_name: str) -> str:
    """Человеческая команда для Создателя — если аптечка не справилась.
    Те же границы, что у аптечки (изолированный бинарный pip своего
    venv). Путь в кавычках: пробелы в пути Windows не ломают команду."""
    pkg = _pin(import_name)[0]
    return '"%s" -m pip install %s %s' % (
        sys.executable, " ".join(_pip_flags()), pkg)


def _audit(import_name: str, ok: bool, note: str) -> None:
    """Установка — значимое действие дома: запись в журнал стража
    (аудит 434: прежде не оставалось следа вообще). Тихо."""
    try:
        from safety import guard
        guard.decide(guard.Verdict("LOW" if ok else "HIGH",
                                   "allow" if ok else "deny",
                                   "аптечка %s: %s" % (import_name, note),
                                   "selfcare.pip"),
                    {"module": import_name, "ok": ok})
    except Exception:
        pass


def ensure_module(import_name: str,
                  timeout: float = INSTALL_TIMEOUT_SEC) -> dict:
    """Модуль есть? Нет — поставить самому и доложить фактами.

    Возвращает отчёт (только простые значения — он ложится в чат):
    ok — модуль импортируется ПОСЛЕ всех попыток;
    already — был ещё до аптечки;
    version / secs / pkg / rc / tail — чем лечили и что вышло;
    why — "not_whitelisted" (модуль дому не знаком) или
          "outside" (аптечка живёт не в venv дома — ставить отказываюсь);
    status — диагноз ПОСЛЕ всех попыток: ok/absent/broken/shadowed
    (трёхзначная правда аудита 431: «ставить» лечит только absent).
    """
    status, ver, err = module_status(import_name)
    if status == "ok":
        return {"ok": True, "already": True, "version": ver, "secs": 0.0,
                "import_name": import_name, "pkg": _pin(import_name)[0],
                "rc": None, "tail": "", "why": None, "status": "ok"}
    if import_name not in config.APTEKA_PINNED:
        return {"ok": False, "already": False, "version": None, "secs": 0.0,
                "import_name": import_name, "pkg": import_name,
                "rc": None, "tail": "", "why": "not_whitelisted",
                "status": status}
    pkg = _pin(import_name)[0]
    if not interpreter_is_ours():
        _audit(import_name, False, "вне venv дома — отказ")
        return {"ok": False, "already": False, "version": None, "secs": 0.0,
                "import_name": import_name, "pkg": pkg, "rc": None,
                "tail": "", "why": "outside", "status": status}
    with _install_lock:                   # один pip в один venv (аудит 430)
        progress_note = ("аптечка: ставлю %s в свой venv — пакет тяжёлый, "
                         "до %d минут, обычно быстрее…"
                         % (pkg, int(timeout // 60)))
        try:
            from core import progress
            progress.stage(progress_note)   # эфир честен о времени (432)
        except Exception:
            pass
        t0 = time.time()
        cmd = pip_command(import_name)
        rc, out = _run_pip(cmd, timeout)
        secs = time.time() - t0
        # истина — импорт, а не код возврата pip
        status2, ver2, err2 = module_status(import_name)
        tail = "" if status2 == "ok" else _tail(out)
        ok = status2 == "ok"
        _audit(import_name, ok,
               "поставила за %.0f с" % secs if ok else
               "не смогла (rc=%s, статус=%s)" % (rc, status2))
        return {"ok": ok, "already": False,
                "version": ver2 if ok else None,
                "secs": round(secs, 1), "import_name": import_name,
                "pkg": pkg, "rc": rc, "tail": tail, "why": None,
                "status": status2}


def _tail(text: str, lines: int = None) -> str:
    """Хвост вывода pip для отчёта: полезная строка ошибки чаще выше
    прежних 4 строк (аудит 438) — потолок задаёт config.APTEKA_TAIL_LINES."""
    n = lines if lines is not None else config.APTEKA_TAIL_LINES
    return "\n".join((text or "").strip().splitlines()[-n:])


def render_report(rep: dict) -> str:
    """Отчёт аптечки одной строкой — для чата и самотеста камеры.
    КРУГ 39: совет строится по ФАКТАМ отчёта (аудит 437: при провале
    любого модуля прежде подставывался fallback «cv2» — для mss и
    pyautogui совет был ложным), диагнозы absent/broken/shadowed
    лечатся по-разному — «поставь руками» лечит только absent."""
    if rep.get("ok") and rep.get("already"):
        return "модуль %s уже стоит (%s)" % (rep.get("pkg"), rep.get("version"))
    if rep.get("ok"):
        return ("поставила сама за %.0f с (%s %s)"
                % (rep.get("secs", 0.0), rep.get("pkg"),
                   rep.get("version") or ""))
    if rep.get("why") == "not_whitelisted":
        return ("модуль «%s» дому не знаком — аптечка ставит только своё "
                "из requirements.txt" % rep.get("pkg"))
    if rep.get("why") == "outside":
        return ("аптечка живёт не в venv дома — ставить в чужой Python "
                "отказываюсь (урок 22.11: системный site-packages). "
                "Запусти дом из venv дома и попроси снова")
    if rep.get("rc") == 124:
        return str(rep.get("tail") or "не дождалась установки")
    status = rep.get("status")
    if status == "broken":
        tail_lines = [l for l in str(rep.get("tail") or "").splitlines()
                      if l.strip()]
        why = tail_lines[-1] if tail_lines else "причина — в журнале аптечки"
        return ("модуль %s СТОИТ, но падает при подъёме: %s — переустановка "
                "не поможет, расскажи архитектору (это не «модуля нет»)"
                % (rep.get("import_name"), why))
    if status == "shadowed":
        return ("модуль %s перекрыт файлом-самозванцем вне site-packages — "
                "аптечка бессильна: убери файл-двойник, настоящий пакет "
                "уже стоит" % rep.get("import_name"))
    why = rep.get("tail") or ("код %s" % rep.get("rc"))
    return ("не смогла: %s — поставь руками: %s"
            % (why, manual_command(str(rep.get("import_name") or
                                       rep.get("pkg") or "cv2"))))

