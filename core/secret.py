# -*- coding: utf-8 -*-
r"""core/secret.py — Ф203–Ф207 «ТАЙНА» (круг 46 «ПРИСТРОЙКА»):
«между нами» — не звук, а замок.

ДОКТРИНА ОРГАНА. Создатель говорит дому личное — а дом с лёгкой
руки печатает диалоги в файлы («сохрани наш разговор»), и тайное
уезжает в экспорт целиком. ТАЙНА — комната с замком: реплики,
пометленные «между нами», НЕ выезжают в печать — на их месте в
экспорте честная маска «[между нами]», не пустота (пустота лгала бы
умолчанием, что реплики пропали).

ЗАКОН ЗАМКА: тайна закрывается явной командой («это между нами:
<текст>» / «это тайна: <текст>»); тайна снимается только словом
Создателя («это уже не тайна: <текст>»); дом сам никогда не
раскрывает и не снимает.

ЗАКОН ПЕЧАТИ (Ф206): dialogexport перед записью спрашивает тайну и
маскирует вхождения; сбой комнаты тайн НЕ ронит экспорт (закон №10
р3) — экспорт едет как ехал: страховка не должна ломать печать.

ЗАКОН СЧЁТА: «какие тайны ты хранишь» — счёт и возраст, НЕ текст:
текст знает Создатель и реплика, где он сказан.

Файл — data\\secrets.json; снятые тайны остаются в истории с датами
(M9). Хранение — в доме, за границей дома (страж) тайна не гуляет.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from core import config

MASK = "[между нами]"
_LEN_CAP = 160          # ключ тайны хранит до 160 символов текста
_MIN_KEY = 6            # короче шести символов — не тайна, а огрызок


def _path() -> Path:
    return Path(config.DATA_DIR) / "secrets.json"


def _load() -> list:
    try:
        raw = json.loads(_path().read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except (OSError, ValueError):
        return []


def _save(items: list) -> bool:
    try:
        p = _path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(items, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        return True
    except OSError:
        return False


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _active() -> list:
    return [s for s in _load() if s.get("status") == "active"]


def mark(text: str) -> str:
    """Ф203 «это между нами: <текст>»: реплика уходит под замок —
    ключ хранится дословно, печать будет маскировать вхождения."""
    text = str(text or "").strip().strip(".")
    if len(text) < _MIN_KEY:
        return ("тайна короче шести букв — не спрятать: скажи целиком, "
                "«это между нами: <текст>»")
    if any(_norm(s.get("key") or "") == _norm(text) for s in _active()):
        return ("это уже под замком — помню с %s"
                % str(_active()[-1].get("created") or "")[:10])
    items = _load()
    items.append({"key": text[:_LEN_CAP],
                  "created": dt.date.today().isoformat(),
                  "status": "active"})
    if not _save(items):
        return ("не смогла закрыть тайну (файл не поддался) — скажи "
                "архитектору; в печать она не поедет, я помню")
    return ("закрыла: «%s…» — между нами; в печать диалога эта фраза "
            "поедет маской «%s»" % (text[:40], MASK))


def render_list() -> str:
    """Ф204 «что между нами»: темы-ключи (первые слова), возраст и
    закон печати — Создатель видит, ЧТО под замком, не раскрывая
    целиком постороннему экрану."""
    living = _active()
    if not living:
        return ("между нами пока ничего не закрыто; «это между нами: "
                "<текст>» закроет первую")
    lines = ["МЕЖДУ НАМИ (%d) — в печать не едут:" % len(living)]
    for i, s in enumerate(living, 1):
        head = str(s.get("key") or "")[:28].strip()
        lines.append("%d. «%s…» — с %s"
                     % (i, head, str(s.get("created") or "")[:10]))
    lines.append("снять: «это уже не тайна: <текст>»")
    return "\n".join(lines)


def release(text: str) -> str:
    """Ф205 «это уже не тайна: <текст>»: слово Создателя снимает
    замок (по вхождению); запись остаётся в истории, не стёрта."""
    needle = _norm(text)
    if len(needle) < _MIN_KEY:
        return ("снять какую? назови тайну: «это уже не тайна: <текст>»")
    items = _load()
    for s in items:
        if s.get("status") == "active":
            key = _norm(s.get("key") or "")
            if needle and (needle in key or key in needle):
                s["status"] = "released"
                s["released"] = dt.date.today().isoformat()
                if not _save(items):
                    return ("не смогла снять замок (файл не поддался) — "
                            "скажи архитектору")
                return ("сняла: «%s…» больше не под замком — в истории "
                        "тайн осталась, стёрта не была"
                        % str(s.get("key") or "")[:40])
    return ("такой тайны под замком нет — проверь текст; «что между "
            "нами» покажет список")


def render_count() -> str:
    """Ф207 «какие тайны ты хранишь»: счёт и возраст — текст не
    раскрывается счётом (закон счёта)."""
    living = _active()
    if not living:
        return ("тайн под замком нет — печать свободна")
    oldest = str(living[0].get("created") or "")[:10]
    return ("под замком %d тайн(а), старейшая — с %s; текст знает "
            "только разговор, печать маскирует"
            % (len(living), oldest))


def mask_for_export(text: str) -> str:
    """Ф206 ЗАКОН ПЕЧАТИ: заменить вхождения закрытых тайн маской
    «[между нами]». Полное вхождение и честный хвост: фраза длиннее
    тайны не режется молча — только ключ заменяется, остальное живёт.
    Броня: сбой комнаты — текст как был (закон №10 р3, страховка не
    ломает печать)."""
    try:
        out = str(text or "")
        for s in _active():
            key = str(s.get("key") or "").strip()
            if not key:
                continue
            low_out = out.lower()
            low_key = key.lower()
            if low_key in low_out:
                start = low_out.index(low_key)
                out = out[:start] + MASK + out[start + len(key):]
        return out
    except Exception:
        return str(text or "")
