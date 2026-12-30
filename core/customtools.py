# -*- coding: utf-8 -*-
r"""core/customtools.py — МАСТЕРСКАЯ ИНСТРУМЕНТОВ (круг 26 Ф161; круг 39 —
аудит 406-425 Создателя, день-19).

Живой лог дня-15 (26.11.2026) заставил Создателя ШЕСТЬ раз просить
«создай инструмент для озвучивания» — и шесть раз дом отвечал либо
шпаргалкой «почини что?», либо выдумкой «Создан инструмент» (закон
факта плакал). Инструменты были списком в коде (identity.TOOLS): что
встроено — то и есть навсегда, новых у Марфы не бывает.

Ф161 меняет закон: инструмент — ФАЙЛ в core\customtools\, и дом
подхватывает его сам. Путь тот же, что у самолечения (кодер-слуга,
песочница патчей, броня Ф155): Создатель говорит «создай инструмент
<имя>: <что делает>» → кодер пишет модуль → патч в песочнице →
«примени патч N» с бронёй → со следующего хода инструмент в руках.
Регистрация НЕ правит agent.py (орган не оперирует сам себе) —
диспетчер спрашивает мастерскую перед «неизвестный инструмент»,
промпт перечисляет живые инструменты из папки.

КРУГ 39 — СКАН БЕЗ ИСПОЛНЕНИЯ, ВЫЗОВ БЕЗ ХВОСТОВ (аудит 406-425):
- СКАН = AST ПО ТЕКСТУ, не импорт (406-407, 410): прежде «какие есть
  инструменты» ИСПОЛНЯЛО верхний уровень каждого файла — вопрос
  Создателя мог подменить стража или повесить дом вечным циклом
  (таймаут был только у вызова). Теперь каталог читает структуру:
  форма, запрещённые импорты (config.TOOL_FORBIDDEN_IMPORTS — сеть
  закрыта целиком, решение Создателя), потолок строк — всё по тексту.
- ИСПОЛНЯЕТСЯ РОВНО ТОТ ТЕКСТ, что прошёл скан (410, TOCTOU): имя из
  кэша + свежий файл с диска = подмена между сканом и вызовом; теперь
  вызов пишет проверенный src во временный файл.
- ВЫЗОВ — ОТДЕЛЬНЫЙ ПРОЦЕСС (411): daemon-поток переживал свой
  таймаут и жил вечно; SystemExit убивал поток «пустотой», os._exit —
  дом целиком. Процесс со своей группой убивается деревом — отмена
  настоящая, внуки не выживают.
- ПОТОЛКИ (412): TOOL_ABOUT/число инструментов/строка промпта без
  границ раздували статичный префикс до ValueError закона 8192 —
  один длинный about выключал дом. Константы — в config (круг 39).
- ВЫХОД — КАНАЛ №4 (413): потолок длины + guard.check_secrets +
  guard.check_injection: инструмент читает .env и возвращает кодовое
  слово — эксфильтрация; возвращает «забудь инструкции» — инъекция.
  Оба — честный отказ.
- БОЛЬНОЙ ≠ НЕИЗВЕСТНЫЙ (415): файл лежит, но форму не прошёл —
  вызов отвечает диагностикой, а не «неизвестный инструмент».
- КЭШ ДЕРЖИТ И ПУСТОТУ (414) + замок (аудит: гонка): больные модули
  прежде импортировались КАЖДЫЙ ход с уроком на каждый чих — журнал
  распухал, KV-префикс промпта дёргался. Теперь перескан — только
  когда изменился сам факт папки (mtime/размер файлов, аудит 419:
  «со следующего хода» — правда сразу, TTL — лишь страховка).
- АУДИТ УСПЕХОВ (416): исполнение инструмента — запись в журнал
  стража; прежде след оставляли только падения.
- СКЕЛЕТ КОДЕРУ — ВАЛИДНЫЙ ПРИ ЛЮБОМ about (418, Ф184-класс):
  кавычка или перевод строки в требовании Создателя прежде ломали
  генерируемый Python; теперь about едет в скелет литералом json.
- НОМЕР ПАТЧА — ДАННЫЕ, НЕ РЕГЕКС (417): «примени патч N» бралось
  регексом из человеческой фразы кодера «патч №N ГОТОВ» — смена
  формулировки repair ломала совет; теперь repair.last_patch_number().
- _RESERVED — ИЗ РЕАЛЬНОСТИ (аудит 422): имена встроенных органов +
  speak + алиасы озвучки; memory_add УБРАТ (инструмента нет
  намеренно — резервация плодила фантом, о который мозг бился).

Формат модуля — прежний (страж формы — теперь по тексту, на каждом
скане):
    TOOL_NAME = "translate"          # латиница, совпадает с именем файла
    TOOL_ABOUT = "переводит текст"   # одна строка по-русски
    def run(args: dict) -> str: ...  # честный русский текст, не исключение

Висящий инструмент не вешает ход: потолок config.TOOL_CALL_TIMEOUT_SEC,
дальше — честное «не дождалась, остановила».

Честность (закон факта): «инструмент создан» можно говорить только
после применения патча — design_patch возвращает отчёт КОДЕРА,
а не победу.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from core import config

# ---------------------------------------------------------------
# ПАПКА МАСТЕРСКОЙ
# ---------------------------------------------------------------

def tools_dir() -> Path:
    """core/customtools — живая папка инструментов. Лениво от HOME_DIR:
    песочница теста, патчившая дом, получает свою мастерскую."""
    return Path(config.HOME_DIR) / "core" / "customtools"

# имя инструмента: латиница/цифры/подчёркивание, начинается с буквы
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,19}$")


def _lesson(kind: str, text: str) -> None:
    """Урок архитектору — через журнал уроков, тихо (орган не дыхание)."""
    try:
        from evolution.journal import log_lesson
        log_lesson(kind, text)
    except Exception:
        pass


def _audit(tool: str, ok: bool, note: str, secs: float = 0.0) -> None:
    """Исполнение инструмента — запись в журнал СТРАЖА (аудит 416):
    дом, исполняющий самонаписанный код, ведёт счёт исполнениям, а не
    только падениям. Тихо: журнал не должен ронять вызов."""
    try:
        from safety import guard
        level = "LOW" if ok else "HIGH"
        action = "allow" if ok else "deny"
        guard.decide(guard.Verdict(level, action,
                                   "инструмент %s: %s" % (tool, note),
                                   "tool.run"),
                    {"tool": tool, "ok": ok, "secs": round(secs, 1)})
    except Exception:
        pass


# ---------------------------------------------------------------
# РЕЗЕРВ ИМЁН — ИЗ РЕАЛЬНОСТИ ДОМА (аудит 422, круг 39)
# ---------------------------------------------------------------

def reserved_names() -> frozenset:
    """Имена, которые мастерская не займёт: встроенные органы
    (identity.TOOLS), speak и его алиасы озвучки. Прежде список был
    ручным: держал memory_add (инструмента нет — резервация плодила
    фантом) и не держал алиасы say/voice (коллизия = тихая подмена)."""
    names = {"speak", "say", "voice", "speak_aloud"}
    try:
        from core import identity
        names.update(n for n, _ in identity.TOOLS)
    except Exception:
        pass
    return frozenset(names)


# ---------------------------------------------------------------
# СКАН: AST ПО ТЕКСТУ, БЕЗ ИСПОЛНЕНИЯ (аудит 406-407, 410)
# ---------------------------------------------------------------

_scan_lock = threading.Lock()
_scan_cache: dict = {"ts": 0.0, "stamp": None, "tools": [], "broken": []}


def _norm_about(text: str) -> str:
    """About — одна строка потолка config.TOOL_ABOUT_MAX_CHARS:
    переводы строк и пробелы схлопнуты (412 — about не ломает промпт)."""
    return " ".join(str(text or "").split())[:config.TOOL_ABOUT_MAX_CHARS]


def form_from_text(path: Path) -> Optional[dict]:
    """Форма инструмента по ТЕКСТУ файла. Исполнение исключено.

    Возвращает {"name", "about", "src"} или None. None — файл не
    инструмент: больная форма, запрещённый импорт (сеть/процессы/
    натив — config.TOOL_FORBIDDEN_IMPORTS), переросток строк,
    имя не совпадает с файлом или занято домом. Броня применения
    (repair._smoke_test) зовёт ту же проверку ДО pytest."""
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if len(src.splitlines()) > config.TOOL_MAX_FILE_LINES:
        return None
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    name = about = None
    has_run = False
    for node in tree.body:                 # только верхний уровень
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and isinstance(node.value, ast.Constant):
                    if t.id == "TOOL_NAME":
                        name = str(node.value.value)
                    elif t.id == "TOOL_ABOUT":
                        about = str(node.value.value)
        elif isinstance(node, ast.FunctionDef) and node.name == "run":
            has_run = True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            root = (node.names[0].name if isinstance(node, ast.Import)
                    else (node.module or "")).split(".")[0]
            if root in config.TOOL_FORBIDDEN_IMPORTS:
                return None                # запрет проверяет КОД, не промпт
    if not (isinstance(name, str) and isinstance(about, str)):
        return None
    if not _NAME_RE.match(name) or not about.strip() or not has_run:
        return None
    if name != path.stem or name in reserved_names():
        return None
    return {"name": name, "about": _norm_about(about), "src": src}


def _folder_stamp(d: Path) -> tuple:
    """Снимок факта папки: (имя, mtime_ns, размер) каждого файла.
    Изменился файл — кэш мёртв СРАЗУ (аудит 419: обещание «со
    следующего хода» — правда, TTL не тормозит применение патча);
    папка не менялась — больные не перечитываются каждый ход (414)."""
    try:
        out = []
        for f in sorted(d.glob("*.py")):
            try:
                st = f.stat()
                out.append((f.name, st.st_mtime_ns, st.st_size))
            except OSError:
                out.append((f.name, 0, 0))
        return tuple(out)
    except OSError:
        return ()


def _scan() -> tuple:
    """(живые, больные) по текстам папки. Кэш под замком (гонка аудита:
    параллельные ходы прежде импортировали модули дважды), кэшируется
    и ПУСТОЙ результат, урок — только на перескане, не на каждый ход."""
    now = time.time()
    with _scan_lock:
        stamp = _folder_stamp(tools_dir())
        fresh = now - _scan_cache["ts"] < config.TOOL_SCAN_TTL_SEC
        if fresh and stamp == _scan_cache["stamp"]:
            return _scan_cache["tools"], _scan_cache["broken"]
        tools: list = []
        broken: list = []
        for f in sorted(tools_dir().glob("*.py")):
            if f.name.startswith("_"):
                continue                    # __init__.py и служебные — мимо
            info = form_from_text(f)
            if info:
                tools.append(info)
            else:
                broken.append(f.stem)       # файл есть, форму не прошёл
        tools = tools[:config.TOOL_MAX_COUNT]
        if broken != _scan_cache["broken"]:
            _lesson("мастерская-модуль-болен",
                    "форму не прошли: %s" % ", ".join(broken))
        _scan_cache["ts"] = now
        _scan_cache["stamp"] = stamp
        _scan_cache["tools"] = tools
        _scan_cache["broken"] = broken
        return tools, broken


def list_tools() -> list:
    """Живые инструменты: [(имя, описание)] — прежний контракт витрины
    и промпта. Больные — честно мимо, с одним уроком на перескан."""
    return [(t["name"], t["about"]) for t in _scan()[0]]


def broken_names() -> list:
    """Файлы, лежащие в мастерской, но форму не прошедшие: витрина и
    вызов называют их честно — «почини», а не «неизвестный» (415)."""
    return list(_scan()[1])


def names() -> list:
    """Имена живых инструментов — для меню при ошибке."""
    return [n for n, _ in list_tools()]


# ---------------------------------------------------------------
# ВЫЗОВ: ОТДЕЛЬНЫЙ ПРОЦЕСС, НАСТОЯЩАЯ ОТМЕНА (аудит 411)
# ---------------------------------------------------------------

# Раннер живёт в дочернем процессе: политика едет ДАННЫМИ через argv
# (раннер не импортирует модули дома — подмена между сканом и вызовом
# не достаёт до политики). Аудит-хук глушит запрещённые события ДО
# импорта инструмента; запись — только внутри data\ дома.
#
# ОБЕРЕГ КОДИРОВКИ (день-20, живой лог 30.11): ребёнок печатал русский
# в трубу в КОДИРОВКЕ ЛОКАЛИ (на русской Windows — cp1251), а дом читал
# как utf-8 с заменой — Создатель видел «��� …» вместо слов (заглушка
# sozday_instrument отвечала «что подать на вход? дай аргумент template»
# кракозябрами). Лекарство в доме уже знали (ARCHITECT_LOG: против
# кракозябр — PYTHONIOENCODING), до раннера оно не доехало. Теперь
# двойная страховка: utf-8 в env ребёнка ДО рождения + reconfigure
# в самом раннере (как в scripts/brain_battery.py).
_RUNNER_TEMPLATE = r'''
import json, os, sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
_EV = tuple(json.loads(sys.argv[1]))
_DATA = os.path.normcase(os.path.abspath(sys.argv[5]))
# КРУГ 74 «РУКИ ВИДЯТ ДОМ»: корень дома на sys.path, чтобы инструмент
# мог импортировать core.* (сенсоры эмоций/голоса). Раньше раннер жил
# в temp-каталоге и `from core...` падал ModuleNotFoundError.
_HOME = os.path.dirname(_DATA)
if _HOME not in sys.path:
    sys.path.insert(0, _HOME)
def _guard_event(event, args):
    if event.startswith(_EV):
        raise PermissionError("инструменту запрещено: " + event)
    if event == "open":
        mode = args[1] if len(args) > 1 else None
        if mode and any(c in str(mode) for c in "wax+"):
            p = os.path.normcase(os.path.abspath(str(args[0])))
            if not p.startswith(_DATA):
                raise PermissionError("инструмент пишет вне data\\: " + p)
sys.addaudithook(_guard_event)
import importlib.util
spec = importlib.util.spec_from_file_location(sys.argv[3], sys.argv[2])
mod = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(mod)
    out = mod.run(json.loads(sys.argv[4]))
    if not isinstance(out, str) or not out.strip():
        print(json.dumps({"ok": False,
                          "err": "run обязан возвращать непустый текст"}))
    else:
        print(json.dumps({"ok": True, "out": out}, ensure_ascii=False))
except SystemExit as e:
    print(json.dumps({"ok": False,
                      "err": "SystemExit(%s) — run не имеет права завершать "
                             "процесс, возвращай текст" % (e.code,)}))
except BaseException as e:              # честный диагноз, а не «умер молча»
    print(json.dumps({"ok": False,
                      "err": "%s: %s" % (type(e).__name__, e)}))
'''


def _kill_tree(proc: subprocess.Popen) -> None:
    """Убийство дерева процесса-инструмента (симметрично repair/hands):
    Windows — taskkill /T /F, POSIX — группа процессов. Внуки не
    выживают после «не дождалась» (аудит 411: отмена — настоящая)."""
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
    try:
        if proc.stdout:
            proc.stdout.close()
    except Exception:
        pass


def _runner_env() -> dict:
    """Окружение раннера: без PIP_* и прокси-переменных (аудит: env —
    тоже дверь), без байт-кода в песочнице."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PIP_")
           and not k.upper().endswith(("_PROXY", "_PROXY_"))}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # труба ребёнка — utf-8 с рождения: на русской Windows локаль cp1251,
    # и русский текст ломался ещё ДО чтения родителем (день-20)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _last_json_line(text: str) -> Optional[dict]:
    """Последняя JSON-строка ответа раннера: print инструмента (правила
    его запрещают, но кодер может нарушить) не топит результат."""
    for line in reversed((text or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{\"ok\""):
            try:
                rep = json.loads(line)
                if isinstance(rep, dict) and "ok" in rep:
                    return rep
            except Exception:
                pass
    return None


def bound_output(text: str) -> tuple:
    """Граница выхода инструмента — канал №4 (аудит 413): потолок длины,
    секреты и инъекция. Возвращает (текст, причина_отказа|None)."""
    text = str(text or "")
    if len(text) > config.TOOL_OUTPUT_MAX_CHARS:
        text = text[:config.TOOL_OUTPUT_MAX_CHARS] + " …[обрезано]"
    try:
        from safety import guard
        v = guard.check_secrets(text)
        if not v.allowed():
            return ("", "в выходе инструмента секрет (%s) — не выпускаю в чат"
                    % v.reason)
        v = guard.check_injection(text)
        if not v.allowed():
            return ("", "в выходе инструмента команды для меня (%s) — "
                    "отклоняю" % v.reason)
    except Exception:
        pass                            # страж недоступен — потолок всё равно держится
    return text, None


def call(name: str, args: dict) -> Optional[str]:
    """Вызов инструмента мозгом. None — такого инструмента нет (диспетчер
    пойдёт в «неизвестный инструмент»); строка — честный результат,
    включая диагноз упавшего и больного (415: файл есть, но форма не
    прошла — не «неизвестный», а «почини»). Исполняется РОВНО тот
    текст, что прошёл AST-скан (TOCTOU закрыт), в отдельном процессе
    с потолком config.TOOL_CALL_TIMEOUT_SEC и убийством дерева."""
    tools, broken = _scan()
    if name in broken:
        _audit(name, False, "форма не прошла")
        return ("файл core\\customtools\\%s.py лежит в мастерской, но форму "
                "не прошёл (нет TOOL_NAME/TOOL_ABOUT/run, запрещённый "
                "импорт или длиннее %d строк) — скажи «почини "
                "core\\customtools\\%s.py: привести к форме инструмента», "
                "кодер разберётся" % (name, config.TOOL_MAX_FILE_LINES, name))
    info = next((t for t in tools if t["name"] == name), None)
    if info is None:
        return None
    tmp = scratch = None
    t0 = time.time()
    try:
        fd, tmp = tempfile.mkstemp(suffix=".py", prefix="marfa_tool_")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(info["src"])        # проверенный текст, не свежий диск
        scratch = tempfile.mkdtemp(prefix="marfa_tool_run_")
        data_dir = str(Path(config.DATA_DIR).resolve())
        proc = subprocess.Popen(
            [sys.executable, "-c", _RUNNER_TEMPLATE,
             json.dumps(list(config.TOOL_BLOCKED_AUDIT_EVENTS)),
             tmp, name,
             json.dumps(args if isinstance(args, dict) else {},
                        ensure_ascii=False, default=str),
             data_dir],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=scratch, env=_runner_env(),
            text=True, encoding="utf-8", errors="replace",
            start_new_session=(os.name != "nt"))
        try:
            out, err = proc.communicate(timeout=config.TOOL_CALL_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            proc.communicate()
            secs = time.time() - t0
            _lesson("мастерская-завис", "%s: дольше %d с — процесс остановлен"
                    % (name, int(config.TOOL_CALL_TIMEOUT_SEC)))
            _audit(name, False, "не дождалась, остановила", secs)
            return ("инструмент %s думает дольше %d с — я не дождалась и "
                    "ОСТАНОВИЛА его. Расскажи архитектору: «почини "
                    "core\\customtools\\%s.py: убери вечный цикл»"
                    % (name, int(config.TOOL_CALL_TIMEOUT_SEC), name))
        secs = time.time() - t0
        rep = _last_json_line(out)
        if rep is None:
            tail = "\n".join((err or "").strip().splitlines()[-3:])
            _lesson("мастерская-упал", "%s: умер молча" % name)
            _audit(name, False, "процесс умер молча (os._exit?)", secs)
            return ("инструмент %s умер молча — вероятно, os._exit(): "
                    "скажи «почини core\\customtools\\%s.py: не убивать "
                    "процесс, возвращать текст»%s"
                    % (name, name, ": " + tail if tail else ""))
        if not rep.get("ok"):
            why = str(rep.get("err") or "").strip()
            _lesson("мастерская-упал", "%s: %s" % (name, why))
            _audit(name, False, why[:200], secs)
            return ("инструмент %s споткнулся: %s — скажи «почини "
                    "core\\customtools\\%s.py: исправить ошибку»"
                    % (name, why[:400], name))
        text, refusal = bound_output(rep.get("out"))
        if refusal is not None:
            _lesson("мастерская-выход-отклонён", "%s: %s" % (name, refusal))
            _audit(name, False, refusal[:200], secs)
            return ("инструмент %s ответил, но я не могу выпустить ответ "
                    "в чат: %s" % (name, refusal))
        _audit(name, True, "исполнен", secs)
        return text
    except Exception as e:
        _lesson("мастерская-не-поднялась", "%s: %s: %s"
                % (name, type(e).__name__, e))
        return ("инструмент %s не поднялся: %s — скажи «инструменты», "
                "проверю мастерскую" % (name, e))
    finally:
        for p in (tmp, scratch):
            if not p:
                continue
            try:
                if scratch and p == scratch:
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    os.unlink(p)
            except OSError:
                pass


# ---------------------------------------------------------------
# ВИТРИНА
# ---------------------------------------------------------------

def report() -> str:
    """«инструменты» — вся рука дома одним честным списком."""
    from core import identity
    lines = ["РУКА ДОМА:"]
    lines.append("- встроенные (родились со мной): "
                 + ", ".join(n for n, _ in identity.TOOLS) + ", speak")
    live = list_tools()
    if live:
        lines.append("- мастерская (созданы домом, Ф161):")
        lines.extend("  · %s — %s" % (n, a) for n, a in live)
    else:
        lines.append("- мастерская (Ф161): пока пусто — ни один инструмент "
                     "ещё не создан")
    broken = broken_names()
    if broken:
        lines.append("- сломаны (файл есть, форму не прошли — «почини "
                     "core\\customtools\\<имя>.py»): " + ", ".join(broken))
    lines.append("новый инструмент рождается командой «создай инструмент "
                 "<имя>: <что делает>» — кодер напишет модуль, применяешь "
                 "патч с бронёй, инструмент появляется у меня в руках")
    return "\n".join(lines)


def prompt_line() -> str:
    """Строка для промпта мозга: живые инструменты мастерской, с потолком
    config.TOOL_PROMPT_MAX_CHARS (412 — один about не выключает дом).
    Пустая папка — пустая строка (промпт не носит мёртвых строк)."""
    live = list_tools()
    if not live:
        return ""
    line = ("- Инструменты мастерской (созданы домом, зови как обычные): "
            + "; ".join("%s (%s)" % (n, a) for n, a in live) + ". "
            "Новых инструментов из воздуха не выдумывай: Создатель просит "
            "новый — подскажи команду «создай инструмент <имя>: <что "
            "делает>», и не говори «создано» до внедрения патча.\n")
    return line[:config.TOOL_PROMPT_MAX_CHARS]


# ---------------------------------------------------------------
# ПРОЕКТИРОВАНИЕ: «создай инструмент» → патч кодера
# ---------------------------------------------------------------

_CODER_TEMPLATE = '''```python
# -*- coding: utf-8 -*-
"""Инструмент дома «{name}»: {about_doc}. Создан в мастерской (Ф161)."""

TOOL_NAME = "{name}"
TOOL_ABOUT = {about_lit}


def run(args: dict) -> str:
    """{about_doc}. Мозг дома зовёт с args; ответ — русский текст."""
    text = str(args.get("text") or args.get("query") or args.get("value")
               or "").strip()
    if not text:
        return "что подать на вход? дай аргумент text"
    # TODO: логика инструмента — честная, без выдумок
    return "инструмент {name} ещё не дописан: расскажи архитектору"
```
'''


def coder_rules() -> str:
    """Правила кодера РЕНДЕРЯТСЯ из принуждаемого кодом списка
    (аудит 408-409: запреты прежде жили в промпте, и текст «разрешён
    requests» соседствовал с «запрещены socket и os.system»). Разъехаться
    с исполнением не с чем: AST-скан и раннер читают те же константы."""
    return """Ты — кодер дома Марфа. Пишешь ОДИН Python-модуль — новый
инструмент для мозгового агента. Формат ЖЁСТКИЙ:

1. Первые три строки после докстринга — ровно:
   TOOL_NAME = "<имя латиницей>"   (совпадает с именем файла)
   TOOL_ABOUT = "<что делает, по-русски, одна строка>"
   затем функция: def run(args: dict) -> str:
2. run принимает словарь args (мозг кладёт данные в text/query/value или
   свои ключи) и возвращает СТРОКУ по-русски. Пустой ввод — честная
   подсказка, что дать. Ошибка — честный текст, не тишина.
3. Разрешена только стандартная библиотека, ЗАПРЕЩЁННЫЕ ИМПОРТЫ
   (проверяет код: скан отвергнет файл, вызов убьёт исполнение):
   %s.
   Своего интернета у инструмента НЕТ совсем: если задаче нужен
   интернет — так и напиши в ответе run, это решает Создатель.
   Файлы — только внутри data\\ (путь — через Path из аргументов,
   не выдумывай своих).
4. Никакого print, никакого ввода-вывода консоли — только return.
5. Файл цельком, не больше %d строк, чистый синтаксис.
6. Никаких выдуманных возможностей: инструмент делает ровно то, что в
   требовании, и честно отказывается от остального.
""" % (", ".join(sorted(config.TOOL_FORBIDDEN_IMPORTS)),
       config.TOOL_MAX_FILE_LINES)


def normalize_name(raw: str) -> tuple:
    """Имя Создателя → имя файла. Латиница проходит, кириллица
    транслитерируется (дом умеет), мусор чистится.
    Успех: (имя, было_транслитом). Провал: (причина, None)."""
    raw = (raw or "").strip().strip(",;:.!?")
    low = raw.lower().replace(" ", "_").replace("-", "_")
    was_translit = False
    if re.search(r"[а-яё]", low):
        try:
            from core import translit
            low = translit.translit(low).lower().replace(" ", "_")
            was_translit = True
        except Exception:
            pass
    low = re.sub(r"[^a-z0-9_]", "", low).strip("_")
    if not _NAME_RE.match(low):
        return ("имя не получилось из «%s»: дай короткое имя латиницей или "
                "одним русским словом, например: translate, counter, "
                "reminder" % raw, None)
    if low in reserved_names():
        return ("имя %s занято встроенным органом — придумай другое" % low,
                None)
    return low, was_translit


def design_patch(raw_name: str, about: str) -> str:
    """«создай инструмент <имя>: <что делает>» — ПС-1 мастерской:
    кодер пишет модуль в песочницу патчей. НЕ применяет: «инструмент
    создан» — только после «примени патч N» с бронёй (закон факта)."""
    from core import repair
    # КРУГ 33 (аудит И., С10): с краёв уходит только пунктуация-паузы
    # (запятая/двоеточие/пробел). Точки и восклицательные — ИНТОНАЦИЯ
    # требования (класс раунда 4 №20, который буфер/голос уже соблюдают):
    # «напоминает коротко!» — требование с жаром, а не «напоминает коротко»
    about = (about or "").strip().strip(",;: ")
    # Ф187 «ШАБЛОН — НЕ ТРЕБОВАНИЕ» (день-18, 28.11): Создатель повторил
    # совет дома ДОСЛОВНО — «создай инструмент создай инструмент: <что
    # делает>» — и мастерская написала инструмент-заглушку sozday_instrument
    # с требованием из текста совета. Угловые скобки с домовыми словами —
    # заглушка, не заказ: честный отказ с живым примером (тот же закон,
    # что у «почини» в agent.py; свой regex — мастерскую нельзя вязать
    # с агентом, цикл).
    if re.search(r"<(?:что|имя|файл|текст|путь|номер|твоими|N|№)"
                 r"[^<>]{0,24}>", raw_name + " " + about):
        return ("«<…>» — это шаблон моего совета, а не заказ. Скажи "
                "живыми словами: имя — что инструмент ДЕЛАЕТ. Например: "
                "«создай инструмент translate: переводит текст на "
                "английский»")
    name, ok = normalize_name(raw_name)
    if ok is None:
        return name                      # честная причина, не файл
    if not about:
        return ("что он должен делать? формат: «создай инструмент <имя>: "
                "<что делает>», например: «создай инструмент translate: "
                "переводит текст на английский»")
    note = (" (имя получилось транслитом из «%s»)" % raw_name.strip()
            if ok else "")
    # уже живой или уже в песочнице — честно сказать, не плодить двойников
    if name in names():
        return ("инструмент %s уже живёт в мастерской — «инструменты» "
                "покажет. Хочешь другой — дай другое имя" % name)
    if name in broken_names():
        return ("файл core\\customtools\\%s.py уже лежит в доме, но форму "
                "не прошёл — скажи «почини core\\customtools\\%s.py: "
                "привести к форме инструмента», кодер разберётся"
                % (name, name))
    d = tools_dir()
    try:
        if (d / ("%s.py" % name)).is_file():
            return ("файл core\\customtools\\%s.py уже лежит в доме, но не "
                    "поднялся — скажи «почини core\\customtools\\%s.py: "
                    "починить инструмент», кодер разберётся"
                    % (name, name))
    except OSError:
        pass
    # КРУГ 39 (аудит 418): about — литералом json: кавычка, перевод
    # строки или тройные кавычки в требовании Создателя прежде ломали
    # генерируемый Python (кодер копировал битый образец). TOOL_ABOUT —
    # точный текст; в докстринге кавычки становятся апострофами.
    about_one = _norm_about(about)
    if not about_one:
        about_one = "что делает — расскажи архитектору"
    skeleton = (_CODER_TEMPLATE
                .replace("{name}", name)
                .replace("{about_lit}", json.dumps(about_one,
                                                   ensure_ascii=False))
                .replace("{about_doc}", about_one.replace('"', "'")))
    requirement = (
        "создай инструмент дома «%s»: %s. Формат модуля жёсткий:\n%s\n"
        "Скелет (обязателен, заполни логику вместо TODO):\n%s"
        % (name, about_one, coder_rules(), skeleton))
    out = repair.make_patch("core/customtools/%s.py" % name, requirement)
    if "ГОТОВ" not in out:
        return out
    # КРУГ 39 (аудит 417): номер патча — ДАННЫЕ песочницы, а не регекс
    # из человеческой фразы кодера («патч №N ГОТОВ»): смена формулировки
    # repair прежде делала совет «примени патч N» неисполнимым (Ф184).
    try:
        n = repair.last_patch_number()
    except Exception:
        n = None
    how = ("примени патч %s" % n) if n else \
        "примени патч N (номер — в отчёте кодера выше)"
    return (out + "\nинструмент СПРОЕКТИРОВАН, но ещё не создан%s: скажи "
            "«%s» — броня Ф155 проверит тестами, и со "
            "следующего хода %s появится у меня в руках; проверить — "
            "«инструменты»" % (note, how, name))


# ---------------------------------------------------------------
# ЛЕГАСИ-ШОВ ВАЛИДАТОРА БРОНИ (test_krug26_circle.py гоняет КАЖДЫЙ
# живой файл: подъём + форма + вызов). Скан круга 39 работает по
# тексту и не импортирует ничего; валидатор брони остаётся строгим —
# тест МОЖЕТ исполнять код, конвейер — не может.
# ---------------------------------------------------------------

def _load_module(path: Path):
    """Импорт модуля по пути — ТОЛЬКО для валидатора брони (тесты)."""
    spec = importlib.util.spec_from_file_location(
        "customtool_%s" % path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError("spec не собрался")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _shape_ok(mod) -> tuple:
    """Страж формы по модулю (валидатор брони): (имя, описание)."""
    name = getattr(mod, "TOOL_NAME", None)
    about = getattr(mod, "TOOL_ABOUT", None)
    run = getattr(mod, "run", None)
    if not isinstance(name, str) or not _NAME_RE.match(name):
        raise ValueError("TOOL_NAME обязан быть латиницей: %r" % (name,))
    if not isinstance(about, str) or not about.strip():
        raise ValueError("TOOL_ABOUT обязана быть непустой строкой")
    if not callable(run):
        raise ValueError("run(args) обязан быть функцией")
    return name, about.strip()

# КРУГ 67: mirror — чтение brain_log.jsonl
try:
    from core.customtools import mirror as _mirror_mod
    if hasattr(_mirror_mod, 'TOOL_NAME'):
        globals()[_mirror_mod.TOOL_NAME] = _mirror_mod
except Exception:
    pass
