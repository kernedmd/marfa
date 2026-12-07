# -*- coding: utf-8 -*-
r"""core/riddle.py — Ф213–Ф217 «УГАДАЙКА» (круг 46 «ПРИСТРОЙКА»):
игра в загадки из живой памяти дома.

ДОКТРИНА ОРГАНА. Дом копит воспоминания, но играет ими только
спроси-ответ. УГАДАЙКА — комната игры: «загадай» достаёт живое
воспоминание, описывает его ФАКТАМИ (что помнит о нём дом: длина,
свежесть, соседние темы), не называя; Создатель угадывает слово.

ЗАКОН ИГРЫ: загадка — ТОЛЬКО из живой памяти (нет данных — честный
отказ, а не загадка из воздуха). Ответ проверяется нормализацией
(регистр/ё/пробелы/знаки не в счёт), «почти» (совпадение слов ≥ 0,6)
— честное «тёплее», не победа.

ЗАКОН СЧЁТА: счёт раундов хранится (загадано/угадано/сдано) — игра
без счёта — не игра. Одна загадка живёт одновременно (не каша).

Файл — data\\riddle.json.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from core import config

_GUESS_CAP = 80          # ответ угадывающего длиннее — не слово, а речь
_JACCARD_WARM = 0.6      # «почти» — совпадение слов не ниже порога


def _path() -> Path:
    return Path(config.DATA_DIR) / "riddle.json"


def _load() -> dict:
    try:
        raw = json.loads(_path().read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> bool:
    try:
        p = _path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        return True
    except OSError:
        return False


def _norm(text: str) -> str:
    low = re.sub(r"[^а-яёa-z0-9 ]", " ", str(text or "").lower())
    return re.sub(r"\s+", " ", low).strip()


def _words(text: str) -> set:
    return {w for w in _norm(text).split() if len(w) >= 3}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _live(data: dict) -> dict:
    """Живая загадка: сегодня и не раскрыта; вчерашняя — уснула,
    честно считаясь сданной (не оставляем дом в вечной игре)."""
    cur = data.get("current")
    if not isinstance(cur, dict):
        return {}
    asked = str(cur.get("asked") or "")[:10]
    try:
        if dt.date.fromisoformat(asked) != dt.date.today():
            return {}
    except ValueError:
        return {}
    if cur.get("solved"):
        return {}
    return cur


def _score(data: dict) -> dict:
    s = data.get("score")
    if not isinstance(s, dict):
        s = {"made": 0, "guessed": 0, "given_up": 0}
    return s


def _memory_records() -> list[str]:
    """Живые воспоминания — текстом; пустая память — пустой список."""
    try:
        from core.memory import Memory
        found = Memory().recall("", top_k=20)
    except Exception:
        found = []
    return [str(r.get("text") or "").strip()[:120]
            for r in (found or [])
            if isinstance(r, dict) and r.get("text")]


def has_live() -> bool:
    """Живая загадка есть? (калитке агента: «это <слово>» — маршрут
    только при живой загадке, обычная речь мимо игры)."""
    return bool(_live(_load()))


def start(topic: str = "") -> str:
    """Ф213 «загадай»: загадка из живой памяти — воспоминание с
    СПРЯТАННЫМ словом (маска «…» на месте ответа): угадывай по контексту;
    живая загадка уже есть — не начинаем вторую."""
    data = _load()
    if _live(data):
        cur = _live(data)
        return ("загадка уже живёт: скажи «это <слово>», «подсказка» "
                "или «сдаюсь»; новую — после этой")
    records = _memory_records()
    if not records:
        return ("загадывать нечего: память пуста — запомни хоть "
                "что-нибудь, и я загадаю первое")
    rec = records[0] if not topic else (
        next((r for r in records if topic.lower() in r.lower()),
             records[0]))
    words = sorted(_words(rec), key=len, reverse=True)
    if not words:
        return ("воспоминание есть, но слова в нём коротки — загадка "
                "не родилась; запомни что-нибудь пожирнее")
    answer = words[0]
    # честная игра: ответ спрятан в самом воспоминании маской
    masked = re.sub(re.escape(answer), "…", rec, flags=re.IGNORECASE)
    riddle_line = ("я вспомнила кое-что и загадала в нём одно слово: "
                   "«%s»" % masked)
    data["current"] = {"answer": answer, "riddle": rec,
                       "hints": [], "asked":
                       dt.date.today().isoformat(), "solved": False}
    s = _score(data)
    s["made"] = int(s.get("made", 0)) + 1
    data["score"] = s
    if not _save(data):
        return ("загадка родилась, но записаться не смогла (файл не "
                "поддался) — скажи архитектору")
    return ("ЗАГАДКА (из живой памяти дома):\n%s\n"
            "что за слово на месте «…»? отвечай «это <слово>»; "
            "устал — «подсказка» или «сдаюсь»" % riddle_line)


def hint() -> str:
    """Ф214 «подсказка»: ещё факт о загаданном — без имени; подсказки
    кончились — честно: дальше только сдача."""
    data = _load()
    cur = _live(data)
    if not cur:
        return ("живой загадки нет — «загадай» начнёт игру")
    hints = [str(h) for h in (cur.get("hints") or [])]
    if len(hints) >= 3:
        return ("подсказки кончились: всё сказала — скажи «сдаюсь», "
                "и я открою ответ")
    answer = str(cur.get("answer") or "")
    rec = str(cur.get("riddle") or "")
    if len(hints) == 0:
        extra = ("первая буква — «%s», длина %d букв"
                 % (answer[:1].upper(), len(answer)))
    elif len(hints) == 1:
        tail_words = sorted(_words(rec) - {answer}, key=len, reverse=True)
        extra = ("рядом в воспоминании живут слова: %s"
                 % (", ".join(w for w in tail_words[:3]) if tail_words
                    else "короткие, не скажу"))
    else:
        extra = ("воспоминание целиком: «%s…»" % rec[:70])
    cur["hints"] = hints + [extra]
    data["current"] = cur
    if not _save(data):
        return ("подсказка не записалась (файл не поддался) — скажи "
                "архитектору; вот она: %s" % extra)
    return ("подсказка: %s" % extra)


def give_up() -> str:
    """Ф215 «сдаюсь»: честный ответ + счёт; сдаться — не стыдно,
    стыдно врать."""
    data = _load()
    cur = _live(data)
    if not cur:
        return ("живой загадки нет — «загадай» начнёт игру")
    answer = str(cur.get("answer") or "")
    cur["solved"] = True
    s = _score(data)
    s["given_up"] = int(s.get("given_up", 0)) + 1
    data["score"] = s
    if not _save(data):
        return ("ответ открыть не смогла (файл не поддался) — скажи "
                "архитектору; ответ: %s" % answer)
    return ("это «%s» — было в воспоминании: «%s»\nновая игра: "
            "«загадай»" % (answer, str(cur.get("riddle") or "")[:80]))


def guess(text: str) -> str:
    """Ф216 «это <X>»: проверка догадки — нормализация, «почти» —
    честное тёплее; победа — счёт и аплодисменты без сарказма."""
    data = _load()
    cur = _live(data)
    if not cur:
        return ("живой загадки нет — «загадай» начнёт игру")
    answer = str(cur.get("answer") or "")
    said = str(text or "").strip()
    if not said:
        return ("пустой ответ — скажи «это <слово>»")
    if len(said) > _GUESS_CAP:
        return ("это речь, а не ответ: скажи короче — «это <слово>»")
    if _norm(said) == _norm(answer):
        cur["solved"] = True
        s = _score(data)
        s["guessed"] = int(s.get("guessed", 0)) + 1
        data["score"] = s
        if not _save(data):
            return ("угадал! но счёт не записался (файл не поддался) — "
                    "скажи архитектору")
        return ("ДА — «%s»! угадал с %d попытки подсказок; счёт: "
                "«счёт угадаек»"
                % (answer, len(cur.get("hints") or [])))
    warm = _jaccard(_words(said), _words(answer))
    if warm >= _JACCARD_WARM:
        return ("тёплее — ты близко, но не точно; ещё подсказка: "
                "«подсказка»")
    return ("холодно; не «%s» — попробуй ещё или скажи «подсказка»"
            % said[:40])


def render_score() -> str:
    """Ф217 «счёт угадаек»: счёт честный, как на дверях комнаты."""
    data = _load()
    s = _score(data)
    live = _live(data)
    tail = ("; сейчас играет живая загадка" if live
            else "; живой загадки нет — «загадай»")
    return ("СЧЁТ УГАДАЕК: загадано %d · угадано %d · сдано %d%s"
            % (s.get("made", 0), s.get("guessed", 0),
               s.get("given_up", 0), tail))
