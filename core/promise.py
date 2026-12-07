# -*- coding: utf-8 -*-
r"""core/promise.py — Ф198–Ф202 «ОБЕЩАНИЕ» (круг 46 «ПРИСТРОЙКА»):
слово Марфы — живой счёт, а не вежливый звук.

ДОКТРИНА ОРГАНА. Дом говорит «обязательно», «сделаю», «постараюсь» —
но счёта обещаниям не было: на «что ты мне обещала?» отвечал
мозг-фантазёр либо отказом. ОБЕЩАНИЕ — комната, где слово Марфы
записывается, живёт и закрывается честно.

ЗАКОН СЛОВА: обещание записывается ТОЛЬКО явной командой «пообещай»
— дом не трактует вежливость как обещание. Пустое «пообещай» —
честный вопрос, не пустая запись.

ЗАКОН ПРОВЕРКИ: сдержанность проверяет Создатель своим словом
(«обещание сдержано» / «обещание нарушено») — дом не решает за
него, дом помнит. «Сдержала ли?» — дом отвечает что помнит + как
проверить, не выдумывая вердикта.

ЗАКОН МЕРЫ: живых обещаний не больше семи (анти-гора: дом, обещавший
всё, не выполнит ничего) — восьмое честно отвергается с числом.

Файл — data\\promises.json; записи не удаляются: сдержанные,
нарушенные и снятые остаются в истории с датами (M9).
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from core import config

MAX_ALIVE = 7


def _path() -> Path:
    return Path(config.DATA_DIR) / "promises.json"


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


def _human(day_iso: str) -> str:
    try:
        day = dt.date.fromisoformat(str(day_iso)[:10])
        gap = (dt.date.today() - day).days
        if gap <= 0:
            return "сегодня"
        if gap == 1:
            return "вчера"
        if gap < 7:
            return "%d дн назад" % gap
        return day.strftime("%d.%m")
    except ValueError:
        return str(day_iso)[:10]


def alive() -> list:
    return [p for p in _load() if p.get("status") == "alive"]


def add(text: str) -> str:
    """Ф198 «пообещай <что>»: живое обещание с датой; пустота — вопрос;
    гора (8+) — честный отказ с числом."""
    text = str(text or "").strip().strip(".")
    if not text:
        return ("пообещать что? скажи сразу: «пообещай: <что>» — "
                "и слово станет живым")
    living = alive()
    if len(living) >= MAX_ALIVE:
        return ("живых обещаний уже %d — дом не обещает гору: закрой "
                "или сними старые («что ты обещала»), потом новое"
                % len(living))
    items = _load()
    items.append({"text": text[:300],
                  "created": dt.date.today().isoformat(),
                  "status": "alive"})
    if not _save(items):
        return ("не смогла записать обещание (файл не поддался) — "
                "скажи архитектору, слово я держу в голове")
    return ("обещаю: «%s» — записала; проверить — «что ты обещала»"
            % text[:120])


def render_list() -> str:
    """Ф199 «что ты обещала»: живые — с возрастом; история честно
    упомянута одной строкой."""
    items = _load()
    living = [p for p in items if p.get("status") == "alive"]
    if not items:
        return ("обещаний нет ни живых, ни закрытых — чистый лист; "
                "«пообещай: <что>» начнёт счёт")
    lines = []
    if living:
        lines.append("ЖИВЫЕ ОБЕЩАНИЯ (%d):" % len(living))
        for i, p in enumerate(living, 1):
            text = str(p.get("text") or "")
            lines.append("%d. «%s» — обещала %s"
                         % (i, text[:120], _human(p.get("created", ""))))
    else:
        lines.append("живых обещаний нет")
    closed = [p for p in items if p.get("status") != "alive"]
    if closed:
        kinds = {}
        for p in closed:
            kinds[p.get("status") or "?"] = kinds.get(p.get("status") or "?", 0) + 1
        tail = ", ".join("%s: %d" % (k, v) for k, v in kinds.items())
        lines.append("история (не удалена): %s" % tail)
    return "\n".join(lines)


def render_check() -> str:
    """Ф200 «сдержала ли обещание»: дом помнит — но вердикт за
    Создателем; подсказка как закрыть, без выдуманного «да»."""
    living = alive()
    if not living:
        return ("живых обещаний нет — проверять нечего; «пообещай: "
                "<что>» начнёт счёт")
    p = living[0]
    return ("первое живое обещание: «%s» (обещала %s).\n"
            "Сдержала ли — решаешь ты, я не выдумываю вердикт: "
            "скажи «обещание сдержано» или «обещание нарушено»"
            % (str(p.get("text") or "")[:120],
               _human(p.get("created", ""))))


def resolve(kind: str) -> str:
    """Ф200 (вторая половина): «обещание сдержано» / «обещание
    нарушено» — слово Создателя закрывает первое живое."""
    if kind not in ("kept", "broken"):
        return "внутренняя ошибка обещания — скажи архитектору"
    living = alive()
    if not living:
        return ("живых обещаний нет — закрывать нечего")
    items = _load()
    for p in items:
        if p.get("status") == "alive":
            p["status"] = kind
            p["resolved"] = dt.date.today().isoformat()
            if not _save(items):
                return ("не смогла закрыть обещание (файл не поддался) — "
                        "скажи архитектору")
            word = "сдержано" if kind == "kept" else "нарушено"
            return ("обещание «%s» закрыто твоим словом: %s — в истории "
                    "дома, не стёрто"
                    % (str(p.get("text") or "")[:100], word))
    return "живых обещаний нет — закрывать нечего"


def release() -> str:
    """Ф201 «сними обещание»: слово Создателя снимает первое живое —
    запись остаётся в истории, ничего не удаляется насовсем (M9)."""
    living = alive()
    if not living:
        return ("живых обещаний нет — снимать нечего")
    items = _load()
    for p in items:
        if p.get("status") == "alive":
            p["status"] = "released"
            p["resolved"] = dt.date.today().isoformat()
            if not _save(items):
                return ("не смогла снять обещание (файл не поддался) — "
                        "скажи архитектору")
            return ("обещание «%s» снято твоим словом — в истории "
                    "дома, не стёрто"
                    % str(p.get("text") or "")[:100])
    return "живых обещаний нет — снимать нечего"


def render_count() -> str:
    """Ф202 «сколько обещаний живо»: счёт коротко, как просыпаясь."""
    items = _load()
    living = [p for p in items if p.get("status") == "alive"]
    if not items:
        return "обещаний нет — чистый лист"
    return ("живых обещаний: %d из %d в истории дома"
            % (len(living), len(items)))
