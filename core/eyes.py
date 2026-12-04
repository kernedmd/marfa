# -*- coding: utf-8 -*-
"""core/eyes.py — ГЛАЗА ДОМА (Г-1 принят, Г-2 — глаза в агенте, v2 — 22.11).

Сенсор зрения: Qwen2.5-VL-3B на порту 8083 (llama-server, CUDA). Мозг (8082)
про порт глаз не знает — агент сам ходит к сенсору за дескриптором экрана.

Правила, выжатые из приёмки Г-1 (tests/vision_smoke.py v1.1-v1.5):
- глаза ТОЛЬКО ЧИТАЮТ экран: ни курсора, ни кликов — это территория РУК
  под надзором стража;
- рабочая ширина кадра 1280 (8.8 с на GTX 1060, принято с отклонением);
- у каждого вопроса своя грамматика: дескриптору — SCHEMA ниже;
- сенсор — не парсер: ответ выковыривается из fences/текста (parse_json);
- состояние экрана проверяют ПИКСЕЛИ, а не мнение сенсора (урок v1.5).

v2 (22.11): «шуточно-фейковый» пример [11,22,33,44] + прямой запрет
копирования, description первой строкой, цепочка грамматик schema →
json_object → raw.

v3 (живой прогон v2, 22.11): антипопугай ПРОВАЛИЛСЯ — модель выдала
фейковый пример КАК РЕАЛЬНОСТЬ («Экран с текстом и кнопкой», оба
бокса [11,22,33,44], кнопка «пример-надпись», 148.2 с). Урок
эскалирован: 3B-модель копирует ЛЮБОЙ пример значений — в промптах
сенсора теперь НЕТ НИ ОДНОГО примера, поля описаны словами. И разводка
путей:
- ЧАТ («посмотри», «что ты видишь») — вообще без JSON: сенсор описывает
  экран живым текстом и цитирует надписи дословно; естественный ответ
  кончается EOS, а не упирается в лимит токенов; если сенсор по привычке
  ответил JSON — из него достаётся description;
- СТРУКТУРНЫЙ ДЕСКРИПТОР (для РУК и экзамена Р-0) — отдельный промпт
  без примера + честная геометрия: bbox обязан жить внутри кадра, что
  отправлен глазам (выдуманные боксы выбрасываются), а шаблонные
  значения («пример-надпись») бракуются на корню — Создателю честная
  ошибка, не фейк про экран.

Камера (22.11, просьба Создателя «онлайн-знакомство»): веб-камера —
второй источник зрения, «посмотри в камеру» / «посмотри на меня».
OpenCV ставится отдельно; нет его или нет камеры — честная ошибка.

Аптечка (22.11, вечер): «ПОчему ты сам не установишь?» — резолюция
Создателя. Нет cv2 — Марфа ставит opencv-python САМА, pip'ом СВОЕГО
интерпретатора (sys.executable -m pip: голый pip на Windows — чужой,
системный, урок живого прогона «Requirement already satisfied …
python311» при по-прежнему мёртвом cv2).

Статистика дескриптора (22.11, вечер): пустой elements — не приговор,
а симптом с причиной. _validate_elements кладёт в d["_stats"]
{raw, kept, dropped}: руки и экзамен честно говорят, ПОЧЕМУ пусто —
модель ничего не вернула / геометрия не прошла проверку / надписи
не прочитаны. Молчаливое выбрасывание боксов лишило архитектора
диагноза в живом прогоне («глаза не прочитали ни одной надписи» —
а почему?).

Швы для тестов: _screenshot_b64 / _camera_b64 / _post_chat / health /
health_cached / _VISION_ERROR — tests/test_eyes.py подменяют их, реальный
сервер, камера и экран не нужны.
"""
from __future__ import annotations

import base64
import io
import json
import re
import time
from pathlib import Path
from typing import Optional, Tuple

import requests

from core import config, progress, selfcare
from safety import guard

try:
    import mss
    from PIL import Image
    _MSS = getattr(mss, "MSS", mss.mss)   # mss.mss устарел в новых версиях
    _VISION_ERROR = None
except ImportError as e:
    _MSS = None
    _VISION_ERROR = "нет модуля зрения: %s (venv\\Scripts\\pip install mss pillow)" % e

EYES = "http://127.0.0.1:%d" % config.PORT_EYES
# КРУГ 38 (аудит 401): константы глаз живут в КОНФИГЕ — единый
# источник (пороги поиска и клика теперь рядом, Ф184 закрыт). Здесь —
# совместимые имена модуля: швы и тесты читают eyes.WORK_WIDTH и родню.
EYES_TIMEOUT = config.EYES_TIMEOUT_SEC
WORK_WIDTH = config.EYES_WORK_WIDTH
CAMERA_WIDTH = config.EYES_CAMERA_WIDTH

# Бюджеты генерации (уроки 132.6 с и 148.2 с): естественный текст
# кончается EOS задолго до лимита, но потолок держит руку на рубильнике.
SCREEN_MAX_TOKENS = config.EYES_SCREEN_MAX_TOKENS
ELEMENTS_MAX_TOKENS = config.EYES_ELEMENTS_MAX_TOKENS

# ЧАТ: живое описание словами. Урок v3: JSON в чате — не сила 3B-модели,
# а описание картинки — её сладкая точка. Примеров значений НЕТ (урок
# v1/v2: любой пример будет списан), требований — словами.
SCREEN_PROMPT = (
    "Ты — зрение Марфы. Посмотри на скриншот и опиши словами, что на "
    "экране: какая программа или окно открыто (назови заголовок, если "
    "читается), о чём написано на экране, какие кнопки, поля и ссылки "
    "видны. ГЛАВНОЕ — ЧИТАЙ надписи и самые важные цитируй дословно. "
    "3-6 предложений по-русски, обычным текстом, без списков координат. "
    "Пиши только то, что реально видно; нечитаемое не выдумывай — скажи "
    "честно «не разберу»."
)

# РЕЖИМ ЧТЕНИЯ (Ф61, №5 роадмапа): все надписи экрана списком —
# для копирования и озвучки. Проза без JSON (урок v3: естественный
# ответ кончается EOS, а не упирается в лимит токенов) и без единого
# примера значений (пример = приглашение списывать его).
READ_PROMPT = (
    "Ты — зрение Марфы. Прочитай ВСЕ надписи, которые видишь на этом "
    "скриншоте, и перечисли их списком: каждая надпись — отдельная "
    "строка, только сам текст надписи, без номеров, кавычек и "
    "пояснений, в порядке сверху вниз, слева направо. Читай дословно: "
    "кнопки, заголовки, пункты меню, тексты полей — всё, что написано. "
    "Нечитаемое пропусти. Не выдумывай того, чего не видишь: пусто "
    "на экране — пустой ответ."
)
READ_MAX_TOKENS = config.EYES_READ_MAX_TOKENS

# СТРУКТУРНЫЙ ДЕСКРИПТОР: для РУК (экзамен Р-0 ищет Пуск по тексту
# элемента и bbox). Поля описаны словами, примера значений нет.
ELEMENTS_PROMPT = (
    "Ты — зрительный сенсор Марфы. Посмотри на скриншот и ответь строго "
    "одним JSON-объектом, без пояснений.\n"
    "Поля объекта:\n"
    "- description — 1-2 предложения по-русски, что происходит на экране;\n"
    "- active_window — заголовок активного окна;\n"
    "- elements — не больше 6 самых важных объектов интерфейса, у каждого "
    "поля: type (ровно одно слово: button, input, link, menu, text, icon "
    "или image), text (надпись, прочитанная с экрана дословно; не "
    "читается — пустая строка), bbox (массив из четырёх целых чисел — "
    "лево, верх, право, низ в пикселях ЭТОГО скриншота), confidence "
    "(число от 0 до 1).\n"
    "Правила: ЧИТАЙ надписи — элемент без прочитанного text почти "
    "бесполезен; не выдумывай — нечитаемому ставь confidence ниже 0.4; "
    "лучше меньше элементов, чем выдуманные. Отвечай только по реальному "
    "скриншоту, не по воображению."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},
        "active_window": {"type": "string"},
        "elements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "text": {"type": "string"},
                    "bbox": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                    "confidence": {"type": "number"},
                },
                "required": ["type", "bbox"],
            },
        },
    },
    "required": ["elements"],
}

# Камера: тоже без примера значений (урок v3 касается и её — пример
# [11,22,33,44] стоял и здесь, «посмотри в камеру» ждала та же беда).
CAMERA_PROMPT = (
    "Ты — зрение Марфы, смотрящее в веб-камеру. Посмотри на кадр и "
    "ответь строго одним JSON-объектом, без пояснений.\n"
    "Поля объекта:\n"
    "- description — 2-4 предложения по-русски: кто и что в кадре;\n"
    "- objects — не больше 5 главных объектов, у каждого поля: name "
    "(слово-два по-русски, что это), bbox (массив из четырёх целых чисел — "
    "лево, верх, право, низ в пикселях ЭТОГО кадра), confidence (число "
    "от 0 до 1).\n"
    "Правила: это живая камера, не скриншот; людей описывай уважительно "
    "и по фактам (мужчина/женщина, во что одет, что делает), лица не "
    "идентифицируй и не выдумывай имён; не выдумывай того, чего нет — "
    "в кадре может быть и пусто."
)

CAMERA_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},
        "objects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "bbox": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                    "confidence": {"type": "number"},
                },
                "required": ["name"],
            },
        },
    },
    "required": ["description"],
}


def health() -> bool:
    """Жив ли сервер зрения (8083)."""
    try:
        return requests.get(EYES + "/health", timeout=5).status_code == 200
    except Exception:
        return False


_health_cache = (False, 0.0)


def health_cached(period: float = 30.0) -> bool:
    """Здоровье глаз с кэшем (Г-2.1). Мозговой трек узнаёт о глазах из
    состояния дома в КАЖДОМ сообщении — а HTTP-пинг по мёртвому порту
    стоит до 5 с тишины. Кэш на `period` секунд: панель остаётся быстрой,
    а Марфа всё равно в курсе, живы ли глаза. Свежесть важнее точности:
    минута устаревания для «посмотри в чат» ничего не решает."""
    global _health_cache
    ok, ts = _health_cache
    now = time.time()
    if ts and now - ts < period:
        return ok
    ok = health()
    _health_cache = (ok, now)
    return ok


def _shrink(img, width: int):
    """Ужать кадр до width БЕЗ апскейла (M12 аудита: маленький экран/камера
    не растягиваем — апскейл кормил сенсор лишними пикселями и секундами).
    PIL — лениво: модуль камеры живёт своей жизнью от mss."""
    from PIL import Image
    width = min(width, img.width)
    scale = width / float(img.width)
    return img.resize((width, max(1, round(img.height * scale))), Image.LANCZOS)


def _screenshot_b64(width: int = WORK_WIDTH):
    """Снимок основного монитора -> PNG base64, ужатый до width (LANCZOS).

    mss снимает в физических пикселях монитора; глаза не трогают мышь,
    поэтому DPI-режим процесса здесь не нужен (в отличие от vision_smoke).

    КРУГ 38 (аудит 373): снимается monitors[1] — ОСНОВНОЙ монитор; окно
    на втором мониторе глаза не видят (честная граница сенсора, не баг
    молчания). Сдвиг монитора в виртуальном столе (left/top) запоминается
    в _screen_offset: клик руками живёт в координатах СТОЛА, а не
    монитора — на основном мониторе Windows сдвиг (0,0), поведение
    прежнее; основной монитор не в начале стола — клик не уезжает.
    """
    global _screen_offset
    with _MSS() as sct:
        mon = sct.monitors[1]
        raw = sct.grab(mon)
        _screen_offset = (int(mon.get("left") or 0), int(mon.get("top") or 0))
        img = Image.frombytes("RGB", raw.size, raw.rgb)
    small = _shrink(img, width)
    buf = io.BytesIO()
    small.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode(), img.size, small.size


_screen_offset = (0, 0)   # сдвиг основного монитора в виртуальном столе


def _post_chat(body: dict, timeout: Optional[float] = None) -> dict:
    """Единый шов HTTP: POST /v1/chat/completions к глазам.

    H5 аудита: timeout задаёт вызывающий из ОБЩЕГО дедлайна вопроса —
    цепочка грамматик не превращается в 3×240 с тишины."""
    r = requests.post(EYES + "/v1/chat/completions", json=body,
                      timeout=EYES_TIMEOUT if timeout is None else timeout)
    r.raise_for_status()
    return r.json()


def _ask(b64: str, prompt: str, schema: Optional[dict],
         max_tokens: int = ELEMENTS_MAX_TOKENS,
         timeout: Optional[float] = None) -> Tuple[str, Optional[str]]:
    """Спросить глаза. Цепочка грамматик (урок 132 секунд):
    строгая схема → простой json_object → без грамматики.

    Если сервер отверг json_schema (мгновенный 400), но знает json_object
    («ответ — только JSON») — модель скована грамматикой и не разговаривает
    в пустоту до лимита токенов. Возвращает (текст ответа, какая грамматика
    сработала: "schema" / "json_object" / None).

    H5 аудита (раунд 2): у вопроса к глазам ОДИН общий бюджет времени
    (EYES_TIMEOUT) на ВСЮ цепочку — раньше висяк сенсора ждал 240 с,
    падал и ждал ЕЩЁ 240 с: до 12 минут блокировки панели. N9: в ошибке —
    ВСЕ попытки, а не только последняя (первая часто информативнее:
    «schema rejected» против голого timeout)."""
    attempts: list = []
    if schema:
        attempts.append("schema")
        attempts.append("json_object")
    attempts.append(None)
    # КРУГ 38 (аудит 387): в сообщении о таймауте — ФАКТИЧЕСКИЙ бюджет
    # вопроса, а не константа: лестница поиска зовёт с остатком, и
    # прежде отчёт врал «240 с» при реальных 37.
    total = EYES_TIMEOUT if timeout is None else timeout
    deadline = time.monotonic() + total
    errors: list[str] = []
    for grammar in attempts:
        left = deadline - time.monotonic()
        if left <= 0:
            errors.append("общее время вопроса вышло (%.0f с)" % total)
            break
        body = {
            "model": "vlm",
            "temperature": 0.1,
            "top_p": 0.8,
            "max_tokens": max_tokens,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "image_url",
                     "image_url": {"url": "data:image/png;base64," + b64}},
                    {"type": "text", "text": prompt},
                ],
            }],
        }
        if grammar == "schema":
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": schema},
            }
        elif grammar == "json_object":
            body["response_format"] = {"type": "json_object"}
        try:
            data = _post_chat(body, timeout=left)
            # КРУГ 38 (аудит 386): finish_reason="length" — ответ ОБРЕЗАН
            # лимитом токенов. Обрезанный JSON не парсится, а отказ
            # выглядел «JSON не закрылся» — другая болезнь, другое
            # лечение. Один ретрай с удвоенным бюджетом генерации —
            # в рамках ОБЩЕГО дедлайна вопроса (у мозга такой ретрай
            # был всегда, у глаз не было).
            choice = (data.get("choices") or [{}])[0]
            if (str(choice.get("finish_reason") or "") == "length"
                    and body["max_tokens"] < _ASK_RETRY_MAX_TOKENS):
                body = dict(body, max_tokens=min(body["max_tokens"] * 2,
                                                 _ASK_RETRY_MAX_TOKENS))
                data = _post_chat(body, timeout=max(0.0, deadline - time.monotonic()))
            return data["choices"][0]["message"]["content"], grammar
        except Exception as e:
            errors.append("%s: %s" % (grammar or "без грамматики", e))
    raise RuntimeError("глаза не ответили: %s" % "; ".join(errors))


_ASK_RETRY_MAX_TOKENS = 1200   # потолок ретрая по finish_reason=length


def parse_json(text: str) -> dict:
    """Сенсор — не парсер: JSON может лежать в ```fences```, сопровождаться
    текстом или хвостом. Выковыриваем первый сбалансированный {...} и парсим
    только его.

    H4 аудита (раунд 2): фигурная скобка ВНУТРИ строкового литерала
    («закрываю } окно») больше не обманывает баланс — парсер ходит
    по строкам с учётом экранирования."""
    clean = text.strip()
    if clean.startswith("```"):
        clean = clean.strip("`").strip()
        if clean.startswith("json"):
            clean = clean[4:]
    try:
        return json.loads(clean)
    except Exception:
        pass
    start = clean.find("{")
    if start < 0:
        raise ValueError("в ответе нет JSON: " + clean[:120])
    in_str = esc = False
    depth = 0
    for i in range(start, len(clean)):
        c = clean[i]
        if esc:
            esc = False
            continue
        if c == "\\":
            if in_str:
                esc = True
            continue
        if c == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return json.loads(clean[start:i + 1])
    raise ValueError("JSON не закрылся: " + clean[start:start + 120])


def _clean_prose(text: str) -> str:
    """Ответ сенсора — в чат: снять мусор генерации (fences, префикс
    «Ответ:», обёртку из кавычек), оставить живой текст. Сенсор не
    парсер — а чат не помойка."""
    s = text.strip()
    if s.startswith("```"):
        s = s.strip("`").strip()
        for pre in ("json", "text"):
            if s.lower().startswith(pre):
                s = s[len(pre):].strip()
                break
    # КРУГ 38 (аудит 359): прежний кортеж был дублем двух ОДИНАКОВЫХ
    # «Ответ:» (побайтово) — вторая итерация ничего не делала. Честная
    # пара — большой и маленький регистр префикса.
    for pre in ("Ответ:", "ответ:"):
        if s.startswith(pre):
            s = s[len(pre):].strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"«»":
        s = s[1:-1].strip()
    return s


# Урок v1→v2→v3: сначала модель списала [64,32,412,58], потом — «шуточный»
# [11,22,33,44] с «пример-надписью». В промптах примеров больше нет; эти
# значения в ответе значат одно: сенсор видит шаблон, а не экран.
_PARROT_TEXTS = ("пример-надпись",)
# КРУГ 38 (аудит 383): комментарий выше обещает браковать и ШАБЛОННЫЕ
# БОКСЫ уроков — [11,22,33,44] (v3) и [64,32,412,58] (v1). Код прежде
# проверял только слово: сенсор, списавший ГЕОМЕТРИЮ примера без его
# надписи, проезжал как «честный элемент». Теперь бракуются оба.
_PARROT_BOXES = ((11, 22, 33, 44), (64, 32, 412, 58))


def _assert_no_parrot(d: dict) -> None:
    """Браковщик шаблонов: если в дескрипторе всплыл текст примера —
    ответ забракован. Создателю — честная ошибка, а не фейк про экран;
    архитектору — сигнал, что пример вернули в промпт."""
    els = d.get("elements") if isinstance(d, dict) else None
    for el in els or []:
        if isinstance(el, dict):
            t = str(el.get("text", "")).strip().lower()
            if any(m in t for m in _PARROT_TEXTS):
                raise ValueError(
                    "глаза вернули шаблон промпта, а не реальный экран — "
                    "ответ забракован; скажи «посмотри» ещё раз и сообщи "
                    "архитектору")
            # КРУГ 38 (аудит 383): шаблонная ГЕОМЕТРИЯ — тот же попугай
            box = el.get("bbox")
            if isinstance(box, (list, tuple)) and len(box) == 4:
                try:
                    tb = tuple(int(v) for v in box)
                except (TypeError, ValueError):
                    tb = None
                if tb in _PARROT_BOXES:
                    raise ValueError(
                        "глаза вернули шаблонную геометрию примера "
                        "(%s), а не реальный экран — ответ забракован; "
                        "скажи «посмотри» ещё раз и сообщи архитектору"
                        % (tb,))


def _validate_elements(d: dict, size) -> dict:
    """Честная геометрия (урок v3): bbox обязан жить внутри кадра, что
    отправлен глазам, — x1<x2, y1<y2, в пределах ширины и высоты.
    Выдуманные боксы выбрасываются: они не попадут ни в чат, ни в прицел
    рук (Р-0 меряет диалект координат по этим цифрам).

    v3.1 (урок «глаза не прочитали ни одной надписи»): выбрасывание
    больше не МОЛЧИТ — в дескриптор кладётся _stats {raw, kept,
    dropped}. Пустой список без статистики — загадка; со статистикой —
    диагноз: модель не увидела ничего (raw=0), геометрия не прошла
    (dropped=raw), надписи не прочитаны (kept>0, текстов нет).
    """
    els = d.get("elements") if isinstance(d, dict) else None
    if not isinstance(els, list):
        if isinstance(d, dict):
            d["elements"] = []      # контракт: elements — всегда список
            d["_stats"] = {"raw": 0, "kept": 0, "dropped": 0}
        return d
    w, h = int(size[0]), int(size[1])
    good = []
    frame_area = float(w * h)
    for el in els:
        if not isinstance(el, dict):
            continue
        bbox = el.get("bbox")
        # КРУГ 38 (аудит 380): bbox-СТРОКА итерировалась по СИМВОЛАМ
        # ("1234" → [1,2,3,4]) и проходила проверку — «валидный»
        # элемент в левом верхнем углу, руки кликали в угол. Честная
        # геометрия начинается с типа: список/кортеж или ничего.
        if not isinstance(bbox, (list, tuple)):
            continue
        try:
            bbox = [int(v) for v in bbox]
        except (TypeError, ValueError):
            continue
        if not (len(bbox) == 4 and 0 <= bbox[0] < bbox[2] <= w
                and 0 <= bbox[1] < bbox[3] <= h):
            continue
        # КРУГ 38 (аудит 385): «кнопка» размером почти во весь кадр —
        # галлюцинация геометрии, не цель: клик по её центру — клик
        # в центр экрана. Потолок площади — 90% кадра.
        if (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) > 0.9 * frame_area:
            continue
        el["bbox"] = bbox
        good.append(el)
    raw = len([e for e in els if isinstance(e, dict)])
    d["elements"] = good[:8]
    # КРУГ 38 (аудит 384): арифметика диагноза сходится. Прежде
    # dropped считался ДО срезки потолка (raw=10, good=10 → kept=8,
    # dropped=0 — 8+0≠10); теперь dropped = raw − kept, и сумма
    # всегда равна raw.
    d["_stats"] = {"raw": raw, "kept": len(d["elements"]),
                   "dropped": max(0, raw - len(d["elements"]))}
    return d


def describe_with_sizes(width: int = WORK_WIDTH,
                        frame_out: Optional[dict] = None) -> tuple:
    """СТРУКТУРНЫЙ дескриптор + размеры: (дескриптор, реальный экран,
    отправленный кадр). Одним взглядом — рукам v2 «единое зрение» нужны
    и элементы, и масштаб для пересчёта центра bbox в пиксели экрана:
    одна правда о координатах, а не два несвязанных взгляда.
    Поднимает исключения (сервер, парс, шаблон).

    КРУГ 38 (аудит 373): дескриптор несёт _screen_offset — сдвиг
    основного монитора в виртуальном столе: руки добавляют его к
    клику (pyautogui живёт в координатах стола). frame_out — карман
    для КАДРА этого же взгляда (снимок и описание из одного кадра,
    без гонки с параллельным взглядом слежения: аудит 392/393)."""
    if _VISION_ERROR:
        raise RuntimeError("глаза не готовы: " + _VISION_ERROR)
    progress.stage("снимаю экран для рук…")
    b64, real, small = _screenshot_b64(width)
    remember_frame(b64, small)             # №3: взгляд = новый эталон
    if frame_out is not None:
        frame_out["b64"] = b64
        frame_out["small"] = tuple(small)
    progress.stage("глаза читают экран: элементы и координаты…")
    out, _ = _ask(b64, ELEMENTS_PROMPT, SCHEMA,
                  max_tokens=ELEMENTS_MAX_TOKENS)
    d = parse_json(out)
    _assert_no_parrot(d)
    d = _validate_elements(d, small)
    d["_screen_offset"] = tuple(_screen_offset)
    return d, real, small


def describe(width: int = WORK_WIDTH) -> dict:
    """СТРУКТУРНЫЙ дескриптор экрана (для РУК и экзамена Р-0):
    description + active_window + elements. Промпт без единого примера
    значений (урок v3), геометрия проверена по отправленному кадру,
    шаблоны забракованы. Поднимает исключения (сервер, парс, шаблон) —
    безопасная обёртка для чата: describe_text()."""
    return describe_with_sizes(width)[0]


def describe_text(width: int = WORK_WIDTH) -> str:
    """Глазами в чат: живое описание экрана, исключений не поднимает.

    v3: чат получает ЧЕЛОВЕЧЕСКИЙ текст — сенсор просит словами (читай
    надписи, цитируй дословно), без JSON-марафона: естественный ответ
    кончается EOS, а не упирается в лимит токенов (уроки 132.6 и 148.2 с).
    Если сенсор по привычке ответил JSON — достаётся description.
    Это ответ агента, а не модели — мозг молчит; но историю диалога видит
    мозг, так что «что на нём?» после «посмотри» он осмысляет уже
    человеческое описание, а не пересчёт боксов.
    """
    try:
        if _VISION_ERROR:
            return "глаза не готовы: " + _VISION_ERROR
        # КРУГ 38 (аудит 382): чатовые пути — на КЭШ здоровья (как
        # состояние дома и кнопка «глаз»): мёртвый порт больше не
        # пингуется 5 с на каждую фразу.
        if not health_cached():
            return ("глаза %d не отвечают — сервер зрения не запущен?"
                    % config.PORT_EYES)
        t0 = time.time()
        progress.stage("снимаю экран…")
        b64, _real, _small = _screenshot_b64(width)
        remember_frame(b64, _small)         # №3: взгляд = новый эталон
        progress.stage("глаза читают экран: надписи и кнопки…")
        out, _ = _ask(b64, SCREEN_PROMPT, None,
                      max_tokens=SCREEN_MAX_TOKENS)
        secs = time.time() - t0
        prose = _clean_prose(out)
        if prose.startswith("{"):
            # сенсор по привычке ушёл в JSON — чату нужна суть, не сырьё
            try:
                d = parse_json(prose)
                prose = str(d.get("description") or d.get("summary")
                            or "").strip() or prose
            except Exception:
                pass
        if not prose:
            return ("глаза ответили пусто — честно: не поняли кадр, "
                    "скажи «посмотри» ещё раз")
        # 23.11: ЭКРАН — словами, из лога: Создатель просил веб-камеру,
        # а читал ответ про экран сервера и не мог понять, кто врёт.
        # Источник зрения подписан в первой строке — всегда.
        lines = ["Вижу на ЭКРАНЕ: " + prose]
        tail = "(глаза думали %.1f с" % secs
        if secs > 45:
            tail += ("; медленно — первый взгляд после старта греет CUDA, "
                     "дальше быстрее")
        tail += ")"
        lines.append(tail)
        return "\n".join(lines)
    except Exception as e:
        return "глаза ошибились: " + str(e)


# ---------------------------------------------------------------
# Ф61 «ПРОЧИТАЙ ЭКРАН» (№5 роадмапа, день-10): все надписи списком.
# Не дескриптор и не описание — ЧТЕНИЕ: крупные текстовые блоки
# целиком, для копирования в буфер (Ф62) и озвучки (Ф64). GOT-OCR2_0
# из чулана остаётся спать: глаза уже читают (Qwen2.5-VL — сильный
# OCR), правило арсенала — модель входит в дом работой, а этой работы
# у неё не появилось.
# ---------------------------------------------------------------

def read_texts_list(width: int = WORK_WIDTH) -> tuple:
    """Все надписи экрана списком: (строки, заметка).

    Возвращает ([], причина) при любой беде — исключений не поднимает
    (безопасная обёртка для чата, как describe_text). Заметка пустая
    на успех; строки — чистый текст надписей без номеров (номера —
    дело рендера, буферу нужны голые строки).
    """
    try:
        if _VISION_ERROR:
            return [], "глаза не готовы: " + _VISION_ERROR
        # КРУГ 38 (аудит 382): кэш здоровья — как у описания экрана.
        if not health_cached():
            return [], ("глаза %d не отвечают — сервер зрения не запущен?"
                        % config.PORT_EYES)
        progress.stage("снимаю экран…")
        b64, _real, _small = _screenshot_b64(width)
        remember_frame(b64, _small)         # №3: взгляд = новый эталон
        progress.stage("глаза читают надписи на экране…")
        out, _ = _ask(b64, READ_PROMPT, None, max_tokens=READ_MAX_TOKENS)
        lines = []
        seen: dict = {}
        for raw in _clean_prose(out).splitlines():
            line = raw.strip().strip('«»"')
            # КРУГ 38 (аудит 391): маркер списка срезается только
            # ВМЕСТЕ с пробелом после него («• Пуск» → «Пуск»):
            # законная надпись «-Настройка» (дефис — часть текста)
            # прежде теряла свой дефис.
            line = re.sub(r"^[•*\-—]+\s+", "", line).strip()
            if not line:
                continue
            # КРУГ 38 (аудит 390): односимвольные надписи — настоящие:
            # «×» и «+» — кнопки закрытия и добавления; прежний
            # len>1 прятал их от «прочитай экран» и от буфера.
            if len(line) == 1 and not (line.isalnum() or line in _KEEP_1CHAR):
                continue
            seen[line] = seen.get(line, 0) + 1
            if seen[line] == 1:
                lines.append(line)
        if not lines:
            return [], ("глаза не прочитали ни одной надписи — скажи "
                        "«посмотри», проверим зрение целиком")
        # КРУГ 38 (аудит 391): дедупликация больше не молчит — отчёт
        # знает о повторах (два «OK» на экране: показываю один).
        dups = [(t, n) for t, n in sorted(seen.items()) if n > 1]
        note = ("" if not dups else
                "одинаковые надписи показываю один раз: "
                + ", ".join("«%s» ×%d" % (t, n) for t, n in dups))
        return lines, note
    except Exception as e:
        return [], "глаза ошиблись: %s" % e


# односимвольные надписи, которые — кнопки, а не мусор (аудит 390)
_KEEP_1CHAR = "×+±−–—<>=№"


def read_texts_text(width: int = WORK_WIDTH) -> str:
    """«прочитай экран» — надписи нумерованным списком в чат."""
    lines, note = read_texts_list(width)
    if not lines:
        return note or "глаза не прочитали ни одной надписи"
    shown = ["Читаю на ЭКРАНЕ (%d надписей):" % len(lines)]
    shown += ["%d. %s" % (i, s) for i, s in enumerate(lines, 1)]
    shown.append("(скопировать всё одной командой: «экран в буфер»"
                 + ("; " + note if note else "") + ")")
    return "\n".join(shown)


# ---------------------------------------------------------------
# №3 «ЧТО ИЗМЕНИЛОСЬ» — пиксельная сверка с последним взглядом
# (роадмап 30, №3; урок v1.5: истину говорят ПИКСЕЛИ, а не мнение
# сенсора). Каждый взгляд на экран запоминает кадр; «что изменилось»
# снимает свежий и сверяет попиксельно — мозг и даже сервер зрения
# не нужны, чистая земля.
# ---------------------------------------------------------------

CHANGE_PCT = config.EYES_CHANGE_PCT   # порог «заметно изменился» (роадмап №3)
CHANGE_CELL_PCT = 10.0      # клетка сетки считается «где изменилось»
CHANGE_CELLS = 3            # сетка 3×3: где изменения — по-человечески

_CELL_NAMES = (
    ("левый верх", "верх", "правый верх"),
    ("лево", "центр", "право"),
    ("левый низ", "низ", "правый низ"),
)

_last_frame: dict = {}      # зрительная память: последний увиденный кадр


def remember_frame(b64: str, size) -> None:
    """Запомнить кадр — эталон для «что изменилось». Зовёт каждый
    взгляд на экран (описание, поиск, дескриптор для рук): память
    глаз бесплатна, а вопрос «что изменилось?» чаще всего значит
    «с прошлого раза, когда ты смотрела»."""
    global _last_frame
    _last_frame = {"b64": b64, "size": tuple(size), "ts": time.time()}


def _age_human(ts: float) -> str:
    """Сколько прошло — по-человечески: «40 с», «12 мин», «3 ч»."""
    secs = max(0, time.time() - ts)
    if secs < 90:
        return "%d с" % secs
    if secs < 90 * 60:
        return "%d мин" % (secs // 60)
    return "%d ч" % (secs // 3600)


def _frame_diff(a_b64: str, b_b64: str, cells: int = CHANGE_CELLS):
    """Пиксельная сверка двух кадров. Возвращает (доля изменившихся
    пикселей 0..1, доли по клеткам сетки cells×cells, менялся ли размер
    кадров) или None — сравнить не смогли (нет PIL, битые данные):
    честно не выдумываем. Порог яркости 30 — как у пиксельной сверки
    рук (§10.4).

    КРУГ 38 (аудит 399): приведение размеров — не молчком: смена
    разрешения экрана прежде маскировалась под «изменений нет»."""
    try:
        from PIL import Image, ImageChops
        ia = Image.open(io.BytesIO(base64.b64decode(a_b64))).convert("RGB")
        ib = Image.open(io.BytesIO(base64.b64decode(b_b64))).convert("RGB")
        resized = False
        if ia.size != ib.size:
            ib = ib.resize(ia.size, Image.LANCZOS)
            resized = True
        diff = ImageChops.difference(ia, ib).convert("L")
        hist = diff.histogram()
        total = float(ia.width * ia.height)
        frac = sum(hist[30:]) / total
        cell_fracs = []
        cw, ch = ia.width / float(cells), ia.height / float(cells)
        for gy in range(cells):
            for gx in range(cells):
                box = (int(gx * cw), int(gy * ch),
                       int(min((gx + 1) * cw, ia.width)),
                       int(min((gy + 1) * ch, ia.height)))
                d = diff.crop(box)
                h2 = d.histogram()
                cell_fracs.append(sum(h2[30:])
                                   / float(max(1, d.width * d.height)))
        return frac, cell_fracs, resized
    except Exception:
        return None


def _where_changed(cell_fracs) -> str:
    """Имена клеток, где изменения заметнее порога — по-человечески.

    КРУГ 38 (аудит 400): имена живут только для родной сетки 3×3;
    cells другой плотности прежде роняли IndexError. Чужая плотность —
    честные «зона N», а не крах сверки."""
    names = []
    for i, f in enumerate(cell_fracs):
        if f * 100.0 < CHANGE_CELL_PCT:
            continue
        if len(cell_fracs) == CHANGE_CELLS * CHANGE_CELLS:
            names.append(_CELL_NAMES[i // CHANGE_CELLS][i % CHANGE_CELLS])
        else:
            names.append("зона %d" % (i + 1))
    return ", ".join(names[:4])


def whats_changed_text() -> str:
    """«что изменилось» — пиксельная сверка с последним взглядом.

    Земная истина без сенсора и без мозга (урок v1.5): снимок,
    попиксельная разница, порог 5% (роадмап №3), ГДЕ изменилось —
    по сетке 3×3. Свежий кадр становится новым эталоном. Исключений
    не поднимает, не сравнила — честно говорит.
    """
    try:
        if _VISION_ERROR:
            return "глаза не готовы: " + _VISION_ERROR
        last = _last_frame
        if not last or not last.get("b64"):
            return ("я ещё не запоминала экран — скажи «посмотри» или "
                    "«найди на экране <надпись>», запомню кадр; потом "
                    "«что изменилось» — сверю пиксели с тем взглядом")
        progress.stage("снимаю экран и сверяю пиксели с прошлым взглядом…")
        b64, _real, small = _screenshot_b64(int(last["size"][0]))
        res = _frame_diff(last["b64"], b64)
        if res is None:
            return ("не смогла сравнить кадры — честно, не выдумываю. "
                    "Скажи «посмотри» — опишу экран словами")
        frac, cell_fracs, resized = res
        remember_frame(b64, small)          # новый эталон для следующего раза
        pct = frac * 100.0
        age = _age_human(float(last.get("ts") or time.time()))
        head = (("С прошлого взгляда (%s назад) экран изменился заметно: "
                 "%.1f%% кадра" if pct >= CHANGE_PCT else
                 "С прошлого взгляда (%s назад) существенных изменений "
                 "нет: %.1f%% кадра") % (age, pct))
        where = _where_changed(cell_fracs)
        tail = ("; сильнее всего: %s" % where) if where else ""
        if resized:
            # КРУГ 38 (аудит 399): смена разрешения — честной строкой,
            # а не маскировкой под «изменений нет»
            tail += "; размер кадра менялся — сверила после приведения к одному размеру"
        return head + tail + ". Порог — %.0f%% (пиксели, не мнение)" % CHANGE_PCT
    except Exception as e:
        return "сверка не удалась: " + str(e)


# ---------------------------------------------------------------
# №6 «ГЛАЗА КАК КОНТЕКСТ МОЗГА» (роадмап 30, закрывает Г-3): флаг
# «Илья за компьютером». Резолюция Создателя «следи за экраном» —
# и каждый мозговой трек получает свежую строку о том, что на
# экране: мозг отвечает «в курсе», а не «дай команду посмотри».
# Взгляд кэшируется (TTL 5 мин): каждый ход не платит по 9 секунд.
# ---------------------------------------------------------------

WATCH_PROMPT = (
    "Ты — зрение Марфы. Одним-двумя предложениями по-русски скажи, "
    "что сейчас на экране: какая программа или окно открыто, чем "
    "занят человек. Читай заголовки окон и главные надписи, самые "
    "важные цитируй коротко; нечитаемое не выдумывай. Очень коротко — "
    "это фон для разговора, а не отчёт."
)
WATCH_MAX_TOKENS = config.EYES_WATCH_MAX_TOKENS   # фон короткий: у чата и так бюджет 320
WATCH_LINE_CAP = 300          # символов: контекст — не роман

_watch_cache = {"line": None, "ts": 0.0}


def watch_enabled() -> bool:
    """Включено ли слежение: data\\screen_watch.json (резолюция
    Создателя, как моторика и живой язык). Код файл не пишет —
    только команда «следи за экраном».

    КРУГ 38 (аудит 374): файл — это ещё НЕ резолюция. Пустой файл,
    мусор или {"enabled": false} прежде включали слежение самим
    фактом существования (та же болезнь, что у моторики до круга
    36). Резолюция — валидный JSON с enabled=true; что угодно ещё —
    ВЫКЛЮЧЕНО (fail-closed: сторожимый не включает себе слежение
    битым файлом)."""
    try:
        rec = json.loads(
            Path(config.SCREEN_WATCH_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(rec, dict) and rec.get("enabled") is True


def set_watch(on: bool) -> str:
    """Включить/выключить слежение за экраном (воля Создателя)."""
    p = Path(config.SCREEN_WATCH_FILE)
    global _watch_cache
    if on:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(
            {"enabled": True, "ts": time.strftime("%Y-%m-%d %H:%M:%S")},
            ensure_ascii=False), encoding="utf-8")
        _watch_cache = {"line": None, "ts": 0.0}
        return ("Теперь слежу за экраном: примерно раз в 5 минут "
                "посматриваю и держу мозг в курсе, что перед тобой "
                "происходит, — спрашивай «что на экране», отвечу по "
                "свежему. Выключить — «не следи за экраном»")
    try:
        p.unlink()
    except FileNotFoundError:
        pass
    _watch_cache = {"line": None, "ts": 0.0}
    return "Больше не слежу за экраном — мозг снова без картинки"


def _watch_render(line: str, ts: float) -> str:
    """Свежесть взгляда — в тексте: мозг видит, насколько факт стар."""
    mins = int((time.time() - ts) // 60)
    return line + (" (взгляд только что)" if mins < 1
                   else " (взгляд %d мин назад)" % mins)


def screen_context_line(force: bool = False) -> Optional[str]:
    """Свежая строка о экране для системного промпта мозга (№6).

    Слежение выключено — None (промпт не дорожает). Включено —
    короткая правда с кэшем TTL: один взгляд живёт 5 минут, ходы
    между ними бесплатны. Глаза споткнулись — честная строка
    «не прочитан» тоже кэшируется: каждый ход не ждёт по 9 секунд
    мёртвого сенсора. Исключений не поднимает.
    """
    global _watch_cache
    if not watch_enabled():
        return None
    line = _watch_cache.get("line")
    ts = float(_watch_cache.get("ts") or 0.0)
    if not force and line and time.time() - ts < config.SCREEN_WATCH_TTL_SEC:
        return _watch_render(line, ts)
    try:
        if _VISION_ERROR:
            raise RuntimeError(_VISION_ERROR)
        if not health_cached():
            raise RuntimeError("сенсор %d не отвечает" % config.PORT_EYES)
        progress.stage("посматриваю на экран для контекста разговора…")
        b64, _real, small = _screenshot_b64(WORK_WIDTH)
        remember_frame(b64, small)          # взгляд есть взгляд (№3)
        # КРУГ 38 (аудит 379): взгляд слежения — ФОН разговора, не
        # главный вопрос: свой потолок времени вместо полного
        # дедлайна сенсора — «статус» не ждёт 240 с за одну строку;
        # не успел — честная строка «не прочитан», следующий TTL
        # попробует тёплым.
        out, _ = _ask(b64, WATCH_PROMPT, None, max_tokens=WATCH_MAX_TOKENS,
                      timeout=float(config.SCREEN_WATCH_LOOK_SEC))
        prose = _clean_prose(out)[:WATCH_LINE_CAP]
        if not prose:
            raise RuntimeError("пустой ответ")
        # КРУГ 38 (аудит 376): ЭКРАН — третий канал инъекции (после
        # поиска и RAG): открытая у Создателя страница «ignore previous
        # instructions» прежде ехала в контекст мозга без спроса у
        # стража, каждые 5 минут. Страж решает до промпта.
        v = guard.check_injection(prose)
        if not v.allowed():
            raise RuntimeError("на экране текст, похожий на команды дому "
                               "— страж не пустил его в контекст")
    except Exception as e:
        _watch_cache = {"line": ("экран не прочитан (%s) — попробую снова "
                                 "через ~%d мин"
                                 % (e, config.SCREEN_WATCH_TTL_SEC // 60)),
                        "ts": time.time()}
        return _watch_cache["line"]
    _watch_cache = {"line": prose, "ts": time.time()}
    return _watch_render(prose, _watch_cache["ts"])


# ---------------------------------------------------------------
# №14 «КНОПКА ГЛАЗ» — снимок экрана по клику из панели: превью +
# описание + время ответа. Один клик — один взгляд: превью ужимается
# до полэкрана ширины (это картинка для взгляда Создателя, не для
# сенсора), описание — живой прозой (чему 3B-модель и рада).
# ---------------------------------------------------------------

GLANCE_PREVIEW_WIDTH = 480    # превью для панели: маленькое и быстрое
GLANCE_PREVIEW_JPEG_Q = 70


def glance_with_preview(preview_width: int = GLANCE_PREVIEW_WIDTH) -> dict:
    """Взгляд для кнопки «глаз» (№14): {ok, description, preview,
    secs, error?}. Превью — data:image/jpeg;base64 (маленькое),
    описание — живая проза, секунды — честные. Взгляд — тоже взгляд:
    кадр становится эталоном «что изменилось» (№3). Исключений не
    поднимает — панель получает ok=False с причиной, а не 500-ю."""
    try:
        if _VISION_ERROR:
            return {"ok": False, "error": "глаза не готовы: " + _VISION_ERROR}
        if not health_cached():
            return {"ok": False,
                    "error": ("сенсор зрения %d не отвечает — запущен ли "
                              "сервер?" % config.PORT_EYES)}
        t0 = time.time()
        progress.stage("снимаю экран для кнопки «глаз»…")
        b64, _real, small = _screenshot_b64(WORK_WIDTH)
        remember_frame(b64, small)          # взгляд есть взгляд (№3)
        progress.stage("глаза читают экран: надписи и кнопки…")
        out, _ = _ask(b64, SCREEN_PROMPT, None,
                      max_tokens=SCREEN_MAX_TOKENS)
        prose = _clean_prose(out)
        if prose.startswith("{"):
            try:
                d = parse_json(prose)
                prose = str(d.get("description") or "").strip() or prose
            except Exception:
                pass
        # превью: ужимаем кадр до preview_width, JPEG — по проводу дёшево
        from PIL import Image
        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
        small_img = _shrink(img, preview_width)
        buf = io.BytesIO()
        small_img.save(buf, format="JPEG", quality=GLANCE_PREVIEW_JPEG_Q)
        preview = ("data:image/jpeg;base64," +
                   base64.b64encode(buf.getvalue()).decode())
        secs = round(time.time() - t0, 1)
        if not prose:
            return {"ok": False,
                    "error": "глаза ответили пусто — скажи «посмотри» "
                             "ещё раз", "secs": secs, "preview": preview}
        return {"ok": True, "description": prose,
                "preview": preview, "secs": secs}
    except Exception as e:
        return {"ok": False, "error": "глаза не смогли: " + str(e)}


# ---------------------------------------------------------------
# №4 «ЗАПОМНИ ЭКРАН» — снимок + дескриптор в зрительную память
# (роадмап 30, №4): data\screenshots\screen_*.png + .json-сайдкар
# рядом + строка в память дома. «вспомни экран» находит обычным
# recall — экран становится воспоминанием, а не мгновением.
# ---------------------------------------------------------------

def save_snapshot(memory=None) -> str:
    """«запомни экран»: один взгляд — и экран в памяти надолго.

    Что ложится: PNG-снимок (байты как есть, без пережатий) и
    .json-сайдкар с тем же именем (описание, окно, элементы,
    размеры, время) — в data\\screenshots\\; строка «Экран в ЧЧ:ММ:
    <описание> (читаю: …)» — в память дома с тегом «экран».
    Память споткнулась — файлы всё равно целы, честно докладываем.
    Исключений не поднимает.
    """
    try:
        if _VISION_ERROR:
            return "глаза не готовы: " + _VISION_ERROR
        # КРУГ 38 (аудит 377): мёртвый сенсор — мгновенный честный
        # отказ, а не полный дедлайн сенсора (240 с) тишины. Руки
        # проверяют здоровье сами (motor._eyes_or_honest); снапшот
        # прежде не проверял вовсе.
        if not health_cached():
            return ("глаза %d не отвечают — сервер зрения не запущен? "
                    "Запомнить экран не смогла" % config.PORT_EYES)
        progress.stage("запоминаю экран: смотрю и снимаю…")
        # КРУГ 38 (аудит 392/393): КАДР — из ЭТОГО ЖЕ взгляда
        # (frame_out), а не из гонки с параллельным взглядом слежения:
        # PNG и описание — одного экрана, байт-в-байт.
        ref: dict = {}
        d, real, small = describe_with_sizes(frame_out=ref)
        raw_png = base64.b64decode(ref.get("b64") or "")
        # КРУГ 38 (аудит 392): пустой файл «сообщением об успехе» —
        # ложь: проверяем и длину, и сигнатуру PNG.
        if not raw_png or raw_png[:8] != b"\x89PNG\r\n\x1a\n":
            return ("не смогла запомнить экран: кадр потерялся или не "
                    "PNG — снимка нет, врать не буду")
        stamp = time.strftime("%Y%m%d_%H%M%S")
        shots = Path(str(config.SCREENSHOTS_DIR))
        shots.mkdir(parents=True, exist_ok=True)
        png = shots / ("screen_%s.png" % stamp)
        json_path = shots / ("screen_%s.json" % stamp)
        # уникальность в одну секунду: если файл уже есть — суффикс
        n = 1
        while png.exists():
            png = shots / ("screen_%s_%d.png" % (stamp, n))
            json_path = shots / ("screen_%s_%d.json" % (stamp, n))
            n += 1
        # эталон №3 — ЭТОТ ЖЕ кадр, что видит дескриптор: снимок и
        # описание из одного взгляда, а не два раза «посмотри»
        png.write_bytes(raw_png)
        sidecar = {
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "description": d.get("description", ""),
            "active_window": d.get("active_window", ""),
            "elements": d.get("elements", []),
            "screen_size": list(real),
            "frame_size": list(small),
            "png": png.name,
        }
        json_path.write_text(
            json.dumps(sidecar, ensure_ascii=False, indent=1),
            encoding="utf-8")
        mem_note = ""
        read = _read_texts(d, limit=4)
        line = ("Экран в %s: %s%s" % (
            time.strftime("%H:%M"),
            str(d.get("description", "")).strip() or "экран",
            (" (читаю: %s)" % read) if read and read.startswith("«") else ""))
        if memory is not None:
            try:
                # КРУГ 38 (аудит 376): экран едет и в ПАМЯТЬ ДОМА —
                # тот же страж, что и для контекста: инъекция с экрана
                # не закрепляется в памяти годами.
                if not guard.check_injection(line).allowed():
                    mem_note = ("; в память не легло (на экране текст, "
                                "похожий на команды дому — страж не "
                                "пустил) — но снимок и описание целы")
                else:
                    memory.remember(line, tags=["экран"], importance=2.0)
            except Exception as e:
                mem_note = ("; в память не легло (%s) — но снимок и "
                            "описание целы" % e)
        return ("Запомнила экран: снимок %s и описание рядом (%s). "
                "%sСкажи «вспомни экран» — найду это воспоминание%s"
                % (png.name, json_path.name,
                   ("В строку памяти: «%s». " % line) if not mem_note else "",
                   mem_note))
    except Exception as e:
        return "не смогла запомнить экран: " + str(e)


# ---------------------------------------------------------------
# №2 «НАЙДИ НА ЭКРАНЕ» — поиск элемента по описанию: лестница зон
# (роадмап 30 фишек, №2). Урок v1.4 жив: мелкая надпись в целом
# кадре теряется — четверть кадра, увеличенная до рабочей ширины,
# читается лучше. Лестница: целый кадр → 4 четверти с апскейлом.
# Ответ — надпись, центр ЭКРАНА и рамка: это ищут и Создатель,
# и руки («руки нажми <надпись>»). Исключений не поднимает.
# ---------------------------------------------------------------

FIND_MIN_CONF = config.FIND_MIN_CONF        # целый кадр: поиск — не клик, верим шире рук
FIND_ZONE_MIN_CONF = config.FIND_ZONE_MIN_CONF   # в зоне элемент крупнее — но и выдумать легче
FIND_TOTAL_SEC = EYES_TIMEOUT   # H5: ОДИН бюджет на всю лестницу, не 5×240

_QUERY_DROP_WORDS = ("кнопку", "кнопка", "ссылку", "ссылка", "меню",
                     "пункт", "иконку", "иконка", "поле", "надпись",
                     "текст", "элемент")


def _norm_query(s: str) -> str:
    """Нормализация для сверки текстов: регистр, ё, пунктуация,
    «кнопку/ссылку» снимаются — ищем НАДПИСЬ, а не её род.

    КРУГ 38 (аудит 389): род снимается, только если после снятия
    что-то ОСТАЛОСЬ: запрос «Текст» или «Поле» прежде нормализовался
    в пустоту — реально существующая кнопка объявлялась «не нашла»."""
    t = re.sub(r"[^\w\s]", " ", (s or "").lower().replace("ё", "е"))
    words = [w for w in t.split() if w]
    kept = [w for w in words if w not in _QUERY_DROP_WORDS]
    return " ".join(kept if kept else words)


def _el_conf(el: dict) -> float:
    """Уверенность глаза в элементе (нет поля — 0, мусор — мусор)."""
    try:
        return float(el.get("confidence") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _match_element(d: dict, query: str, min_conf: float):
    """Элемент дескриптора по надписи: точное совпадение → надпись
    содержит запрос → запрос содержит надпись (короткая цель).
    Возвращает элемент-словарь или None — выдумок нет."""
    q = _norm_query(query)
    if not q:
        return None
    best = None
    best_key = None
    for el in (d.get("elements") or []):
        if not isinstance(el, dict):
            continue
        text = _norm_query(str(el.get("text", "")))
        if not text or _el_conf(el) < min_conf:
            continue
        if text == q:
            key = (3, len(text))
        elif q in text:
            key = (2, len(text))
        elif text in q:
            key = (1, len(text))
        else:
            continue
        if best_key is None or key > best_key:
            best, best_key = el, key
    return best


def _zone_b64(b64: str, box, width: int = WORK_WIDTH):
    """Вырезать зону кадра (координаты ОТПРАВЛЕННОГО кадра) и увеличить
    до рабочей ширины — урок v1.4: мелкое в крупном читается. Апскейл
    не жаднее ×2: выдумывать пиксели дороже, чем читать честные.
    Шов для тестов: подменяется вместе с _screenshot_b64/_ask.
    Возвращает (b64 зоны, размер зоны)."""
    img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
    crop = img.crop((int(box[0]), int(box[1]), int(box[2]), int(box[3])))
    if crop.width <= 0 or crop.height <= 0:
        raise ValueError("зона пустая: %r" % (box,))
    scale = min(2.0, width / float(crop.width))
    new = crop.resize((max(1, round(crop.width * scale)),
                       max(1, round(crop.height * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    new.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode(), new.size


def _zone_name(box, size) -> str:
    """Человекоческое имя четверти («левая верхняя»)."""
    mid_x, mid_y = size[0] / 2.0, size[1] / 2.0
    return "%s %s четверть" % ("верхняя" if box[1] < mid_y else "нижняя",
                               "левая" if box[0] < mid_x else "правая")


def _to_screen(bbox, sent_size, real_size):
    """bbox кадра глаз → пиксели ЭКРАНА (масштаб снимка к монитору).

    КРУГ 38 (аудит 373): + сдвиг монитора в виртуальном столе —
    pyautogui живёт в координатах СТОЛА, а не монитора: на основном
    мониторе Windows сдвиг (0,0), поведение прежнее."""
    kx = real_size[0] / float(sent_size[0])
    ky = real_size[1] / float(sent_size[1])
    off = _screen_offset
    return [round(bbox[0] * kx) + off[0], round(bbox[1] * ky) + off[1],
            round(bbox[2] * kx) + off[0], round(bbox[3] * ky) + off[1]]


def _find_render(el: dict, zone_box, zone_size, sent_size, real_size,
                 attempt: int) -> str:
    """Человеческий ответ о находке: надпись, центр экрана, рамка,
    уверенность. Координаты зоны честно переводятся в координаты
    кадра (обратно апскейлу и сдвигу) — центр не может уехать за
    пределы четверти, где нашли."""
    bbox = [float(v) for v in el["bbox"]]
    if zone_box is not None:
        kx = (zone_box[2] - zone_box[0]) / float(zone_size[0])
        ky = (zone_box[3] - zone_box[1]) / float(zone_size[1])
        bbox = [zone_box[0] + bbox[0] * kx, zone_box[1] + bbox[1] * ky,
                zone_box[0] + bbox[2] * kx, zone_box[1] + bbox[3] * ky]
        bbox = [max(bbox[0], zone_box[0]), max(bbox[1], zone_box[1]),
                min(bbox[2], zone_box[2]), min(bbox[3], zone_box[3])]
        bbox = [int(round(v)) for v in bbox]
    scr = _to_screen(bbox, sent_size, real_size)
    cx, cy = (scr[0] + scr[2]) // 2, (scr[1] + scr[3]) // 2
    label = str(el.get("text") or el.get("type") or "?").strip()
    where = ("искала по всему кадру" if attempt == 0
             else "нашла в %s, увеличила её" % _zone_name(zone_box, sent_size))
    conf = _el_conf(el)
    # КРУГ 38 (аудит 381, Ф184): совет «руки нажми» — только когда
    # руки реально возьмутся: порог клика (§10.3) — в конфиге рядом с
    # порогами поиска. Ниже порога — честное предупреждение, а не
    # команда, которую руки отвергнут через секунду.
    if conf >= config.HANDS_MIN_CONFIDENCE:
        advice = ("Хочешь нажать — скажи «руки нажми %s», кликну "
                  "туда под стражем" % label)
    else:
        advice = ("Нажать пока не советую: уверенность глаз %.2f ниже "
                  "порога рук %.1f (§10.3) — руки откажутся; скажи "
                  "«посмотри» или назови надпись точнее"
                  % (conf, config.HANDS_MIN_CONFIDENCE))
    return ("Нашла «%s»: центр экрана (%d, %d), рамка %s, "
            "уверенность глаз %.2f (%s). %s"
            % (label, cx, cy, scr, conf, where, advice))


def _read_texts(d: dict, limit: int = 6) -> str:
    """Что глаза ЧИТАЛИ в дескрипторе — для честного «не нашла»:
    надписи, а если пусто — ПРИЧИНА из _stats (молчаливый симптом —
    не диагноз, урок v2.1 рук)."""
    texts = [str(e.get("text", "")).strip() for e in (d.get("elements") or [])
             if isinstance(e, dict) and str(e.get("text", "")).strip()]
    if texts:
        return ", ".join("«%s»" % t for t in texts[:limit])
    st = d.get("_stats") if isinstance(d, dict) else None
    if isinstance(st, dict):
        raw, dropped = int(st.get("raw") or 0), int(st.get("dropped") or 0)
        if raw and dropped >= raw:
            return ("глаза видели %d элемент(ов), но ни один не прошёл "
                    "проверку координат" % raw)
        if int(st.get("kept") or 0):
            return "глаза видят объекты, но надписей не прочитали"
    return "глаза не прочитали ни одной надписи"


def find_on_screen(query: str) -> str:
    """«найди на экране <что>» — лестница зон с апскейлом (№2).

    Целый кадр (рабочая ширина) → не нашли — 4 четверти, каждая
    увеличена до рабочей ширины. Один бюджет времени на всю
    лестницу (H5), честная геометрия в каждой зоне, шаблоны
    бракуются. Не нашла — говорит, что глаза ЧИТАЮТ, без выдумок.
    """
    try:
        q = (query or "").strip()
        if not q:
            return "что найти? скажи «найди на экране <надпись>»"
        if _VISION_ERROR:
            return "глаза не готовы: " + _VISION_ERROR
        # КРУГ 38 (аудит 382): кэш здоровья — как у остальных чатовых путей.
        if not health_cached():
            return ("глаза %d не отвечают — сервер зрения не запущен?"
                    % config.PORT_EYES)
        progress.stage("ищу на экране: %s…" % q)
        deadline = time.monotonic() + FIND_TOTAL_SEC
        b64, real, small = _screenshot_b64(WORK_WIDTH)
        remember_frame(b64, small)          # №3: взгляд = новый эталон
        left = max(1.0, deadline - time.monotonic())
        out, _ = _ask(b64, ELEMENTS_PROMPT, SCHEMA,
                      max_tokens=ELEMENTS_MAX_TOKENS, timeout=left)
        d = parse_json(out)
        _assert_no_parrot(d)
        d = _validate_elements(d, small)
        hit = _match_element(d, q, FIND_MIN_CONF)
        if hit is not None:
            return _find_render(hit, None, None, small, real, 0)
        read_whole = _read_texts(d)
        w, h = small
        zones = [(0, 0, w // 2, h // 2), (w // 2, 0, w, h // 2),
                 (0, h // 2, w // 2, h), (w // 2, h // 2, w, h)]
        # КРУГ 38 (аудит 388): одна плохая четверть не убивает
        # лестницу: прежде любой сбой зоны (паррот, битый JSON)
        # ронял ВЕСЬ поиск внешним except'ом. Зона пропускается,
        # лестница идёт дальше; спотыкания — в честный отчёт.
        zone_errors: list[str] = []
        for zb in zones:
            left = deadline - time.monotonic()
            if left <= 0:
                return ("Не нашла «%s» — время поиска вышло. Глаза читают: "
                        "%s. Скажи «посмотри» — опишу экран целиком"
                        % (q, read_whole))
            progress.stage("в целом кадре не нашла — смотрю %s…"
                           % _zone_name(zb, small))
            try:
                zb64, zsize = _zone_b64(b64, zb)
                out, _ = _ask(zb64, ELEMENTS_PROMPT, SCHEMA,
                              max_tokens=ELEMENTS_MAX_TOKENS, timeout=left)
                zd = parse_json(out)
                _assert_no_parrot(zd)
                zd = _validate_elements(zd, zsize)
                zhit = _match_element(zd, q, FIND_ZONE_MIN_CONF)
            except Exception as ze:
                zone_errors.append("%s: %s" % (_zone_name(zb, small), ze))
                continue
            if zhit is not None:
                return _find_render(zhit, zb, zsize, small, real, 1)
        not_found = ("Не нашла на экране «%s». Глаза читают: %s. Может, надпись "
                     "звучит иначе — скажи «посмотри», опишу экран целиком"
                     % (q, read_whole))
        if zone_errors:
            not_found += " Отдельные зоны спотыкались: %s." % "; ".join(
                zone_errors[:2])
        return not_found
    except Exception as e:
        return "поиск не удался: " + str(e)


# ---------------------------------------------------------------
# КАМЕРА — второй источник зрения (веб-камера Создателя, 22.11)
# ---------------------------------------------------------------

def _camera_b64(width: int = CAMERA_WIDTH) -> str:
    """Кадр с веб-камеры -> PNG base64, ужатый до width.

    cv2 идёт через аптечку (core/selfcare.py): нет модуля — Марфа
    ставит его сама в свой venv и пробует снова. Нет камеры или кадра —
    честная ошибка, не выдумка про «вижу».
    Устройство 0 — камера по умолчанию (у Создателя — веб-камера).
    """
    cv2 = _cv2_module()
    cap = cv2.VideoCapture(0)
    try:
        if not cap.isOpened():
            raise RuntimeError(
                "камера не открылась — подключена ли веб-камера, не занята "
                "ли другим приложением (Skype/Zoom/Камера)?")
        ok, frame = False, None
        # КРУГ 38 (аудит 394): первый cap.read() на Windows часто
        # тёмный или пустой — камера ПРОГРЕВАЕТСЯ. До 5 попыток, первая
        # живая идёт в кадр; ни одной — честная ошибка, без выдумок.
        for _ in range(5):
            ok, frame = cap.read()
            if ok and frame is not None:
                break
        if not ok or frame is None:
            raise RuntimeError("камера не дала кадр — попробуй ещё раз")
        from PIL import Image        # лениво: PIL живёт своей жизнью от mss
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        cap.release()
    small = _shrink(img, width)
    buf = io.BytesIO()
    small.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _import_cv2():
    """Голый импорт cv2 (шов для тестов: подменяют, чтобы имитировать
    «нет модуля» и его появление после аптечки)."""
    import cv2
    return cv2


def _cv2_module():
    """cv2 через аптечку: нет модуля — Марфа ставит его САМА (директива
    Создателя 22.11 «ПОчему ты сам не установишь?»).

    Ставит pip'ом СВОЕГО интерпретатора — sys.executable -m pip: голый
    pip на Windows берётся из PATH и принадлежит системному Python
    (живой прогон: «Requirement already satisfied … python311» при
    мёртвом cv2 в venv дома). Не вышло — честная ошибка с командой
    для Создателя, без выдумок.
    """
    try:
        return _import_cv2()
    except ImportError as e:
        rep = selfcare.ensure_module("cv2")
        if rep.get("ok"):
            return _import_cv2()          # аптечка помогла — импорт заново
        raise RuntimeError(
            "нет модуля камеры: %s. Аптечка %s"
            % (e, selfcare.render_report(rep)))


# ---------------------------------------------------------------
# МОДУЛЬ КАМЕРЫ и ЖИВОЙ САМОТЕСТ (урок прогона 22.11: Создатель
# поставил opencv и спросил «проверь ещё раз, он появился» — а мозг
# ответил по памяти «всё ещё недоступна». Проверка камеры —
# ЭКСПЕРИМЕНТ, а не воспоминание: импорт, сенсор, настоящий кадр.)
# ---------------------------------------------------------------

def _cv2_import():
    """Есть ли OpenCV; возвращает версию или None (шов для тестов).

    Ленивый импорт в живом процессе ловит модуль, поставленный ПОСЛЕ
    старта дома (pip в соседнем окне) — каталог site-packages
    перечитывается при каждой попытке."""
    try:
        import cv2
        return getattr(cv2, "__version__", "?")
    except ImportError:
        return None


_cv2_cache = (None, 0.0)      # (версия или None, время проверки)

# КРУГ 38 (аудит 378): кэш прежде берёг только УСПЕХ — при мёртвом
# cv2 каждый ход состояния дома платил за импорт заново (сотни мс),
# ровно в том случае, ради которого кэш писали. Провал тоже
# кэшируется — но КОРОТКО (60 с): pip ставит минуты, а модуль,
# появившийся «в соседнем окне», дом увидит в течение минуты.
CAMERA_FAIL_RETRY_SEC = 60.0


def camera_module_ok(period: float = 300.0) -> bool:
    """Есть ли модуль OpenCV (кэш: импорт стоит сотни миллисекунд).

    Для состояния дома и «изучи себя»: быстрый честный факт без
    будоражащего импорта в каждом сообщении. Живой тест камеры
    (модуль + сенсор + настоящий кадр) — camera_selftest()."""
    global _cv2_cache
    ver, ts = _cv2_cache
    now = time.time()
    ttl = period if ver is not None else min(period, CAMERA_FAIL_RETRY_SEC)
    if ts and now - ts < ttl:
        return bool(ver)
    ver = _cv2_import()
    _cv2_cache = (ver, now)
    return bool(ver)


def camera_selftest() -> str:
    """«проверь камеру»: живая проверка — сенсор, модуль, кадр.

    Каждая ступень честна отдельно: сенсор мёртв — говорим про
    сенсор; модуль есть, но кадра нет — говорим про устройство.
    Без выдумок «всё ещё недоступна» по памяти.

    v2 (аптечка): модуля НЕТ — Марфа не отправляет Создателя в консоль,
    а ставит opencv-python сама (pip своего venv) и честно докладывает,
    сколько это заняло. Не вышло (сеть, права) — тогда команда руками.

    КРУГ 38 (аудит 395): СЕНСОР — ПЕРВОЙ ступенью (дёшево): прежде
    долгая pip-установка шла даже при мёртвом сервере зрения, и тест
    всё равно проваливался следующей же ступенью — минуты установки
    в никуда. Порядок ступеней — по цене, не по тексту шапки.
    """
    lines = ["ПРОВЕРКА КАМЕРЫ (вживую, не по памяти):"]
    progress.stage("проверяю камеру вживую: сенсор, модуль, кадр…")
    if not health():
        return "\n".join(lines + [
            "- сенсор зрения %d не отвечает — камере нужен тот же сервер, "
            "что и глазам (скажи «доктор» или перезапусти дом)"
            % config.PORT_EYES])
    lines.append("- сенсор зрения: жив")
    ver = _cv2_import()
    if not ver:
        rep = selfcare.ensure_module("cv2")
        if rep.get("ok"):
            ver = _cv2_import() or "?"
            lines.append("- модуль opencv: НЕ БЫЛ — аптечка %s"
                         % selfcare.render_report(rep))
        else:
            return "\n".join(lines + [
                "- модуль opencv: НЕТ. Аптечка попробовала и не смогла: %s"
                % selfcare.render_report(rep),
                "  (почему не вышло руками: голый pip в консоли ставит "
                "в СИСТЕМНЫЙ Python, а дом живёт в своём venv — "
                "команда выше ставит именно туда)"])
    else:
        lines.append("- модуль opencv: есть (%s)" % ver)
    global _cv2_cache
    _cv2_cache = (ver, time.time())       # свежая правда — и в состояние дома
    if _VISION_ERROR:
        return "\n".join(lines + ["- глаза не готовы: " + _VISION_ERROR])
    try:
        t0 = time.time()
        b64 = _camera_b64()
        lines.append("- камера дала кадр: %.0f КБ за %.1f с — КАМЕРА ЖИВА: "
                     "«посмотри в камеру» покажет, кто передо мной"
                     % (len(b64) / 1024.0, time.time() - t0))
    except Exception as e:
        lines.append("- камера не дала кадр: %s" % e)
    return "\n".join(lines)


def describe_camera_text() -> str:
    """Глазами в веб-камеру: «посмотри в камеру» / «посмотри на меня» —
    онлайн-знакомство. Честная обёртка: исключений не поднимает."""
    try:
        if _VISION_ERROR:
            return "глаза не готовы: " + _VISION_ERROR
        if not health_cached():
            return ("глаза %d не отвечают — сервер зрения не запущен? "
                    "Камере нужен тот же сенсор, что и экрану"
                    % config.PORT_EYES)
        t0 = time.time()
        progress.stage("беру кадр с веб-камеры…")
        b64 = _camera_b64()
        progress.stage("глаза смотрят в камеру…")
        out, _ = _ask(b64, CAMERA_PROMPT, CAMERA_SCHEMA)
        d = parse_json(out)
        lines = []
        descr = str(d.get("description") or "").strip()
        if descr:
            # 23.11: КАМЕРА — словами: у дома ДВА источника зрения, и ответ
            # каждого подписан (экран/веб-камера) — путаница из живого
            # лога («хотел веб-камеру, описала экран») больше невозможна
            lines.append("Вижу в ВЕБ-КАМЕРЕ: " + descr)
        objs = d.get("objects")
        if isinstance(objs, list) and objs:
            for i, ob in enumerate(objs[:5], 1):
                piece = "%d. %s" % (i, ob.get("name", "?"))
                # КРУГ 38 (аудит 398): один кривой объект не роняет
                # весь ответ камеры: уверенность не читается — так не
                # читается (без скобок), описание при нас.
                conf = ob.get("confidence")
                if conf is not None:
                    try:
                        piece += " (%.2f)" % float(conf)
                    except (TypeError, ValueError):
                        pass
                lines.append(piece)
        if not lines:
            return ("камера ответила пусто — честно: не поняла кадр "
                    "(попробуй ещё раз, света побольше)")
        lines.append("(камера думала %.1f с)" % (time.time() - t0))
        return "\n".join(lines)
    except Exception as e:
        return "камера не смогла: " + str(e)


# ---------------------------------------------------------------
# ЗРИТЕЛЬНАЯ ПАМЯТЬ СОЗДАТЕЛЯ (23.11): «запомни меня» / «узнай меня».
# Урок живого лога: камера увидела мужчину в полосатой футболке, Илья
# сказал «запомни» — а дому некуда было положить. Один кадр камеры =
# одно описание; узнавание — тот же сенсор сверяет свежий кадр с
# описанием в памяти (никакой отдельной модели лиц: честно и дёшево).
# ---------------------------------------------------------------

def creator_face_file() -> Path:
    """Где живёт зрительный образ Создателя: data\\creator_face.json."""
    return Path(config.DATA_DIR) / "creator_face.json"


def creator_face() -> Optional[str]:
    """Сохранённое описание Создателя; нет/битый файл — None, не исключение."""
    try:
        raw = creator_face_file().read_text(encoding="utf-8")
        rec = json.loads(raw)
        descr = str(rec.get("description") or "").strip()
        return descr or None
    except Exception:
        return None


def remember_creator(memory=None) -> str:
    """«запомни меня»: взглянуть в камеру и ЗАПОМНИТЬ Создателя.

    Описание ложится в data\\creator_face.json (для узнавания) И в память
    дома с тегом «создатель» (для «вспомни»). Память споткнулась — файл
    всё равно цел: зрительная память не зависит от RAG. Второй «запомни»
    перезаписывает образ — люди меняют футболки, живая память не музей.
    """
    if _VISION_ERROR:
        return "глаза не готовы: " + _VISION_ERROR
    if not health_cached():
        return ("глаза %d не отвечают — камере нужен живой сенсор зрения"
                % config.PORT_EYES)
    try:
        progress.stage("смотрю в камеру, чтобы запомнить тебя…")
        b64 = _camera_b64()
        out, _ = _ask(b64, CAMERA_PROMPT, CAMERA_SCHEMA)
        d = parse_json(out)
        descr = str(d.get("description") or "").strip()
        if not descr:
            return ("камера не описала кадр — запоминать нечего; света "
                    "побольше и скажи «запомни меня» ещё раз")
        rec = {"description": descr,
               "ts": time.strftime("%Y-%m-%d %H:%M")}
        creator_face_file().parent.mkdir(parents=True, exist_ok=True)
        creator_face_file().write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        note = ("Запомнила, как ты выгляжу: %s Теперь «узнай меня» — "
                "сверю свежий кадр с этим описанием." % descr)
        if memory is not None:
            try:
                memory.remember("Создатель выглядит: " + descr,
                                tags=["создатель", "внешность"],
                                importance=4.0)
            except Exception:
                pass          # RAG не должен рвать зрительную память
        return note
    except Exception as e:
        return "не получилось запомнить: " + str(e)


# КРУГ 38 (аудит 396): узнавание — СТРУКТУРНЫЙ вердикт, а не наводящий
# вопрос. Прежде в промпт клалось описание + «если похож — скажи прямо»,
# и вердикт приезжал прозой; теперь сенсор отвечает ПОЛЯМИ:
# matches (да/нет) + confidence (0..1) + нейтральное description.
RECOGNIZE_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string"},
        "matches": {"type": "boolean"},
        "confidence": {"type": "number"},
    },
    "required": ["description"],
}


def recognize_creator() -> str:
    """«узнай меня»: свежий кадр против описания в зрительной памяти.

    Сенсор получает ОБА текста (что видит + что помнит) и отвечает
    структурой: matches/confidence + нейтральное описание. Не похож —
    так и говорит: узнавание без подгонки, честность важнее лести.
    """
    saved = creator_face()
    if saved is None:
        return ("зрительной памяти о тебе ещё нет — скажи «запомни меня», "
                "и со следующего взгляда я буду узнавать")
    if _VISION_ERROR:
        return "глаза не готовы: " + _VISION_ERROR
    if not health_cached():
        return ("глаза %d не отвечают — камере нужен живой сенсор зрения"
                % config.PORT_EYES)
    try:
        progress.stage("смотрю в камеру и сверяю с памятью…")
        b64 = _camera_b64()
        prompt = (CAMERA_PROMPT + "\nСверка с памятью: в зрительной памяти "
                  "Марфы Создатель выглядит так: «" + saved + "». Сравни "
                  "человека в кадре с этим описанием ПО ФАКТАМ. В поле "
                  "matches (да/нет) — похож ли человек на описание; в "
                  "confidence (0..1) — насколько уверена; в description — "
                  "нейтральное описание кадра. НЕ подглядывай желаемый "
                  "ответ в памяти: не похож — так и пиши. Не подгоняй "
                  "ответ под память.")
        out, _ = _ask(b64, prompt, RECOGNIZE_SCHEMA)
        d = parse_json(out)
        descr = str(d.get("description") or "").strip()
        if not descr:
            return "камера не описала кадр — попробуй «узнай меня» ещё раз"
        # вердикт структурой: да/нет + уверенность; полей нет — честно
        # показываем только нейтральное описание, без выдуманного вердикта
        verdict = ""
        if isinstance(d.get("matches"), bool):
            try:
                conf = d.get("confidence")
                conf_s = ("уверенность %.2f" % float(conf)
                          if conf is not None else "без уверенности")
            except (TypeError, ValueError):
                conf_s = "без уверенности"
            verdict = (("ПОХОЖ на Создателя (%s)" if d["matches"]
                        else "НЕ ПОХОЖ на Создателя (%s)") % conf_s)
        return ("Сверяю с зрительной памятью (помню: «%s»): %s%s"
                % (saved[:160], verdict + " — " if verdict else "", descr))
    except Exception as e:
        return "узнавание не вышло: " + str(e)
