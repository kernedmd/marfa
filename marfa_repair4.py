# -*- coding: utf-8 -*-
r"""
МАРФА — осмотр под присмотром: мозг и панель (четвёртый заход ремонта).

Положите файл в C:\Marfa, рядом со start_marfa.py, и запустите тем же
питоном, которым стартует дом (у вас это venv):

    C:\Marfa\venv\Scripts\python.exe C:\Marfa\marfa_repair4.py

Зачем: старт дома и кнопка 92 поднимают слуг в ОТДЕЛЬНЫХ консолях —
если слуга умирает, окно захлопывается, и текст смерти никто не видит;
ждут они при этом только 120/15 с. Осмотр поднимает панель и мозг сам,
но не в консоли, а с перехваченным выводом в лог — и видит всё: что
сказал умирающий сервер и сколько секунд на самом деле грузится живой.

Что делает:
  Шаг 1 — панель 5001: до 30 с под присмотром. Умирает обычно на
           «No module named flask» — потерянные библиотеки venv,
           их ставит marfa_repair3.py --fix;
  Шаг 2 — мозг 8082: до 600 с под присмотром (30B на CPU грузится
           минутами — старт со своими 120 с мог просто не дождаться);
  Шаг 3 — приговор по каждому: ЖИВ (сколько грузился) / УМЕР (последние
           строки его собственной консоли — это и есть диагноз) /
           НЕ ДОЖДАЛСЯ (процесс жив, но порт молчит).

Под присмотром = вывод пишется в logs\probe_панель_<время>.log и
logs\probe_мозг_<время>.log — в доме появляется первый честный лог
мозга. Поднятого живым слугу НЕ убиваю: мозг и панель остаются
крутиться, старт дома их не тронет («уже жив — не трогаю»).

Окна ожидания меняются переменными среды: MARFA_PANEL_WAIT (30) и
MARFA_BRAIN_WAIT (600), в секундах.

Дом не переписывает: start_marfa.json только читается. Если в команде
мозга до сих пор ядовитый хвост (кавычки терапии §15) — запускать его
бессмысленно, осмотр честно откажется и попросит кнопку 92 или старт
дома. Слепую зону дома ловит отдельно: если в brain_cmd стоит флаг
--cache-reuse, осмотр сам пробует сборку сервера (запускает --help) —
не знает сборка флага, так и скажет ДО подъёма.

Коды выхода: 0 — оба живы (или уже были живы); 1 — кто-то умер или
не дождались (пришлите вывод архитектору); 2 — пробовать не пришлось
(конфига нет или не читается).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(__file__).resolve().parent
CONFIG_FILE = HOME / "start_marfa.json"
LOGS_DIR = HOME / "logs"
LINE = "=" * 62

PANEL_WAIT = 30
try:
    PANEL_WAIT = int(os.environ.get("MARFA_PANEL_WAIT", "30"))
except ValueError:
    pass
BRAIN_WAIT = 600
try:
    BRAIN_WAIT = int(os.environ.get("MARFA_BRAIN_WAIT", "600"))
except ValueError:
    pass

POLL_SECS = 2.0          # как часто щупаем порт
PRINT_EVERY_PANEL = 5.0  # как часто докладываем прогресс панели
PRINT_EVERY_BRAIN = 15.0 # и мозга
TAIL_LINES = 25          # строк хвоста в приговоре «УМЕР»
CAPTURE_TAIL_BYTES = 64 * 1024  # читаем только хвост лога
PROBE_TIMEOUT = 30      # сек на пробу --help сборки сервера

# те же яды, что в start_marfa.py (день-8): кавычки терапии §15
POISON_MARKERS = ("chat-template-kwargs", "--jinja")


def step(msg):
    print("  " + msg)


def read_decoded(data: bytes) -> str:
    for enc in ("utf-8", "cp1251", "cp866"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def tail_lines(path: Path, n: int):
    """Последние n строк растущего лога (без чтения всего файла)."""
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            if size > CAPTURE_TAIL_BYTES:
                f.seek(size - CAPTURE_TAIL_BYTES)
            data = f.read()
    except OSError:
        return []
    return read_decoded(data).splitlines()[-n:]


def probe(port: int, path: str):
    """HTTP-код по пути здоровья; None — порт молчит."""
    url = "http://127.0.0.1:%d%s" % (port, path)
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code       # порт отвечает, но не 200 — тоже информация
    except Exception:
        return None


def human_gb(num_bytes: float) -> str:
    return "%.1f ГБ" % (num_bytes / (1024.0 ** 3))


def parse_cmd(cmd: str, default_port: int, track_model: bool = True) -> dict:
    r"""Из команды достать экзешник, порт (--port) и модель (-m).

    Модель ловим ТОЛЬКО по флагу -m llama-server: в команде панели
    «venv\Scripts\python.exe -m flask ...» тот же -m — питоний запуск
    модуля, не модель (ловить его — сболтнуть ерунду).
    """
    tokens = cmd.split()
    info = {"exe": tokens[0] if tokens else "", "model": None,
            "port": default_port}
    for i, piece in enumerate(tokens):
        if piece == "-m" and i + 1 < len(tokens) and track_model:
            info["model"] = tokens[i + 1]
        elif piece == "--port" and i + 1 < len(tokens):
            try:
                info["port"] = int(tokens[i + 1])
            except ValueError:
                pass
    return info


def resolve(rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute():
        return p
    for cand in (p, HOME / p):
        if cand.exists():
            return cand
    which = shutil.which(rel)  # голое имя из PATH (стенды, системные exe)
    return Path(which) if which else HOME / p


def ram_gb():
    """Физическая память машины (Windows); None — не узнали."""
    try:
        import ctypes
        total = ctypes.c_ulonglong(0)
        if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(
                ctypes.byref(total)):
            return round(total.value / (1024.0 ** 2))  # КБ -> ГБ
    except Exception:
        pass
    return None


def spawn_captured(cmd: str, log_path: Path):
    """Поднять слугу с выводом в файл (без окна консоли — окно убивает
    слугу при закрытии, а нам нужно, чтобы выживший мозг остался жить)."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    f = log_path.open("wb")
    proc = subprocess.Popen(
        cmd, shell=True, cwd=str(HOME), stdout=f,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return proc, f


def supervised(name: str, cmd: str, port: int, health: str,
               wait_secs: float, print_every: float):
    """Поднять и слушать до приговора.

    Возвращает (вердикт, секунд, код_выхода_процесса, путь_лога).
    Вердикт: already | alive | died | timeout.
    """
    code = probe(port, health)
    if code == 200:
        return "already", 0.0, None, None
    if code is not None:
        step("порт %d занят чужим (отвечает %d на %s) — не поднимаю,"
             % (port, code, health))
        return "busy", 0.0, None, None

    stamp = time.strftime("%Y%m%d_%H%M%S")
    log_path = LOGS_DIR / ("probe_%s_%s.log" % (name, stamp))
    step("поднимаю под присмотром; вывод пишется: %s"
         % log_path.relative_to(HOME))
    proc, f = spawn_captured(cmd, log_path)
    t0 = time.time()
    next_print = print_every
    verdict, rc = None, None
    while True:
        if probe(port, health) == 200:
            verdict = "alive"
            break
        rc = proc.poll()
        if rc is not None:
            if probe(port, health) == 200:  # умер ровно после оживания
                verdict = "alive"
            else:
                verdict = "died"
            break
        elapsed = time.time() - t0
        if elapsed >= wait_secs:
            verdict = "timeout"
            break
        time.sleep(min(POLL_SECS, wait_secs - elapsed))
        elapsed = time.time() - t0
        if elapsed >= next_print:
            last = tail_lines(log_path, 1)
            step("%3.0f с: процесс жив%s" % (
                elapsed,
                "; последняя строка: " + last[-1][:70] if last
                else " (лог пока пуст)"))
            next_print += print_every
    elapsed = time.time() - t0
    f.close()  # свой хвост закрываем; живой слуга держит свой и пишет дальше
    return verdict, elapsed, rc, log_path


def precheck(name: str, cmd: str, info: dict):
    """Что можно проверить ДО подъёма — коротко, без гадания."""
    exe_path = resolve(info["exe"]) if info["exe"] else None
    if exe_path is None or not exe_path.exists():
        step("экзешник «%s» НЕ найден — %s не сможет стартовать"
             % (info["exe"], name))
    else:
        step("экзешник: %s — есть" % info["exe"])
    if info["model"]:
        model_path = resolve(info["model"])
        if model_path.exists():
            size = model_path.stat().st_size
            note = ""
            if "30B" in info["model"] and size < 15 * 1024 ** 3:
                note = " — ПОДОЗРИТЕЛЬНО мала для 30B, проверь файл"
            step("модель: %s — есть, %s%s"
                 % (info["model"], human_gb(size), note))
            ram = ram_gb()
            if ram:
                step("памяти в машине: %d ГБ; модели при загрузке нужно"
                     " ~%s и больше" % (ram, human_gb(size)))
        else:
            step("модель: %s — НЕ НАЙДЕНА, сервер умрёт на старте"
                 % info["model"])
    # слепая зона дома: флаг --cache-reuse от старой сборки
    if "--cache-reuse" in cmd and exe_path is not None \
            and exe_path.exists():
        step("в команде есть --cache-reuse — пробую сборку (--help)…")
        try:
            r = subprocess.run([str(exe_path), "--help"],
                               capture_output=True, timeout=PROBE_TIMEOUT,
                               cwd=str(HOME))
            blob = read_decoded(r.stdout) + read_decoded(r.stderr)
            if "cache-reuse" in blob:
                step("сборка флаг знает — это не причина")
            else:
                step("СЛЕПАЯ ЗОНА: сборка НЕ знает --cache-reuse, а флаг"
                     " в команде — сервер умрёт на старте; лекарство:")
                step("открой start_marfa.json и убери из brain_cmd хвост"
                     " « --cache-reuse ЧИСЛО», сохрани")
        except Exception as exc:
            step("проба --help не удалась (%s) — увидим в приговоре"
                 % exc)


def verdict_text(name, verdict, elapsed, rc, log_path, tail, slow_secs):
    """Напечатать приговор; вернуть код выхода для слуги."""
    if verdict == "already":
        step("%s УЖЕ ЖИВ на порту — не трогаю (живого не поднимают"
             " дважды)" % name)
        return 0
    if verdict == "busy":
        step("%s: приговор отложен — разберись, кто сидит на порту" % name)
        return 1
    if verdict == "alive":
        step("%s ЖИВ — ожил за %.0f с; оставлен крутиться" % (name,
                                                              elapsed))
        if log_path is not None:
            step("его лог (впервые честный): %s"
                 % log_path.relative_to(HOME))
        if elapsed > slow_secs:
            step("старт дома ждёт лишь %.0f с — он говорил «НЕ ожил» не"
                 " потому, что %s умер, а потому что не дождался"
                 % (slow_secs, name))
        return 0
    if verdict == "timeout":
        step("%s НЕ ДОЖДАЛСЯ за %.0f с, но ПРОЦЕСС ЖИВ и что-то делает —"
             " вероятно, грузится дольше окна" % (name, elapsed))
        step("хвост его консоли:")
        for ln in tail:
            print("      " + ln)
        step("дай ему больше времени: запусти меня с"
             " MARFA_BRAIN_WAIT=1800 (полчаса)")
        return 1
    # died
    step("%s УМЕР через %.0f с (код выхода %s). Последние строки его"
         " консоли — это и есть диагноз:" % (name, elapsed, rc))
    for ln in tail:
        print("      " + ln)
    blob = "\n".join(tail)
    if "No module named" in blob:
        step("→ потерянная библиотека venv: запусти"
             " marfa_repair3.py --fix — он поставит всё недостающее")
    elif "invalid argument" in blob or "unknown argument" in blob \
            or "unrecognized argument" in blob:
        step("→ флаг не знает сборка сервера: убери его из команды в"
             " start_marfa.json (или смени сборку llama.cpp)")
    elif "bind" in blob.lower() or "in use" in blob.lower():
        step("→ порт занят: вероятно, МОЗГ ОТ ПРЕЖНЕГО СТАРТА всё ещё"
             " грузится в своём окне; подожди, не закрывая его, или"
             " закрой то окно и позови осмотр снова")
    elif "No such file" in blob or "failed to open" in blob \
            or "unable to load" in blob.lower():
        step("→ не найден файл (модель/сборка): проверь путь в команде")
    else:
        step("→ пришли эти строки архитектору — по ним будет видно")
    return 1


def main() -> int:
    print(LINE)
    print("МАРФА — осмотр под присмотром (четвёртый заход ремонта)")
    print(LINE)
    step("Дом: %s" % HOME)
    step("Интерпретатор: %s" % sys.executable)
    step("Окна ожидания: панель %d с, мозг %d с"
         " (меняются MARFA_PANEL_WAIT / MARFA_BRAIN_WAIT)"
         % (PANEL_WAIT, BRAIN_WAIT))
    print(LINE)

    if not CONFIG_FILE.exists():
        step("start_marfa.json не найден рядом со мной.")
        step("запусти один раз старт дома (start_marfa.py) — он создаст"
             " шаблон конфига, — и вернись ко мне")
        return 2
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        step("start_marfa.json не читается: %s" % exc)
        return 2
    if not isinstance(cfg, dict):
        step("start_marfa.json пуст или не словарь — впиши команды"
             " старта дома")
        return 2

    exit_code = 0

    # ---- Шаг 1: панель -------------------------------------------------
    print("Шаг 1. Панель 5001")
    cmd = (cfg.get("panel_cmd") or "").strip()
    if not cmd:
        step("нет команды panel_cmd — нечего поднимать; старт дома"
             " подскажет, что вписать")
        exit_code = max(exit_code, 1)
    else:
        step("команда: %s" % cmd)
        info = parse_cmd(cmd, 5001, track_model=False)
        precheck("панель", cmd, info)
        verdict, elapsed, rc, log = supervised(
            "панель", cmd, info["port"], "/api/status",
            PANEL_WAIT, PRINT_EVERY_PANEL)
        code = verdict_text("панель", verdict, elapsed, rc, log,
                            tail_lines(log, TAIL_LINES) if log else [],
                            15)
        exit_code = max(exit_code, code)
    print(LINE)

    # ---- Шаг 2: мозг ---------------------------------------------------
    print("Шаг 2. Мозг 8082")
    step("если от прежних попыток осталось ОТКРЫТОЕ окно мозга —"
         " закрой его: мне нужен свободный порт")
    cmd = (cfg.get("brain_cmd") or "").strip()
    if not cmd:
        step("нет команды brain_cmd — нечего поднимать; впиши её в"
             " start_marfa.json (или запусти старт дома — шаблон)")
        exit_code = max(exit_code, 1)
    elif any(marker in cmd for marker in POISON_MARKERS):
        step("в команде мозга ЯД (кавычки терапии §15) — запускать"
             " бессмысленно: сервер умрёт на старте")
        step("лекарство уже в доме: кнопка scripts\\92_brain_fix.bat"
             " или старт дома снимут хвост, потом вернись ко мне")
        exit_code = max(exit_code, 1)
    else:
        step("команда: %s" % cmd)
        info = parse_cmd(cmd, 8082)
        precheck("мозг", cmd, info)
        verdict, elapsed, rc, log = supervised(
            "мозг", cmd, info["port"], "/health",
            BRAIN_WAIT, PRINT_EVERY_BRAIN)
        code = verdict_text("мозг", verdict, elapsed, rc, log,
                            tail_lines(log, TAIL_LINES) if log else [],
                            120)
        exit_code = max(exit_code, code)
    print(LINE)

    print("Итог:")
    if exit_code == 0:
        step("оба живы — дом в сборе; чат на панели 5001")
    else:
        step("пришли мне весь этот вывод — по приговорам будет видно,")
        step("что именно лечить: библиотеки (repair3 --fix), флаг"
             " сборки или путь модели")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
