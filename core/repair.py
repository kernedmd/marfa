# -*- coding: utf-8 -*-
r"""core/repair.py — САМОЛЕЧЕНИЕ ДОМА v1+v2 + Ф75 СВОБОДА ВНЕДРЯТЬ СЕБЯ.

Создатель: «надо идти дальше по строению дома, и давать Марфе самой
себя лечить и доделывать, она достаточно умная модель... среди умных
рук у неё есть очень прокачанная модель 7b, которая хорошо знает
питон». qwen2.5-coder-7b-instruct спала в чулане (АРСЕНАЛ: «вернёмся,
когда Марфа начнёт чинить свои кнопки сама») — день наступил.

Пятый слуга-разум — КОДЕР (порт 8085, СЛУГА ПО ВЫЗОВУ, как руки).
Доктрина ролей: МОЗГ (или Создатель) ставит требование, КОДЕР печатает
код, СТРАЖ проверяет, применяет — Создатель ИЛИ сама Марфа (Ф75).
Конвейер:

    «почини <файл>: <что сделать>»
      → файл читается (руки + страж: только внутри дома)
      → кодер поднимается (VRAM-танец: кодер ~4.7 + глаза 3.0 > 6 ГБ,
        глаза присели — та же механика, что у рук)
      → кодер пишет файл ЦЕЛИКОМ в одном блоке ```python
      → страж патча: только .py, лимит строк, AST-синтаксис,
        канарейки, «вернул без изменений» = брак
      → Ф154: рядом рождается patch.diff + счётчики строк в meta —
        «что меняет патч N» говорит дифф и AST, не пересказ LLM
      → патч ложится в data\patches\000N\ — ПЕСОЧНИЦА, не core\
      → кодер ложится, глаза возвращаются (доктором)
      → Создатель: «примени патч N» / Марфа: «внедри патч N» —
        оба пути в ОДНОЙ броне (Ф155): бэкап → запись → тесты
        модуля И привязанные тесты → красные? автоОткат

САМОЛЕЧЕНИЕ v2 (круг 25, Ф154–Ф155):
  - Ф154 «ДИФФ ПАТЧА» — каждый патч несёт unified diff и сводку
    фактов (+N −M строк, имена функций/классов новые/задеты/ушли);
    команды «что меняет патч N» и «покажи патч N»;
  - Ф155 «БРОНЯ ПРИМЕНЕНИЯ» — «примени патч N» получает броню
    «внедри патч N»: дым-тест расширен до привязанных тестов
    (чей тест импортирует модуль — тот и задаёт поведение), красный
    прогон = автоОткат для КОГО УГОДНО, кто трогает дом.

Неприкосновенность (главный закон модуля): make_patch НИКОГДА не пишет
вне data\patches\ — код дома меняет только Создатель своей командой
или Марфа с резолюцией (self_apply), всегда с бэкапом, дым-тестом
и откатом. Мозг получает инструменты code_patch (написать) и
apply_patch (внедрить) с тем же конвейером.

Швы для тестов (tests/test_repair.py подменяет): _ask_coder /
ensure_server / release / _find_model / _smoke_test / _run_pytest —
реальный сервер и настоящий pytest не нужны.
"""
from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

import requests

from core import config, hands, loghygiene, progress
from safety import guard

CODER_PROMPT = (
    "Ты — кодер дома Марфа. Тебе дают файл дома и требование. Верни "
    "ИСПРАВЛЕННЫЙ ФАЙЛ ЦЕЛИКОМ в одном блоке ```python ... ```, без "
    "пояснений до и после.\n"
    "Правила: меняй только то, что требует задание; сохраняй стиль дома "
    "(комментарии по-русски); НЕ УДАЛЯЙ существующие функции и классы; "
    "импорты — только стандартная библиотека и то, что уже используется в "
    "доме (новый импорт допустим, если он нужен и файл от этого рабочий); "
    "файл обязан быть рабочим Python без обрезок.\n"
    "Полная перезапись — твой режим для файлов до 500 строк, когда уверена "
    "в себе; не уверен в целом файле — проси режим блоков (скажи это "
    "словами в начале ответа: РЕЖИМ БЛОКОВ).\n"
    "Контракт: сохрани назначение файла — дома импортируют его целиком."
)

# Указ Создателя 08.12 «КОДЕР БЕЗ ПОТОЛКА 250»: файл больше 500 строк
# (или не влезающий в контекст) правится БЛОКАМИ — файл целиком в промпт
# не едет: сначала контур (номера блоков), потом фрагменты → патч блоками.
CODER_BLOCK_PROMPT = (
    "Ты — кодер дома Марфа, режим БЛОКОВ: файл большой, целиком его не "
    "переписывай. Правь ТОЧЕЧНО — верни патч БЛОКАМИ в одном блоке "
    "```python ... ``` строго по формату, без пояснений:\n"
    "### 1 заменить\nНАЙТИ:\n<точная копия строк из фрагмента, какие менять>"
    "\nЗАМЕНИТЬ:\n<новый код на этом месте>\n"
    "### 2 конец\n<новой код, добавляемый в КОНЕЦ файла>\n"
    "### 3 начало\n<новой код, добавляемый в НАЧАЛО файла>\n"
    "Правила блоков: НАЙТИ — дословные строки из файла (достаточно длинные, "
    "чтобы встретиться в файле ровно один раз); не удаляй существующие "
    "функции и классы; стиль дома — комментарии по-русски; сложную правку "
    "(больше трёх изменений) давай несколькими блоками — их применят по "
    "одному, синтаксис проверяется после каждого."
)

# УКАЗ СОЗДАТЕЛЯ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: новый модуль (до 150 строк)
# Марфа пишет сама — при ЧЁТКОМ ТЗ Архитектора. Кодер пишет С НУЛЯ,
# страж смотрит на результат тем же законом, что и на правки.
CODER_NEW_PROMPT = (
    "Ты — кодер дома Марфа. Тебе дают путь НОВОГО модуля и ТЗ. Создай "
    "модуль ЦЕЛИКОМ в одном блоке ```python ... ```, без пояснений.\n"
    "Правила: до 150 строк; докстринг файла — по-русски: что модуль "
    "делает, кто и когда его зовёт; стиль дома — комментарии "
    "по-русски; импорты — только стандартная библиотека и то, что уже "
    "живёт в доме; делай ровно то, что требует ТЗ — не больше и не "
    "меньше; модуль обязан быть рабочим Python без обрезок."
)

# К11 аудита-6: у конвейера СВОЙ неприкосновенный список. Страж пускает
# repair в тело дома (замок immutable — для рук; у ремонта бэкап и
# дым-тест), значит сам repair обязан отказываться от ядра: кодер 7B,
# ведомый инъекцией в требовании, не переписывает стража легальным
# путём «почини safety/guard.py: …». Defence in depth: замок в guard +
# отказник в repair. К7 туда же: тесты не патчит кодер — иначе мозг
# прописывает себе оракул исполнения (tests/test_x.py с кодом на
# уровне модуля исполняется прогоном pytest).
# УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: core/config.py СНЯТ с этого списка —
# правится без согласования (порты, пути, параметры модели — значения);
# граница теперь ДРУГАЯ: набор имён верхнего уровня (API) —
# неприкосновенен, закон держит _check_config_api ниже: убрать константу
# или добавить новую — уже архитектурное решение, не правка.
REPAIR_IMMUTABLE = (
    "safety/",                # страж и журнал аудита
    "core/creator_gate.py",   # калитка слова Создателя
    "core/hands.py",          # руки — инструмент, не цель патча
    "core/repair.py",         # сам конвейер
    "tests/",                 # броня не патчится тем, кого она проверяет
)

# В14 аудита-6: два параллельных make_patch — один номер патча и двойной
# VRAM-танец (release() первого убивает кодера второго посреди генерации).
# Дом делает ходы по очереди, но панель и мост могут позвать одновременно.
_CONV_LOCK = threading.Lock()


# ---------------------------------------------------------------
# Слуга по вызову: подъём и укладывание (VRAM-танец с глазами)
# ---------------------------------------------------------------

def server_alive() -> bool:
    """Жив ли сервер кодера (8085)."""
    try:
        return requests.get(config.CODER_URL + "/health",
                            timeout=3).status_code == 200
    except Exception:
        return False


def model_present() -> bool:
    """Публичная правда о чулане кодера (круг 40, аудит 471): тело модели
    на диске? Зеркало (identity.coder_note) спрашивает этим именем —
    приватная щель _find_model закрыта для чужих модулей; «слуга по
    вызову» и «слуга готов» — разные состояния, и зеркало обязано их
    различать (модель есть ≠ бинарник llama-server в сборке ≠ сервер
    поднят)."""
    try:
        return _find_model() is not None
    except Exception:
        return False


_MODEL_PREFS = ("Q4_K_M", "Q4_K_S", "Q5_K_M", "Q5_K_S", "Q3_K_M", "IQ4",
                "Q6_K", "Q8_0", "F16")


def _find_model() -> Optional[Path]:
    """Найти тело кодера в чулане. АРСЕНАЛ зовёт его qwen2.5-coder-7b
    -instruct; точное имя файла/квант могло измениться — ищем по шаблону.
    Н6 аудита-6: алфавитная сортировка брала первый по имени — мог быть
    худший квант или обрезанный недокачанный файл (180 с подъёма и отказ).
    Теперь порядок по предпочтению квантов + целостность: тело меньше
    100 МБ — не кодер-7B, а мусор, в чулане не считается.
    Нет — None, честно (чинить нечем)."""
    cands = sorted(config.MODELS_DIR.glob("*coder*7b*.gguf"))
    if not cands:
        cands = sorted(config.MODELS_DIR.glob("*coder*.gguf"))

    def _rank(p: Path) -> tuple:
        up = p.name.upper()
        for i, q in enumerate(_MODEL_PREFS):
            if q in up:
                return (0, i)
        return (1, 0)

    cands.sort(key=_rank)
    for p in cands:
        try:
            if p.stat().st_size >= 100 * 1024 * 1024:
                return p
        except OSError:
            continue
    return None


CODER_NGL = 99                # С11 аудита-6: константы подъёма — не магия
CODER_THREADS = 2             # в строке запуска
CODER_TEMPERATURE = 0.1       # и в запросе


def _spawn_server(model: Path) -> None:
    """Поднять сервер кодера в отдельной консоли — как старт дома.
    Кодер — текстовая модель: без --mmproj, в отличие от глаз и рук.
    В13 аудита-6: БЕЗ shell=True — имя модели было интерполяцией %s в
    строку shell: файл models/coder7b";команда;".gguf исполнял бы
    произвольную команду при следующем подъёме. Список аргументов."""
    exe = config.HOME_DIR / "llama.cpp" / "llama-server.exe"
    cmd = [str(exe), "-m", str(model),
           "-ngl", str(CODER_NGL), "-c", str(config.CODER_CTX_TOKENS),
           "-t", str(CODER_THREADS), "--temp", str(CODER_TEMPERATURE),
           "--host", "127.0.0.1", "--port", str(config.PORT_CODER)]
    subprocess.Popen(cmd, cwd=str(config.HOME_DIR),
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def ensure_server(wait_secs: Optional[float] = None) -> tuple:
    """Поднять кодера: (жив ли, честная сводка действий).

    VRAM-танец остался только у кодера (Руки v2 «единое зрение»
    больше не танцуют — работают на координатах глаз): кодер ~4.7 ГБ
    + глаза ~3.0 ГБ > 6 ГБ — глаза присаживает на время патча,
    после задачи release() возвращает их доктором.

    КРУГ 36 (аудит 269–271): «глаза присели» — теперь ФАКТ, а не
    догадка. Прежде ложный stop_llama означал «не смогла уложить»,
    «psutil не стоит» и «глаз не было» одновременно — и ensure_server
    просто ШЁЛ ДАЛЬШЕ: спавнил кодера в ещё занятые 6 ГБ → OOM
    посреди патча. Теперь танец ОТКАЗЫВАЕТСЯ, если глаза не
    уложились: патч не начат — лучше честный отказ, чем мёртвый
    посреди работы орган.
    """
    from core.vram import lay_down

    def _return_eyes(notes: list) -> None:
        """К13 аудита-6: провал подъёма НЕ оставляет глаза мёртвыми —
        присадка уже сделана, освобождать её обязан тот же вызывающий."""
        try:
            from core import doctor
            actions = doctor.heal(["eyes"])
            notes.append("; ".join(a.replace("глаза %d: " % config.PORT_EYES,
                                             "") for a in actions))
        except Exception as e:
            notes.append("глаза не поднять: %s" % e)

    wait_secs = config.CODER_START_WAIT_SECS if wait_secs is None else wait_secs
    if server_alive():
        # К12 аудита-6: «кодер уже на посту» — не пропуск танца. Если кодер
        # пережил сбой (release не отработал), глаза занимают VRAM: 4.7 +
        # 3.0 > 6 ГБ — генерация умирает OOM посреди патча. Присаживаем всегда.
        res = lay_down(config.PORT_EYES)
        if res.ok:
            return True, ("кодер уже на посту; глаза присели "
                          "(VRAM 6 ГБ: двоим не хватит)")
        if res.status == "no-server":
            return True, "кодер уже на посту; глаз на посту не было"
        return True, ("кодер уже на посту; глаза НЕ присели (%s) — "
                      "VRAM 6 ГБ: двоим не хватит, патч может умереть "
                      "OOM; скажи архитектору" % (res.text or res.status))
    model = _find_model()
    if model is None:
        return False, ("модели кодера нет в чулане: жду qwen2.5-coder-7b"
                       "*.gguf в %s — проверь, доехал ли файл (АРСЕНАЛ, "
                       "раздел «в строю»)" % config.MODELS_DIR)
    notes = []
    res = lay_down(config.PORT_EYES)
    if res.ok:
        notes.append("глаза присели (VRAM 6 ГБ: двоим не хватит)")
    elif res.status == "no-server":
        notes.append("глаза и не стояли — VRAM свободна")
    else:
        # could-not / no-psutil / busy / forbidden: танец ОТКАЗАН —
        # «не смогла» ≠ «не нужно» (закон факта): поднимать кодера в
        # занятую VRAM — это OOM посреди патча
        return False, ("танец отменён: глаза не уложить (%s) — кодер не "
                       "поднимается, патч не начат. VRAM 6 ГБ на двоих "
                       "не хватит" % (res.text or res.status))
    try:
        _spawn_server(model)
        notes.append("кодер поднимается (%s с NVMe — десятки секунд)"
                     % model.name)
    except Exception as e:
        _return_eyes(notes)
        return False, "; ".join(notes) + "; не поднялся: %s" % e
    deadline = time.time() + wait_secs
    while time.time() < deadline:
        if server_alive():
            notes.append("кодер на посту")
            return True, "; ".join(notes)
        time.sleep(3.0)
    _return_eyes(notes)
    return False, "; ".join(notes) + " — не ожил за %.0f с, смотри консоль кодера" % wait_secs


def release() -> str:
    """Кодер ложится, глаза возвращаются (церемония заёма — core/vram.py;
    после Рук v2 кодер — единственный танцор VRAM).

    КРУГ 36 (аудит 269–271): «лёг» — подтверждённый факт смерти.
    Если кодер НЕ лёг (выжил terminate и kill) — глаза НЕ
    поднимаются: 4.7 занятых гигабайта + 3.0 свежих > 6 ГБ, поднимать
    глаза в занятую VRAM — гарантированный OOM обоим. Честная
    сводка зовёт архитектора, дом не изображает здоровье.
    """
    from core.vram import lay_down
    res = lay_down(config.PORT_CODER)
    if res.status == "no-server":
        try:
            from core import doctor
            actions = doctor.heal(["eyes"])
            return ("кодера на посту не было; " + "; ".join(
                a.replace("глаза %d: " % config.PORT_EYES, "")
                for a in actions))
        except Exception as e:
            return "кодера на посту не было; глаза не поднять: %s" % e
    if not res.ok:
        return ("КОДЕР НЕ ЛЁГ (%s) — глаза НЕ поднимаю: VRAM занята, "
                "двоим не хватит. Скажи архитектору: порт %d занят"
                % (res.text or res.status, config.PORT_CODER))
    try:
        from core import doctor
        actions = doctor.heal(["eyes"])
        note = "кодер лёг; " + "; ".join(
            a.replace("глаза %d: " % config.PORT_EYES, "") for a in actions)
    except Exception as e:
        note = "кодер лёг; глаза не поднять: %s" % e
    return note


# ---------------------------------------------------------------
# Швы HTTP и промпт (тесты подменяют)
# ---------------------------------------------------------------

def _ask_coder(prompt: str, max_tokens: int = None) -> str:
    _ensure_coder()
    """Один вопрос кодеру: требование + файл → новый файл."""
    body = {
        "model": "coder",
        "temperature": 0.2,
        "top_p": 0.8,
        "max_tokens": config.CODER_MAX_TOKENS if max_tokens is None else max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }

    if not _ensure_coder():
        raise RuntimeError("кодер 8085 не поднялся (проверь VRAM и start_marfa.json)")
    try:
        r = requests.post(config.CODER_URL + "/v1/chat/completions",
                          json=body, timeout=config.CODER_TIMEOUT_SEC)
    except requests.exceptions.RequestException:
        _ensure_coder()
        r = requests.post(config.CODER_URL + "/v1/chat/completions",
                          json=body, timeout=config.CODER_TIMEOUT_SEC)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


# ---------------------------------------------------------------
# СТРАЖ ПАТЧА: синтаксис — истина, не мнение модели
# ---------------------------------------------------------------

def _extract_code(answer: str) -> str:
    """Код из ответа кодера: ОДИН блок ```python ... ``` (или ```/```python3).
    В4 аудита-6: раньше брался ПЕРВЫЙ fence — сниппет перед целым файлом
    молча побеждал; несколько блоков теперь честный брак, ```python3
    распознаётся (суффикс «3» ломал прежний шаблон)."""
    blocks = re.findall(r"```(?:python3?|py)?\s*\n(.*?)```", answer or "", re.S)
    if not blocks:
        raise ValueError("кодер ответил без блока кода: %s"
                         % (answer or "")[:160])
    if len(blocks) > 1:
        # КРУГ 74: кодер иногда шлёт файл + сниппет/тест. Берём САМЫЙ
        # БОЛЬШОЙ компилируемый блок (целый файл), а не браним весь ответ;
        # сниппет перед целым файлом не победит — он меньше и не компилируется.
        import ast as _ast
        good = []
        for b in blocks:
            try:
                _ast.parse(b)
                good.append(b)
            except SyntaxError:
                continue
        if not good:
            raise ValueError("кодер вернул %d блоков кода — нужен ОДИН файл "
                             "целиком; требование точнее или ретрай"
                             % len(blocks))
        return max(good, key=len).strip() + "\n"
    return blocks[0].strip() + "\n"


# -------------------------------------------------------------------
# УКАЗ СОЗДАТЕЛЯ 08.12 «КОДЕР БЕЗ ПОТОЛКА 250» — режим БЛОКОВ для
# больших файлов: точечная замена «найти фрагмент → заменить», добавление
# блока в начало/конец. Файл целиком в контекст кодера не едет: сначала
# контур по AST (номера блоков), кодер выбирает, какие смотреть, — потом
# фрагменты и патч блоками. Применение ПОШАГОВОЕ: одно изменение за
# другим, после КАЖДОГО шага — проверка синтаксиса (закон указания).
# -------------------------------------------------------------------

def _outline(src: str) -> "list[tuple[int, int, str]]":
    """Контур файла: верхнеуровневые def/class → (первая, последняя,
    подпись). Кодер видит карту этажей, не читая дом целиком."""
    import ast as _ast
    try:
        tree = _ast.parse(src)
    except SyntaxError:
        return [(1, len(src.splitlines()), "(файл с битым синтаксисом)")]
    out = []
    for node in tree.body:
        if isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef,
                             _ast.ClassDef)):
            name = node.name
            kind = "class" if isinstance(node, _ast.ClassDef) else "def"
            out.append((node.lineno, node.end_lineno or node.lineno,
                       "%s %s" % (kind, name)))
    return out or [(1, len(src.splitlines()), "(без верхнеуровневых def/class)")]


def _pick_fragments(src: str, requirement: str) -> tuple:
    """Шаг 1 режима БЛОКОВ: контур + требование → кодер называет номера
    блоков. Возвращает (текст фрагментов для шага 2, подпись выбора)."""
    ol = _outline(src)
    lines = src.splitlines()
    menu = "\n".join("блок %d: строки %d-%d, %s" % (i + 1, a, b, sig)
                     for i, (a, b, sig) in enumerate(ol))
    ask = ("ФАЙЛ БОЛЬШОЙ — вот его контур (номера блоков и строки):\n%s\n\n"
           "ТРЕБОВАНИЕ: %s\n\nКакие блоки смотреть для правки? Верни ТОЛЬКО "
           "номера блоков через запятую (например: 3, 7), без пояснений."
           % (menu, requirement))
    answer = _ask_coder(ask, max_tokens=64)
    nums = [int(m) for m in re.findall(r"\d+", answer or "")[:8]]
    if not nums:
        raise ValueError("кодер не назвал блоки для правки (ответ: %s) — "
                         "скажи требование точнее" % (answer or "")[:120])
    picked, seen = [], set()
    for k in nums:
        if 1 <= k <= len(ol) and k not in seen:
            seen.add(k)
            a, b, _sig = ol[k - 1]
            picked.append((k, a, b))
    if not picked:
        raise ValueError("кодер назвал блоки вне контура: %s"
                         % (answer or "")[:120])
    parts = []
    for k, a, b in picked:
        lo = max(1, a - 5)          # немного воздуха вокруг блока
        hi = min(len(lines), b + 5)
        parts.append("=== блок %d (строки %d-%d) ===\n%s"
                     % (k, lo, hi, "\n".join(lines[lo - 1:hi])))
    return "\n\n".join(parts), "блоки %s" % ", ".join(str(k) for k, _a, _b in picked)


_BLOCK_RE = re.compile(r"^###\s*(\d+)\s*(заменить|конец|начало)\s*$", re.M)


def _parse_blocks(answer: str) -> list:
    """Шаг 2: ответ кодера → [(«заменить», найти, заменить) |
    («конец»|«начало», None, код)]. Формат — из CODER_BLOCK_PROMPT."""
    text = _extract_code(answer)
    heads = list(_BLOCK_RE.finditer(text))
    if not heads:
        raise ValueError("кодер ответил без блоков (нужно «### N "
                         "заменить/конец/начало»): %s" % text[:160])
    out = []
    for i, m in enumerate(heads):
        body = text[m.end():
                    heads[i + 1].start() if i + 1 < len(heads)
                    else len(text)].strip()
        mode = m.group(2)
        if mode == "заменить":
            padded = "\n" + body          # НАЙТИ: может стоять и первым
            if "\nНАЙТИ:" not in padded or "\nЗАМЕНИТЬ:" not in padded:
                raise ValueError("блок %s (заменить) без НАЙТИ:/ЗАМЕНИТЬ: — "
                                 "патч забракован" % m.group(1))
            _pre, rest = padded.split("\nНАЙТИ:", 1)
            find, repl = rest.split("\nЗАМЕНИТЬ:", 1)
            out.append(("заменить", find.strip("\n"), repl.strip("\n")))
        else:
            out.append((mode, None, body))
    return out


def _apply_blocks(src: str, blocks: list, name: str) -> tuple:
    """Пошаговое применение блоков (закон указания: больше трёх изменений —
    по одному, синтаксис после КАЖДОГО шага). Возвращает (новый_текст,
    применено). Сломался шаг — ValueError с номером блока и причиной:
    кодер чинит сам себя одним ретраем (make_patch), не молча."""
    text = src
    applied = 0
    for i, (mode, find, repl) in enumerate(blocks, 1):
        if mode == "заменить":
            n = text.count(find)
            if n == 0:
                raise ValueError("блок %d: НАЙТИ не найден в файле дословно — "
                                "скопируй строки точнее" % i)
            if n > 1:
                raise ValueError("блок %d: НАЙТИ встречается %d раз — возьми "
                                 "более длинный фрагмент" % (i, n))
            text = text.replace(find, repl, 1)
        elif mode == "конец":
            text = text.rstrip("\n") + "\n" + repl.rstrip("\n") + "\n"
        else:                                   # начало
            text = repl.rstrip("\n") + "\n" + text.lstrip("\n")
        applied += 1
        try:                                    # синтаксис — после КАЖДОГО шага
            compile(text, name, "exec")
        except SyntaxError as e:
            raise ValueError("блок %d сломал синтаксис (строка %s: %s) — "
                             "исправь блок и верни блоки заново"
                             % (i, e.lineno or "?", e.msg))
    return text, applied


def _py_compile(path: Path) -> "tuple[bool, str]":
    """Указ Создателя 08.12: python -m py_compile ПОСЛЕ любой правки —
    буквально. Компилирует ФАЙЛ НА ДИСКЕ (ловит и кодировку, что мимо
    ast.parse в памяти). (ok, честный отчёт)."""
    proc = subprocess.run(
        [sys.executable, "-m", "py_compile", str(path)],
        capture_output=True, text=True, timeout=60)
    if proc.returncode == 0:
        return True, "OK"
    tail = (proc.stderr or "").strip().splitlines()
    return False, tail[-1] if tail else "код %d" % proc.returncode


_DANGER_ATTRS = ("__reduce__", "__globals__", "__subclasses__", "__builtins__")

def _patch_danger(code: str) -> "str | None":
    """К5 аудита-6: ПОСТОЯННЫЙ код дома проверяется НЕ СЛАБЕЕ одноразовой
    песочницы (перевёрнутая модель угроз). Regex-страж обходится склейкой
    строк — AST-сканер опасных вызовов смотрит на СТРУКТУРУ: имя вызова
    из запрещённого набора или вызов через запрещённый корень. Белый
    список run_python (guard.check_code_ast) здесь НЕ годится: домашние
    модули законно импортируют requests/время/JSON — чёрный по AST.
    Строковая обфускация ("exe"+"c") падает: имя вызова обязано быть
    литералом, динамика (getattr(x, name)) отсекается отдельно."""
    try:
        import ast
        tree = ast.parse(code)
    except SyntaxError:
        return None              # синтаксис поймает _check_patch выше
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else (
                f.attr if isinstance(f, ast.Attribute) else "")
            root = ""
            if isinstance(f, ast.Attribute):
                # корень — по ВСЕЙ цепочке атрибутов: ctypes.windll.kernel32
                # — attr=kernel32, а корень ctypes двумя уровнями выше
                v = f.value
                while isinstance(v, ast.Attribute):
                    v = v.value
                if isinstance(v, ast.Name):
                    root = v.id
            if name in ("exec", "eval", "compile", "__import__",
                        "open") and isinstance(f, ast.Name):
                if name == "open":
                    # литеральное чтение — ок (R1), запись/динамика — нет
                    if len(node.args) >= 2 or node.keywords:
                        return "open с флагом/динамикой (запись мимо стража)"
                    if not isinstance(node.args[0], ast.Constant):
                        return "open с не-литеральным именем"
                    continue
                return "вызов %s в постоянном коде" % name
            if root in ("os", "shutil"):
                if name in ("system", "popen", "spawn", "spawnl", "spawnv",
                            "remove", "unlink", "rename", "replace",
                            "rmtree", "popen2", "chmod", "chown", "kill"):
                    return "вызов %s.%s в постоянном коде" % (root, name)
            elif root == "subprocess":
                # embedder/selfcare/shores законно спавнят слуг — закон
                # допускает subprocess только с ЛИТЕРАЛЬНЫМ списком
                # аргументов и без shell (динамическая команда = инъекция)
                if node.keywords and any(
                        kw.arg == "shell" for kw in node.keywords):
                    return "subprocess с shell=True в постоянном коде"
                if not node.args or not isinstance(
                        node.args[0], (ast.List, ast.Tuple)):
                    return ("subprocess с не-литеральной командой в "
                            "постоянном коде (список строк, не строка)")
                for el in node.args[0].elts:
                    if not isinstance(el, ast.Constant):
                        return "subprocess с не-литеральным аргументом"
            elif root in ("socket", "ctypes", "marshal", "winreg", "pickle",
                          "importlib", "ftplib", "smtplib", "http", "urllib"):
                return "корень %s в постоянном коде" % root
        if isinstance(node, ast.Attribute) and isinstance(node.attr, str) \
                and node.attr.startswith("__") and node.attr.endswith("__"):
            return "dunder-атрибут %s в постоянном коде" % node.attr
        if isinstance(node, ast.Attribute):
            # доступ без вызова тоже смотрит в корень: ctypes.windll.kernel32
            # — Attribute-цепочка, а не Call (спавн-сканер выше её не видит)
            v = node.value
            while isinstance(v, ast.Attribute):
                v = v.value
            if isinstance(v, ast.Name) and \
                    v.id in ("socket", "ctypes", "marshal", "winreg",
                             "pickle", "ftplib", "smtplib"):
                return "корень %s в постоянном коде" % v.id
    return None


def _check_patch(path: Path, code: str) -> None:
    """Вердикт стража на патч. Поднимает ValueError с честной причиной:
    только .py, AST-синтаксис, канарейки, опасные вызовы.
    К5 аудита-6: регулярный страж (guard.check_code) + AST-сканер —
    постоянный код держит двойную границу.
    Указ Создателя 08.12: лимит строк СНЯТ — файлы любого размера;
    синтаксис остаётся законом."""
    if path.suffix.lower() != ".py":
        raise ValueError("чиню только .py файлы (v1): %s" % path.name)
    try:
        import ast
        ast.parse(code)
    except SyntaxError as e:
        raise ValueError("кодер написал не-Python (строка %s: %s) — "
                         "патч забракован" % (e.lineno or "?", e.msg))
    danger = _patch_danger(code)
    if danger:
        raise ValueError("СТРАЖ (AST): %s — постоянный код держит "
                         "границу не слабее песочницы" % danger)
    v = guard.check_secrets(code)
    if not v.allowed():
        raise ValueError("СТРАЖ: %s" % v.reason)
    v = guard.check_code(code)
    if not v.allowed():
        raise ValueError("СТРАЖ (regex): %s" % v.reason)


# ---------------------------------------------------------------
# УКАЗ СОЗДАТЕЛЯ 08.12 «ТРИ СВОБОДЫ КОДЕРА», свобода 3: core/config.py
# правится БЕЗ согласования — порты, пути, параметры модели — ЗНАЧЕНИЯ.
# Граница — API: набор имён верхнего уровня (константы, функции,
# классы). Убрать константу, добавить новую, переименовать — уже
# другой дом: это архитектурное решение, за Архитектором. Истину
# говорит AST, не пересказ LLM (гейт §5).
# ---------------------------------------------------------------

def _api_names(src: str) -> set:
    """Имена верхнего уровня — API модуля: присваивания (константы),
    def/class. Вложенное и локальное — не API: значения в теле
    функции меняются свободно."""
    import ast
    out: set = set()
    try:
        tree = ast.parse(src or "")
    except SyntaxError:
        return out
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out.add(t.id)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    for el in t.elts:
                        if isinstance(el, ast.Name):
                            out.add(el.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target,
                                                           ast.Name):
            out.add(node.target.id)
    return out


def _check_config_api(target: Path, code: str,
                      old_src: "Optional[str]" = None) -> None:
    """Закон свободы 3: цель — core/config.py ⟹ набор имён верхнего
    уровня НЕ меняется (значения — можно). Поднимает ValueError с
    человеческим перечнем новых/ушедших имён. Не-config — мимо."""
    try:
        rel = (target.resolve()
               .relative_to(Path(config.HOME_DIR).resolve())).as_posix()
    except (ValueError, OSError):
        return
    if rel.lower() != "core/config.py":
        return
    if old_src is None:
        old_src = _read_capped(target) if target.is_file() else ""
    old_names = _api_names(old_src)
    new_names = _api_names(code)
    added = new_names - old_names
    gone = old_names - new_names
    if added or gone:
        raise ValueError(
            "правка core/config.py меняет API дома: новые имена (%s), "
            "ушедшие (%s) — это архитектурное решение, не правка. Мне "
            "можно без согласования менять только ЗНАЧЕНИЯ существующих "
            "констант (порты, пути, параметры модели); новый орган или "
            "смена контракта — за Архитектором"
            % (", ".join(sorted(added)[:6]) or "нет",
               ", ".join(sorted(gone)[:6]) or "нет"))


# Ф167 «КОД-ПАТЧ ГОВОРИТ ЧЕЛОВЕЧЕСКИ» (круг 27, живой лог дня-16):
# «А ты сможешь себя починить?» — мозг повёл кодера патчить МОДЕЛЬ
# горла v5_6_ru.pt (140 МБ) и уронил ход об 2 МБ-лимит чтения:
# «инструмент code_patch споткнулся: файл больше 2097152 байт».
# Категорийная ошибка: спящий слуга — НЕ СЛОМАННЫЙ ФАЙЛ, его
# ПОДНИМАЮТ («разбуди горло», кнопка 95), а не патчат. Кодер —
# врач КОДА, не моделей: страж отказывает ДО чтения, словами,
# которые понятны Создателю без архитектора.
NOT_CODE_EXT = {
    ".pt": "модель", ".pth": "модель", ".gguf": "модель",
    ".onnx": "модель", ".safetensors": "модель", ".bin": "модель",
    ".wav": "звук", ".mp3": "звук", ".ogg": "звук",
    ".exe": "программа", ".dll": "библиотека",
    ".zip": "архив", ".7z": "архив", ".rar": "архив",
    ".jpg": "картинка", ".jpeg": "картинка", ".png": "картинка",
    ".pdf": "документ",
}


def not_code_reply(path: Path) -> "str | None":
    """Честный отказ, если цель патча — не код. None — путь открыт."""
    kind = NOT_CODE_EXT.get(path.suffix.lower())
    if not kind:
        return None
    size = ""
    try:
        size = " (%d МБ)" % (path.stat().st_size // 1048576)
    except OSError:
        pass
    hint = ""
    if path.suffix.lower() in (".pt", ".pth", ".gguf", ".onnx"):
        hint = (" Если речь про горло: спящий слуга — не сломанный файл, "
                "его ПОДНИМАЮТ, а не патчат — скажи «разбуди горло» "
                "(или кнопка scripts\\95_Горло.bat), потом «скажи вслух "
                "привет» — проверим живой голос")
    return ("%s — это %s%s, не код. Кодер — врач кода (.py-файлы любого "
            "размера: малые — целиком, большие — блоками), модели и "
            "бинарники он не лечит.%s"
            % (path.name, kind, size, hint))


# ---------------------------------------------------------------
# ПЕСОЧНИЦА ПАТЧЕЙ (data\patches\000N\)
# ---------------------------------------------------------------

def _read_meta(d: Path) -> dict:
    try:
        raw = (d / "meta.json").read_text(encoding="utf-8")
        rec = json.loads(raw)
        return rec if isinstance(rec, dict) else {}
    except Exception:
        return {}


def _write_meta(d: Path, meta: dict) -> None:
    """С6 аудита-6: мета пишется АТОМАРНО (tmp+replace) — сбой диска между
    записью патча и метой больше не оставляет дом с «битым» патчем, а
    патч-файл уже лежит — мета может отстать только на крах диска."""
    tmp = d / "meta.json.tmp"
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, d / "meta.json")


def _patch_file(d: Path, meta: dict) -> Optional[Path]:
    """К2 аудита-6: file_name из meta — это путь, подложенный мозгом.
    "../../core/agent.py" или абсолютный ехали мимо песочницы без проверки.
    Имя обязано быть ГОЛЫМ именем файла и жить внутри каталога патча."""
    fname = str(meta.get("file_name") or "")
    if (not fname or fname in (".", "..")
            or Path(fname).name != fname
            or "/" in fname or "\\" in fname or ":" in fname):
        return None
    f = d / fname
    try:
        f.resolve().relative_to(d.resolve())
    except (OSError, ValueError):
        return None
    return f


def _read_capped(path: Path, cap: int = 8 * 1024 * 1024) -> str:
    """В2 аудита-6: бэкап и цель читаются С ПОТОЛКОМ (старый файл не обязан
    быть маленьким: лимит строк стоит на НОВОМ коде, а 2 ГБ-лог с
    расширением .py разваливал RAM). Декод utf-8 с заменой — бинарник
    не валит откат ValueError'ом."""
    with open(path, "rb") as fh:
        data = fh.read(cap + 1)
    if len(data) > cap:
        raise ValueError("файл больше %d МБ — конвейер его не читает"
                         % (cap // 1048576))
    return data.decode("utf-8", errors="replace")


def _immutable_refusal(p: Path) -> "str | None":
    """К11 аудита-6: ядро дома конвейер не патчит даже по просьбе."""
    try:
        rel = p.resolve().relative_to(Path(config.HOME_DIR).resolve())
    except (ValueError, OSError):
        return None
    parts = "/".join(rel.parts).lower()
    for pref in REPAIR_IMMUTABLE:
        if parts == pref.rstrip("/") or parts.startswith(pref):
            return ("Это ядро дома (%s) — конвейер ремонта его не трогает "
                    "даже по моей просьбе: страж, калитку, руки и тесты "
                    "чинит архитектор на берегу. Скажи «расскажи "
                    "архитектору»" % pref.rstrip("/"))
    return None


def last_patch_number() -> Optional[int]:
    """КРУГ 39 (аудит 417): номер последнего патча — ДАННЫЕ песочницы.
    Мастерская прежде выковыривала номер регексом из человеческой фразы
    кодера «патч №N ГОТОВ» — смена формулировки отчёта ломала совет
    «примени патч N» (Ф184: дом советует команду, которой нет). Под
    замком конвейера: параллельный ход не подсунет чужой номер."""
    with _CONV_LOCK:
        try:
            nums = [int(p.name) for p in config.PATCHES_DIR.iterdir()
                    if p.is_dir() and p.name.isdigit()]
        except OSError:
            return None
        return max(nums) if nums else None


def _next_patch_dir() -> Path:
    config.PATCHES_DIR.mkdir(parents=True, exist_ok=True)
    # С2 аудита-6: name[:4] ломался за 9999 («10000» → «1000» → коллизия).
    # Число — целиком, имя каталога обязано быть чистым номером.
    nums = [0]
    for d in config.PATCHES_DIR.iterdir():
        if d.is_dir() and d.name.isdigit():
            nums.append(int(d.name))
    return config.PATCHES_DIR / ("%04d" % (max(nums) + 1))


def _log(rec: dict) -> None:
    """Лог ремонта — правило 6.6: логи истина, даже когда всё упало."""
    try:
        p = Path(config.REPAIR_LOG_FILE)
        rec = dict(rec)
        rec.setdefault("ts", dt.datetime.now().isoformat(timespec="seconds"))
        # Ф96 (круг 17): копилка ремонта — через дверь ротации, как все
        loghygiene.append_line(p, json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError as e:
        # Н4 аудита-6: потеря журнала ремонта — не молчание (шапка обещает
        # «логи истина, даже когда всё упало»); урок уходит в эволюцию.
        try:
            from evolution.journal import log_lesson
            log_lesson("прочее", "журнал ремонта недоступен: %s" % e)
        except Exception:
            pass


def _lesson(kind: str, text: str) -> None:
    try:
        from evolution.journal import log_lesson
        log_lesson(kind, text)
    except Exception:
        pass


# ---------------------------------------------------------------
# КОНВЕЙЕР: ПС-1 написать, ПС-2 применить, откат, список
# ---------------------------------------------------------------

def make_patch(path_str: str, requirement: str) -> str:
    """ПС-1: кодер пишет патч — В ПЕСОЧНИЦУ data\\patches, не в core\\.

    Создатель или мозг (инструмент code_patch) дают файл и требование.
    Возвращает честный отчёт: где патч лежит и как его применить.
    В14 аудита-6: весь конвейер под мьютексом — два параллельных вызова
    не делят один номер патча и не танцуют VRAM дважды.
    """
    requirement = (requirement or "").strip().strip(",;:.! ")
    path_str = (path_str or "").strip()
    if not path_str or not requirement:
        return ("почини что? Формат: «почини <файл>: <что сделать>», "
                "например: «почини scripts\\hello.py: добавь функцию "
                "приветствия». Список готовых — «патчи»")
    p = guard.resolve_path(path_str)
    guard.enforce(guard.check_path(p), {"tool": "code_patch"})
    # К11: ядро дома не патчим даже легальным конвейером (defence in depth
    # к immutable-замку стража: страж ремонт пускает, repair — нет)
    imm = _immutable_refusal(p)
    if imm is not None:
        _log({"path": str(p), "requirement": "(скрыто)", "ok": False,
              "note": "immutable-цель"})
        return imm
    # К7/К11: тесты кодер не патчит (оракул исполнения) — уже в списке
    # Ф167: спящие слуги (модели) — человеческий диагноз ПЕРВЫМ (важнее
    # сит-чека: «разбуди горло» полезнее «не .py»)
    not_code = not_code_reply(p)
    if not_code is not None:
        _lesson("кодер-взялся-за-модель",
                "мозг вёл кодера в %s (%s)" % (p.name, p.suffix or "без суффикса"))
        _log({"path": str(p), "requirement": requirement, "ok": False,
              "note": "не-код: %s" % (p.suffix or "без суффикса")})
        return not_code
    # В6/Ф167: остальные не-.py (.json/.bat/.md...) — ранний отказ ДО
    # чтения, танца VRAM и генерации (раньше они проходили к кодеру ради
    # отказа «чиню только .py» в самом конце конвейера)
    if p.suffix.lower() != ".py" and p.is_file():
        _log({"path": str(p), "requirement": requirement, "ok": False,
              "note": "не .py"})
        return ("%s — не .py-файл: кодер лечит только код (любого размера: "
                "малые — целиком, большие — блоками). Если это конфиг/"
                "документ — правит Создатель в блокноте, если модель — "
                "«разбуди <слугу>»" % p.name)
    try:
        if p.is_file():
            # Windows-прогон батареи 30.11.2026: hands читает байты
            # честно, диск Windows хранит CRLF — и \r\n уезжал в промпт
            # кодера и в сравнение «без изменений». Конвейер живёт в
            # LF-нормализованном тексте (бэкап — байт-в-байт, см. ниже).
            # УКАЗ 08.12 «БЕЗ ПОТОЛКА 250»: размер файла больше не отказ —
            # большие файлы правятся режимом БЛОКОВ (ниже).
            src = hands.read_file(p).replace("\r\n", "\n")
        else:
            src = ""      # новый файл — самый лёгкий случай для кодера
    except PermissionError as e:
        return "СТРАЖ не пустил к файлу: %s" % e
    except ValueError as e:
        # Ф167: 2 МБ-лимит чтения раньше улетал в панель загадкой
        # «инструмент споткнулся» — теперь диагноз человеческим языком
        _lesson("кодер-файл-не-по-зубам", "%s: %s" % (p.name, e))
        _log({"path": str(p), "requirement": requirement, "ok": False,
              "note": "не читается: %s" % e})
        return ("файл %s не читается: %s. Если это модель или слуга — "
                "лечение не патч: «разбуди горло» поднимает слугу, а "
                "модели не чинят — их ставят"
                % (p.name, e))
    # эфир: VRAM-танец — САМОЕ долгое действие дома (десятки секунд,
    # дважды: глаза приседают, кодер поднимается) — чат обязан это видеть
    progress.stage("поднимаю кодера: VRAM-танец — глаза присядут, это десятки секунд…")
    ok, note = ensure_server()
    if not ok:
        _log({"path": str(p), "requirement": requirement, "ok": False,
              "note": note})
        return "КОДЕР не поднялся: %s" % note
    # К4 аудита-6: подпись содержимого — между «патч готов» и «примени»
    # мозг свободно перезаписывает файл в data/: sha256 едет в мете и
    # журнале, применении сверяется. К7/С7: требование с секретом в лог
    # и уроки не уезжает дословно (уезжает пометка).
    req_clean = requirement
    try:
        if not guard.check_secrets(requirement).allowed():
            req_clean = "(требование содержит секрет — в лог не пишем)"
    except Exception:
        pass
    lines = ["КОДЕР — требование: %s" % requirement,
             "файл: %s%s" % (p, " (новый)" if not src else ""), note]
    try:
        n_lines = len(src.splitlines()) if src else 0
        # УКАЗ 08.12: файл ЛЮБОГО размера. Малый (и влезающий в контекст) —
        # ЦЕЛИКОМ (полная перезапись до 500 строк, по уверенности кодера);
        # большой или не влезающий — режим БЛОКОВ: точечная замена или
        # добавление блока, файл целиком в контекст не едет.
        mode = "full"
        prompt = CODER_PROMPT + "\n\nЦЕЛЬ ПАТЧА: " + str(p) + \
            "\n\nТРЕБОВАНИЕ: " + requirement + "\n\n"
        if src:
            prompt += "ФАЙЛ (целиком):\n```python\n" + src + "```\n"
        else:
            prompt += "ФАЙЛ НОВЫЙ — создай его с нуля по требованию.\n"
        if src and n_lines > config.CODER_FULL_FILE_LINES:
            mode = "blocks"
        else:
            # В3 аудита-6: бюджет контекста — закон физики, ДО запроса:
            # файл + требование + генерация > 8192 = context shift и патч
            # по обрезанному файлу (config-195). Теперь это не отказ, а
            # перевод в режим БЛОКОВ.
            need = config.token_estimate(prompt) + config.CODER_MAX_TOKENS
            if need > config.CODER_CTX_TOKENS:
                mode = "blocks"
        blocks_note = None
        if mode == "full":
            progress.stage("кодер печатает патч: 7B пишет файл целиком…")
            answer = _ask_coder(prompt)
            code = _extract_code(answer)
        else:
            # шаг 1: контур → кодер выбирает блоки; шаг 2: фрагменты →
            # патч блоками; применение ПОШАГОВОЕ — синтаксис после
            # КАЖДОГО блока; брак — один ретрай «исправить самой».
            progress.stage("файл большой (%d строк) — кодер смотрит контур "
                           "и выбирает блоки…" % n_lines)
            frags, pick = _pick_fragments(src, requirement)
            bprompt = (CODER_BLOCK_PROMPT + "\n\nЦЕЛЬ ПАТЧА: " + str(p) +
                       "\n\nТРЕБОВАНИЕ: " + requirement +
                       "\n\nФРАГМЕНТЫ ФАЙЛА (%s):\n```python\n" % pick +
                       frags + "```\n")
            need = config.token_estimate(bprompt) + config.CODER_MAX_TOKENS
            if need > config.CODER_CTX_TOKENS:
                raise ValueError("фрагменты не влезают в контекст кодера "
                                 "(~%d ток нужно, есть %d): скажи точнее, "
                                 "какой блок менять — уберу лишние"
                                 % (need, config.CODER_CTX_TOKENS))
            progress.stage("кодер печатает блочный патч (применю по одному, "
                           "синтаксис после каждого)…")
            try:
                answer = _ask_coder(bprompt)
                blocks = _parse_blocks(answer)
                code, applied_n = _apply_blocks(src, blocks, p.name)
            except ValueError as e:
                # закон «исправить самой»: один ретрай с ошибкой в промпте
                progress.stage("блок забракован — кодер чинит сам себя "
                               "(один ретрай)…")
                retry = (bprompt + "\n\nПРЕДЫДУЩАЯ ПОПЫТКА БРАКОВАНА: " +
                         str(e) + "\nВерни исправленные блоки заново, "
                         "строго по формату.")
                answer = _ask_coder(retry)
                blocks = _parse_blocks(answer)
                code, applied_n = _apply_blocks(src, blocks, p.name)
            blocks_note = "режим БЛОКОВ: %s, применено блоков: %d" % (
                pick, applied_n)
        _check_patch(p, code)
        # К6 аудита-6: исчезнувшие функции — НЕ мнение LLM, а закон кода
        # (урок круга 22). _names_summary их показывает, _check_patch
        # раньше пропускал: ампутация половины модуля проходила AST.
        if src:
            of, _oc = _ast_names(src)
            nf, _nc = _ast_names(code)
            gone = of - nf
            if gone:
                raise ValueError("патч ампутировал функции (%s) — кодер "
                                 "обязан сохранять существующие; скажи "
                                 "точнее, что именно менять"
                                 % ", ".join(sorted(gone)[:6]))
            # УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: config.py — значения без
            # согласования; имена верхнего уровня (API) — закон
            _check_config_api(p, code, src)
        if src and code.strip() == src.strip():
            raise ValueError("кодер вернул файл БЕЗ ИЗМЕНЕНИЙ — требование "
                             "не выполнено (скажи точнее, что именно менять)")
        d = _next_patch_dir()
        d.mkdir(parents=True, exist_ok=True)
        # write_bytes: трансляция LF->CRLF на Windows расходила sha256
        # (мета считала LF, на диске лежал CRLF) — патч «менялся сам».
        (d / p.name).write_bytes(code.encode("utf-8"))
        # Ф154 «ДИФФ ПАТЧА»: дифф рождается ВМЕСТЕ с патчем — «что
        # меняет патч N» отвечает фактами диффа и AST, а не пересказом
        # требования (гейт §5: истину говорит код, не LLM)
        diff_text = _build_diff(src, code, p.name)
        _patch_diff_path(d).write_bytes(diff_text.encode("utf-8"))
        add_n, rem_n = _diff_stats(diff_text)
        meta = {"target": str(p), "file_name": p.name,
                "requirement": requirement, "new_file": not bool(src),
                "applied": False, "added": add_n, "removed": rem_n,
                "mode": mode,
                "src_lines": n_lines,
                "sha256": hashlib.sha256(code.encode("utf-8")).hexdigest(),
                "ts": dt.datetime.now().isoformat(timespec="seconds")}
        if blocks_note:
            meta["blocks"] = blocks_note
        _write_meta(d, meta)
        _log({"path": str(p), "requirement": req_clean, "ok": True,
              "patch": str(d), "mode": mode, "sha256": meta["sha256"]})
        _lesson("кодер-патч", "%s (%s): %s"
                % (p.name, mode, req_clean[:200]))
        own = ("; мне можно самой — «внедри патч %s»: бэкап, дым-тест, "
               "автоОткат при красном (Ф75)" % d.name
               if self_write_resolution() is not None else "")
        extra = ([blocks_note] if blocks_note else []) + [
            "файл %d строк; патч тронет: +%d/−%d строк"
            % (n_lines, add_n, rem_n)] if src else []
        return "\n".join(lines + extra + [
            "патч №%s ГОТОВ: %s" % (d.name, d / p.name),
            "посмотреть можно в блокноте; применить — скажи «примени "
            "патч %s» (старый файл уйдёт в бэкап; откат — «откати "
            "патч %s»)%s" % (d.name, d.name, own),
            release()])
    except ValueError as e:
        _log({"path": str(p), "requirement": req_clean, "ok": False,
              "error": str(e)})
        _lesson("кодер-брак", str(e))
        return "\n".join(lines + [str(e), release()])
    except Exception as e:
        _log({"path": str(p), "requirement": req_clean, "ok": False,
              "error": str(e)})
        _lesson("кодер-ошибка", str(e))
        return "\n".join(lines + ["ошибка кодера: %s" % e, release()])


def create_module(path_str: str, tz: str) -> str:
    """УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА», свобода 1: НОВЫЙ модуль — сама.

    До CODER_NEW_MODULE_LINES строк (core/voice.py, core/emotions.py),
    при ЧЁТКОМ ТЗ Архитектора/Создателя. Конвейер тот же, что у починки:
    кодер пишет → страж → патч в песочницу → «примени патч N» с бронёй
    (py_compile, старт-проверка web\\app.py, тесты, автоОткат). После
    создания — py_compile (буквально, файлом в песочнице); копия
    создания живёт в песочнице патча — это бэкап нового модуля: откат
    убирает файл, дом как до рождения (С5 — симметрия автоОтката)."""
    tz = (tz or "").strip().strip(",;:.! ")
    path_str = (path_str or "").strip()
    if not path_str or not tz:
        return ("создать какой модуль? Формат: «создай модуль <файл>: "
                "<ТЗ>», например: «создай модуль core/emotions.py: орган "
                "чувств по фактам дома, feelings() — строка состояния»")
    if len(tz) < config.CODER_TZ_MIN_CHARS:
        return ("ТЗ нечёткое (%d симв. — минимум %d): скажи, что модуль "
                "делает — кто зовёт, вход, выход. Заглушка — не ТЗ"
                % (len(tz), config.CODER_TZ_MIN_CHARS))
    try:
        p = guard.resolve_path(path_str)
        guard.enforce(guard.check_path(p), {"tool": "module_create"})
    except PermissionError as e:
        return ("СТРАЖ не пустил: %s\nПуть нового модуля — с подпапкой "
                "дома: «создай модуль core/<имя>.py: <ТЗ>»" % e)
    if p.suffix.lower() != ".py":
        return ("новый модуль — .py-файл, а %s — нет. Формат: «создай "
                "модуль core/<имя>.py: <ТЗ>»" % p.name)
    # К11: ядро дома (страж, калитка, руки, сам конвейер, тесты) —
    # не место для новых модулей кодера; config.py — только значения,
    # а новый модуль в core/ — обычная свобода (указ 08.12)
    imm = _immutable_refusal(p)
    if imm is not None:
        _log({"path": str(p), "tz": "(скрыто)", "ok": False,
              "note": "immutable-цель"})
        return imm
    if p.is_file():
        return ("файл %s уже есть — это правка, не создание: скажи "
                "«почини %s: <что сделать>», конвейер тот же с бронёй"
                % (p.name, _typed_path(p) or p.name))
    req_clean = tz
    try:
        if not guard.check_secrets(tz).allowed():
            req_clean = "(ТЗ содержит секрет — в лог не пишем)"
    except Exception:
        pass
    lines = ["КОДЕР — ТЗ на новый модуль: %s" % tz,
             "файл: %s (новый, до %d строк)"
             % (p.as_posix(), config.CODER_NEW_MODULE_LINES)]
    try:
        # эфир: VRAM-танец — то же долгое действие дома, что у починки
        progress.stage("поднимаю кодера: VRAM-танец — глаза присядут, "
                       "это десятки секунд…")
        ok, note = ensure_server()
        if not ok:
            _log({"path": str(p), "tz": req_clean, "ok": False,
                  "note": note})
            return "КОДЕР не поднялся: %s" % note
        lines.append(note)
        progress.stage("кодер печатает новый модуль по ТЗ (до %d строк)…"
                      % config.CODER_NEW_MODULE_LINES)
        prompt = (CODER_NEW_PROMPT + "\n\nЦЕЛЬ (НОВЫЙ ФАЙЛ): " + p.as_posix() +
                  "\n\nТЗ:\n" + tz + "\n")
        answer = _ask_coder(prompt)
        code = _extract_code(answer)
        _check_patch(p, code)
        n_lines = len(code.splitlines())
        if n_lines > config.CODER_NEW_MODULE_LINES:
            raise ValueError(
                "модуль вышел на %d строк — потолок новых модулей %d "
                "(указ Создателя). Скажи ТЗ ýже: один модуль — одна "
                "задача; орган больше потолка — работа Архитектора"
                % (n_lines, config.CODER_NEW_MODULE_LINES))
        d = _next_patch_dir()
        d.mkdir(parents=True, exist_ok=True)
        (d / p.name).write_bytes(code.encode("utf-8"))
        # «после создания — py_compile»: буквально, файлом на диске
        ok_c, msg_c = _py_compile(d / p.name)
        if not ok_c:
            raise ValueError("новый модуль не прошёл py_compile: %s"
                             % msg_c)
        diff_text = _build_diff("", code, p.name)
        _patch_diff_path(d).write_bytes(diff_text.encode("utf-8"))
        add_n, rem_n = _diff_stats(diff_text)
        meta = {"target": str(p), "file_name": p.name,
                "requirement": tz, "new_file": True, "new_module": True,
                "applied": False, "added": add_n, "removed": rem_n,
                "mode": "new", "src_lines": 0,
                "sha256": hashlib.sha256(code.encode("utf-8")).hexdigest(),
                "ts": dt.datetime.now().isoformat(timespec="seconds")}
        _write_meta(d, meta)
        _log({"path": str(p), "tz": req_clean, "ok": True,
              "patch": str(d), "mode": "new", "sha256": meta["sha256"]})
        _lesson("кодер-модуль", "%s (%d строк): %s"
                % (p.name, n_lines, req_clean[:200]))
        own = ("; мне можно самой — «внедри патч %s» (с резолюцией)"
               % d.name
               if self_write_resolution() is not None else "")
        return "\n".join(lines + [
            "модуль написан: %d строк из %d. Синтаксис: OK (py_compile)."
            % (n_lines, config.CODER_NEW_MODULE_LINES),
            "Резервная копия создания: %s" % (d / p.name),
            "патч №%s ГОТОВ — применить: «примени патч %s» (броня: "
            "старт-проверка web\\app.py, тесты, красное — автоОткат)%s"
            % (d.name, d.name, own),
            release()])
    except ValueError as e:
        _log({"path": str(p), "tz": req_clean, "ok": False,
              "error": str(e)})
        _lesson("кодер-брак", str(e))
        return "\n".join(lines + [str(e), release()])
    except Exception as e:
        _log({"path": str(p), "tz": req_clean, "ok": False,
              "error": str(e)})
        _lesson("кодер-ошибка", str(e))
        return "\n".join(lines + ["ошибка кодера: %s" % e, release()])


# ---------------------------------------------------------------
# Ф154 «ДИФФ ПАТЧА» (круг 25, самолечение v2): патч без диффа —
# чёрный ящик. Кодер пишет файл целиком, а Создатель видит ЧТО
# изменилось: у каждого патча рождается patch.diff (unified, difflib —
# без новых зависимостей) и человеческая сводка из фактов (строки,
# имена функций/классов по AST — гейт §5: истину говорит код, не LLM).
# ---------------------------------------------------------------

def _build_diff(old_text: str, new_text: str, name: str) -> str:
    """Unified diff «было → стало». Новый файл — весь в плюсах."""
    d = list(difflib.unified_diff(
        (old_text or "").splitlines(keepends=True),
        (new_text or "").splitlines(keepends=True),
        fromfile="было/" + name, tofile="стало/" + name))
    if d and not d[-1].endswith("\n"):
        d[-1] += "\n"
    return "".join(d)


def _diff_stats(diff_text: str) -> tuple:
    """(+строк, −строк) по диффу. Заголовки "+++ путь"/"--- путь" не считаются;
    Н1 аудита-6: добавленная строка с содержимым "+++ hi" даёт дифф-строку
    "++++ hi" — она КОД, а не заголовок (проверка по "+++ " с пробелом)."""
    add = rem = 0
    for line in diff_text.splitlines():
        if line.startswith("+") and not line.startswith("+++ "):
            add += 1
        elif line.startswith("-") and not line.startswith("--- "):
            rem += 1
    return add, rem


def _ast_names(code: str) -> tuple:
    """(функции, классы) по AST. Не-код — пустые множества, не ошибка."""
    import ast
    funcs: set = set()
    classes: set = set()
    try:
        tree = ast.parse(code or "")
    except SyntaxError:
        return funcs, classes
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.add(node.name)
        elif isinstance(node, ast.ClassDef):
            classes.add(node.name)
    return funcs, classes


def _names_summary(old_code: str, new_code: str) -> str:
    """Человеческая сводка изменений имён: новая/задета/ушла."""
    of, oc = _ast_names(old_code)
    nf, nc = _ast_names(new_code)
    parts = []
    f_new, f_gone, f_touch = (nf - of, of - nf, nf & of)
    if f_new:
        parts.append("функции: %s (новые)" % ", ".join(sorted(f_new)[:6]))
    if f_touch:
        parts.append("функции: %s (задеты)" % ", ".join(sorted(f_touch)[:6]))
    if f_gone:
        parts.append("функции: %s (ушли)" % ", ".join(sorted(f_gone)[:6]))
    c_new, c_gone = nc - oc, oc - nc
    if c_new:
        parts.append("классы: %s (новые)" % ", ".join(sorted(c_new)[:4]))
    if c_gone:
        parts.append("классы: %s (ушли)" % ", ".join(sorted(c_gone)[:4]))
    return "; ".join(parts) if parts else "имена не менялись"


def _patch_diff_path(d: Path) -> Path:
    return d / "patch.diff"


def _old_source(d: Path, target: Path) -> str:
    """Честное «было» для диффа: бэкап (патч применялся) → сегодняшний
    файл цели (патч ждёт — именно против него писал его кодер) →
    пустота (файл был новым)."""
    backup = next(d.glob("backup_*"), None)
    if backup is not None:
        return backup.read_text(encoding="utf-8")
    try:
        if target.is_file():
            return target.read_text(encoding="utf-8")
    except OSError:
        pass
    return ""


def patch_diff(n: int) -> str:
    """«покажи патч N» — дифф целиком. Патч до v2 (без сохранённого
    диффа) — честная сборка из того, что есть: бэкап (а если его нет —
    пустота) против файла патча; эпоха названа, правда не выдумана.
    К3 аудита-6: чтение цели гейтится стражем (meta.target — данные от
    мозга; resolve_path без enforce печатал любой файл дома как «дифф»).
    В11: цель менялась ПОСЛЕ создания патча — сохранённый дифф врёт,
    показывается свежая сборка с пометкой."""
    d = _patch_dir(n)
    if d is None:
        return "патча №%d нет — скажи «патчи», покажу список" % n
    meta = _read_meta(d)
    pf = _patch_file(d, meta)
    if pf is None:
        return ("патч №%d битый: file_name не пустое имя внутри песочницы"
                % n)
    dp = _patch_diff_path(d)
    try:
        target = guard.resolve_path(str(meta.get("target") or "?"))
        guard.enforce(guard.check_path(target), {"tool": "patch_view"})
    except PermissionError as e:
        return "патч №%d: цель недоступна стражу — %s" % (n, e)
    stale = False
    if target.is_file() and dp.is_file():
        try:
            stale = (dt.datetime.fromtimestamp(target.stat().st_mtime)
                     > dt.datetime.fromisoformat(str(meta.get("ts"))))
        except Exception:
            stale = False
    if dp.is_file() and not stale:
        return dp.read_text(encoding="utf-8").strip() or "дифф пуст — файл не менялся"
    old_src = _old_source(d, target)
    fresh = _build_diff(old_src, pf.read_text(encoding="utf-8"), pf.name)
    head = ("ЦЕЛЬ МЕНЯЛАСЬ ПОСЛЕ СОЗДАНИЯ ПАТЧА — сохранённый дифф устарел, "
            "вот свежий:\n" if stale
            else "дифф не сохранился (патч круга до диффов) — вот свежий: "
                 "файл патча против %s:\n" % pf.name)
    return head + (fresh.strip() or "разницы нет")


def patch_summary(n: int) -> str:
    """«что меняет патч N» — человеческая сводка ИЗ ФАКТОВ: строки
    +/−, имена функций/классов (новые/задеты/ушли), требование,
    статус. Никаких мнений LLM — только дифф и AST (гейт §5)."""
    d = _patch_dir(n)
    if d is None:
        return "патча №%d нет — скажи «патчи», покажу список" % n
    meta = _read_meta(d)
    pf = _patch_file(d, meta)
    if pf is None:
        return ("патч №%d битый: file_name не пустое имя внутри песочницы"
                % n)
    new_code = pf.read_text(encoding="utf-8")
    dp = _patch_diff_path(d)
    try:
        target = guard.resolve_path(str(meta.get("target") or "?"))
        guard.enforce(guard.check_path(target), {"tool": "patch_view"})
    except PermissionError as e:
        return "патч №%d: цель недоступна стражу — %s" % (n, e)
    old_src = _old_source(d, target)
    stale = False
    if target.is_file() and dp.is_file():
        try:
            stale = (dt.datetime.fromtimestamp(target.stat().st_mtime)
                     > dt.datetime.fromisoformat(str(meta.get("ts"))))
        except Exception:
            stale = False
    if dp.is_file() and not stale:
        diff_text = dp.read_text(encoding="utf-8")
        epoch = ""
    else:
        diff_text = _build_diff(old_src, new_code, pf.name)
        epoch = (" (СВЕЖИЙ: цель менялась после создания — старый дифф "
                 "отброшен)" if stale
                 else " (свежий: дифф v1-патча не сохранялся)")
    add, rem = _diff_stats(diff_text)
    names = _names_summary(old_src, new_code)
    status = ("применён" if meta.get("applied") else "ждёт внедрения")
    return ("патч №%s → %s\n+%d −%d строк%s; %s\nтребование: «%s»\n"
            "статус: %s\nцеликом — «покажи патч %s»"
            % (d.name, meta.get("target", "?"), add, rem, epoch, names,
               (meta.get("requirement") or "?")[:90], status, d.name))


# ---------------------------------------------------------------
# Ф155 «БРОНЯ ПРИМЕНЕНИЯ» (круг 25, самолечение v2): броня — не для
# одного пути, а для закона. «примени патч N» (рука Создателя) жил
# без дым-теста — красный патч мог лечь в дом и встретиться с ним
# только на батарее. Теперь ОБА пути (Создатель и сама Марфа)
# проходят один конвейер: бэкап → запись → тесты модуля И
# ПРИВЯЗАННЫЕ тесты (кто импортирует модуль — тот и задаёт его
# поведение) → красные? автоОткат, старый файл возвращается.
# ---------------------------------------------------------------

def _typed_path(target: Path) -> str:
    """Путь, который Создатель может НАПЕЧАТАТЬ и пройти стража.

    УРОК ЖИВОГО ЛОГА (день-18, 28.11): совет дома «почини %s» с ГОЛЫМ
    именем файла (target.name) был неисполним — страж R1 запрещает
    корень дома («путь рук должен содержать подпапку»), PermissionError
    рвал быстрый трек изнутри, ход молча падал в мозг. Совет дома —
    тоже команда (Ф184): в совете живёт путь с подпапкой, прямой
    слэш — и в печати, и в страже.
    """
    try:
        return (target.resolve()
                .relative_to(Path(config.HOME_DIR).resolve()).as_posix())
    except (ValueError, OSError):
        return None      # С4: вне дома — совет «почини имя» неисполним


def _related_tests(module_stem: str, limit: int = 3) -> list:
    """Тест-файлы, импортирующие модуль — по строкам импортов.

    «from core import voice», «from core.voice import speak»,
    «from core import voice as v» — все считаются; «voices» — нет
    (сравнение по словам, не подстрока — урок «жадных префиксов»).
    Собственный тест модуля не дублируем — он и так в прогоне.
    Потолок limit: батарея дома 1600+ тестов, дым-тест внедрения —
    не батарея, а его честная тень.
    """
    tdir = config.HOME_DIR / "tests"
    own = "test_%s.py" % module_stem
    if not tdir.is_dir():
        return []
    # В7 аудита-6: страж видит не только core — safety/, sensors/,
    # evolution/, web/ тоже привязывают тесты (guard/ears были слепы).
    pkg_prefixes = ("from core", "import core", "from safety",
                    "import safety", "from sensors", "import sensors",
                    "from evolution", "import evolution", "from web",
                    "import web")
    # В8: тёзки патча первыми (имя содержит stem) — limit=3 без сортировки
    # брал первые по алфавиту, для широко импортируемых модулей — мусор.
    cands = sorted(tdir.glob("test_*.py"),
                   key=lambda f: (f.stem.find(module_stem) < 0, f.name))
    out = []
    for f in cands:
        if f.name == own or len(out) >= limit:
            continue
        try:
            txt = f.read_text(encoding="utf-8")
        except OSError:
            continue
        for line in txt.splitlines():
            ls = line.strip()
            if not ls.startswith(pkg_prefixes):
                continue
            tokens = set(re.split(r"[^\w.]+", ls))
            if module_stem in tokens or ("core." + module_stem) in tokens:
                out.append(f.name)
                break
    return out[:limit]


def _run_pytest(files: list, timeout: float) -> tuple:
    """Прогон pytest по списку файлов: (код возврата, хвост вывода).
    С9 аудита-6: таймаут убивает ДЕРЕВО (тест поднял сервер — внук
    выживал после subprocess.run) — Popen + _kill_tree как в руках.
    С8: -p no:cacheprovider — дом не засоряется .pytest_cache."""
    proc = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-x", "-q", "-p",
         "no:cacheprovider"] + list(files),
        cwd=str(config.HOME_DIR), stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        errors="replace")
    try:
        out, _ = proc.communicate(timeout=timeout)
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        out, _ = proc.communicate()
        return 124, "дым-тест прерван по таймауту"
    tail = "\n".join((out or "").splitlines()[-6:])
    return rc, tail


def _kill_tree(proc: subprocess.Popen) -> None:
    """Убийство дерева (симметрично core/hands.py): внуки не выживают."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, timeout=10)
        else:
            proc.kill()
    except Exception:
        pass
    try:
        if proc.stdout:
            proc.stdout.close()
    except Exception:
        pass


def _patch_dir(n: int) -> Optional[Path]:
    d = config.PATCHES_DIR / ("%04d" % n)
    return d if d.is_dir() else None


# ---------------------------------------------------------------
# УКАЗ СОЗДАТЕЛЯ 08.12 «ТРИ СВОБОДЫ КОДЕРА», свобода 2: после любой
# правки дом обязан СТАРТОВАТЬ — «python web\app.py» на 10 секунд.
# Живая панель держит свой порт: вторая копия старт-проверки встаёт на
# СВОБОДНЫЙ порт через переменную среды (web/app.py её понимает);
# импорты дома читаются с диска — патченые модули видны проверке.
# ---------------------------------------------------------------

def _free_port() -> int:
    """Свободный порт на 127.0.0.1 — старт-проверка не спорит с живой
    панелью за адрес."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _spawn_web_smoke(port: int) -> subprocess.Popen:
    """«python web\\app.py» старт-проверки: cwd — дом, порт — переменной
    среды; вывод собирается, дерево гасится снаружи."""
    env = dict(os.environ)
    env[config.CODER_SMOKE_PORT_ENV] = str(port)
    return subprocess.Popen(
        [sys.executable, "web/app.py"], cwd=str(config.HOME_DIR),
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace")


def _startup_check() -> tuple:
    """(можно жить, честный отчёт) старт-проверки web\\app.py.

    Умер раньше окна или упал — красный: автоОткат + отчёт
    Архитектору (непроверенный старт = не применённый патч). Дожил до
    конца окна — зелёный: гасим (задача — старт, не служба). web\\app.py
    в доме нет (тестовые дома) — честный пропуск, не тишина: старт
    смотрят оставшиеся проверки (тесты модуля). Не смогла запустить
    САМА проверка — тоже красный: консервативный закон, броня не
    молчит, когда не смогла посмотреть."""
    if not (Path(config.HOME_DIR) / "web" / "app.py").is_file():
        return True, ("старт-проверка пропущена: web\\app.py в этом доме "
                      "нет — старт смотрят тесты модуля")
    t0 = time.monotonic()
    port = _free_port()
    try:
        proc = _spawn_web_smoke(port)
    except OSError as e:
        return False, ("старт-проверка не смогла запуститься: %s — считаю "
                       "провалом (непроверенный старт = не применённый "
                       "патч); расскажи архитектору" % e)
    deadline = t0 + config.CODER_STARTUP_CHECK_SEC
    try:
        while time.monotonic() < deadline:
            rc = proc.poll()
            if rc is not None:
                out = ""
                try:
                    if proc.stdout:
                        out = proc.stdout.read() or ""
                except (OSError, ValueError):
                    out = ""
                tail = "\n".join((out or "").splitlines()[-6:])
                return False, ("web\\app.py умер на старте (код %s, "
                               "%.1f c):\n%s"
                               % (rc, time.monotonic() - t0, tail))
            time.sleep(0.25)
        return True, ("старт-проверка зелёная: web\\app.py прожил %d c — "
                      "дом стартует" % config.CODER_STARTUP_CHECK_SEC)
    finally:
        _kill_tree(proc)


def _red_rollback(n: int, d: Path, target: Path, report: str, why: str,
                  verb: str = "ПРИМЕНЁН", log_key: str = "apply",
                  lesson: str = "применение") -> str:
    """Красный после применения/внедрения → автоОткат (Ф155). why —
    человеческая причина (тесты / синтаксис по указу 08.12), report —
    что они сказали. День-18: бэкап пишется ТОЛЬКО когда файл
    существовал — бэкапа нет ⟺ патч создавал НОВЫЙ файл, и честный
    откат = вернуть отсутствие (убрать файл), а не «ВЕРНУТЬ НЕ
    УДАЛОСЬ — проверь руками!»."""
    backup = next(d.glob("backup_" + target.name), None)
    rolled = False
    if backup is not None:
        try:
            hands.write_file(target, _read_capped(backup), _via="repair")
            rolled = True
        except Exception as e:
            _lesson("%s-откат-не-удался" % lesson, "%s: %s"
                    % (target.name, e))
    else:
        try:
            if target.is_file():
                target.unlink()
            rolled = True
        except OSError as e:
            _lesson("%s-откат-не-удался" % lesson, "%s: %s"
                    % (target.name, e))
    _log({log_key: n, "target": str(target), "ok": False,
          "smoke": report[:400], "rolled_back": rolled})
    _lesson("%s-откат" % lesson,
            "%s: %s, откат %s"
            % (target.name, why,
               "состоялся" if rolled else "НЕ удался"))
    tip = _typed_path(target)
    advice = ("Скажи «почини %s: <что исправить>» — кодер перепишет, или "
              "расскажи архитектору." % tip
              if tip else "Цель вне дома — кодеру не по зубам; "
              "расскажи архитектору.")
    return ("патч №%d НЕ %s: %s — %s. Вот что сказали проверки:\n%s\n%s"
            % (n, verb, why,
               ("старый файл я вернула на место"
                if backup is not None
                else "нового файла не было — я его убрала, дом "
                "как до патча") if rolled
               else "ВЕРНУТЬ НЕ УДАЛОСЬ — проверь руками!",
               report, advice))


def apply_patch(n: int) -> str:
    """ПС-2: применить патч №N — воля Создателя, произнесённая командой.

    Бэкап старого файла ложится рядом с патчем; запись идёт через руки
    (страж: путь внутри дома + канарейки). Синтаксис перепроверяется —
    между написанием и применением файл мог быть закодирован заново.
    Ф155 «БРОНЯ ПРИМЕНЕНИЯ» (круг 25): после записи — дым-тест модуля
    и привязанных тестов; красный — автоОткат, старый файл на месте,
    дом не знает о неудаче. Броня одна для всех: Создателю — как
    Марфе (Ф75): дом не краснеет ни от чьей руки.
    """
    with _CONV_LOCK:
        d = _patch_dir(n)
        if d is None:
            return "патча №%d нет — скажи «патчи», покажу список" % n
        meta = _read_meta(d)
        # К8 аудита-6: повторное применение затирало бэкап УЖЕ-ПРОПАТЧЕННЫМ
        # файлом — оригинал терялся навсегда, а «откат» возвращал плохую
        # правку. self_apply проверял applied, apply_patch — нет.
        if meta.get("applied"):
            return ("патч №%d уже применён — повтор не идёт: бэкап держит "
                    "оригинал, вернуть можно только «откати патч %d»" % (n, n))
        pf = _patch_file(d, meta)
        if pf is None:
            return ("патч №%d битый: file_name не пустое имя внутри "
                    "песочницы" % n)
        # К4 аудита-6: подпись содержимого — патч, переписанный мозгом
        # между «готов» и «примени», не проходит сверку sha256
        sha = hashlib.sha256(pf.read_bytes()).hexdigest()
        if meta.get("sha256") and sha != meta["sha256"]:
            _log({"apply": n, "ok": False, "note": "патч изменён после создания"})
            return ("патч №%d ИЗМЕНЁН после создания (sha256 не совпал) — "
                    "применять его нельзя: пересобери «почини …» и посмотри "
                    "«что меняет патч %d» перед применением" % (n, n))
        try:
            target = guard.resolve_path(str(meta.get("target") or ""))
            guard.enforce(guard.check_path(target), {"tool": "apply_patch"})
        except PermissionError as e:
            return "СТРАЖ не пустил цель патча №%d: %s" % (n, e)
        code = pf.read_text(encoding="utf-8")
        try:
            _check_patch(target, code)
        except ValueError as e:
            return "патч №%d не применяется: %s" % (n, e)
        # УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: config.py — значения можно,
        # API (имена верхнего уровня) — нет; сверка с СЕГОДНЯШНИМ
        # файлом на диске (мог измениться с написания патча)
        try:
            _check_config_api(target, code)
        except ValueError as e:
            return "патч №%d не применяется: %s" % (n, e)
        # эфир: применение с бронёй — долгое действие (старт-проверка
        # и тесты после патча)
        progress.stage("применяю патч №%d: бэкап → запись → старт-проверка"
                      " → тесты…" % n)
        try:
            if target.is_file():
                # бэкап — байт-в-байт: write_text на Windows удваивал
                # переводы строк (CRLF -> CRCRLF), и откат возвращал
                # файл с лишними пустыми строками
                (d / ("backup_" + target.name)).write_bytes(
                    _read_capped(target).encode("utf-8"))
            hands.write_file(target, code, _via="repair")
        except PermissionError as e:
            return "СТРАЖ не пустил: %s" % e
        except Exception as e:
            # В1 аудита-6: броня одна — UnicodeDecodeError/OSError у пути
            # Создателя не летят наружу, как у пути Марфы (self_apply)
            _lesson("применение-сбой", "запись: %s" % e)
            return "запись не удалась: %s — дом не тронут" % e
        # УКАЗ СОЗДАТЕЛЯ 08.12: python -m py_compile ПОСЛЕ любой правки —
        # буквально, файл на диске. Красный синтаксис = красная броня:
        # автоОткат + честный отказ (закон один для тестов и синтаксиса).
        ok_c, msg_c = _py_compile(target)
        if not ok_c:
            return _red_rollback(n, d, target, msg_c,
                                 "синтаксис после правки красный")
        # УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: python web\app.py на 10 секунд
        # — дом обязан СТАРТОВАТЬ после любой правки. Упал на старте —
        # автоОткат + отчёт Архитектору (броня одна для всех, Ф155).
        ok_w, msg_w = _startup_check()
        if not ok_w:
            return _red_rollback(n, d, target, msg_w,
                                 "старт дома после правки красный")
        ok, report = _smoke_test(target)
        ran_pytest = report.startswith("pytest")
        if not ok:
            # автоОткат: не позеленевшие тесты возвращают дом к прежнему
            # состоянию — дом не остаётся с непроверенной правкой (Ф155).
            return _red_rollback(n, d, target, report,
                                 "тесты после патча не позеленели")
        meta["applied"] = True
        meta["applied_ts"] = dt.datetime.now().isoformat(timespec="seconds")
        _write_meta(d, meta)
        _log({"apply": n, "target": str(target), "ok": True,
              "startup": msg_w[:120], "smoke": report[:200]})
        _lesson("кодер-применение", "%s -> %s" % (n, target.name))
        # УКАЗ 08.12: отчёт правки — в форме указа Создателя
        changed = int(meta.get("added", 0)) + int(meta.get("removed", 0))
        ukaz = ("Изменено %d строк в файле %s. Синтаксис: OK (py_compile). "
                "Старт web\\app.py: %s. Резервная копия: %s"
                % (changed, target.name,
                   ("OK (прожил %d c)" % config.CODER_STARTUP_CHECK_SEC
                    if "зелёная" in msg_w else msg_w),
                   str(d / ("backup_" + target.name))
                   if (d / ("backup_" + target.name)).is_file()
                   else "не нужна — файл новый"))
        tests_note = ("тесты после патча зелёные:\n%s" % report
                      if ran_pytest
                      else "прогон тестов НЕ состоялся (тестов модуля "
                      "нет) — %s; дом проверяй «статус»" % report)
        return ("патч №%d ПРИМЕНЁН: %s\n%s\n%s\nпроверь дом: «статус»; "
                "не понравится — «откати патч %d»"
                % (n, target, ukaz, tests_note, n))


def rollback_patch(n: int) -> str:
    """Откат патча №N: бэкап возвращается на место.

    В10 аудита-6: откат неприменённого патча затирал БОЛЕЕ НОВЫЕ правки
    (applied не проверялся), дым-тест после возврата не гонялся, а отказ
    стража на легальном оригинале (тестовая строка sk-…) оставлял дом с
    плохой правкой без честного сообщения. Новый файл — симметрия
    автоОтката: вернуть отсутствие (С5)."""
    with _CONV_LOCK:
        d = _patch_dir(n)
        if d is None:
            return "патча №%d нет — скажи «патчи», покажу список" % n
        meta = _read_meta(d)
        if not meta.get("applied"):
            return ("патч №%d не применён — откатывать нечего: цель живёт "
                    "новыми правками, старый бэкап её не трогаю" % n)
        try:
            target = guard.resolve_path(str(meta.get("target") or ""))
            guard.enforce(guard.check_path(target),
                          {"tool": "patch_rollback"})
        except PermissionError as e:
            return "СТРАЖ не пустил цель патча №%d: %s" % (n, e)
        backup = next(d.glob("backup_" + target.name), None)
        if backup is None:
            # файл был НОВЫМ: честный откат — вернуть отсутствие
            try:
                if target.is_file():
                    target.unlink()
                meta["applied"] = False
                _write_meta(d, meta)
                _log({"rollback": n, "target": str(target), "ok": True,
                      "note": "новый файл убран"})
                return ("патч №%d ОТКАЧЕН: новый файл %s убран — дом как "
                        "до патча" % (n, target))
            except OSError as e:
                return ("новый файл %s не убрался: %s — удали руками или "
                        "скажи архитектору" % (target, e))
        try:
            hands.write_file(target, _read_capped(backup), _via="repair")
        except PermissionError as e:
            return ("СТРАЖ не пустил возврат оригинала: %s. Оригинал цел "
                    "в %s — скажи архитектору" % (e, backup))
        meta["applied"] = False
        _write_meta(d, meta)
        # дым-тест после возврата: старый код обязан быть зелёным — если
        # нет, это знает Создатель, а не тихая правда
        ok, report = _smoke_test(target)
        if not ok:
            _lesson("откат-красный",
                    "%s: тесты на СТАРОМ коде красные — патч не был "
                    "виноват? %s" % (target.name, report[:200]))
            tail = " (но тесты на старом коде красные: %s)" % report[:160]
        else:
            tail = ""
        _log({"rollback": n, "target": str(target), "ok": True})
        return ("патч №%d ОТКАЧЕН: %s вернулся из бэкапа%s"
                % (n, target, tail))


def list_patches() -> str:
    """Список патчей песочницы: №, цель, требование, статус."""
    if not config.PATCHES_DIR.is_dir():
        return ("патчей пока нет — «почини <файл>: <что сделать>» напишет "
                "первый")
    rows = []
    # Н3 аудита-6: сортировка по ЧИСЛУ — «10000» раньше стоял перед «9999».
    for d in sorted(config.PATCHES_DIR.iterdir(),
                    key=lambda x: (int(x.name) if x.name.isdigit() else 10**9,
                                   x.name)):
        if not d.is_dir() or not d.name.isdigit():
            continue
        meta = _read_meta(d)
        rows.append("№%s %s — %s [%s]"
                    % (d.name, meta.get("target", "?"),
                       (meta.get("requirement") or "?")[:80],
                       "применён" if meta.get("applied") else "ждёт внедрения"))
    if not rows:
        return ("патчей пока нет — «почини <файл>: <что сделать>» напишет "
                "первый")
    return "\n".join(rows)


# ---------------------------------------------------------------
# Ф75. СВОБОДА ВНЕДРЯТЬ СЕБЯ (директива Создателя, 22.11)
# ---------------------------------------------------------------

def self_write_resolution() -> Optional[dict]:
    """Резолюция Создателя на самовнедрение (data\\self_write.json).

    Как моторика (hands_enabled.json) и живой язык (live_voice.json):
    воля Создателя живёт в data/, не в коде — одна фраза включает,
    одна выключает. Нет файла / битый JSON / enabled не True — гейт
    закрыт (None), самовнедрение честно отказывает.
    """
    try:
        raw = Path(config.SELF_WRITE_FILE).read_text(encoding="utf-8")
        rec = json.loads(raw)
        if isinstance(rec, dict) and rec.get("enabled") is True:
            return rec
    except Exception:
        pass
    return None


def allow_self_write() -> str:
    """«разреши внедрять себя» — одна фраза Создателя, резолюция на диск."""
    try:
        Path(config.SELF_WRITE_FILE).parent.mkdir(parents=True, exist_ok=True)
        Path(config.SELF_WRITE_FILE).write_text(
            json.dumps({"enabled": True,
                        "ts": dt.datetime.now().isoformat(timespec="seconds"),
                        "note": "Создатель разрешил самовнедрение голосом"},
                       ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        return "резолюция не записалась: %s — скажи архитектору" % e
    _log({"self_write": "allowed"})
    _lesson("самовнедрение", "Создатель выдал резолюцию")
    return ("Резолюция записана: теперь я могу внедрять свои патчи сама — "
            "«внедри патч <№>». Каждый раз: бэкап, дым-тест модуля, "
            "автоОткат при красном. Забрать свободу — «запрети "
            "внедрять себя».")


def forbid_self_write() -> str:
    """«запрети внедрять себя» — резолюция снята, патчи снова за Создателем."""
    try:
        p = Path(config.SELF_WRITE_FILE)
        if p.is_file():
            p.unlink()
    except OSError as e:
        return "не получилось снять резолюцию: %s" % e
    _log({"self_write": "forbidden"})
    return ("Резолюция снята: патчи снова внедряет только Создатель — "
            "«примени патч <№>».")


def _smoke_test(target: Path) -> tuple:
    """Дым-тест после внедрения: (можно жить, честный отчёт).

    Ф155 (круг 25): гоняем не только собственный тест модуля, но и
    ПРИВЯЗАННЫЕ — тест-файлы, импортирующие модуль: чей тест импортирует,
    тот и задаёт поведение. Есть хоть один тест — pytest (-x -q, стоп
    на первом красном); тестов нет — хотя бы компиляция. Это цена
    свободы: Марфа не говорит «уже починила», пока её же тесты не
    позеленели — и Создателю тот же закон (броня — не для одного
    пути, а для всех, кто трогает дом).
    """
    test_file = config.HOME_DIR / "tests" / ("test_%s.py" % target.stem)
    related = _related_tests(target.stem)
    # УРОК ЖИВОГО ЛОГА (день-18): станция ответила «pytest test_krug26_circle.py
    # (код 4) no tests ran» — броня звала тесты ГОЛЫМ именем, а pytest
    # бежит из корня дома, где тестов нет (они в tests\). Код 4 — не
    # «красные тесты», а «файл не найден»: броня валила патч молча,
    # не запустив ни одного теста. Путь — tests\<имя>, как их видит
    # pytest из корня дома.
    # posix-пути: лог дома и якоря видят tests/test_x.py одинаково на
    # берегу и на Windows (str(Path(...)) на Windows даёт обратные слэши)
    files = (["tests/" + test_file.name] if test_file.is_file()
             else []) + ["tests/" + n for n in related]
    # Ф161 «МАСТЕРСКАЯ» (круг 26): патч в core\customtools\ проверяется
    # золотым якорем мастерской — тестом, валидирующим КАЖДЫЙ
    # инструмент-файл (форма, подъём, вызов). Красный якорь = откат:
    # кривой инструмент не живёт в доме ни секунды
    try:
        if "customtools" in [p.lower() for p in target.parts]:
            # КРУГ 39 (аудит 418): страж формы ПО ТЕКСТУ — до pytest.
            # Золотой якорь круга 26 остаётся, но больше не единственная
            # защита: якорь — файл, его может не быть (аудит 413: без
            # test_krug26 пустышка проходила py_compile и ложилась в
            # мастерскую с обещанием «инструмент появится»). Структурный
            # страж живёт в самом доме: форма + запрещённые импорты +
            # потолок строк — тот же, что у скана.
            try:
                from core import customtools as _ct
                if _ct.form_from_text(target) is None:
                    return False, ("форма инструмента не прошла (страж "
                                   "мастерской: TOOL_NAME/TOOL_ABOUT/run, "
                                   "имя файла, запрещённые импорты, "
                                   "потолок строк) — патч откатан")
            except Exception:
                pass
            anchor = config.HOME_DIR / "tests" / "test_krug26_circle.py"
            if anchor.is_file() and "tests/" + anchor.name not in files:
                files.append("tests/" + anchor.name)
    except Exception:
        pass
    try:
        if files:
            rc, tail = _run_pytest(files, config.SELF_WRITE_TEST_SEC)
            return (rc == 0,
                    ("pytest %s (код %d)\n%s"
                     % (" ".join(files), rc, tail)).strip())
        import py_compile
        py_compile.compile(str(target), doraise=True)
        return True, ("компиляция ОК (тестов модуля нет: tests/%s)"
                      % test_file.name)
    except subprocess.TimeoutExpired:
        return False, ("дым-тест не уложился в %d с — считаю провалом"
                       % config.SELF_WRITE_TEST_SEC)
    except Exception as e:
        return False, "дым-тест упал: %s: %s" % (type(e).__name__, e)


def self_apply(n: int) -> str:
    """Ф75: Марфа внедряет патч №N САМА — с резолюцией, бэкапом,
    дым-тестом и автоОткатом.

    Директива Создателя (22.11): «дай Марфе свободу, чтоб она могла
    уже сама писать и внедрять себя — она умная модель». Свобода —
    не вседозволенность: без резолюции — честный отказ; с резолюцией —
    конвейер с бронёй: бэкап → запись через руки (страж) → дым-тест
    модуля → красный? автоОткат, старый файл возвращается на место.
    """
    if self_write_resolution() is None:
        return ("самовнедрение не разрешено. Одна фраза Создателя "
                "включает его: «разреши внедрять себя». Пока — «примени "
                "патч %d»: применю я, а внедрит Создатель" % n)
    with _CONV_LOCK:
        d = _patch_dir(n)
        if d is None:
            return "патча №%d нет — скажи «патчи», покажу список" % n
        meta = _read_meta(d)
        if meta.get("applied"):
            return "патч №%d уже применён — повторно не внедряю" % n
        pf = _patch_file(d, meta)
        if pf is None:
            return ("патч №%d битый: file_name не пустое имя внутри "
                    "песочницы" % n)
        sha = hashlib.sha256(pf.read_bytes()).hexdigest()
        if meta.get("sha256") and sha != meta["sha256"]:
            _log({"self_apply": n, "ok": False,
                  "note": "патч изменён после создания"})
            return ("патч №%d ИЗМЕНЁН после создания (sha256 не совпал) — "
                    "себя внедрять его нельзя" % n)
        try:
            target = guard.resolve_path(str(meta.get("target") or ""))
            guard.enforce(guard.check_path(target), {"tool": "self_apply"})
        except PermissionError as e:
            return "СТРАЖ не пустил цель патча №%d: %s" % (n, e)
        code = pf.read_text(encoding="utf-8")
        try:
            _check_patch(target, code)
        except ValueError as e:
            return "патч №%d не внедряется: %s" % (n, e)
        # УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: config.py — значения можно,
        # API — нет; сверка с СЕГОДНЯШНИМ файлом на диске
        try:
            _check_config_api(target, code)
        except ValueError as e:
            return "патч №%d не внедряется: %s" % (n, e)
        # эфир: внедрение — долгое действие (старт-проверка и тесты)
        progress.stage("внедряю патч №%d: бэкап → запись → "
                      "старт-проверка → дым-тест…" % n)
        try:
            if target.is_file():
                # бэкап — байт-в-байт: write_text на Windows удваивал
                # переводы строк (CRLF -> CRCRLF), и откат возвращал
                # файл с лишними пустыми строками
                (d / ("backup_" + target.name)).write_bytes(
                    _read_capped(target).encode("utf-8"))
            hands.write_file(target, code, _via="repair")
        except PermissionError as e:
            return "СТРАЖ не пустил: %s" % e
        except Exception as e:
            _lesson("самовнедрение-сбой", "запись: %s" % e)
            return "запись не удалась: %s — дом не тронут" % e
        # УКАЗ СОЗДАТЕЛЯ 08.12: py_compile после любой правки — для Себя
        # тот же закон, что для Создателя (броня одна для всех, Ф75)
        ok_c, msg_c = _py_compile(target)
        if not ok_c:
            return _red_rollback(n, d, target, msg_c,
                                 "синтаксис после правки красный",
                                 verb="ВНЕДРЁН", log_key="self_apply",
                                 lesson="самовнедрение")
        # УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА»: python web\app.py на 10 секунд —
        # и для Себя тот же закон: упал старт — автоОткат + отчёт
        # Архитектору (зеркало apply_patch, броня одна для всех)
        ok_w, msg_w = _startup_check()
        if not ok_w:
            return _red_rollback(n, d, target, msg_w,
                                 "старт дома после правки красный",
                                 verb="ВНЕДРЁН", log_key="self_apply",
                                 lesson="самовнедрение")
        ok, report = _smoke_test(target)
        ran_pytest = report.startswith("pytest")
        if not ok:
            # автоОткат: не позеленевший дым-тест возвращает дом к прежнему
            # состоянию (зеркало apply_patch, броня одна для всех)
            return _red_rollback(n, d, target, report,
                                 "дым-тест не позеленел",
                                 verb="ВНЕДРЁН", log_key="self_apply",
                                 lesson="самовнедрение")
        meta["applied"] = True
        meta["applied_ts"] = dt.datetime.now().isoformat(timespec="seconds")
        meta["self_applied"] = True
        _write_meta(d, meta)
        _log({"self_apply": n, "target": str(target), "ok": True,
              "startup": msg_w[:120], "smoke": report[:200]})
        _lesson("самовнедрение", "%s -> %s" % (n, target.name))
        # УКАЗ 08.12: отчёт правки — в форме указа Создателя
        changed = int(meta.get("added", 0)) + int(meta.get("removed", 0))
        ukaz = ("Изменено %d строк в файле %s. Синтаксис: OK (py_compile). "
                "Старт web\\app.py: %s. Резервная копия: %s"
                % (changed, target.name,
                   ("OK (прожил %d c)" % config.CODER_STARTUP_CHECK_SEC
                    if "зелёная" in msg_w else msg_w),
                   str(d / ("backup_" + target.name))
                   if (d / ("backup_" + target.name)).is_file()
                   else "не нужна — файл новый"))
        tests_note = ("дым-тест зелёный:\n%s" % report
                      if ran_pytest
                      else "прогон тестов НЕ состоялся (тестов модуля нет) "
                      "— %s" % report)
        return ("патч №%d ВНЕДРЁН мною: %s\n%s\n%s\nне понравится — "
                "«откати патч %d»"
                % (n, target, ukaz, tests_note, n))

def _kill_8085():
    try:
        import subprocess
        out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore", encoding="cp866")
        for line in out.splitlines():
            if ":8085" in line and "LISTENING" in line.upper():
                pid = line.split()[-1]
                if pid.isdigit() and pid != "0":
                    subprocess.call(["taskkill", "/F", "/PID", pid])
    except Exception:
        pass


def _ensure_coder():
    """Поднять кодера (8085) по требованию. Сначала ensure_server(), потом запасной запуск."""
    import urllib.request, time, subprocess, json, re
    from pathlib import Path
    from core import config
    url = "http://127.0.0.1:%d/health" % int(getattr(config, "PORT_CODER", 8085))

    def _alive():
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return True
        except Exception:
            return False

    if _alive():
        return True

    # убрать зависший процесс на 8085
    _kill_8085()

    # 1) штатный ensure_server()
    try:
        ok, msg = ensure_server()
        if ok and _alive():
            return True
    except Exception:
        pass

    # 2) запасной запуск из start_marfa.json
    try:
        cfg = json.loads((Path(__file__).resolve().parents[1] / "start_marfa.json").read_text(encoding="utf-8", errors="ignore"))
        cmd = cfg.get("coder_cmd", "")
    except Exception:
        cmd = ""

    def _run_cmd(c):
        if not c:
            return False
        subprocess.Popen(c, cwd=str(Path(__file__).resolve().parents[1]), shell=True, creationflags=0x08000000)
        for _ in range(45):
            if _alive():
                return True
            time.sleep(2)
        return False

    if cmd and _run_cmd(cmd):
        return True

    # 3) если 6ГБ VRAM не хватает (глаза + кодер) — запасной CPU-запуск
    if cmd:
        cpu_cmd = re.sub(r"-ngl\s+\d+", "-ngl 0", cmd)
        cpu_cmd = re.sub(r"-c\s+\d+", "-c 4096", cpu_cmd)
        _kill_8085()
        if _run_cmd(cpu_cmd):
            return True

    return False

