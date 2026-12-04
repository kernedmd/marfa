# -*- coding: utf-8 -*-
r"""core/speechmode.py — Ф186 «РЕЖИМЫ РЕЧИ» (круг 31 «Живая правда», №50
триажа v1): темп и простор ответов Марфы — голосом Создателя.

ДОКТРИНА РЕЖИМОВ. Три режима — как три повадки речи, не три личности:

  · «точный» (по умолчанию) — закон дома: 320 ток, temp 0.7/top_p 0.8
    (фикс §15, вердикт батареи 21.11). Ничего не меняет — это жизнь,
    которой дом жил до круга 31.
  · «быстрый» — 240 ток, temp 0.5: мелочь и погода, ответ поскорее.
    Цена: короче и суше.
  · «творческий» — 768 ток, temp 0.9/top_p 0.95: сказки, идеи, письма.
    Цена: дольше — CPU платит секундой за каждый ток простора.

ГРАНИЦЫ: режимы правят ТОЛЬКО чат-треком Марфы (ход Создателя в agent.py).
JSON-дорожки дома (маршрутизация, дневник, кодер, рефлексии) остаются на
законе — аналитика не играет, и пустой темперамент её не ломает.

СТАРШИНСТВО: явный режим сильнее характера доктрины (mood в
creator_doctrine.json): Создатель сказал вслух — значит сказал. «Точный»
не отменяет характер: он просто не подмешивает своего.

Файл — data\speech_mode.json, лениво от DATA_DIR (закон песочницы).
Битый файл — честный дефолт «точный», полумеры опаснее дефолта.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from core import config

DEFAULT = "accurate"

# gen=None — бюджет хода не трогаем (закон BRAIN_ANSWER_TOKENS);
# temp/top_p=None — сэмплинг не подмешиваем (характер доктрины правит)
MODES = {
    "accurate": {
        "title": "точный",
        "gen": None, "temp": None, "top_p": None,
        "about": "закон дома: кратко и точно, как жила всегда",
    },
    "fast": {
        "title": "быстрый",
        "gen": 240, "temp": 0.5, "top_p": 0.8,
        "about": "240 ток, temp 0.5 — мелочь и погода, поскорее",
    },
    "creative": {
        "title": "творческий",
        "gen": 768, "temp": 0.9, "top_p": 0.95,
        "about": "768 ток, temp 0.9 — сказки, идеи, письма; дольше — "
                 "цена простора",
    },
}

# команды чата: точные слова → режим (None — просто показать, как живём)
COMMANDS = {
    "режим быстрый": "fast",
    "режим точный": "accurate",
    "режим творческий": "creative",
    "режим речи": None,
    "какой режим": None,
    "режим": None,
}

def mode_file() -> Path:
    """Ленивый путь — всегда от ЖИВОГО config.DATA_DIR (песочница)."""
    return Path(config.DATA_DIR) / "speech_mode.json"


def active() -> str:
    """Живой режим. Битый/чужой файл — честный дефолт, полумеры опаснее."""
    try:
        name = str(json.loads(mode_file().read_text(encoding="utf-8"))
                   .get("mode") or "").strip()
        return name if name in MODES else DEFAULT
    except (OSError, ValueError, AttributeError):
        return DEFAULT


def set_mode(name: str) -> str:
    """Включить режим и сказать Создателю, что поменялось. Неизвестное
    имя — честный отказ со списком, не молчаливый дефолт."""
    name = str(name or "").strip().lower()
    if name not in MODES:
        return ("не знаю такого режима. Есть: %s"
                % ", ".join(m["title"] for m in MODES.values()))
    mode = MODES[name]
    try:
        mode_file().parent.mkdir(parents=True, exist_ok=True)
        mode_file().write_text(
            json.dumps({"mode": name}, ensure_ascii=False),
            encoding="utf-8")
    except OSError as e:
        return "режим «%s» не записался: %s" % (mode["title"], e)
    return "Режим речи: %s — %s." % (mode["title"], mode["about"])


def sampling(name: Optional[str] = None) -> dict:
    """Сэмплинг режима для payload мозга. «Точный» и неизвестное — {}:
    характер доктрины (mood) правит как раньше, поведение прежнее."""
    mode = MODES[name if name is not None else active()]
    out = {}
    if mode["temp"] is not None:
        out["temperature"] = mode["temp"]
    if mode["top_p"] is not None:
        out["top_p"] = mode["top_p"]
    return out


def gen_tokens(default: int, name: Optional[str] = None) -> int:
    """Бюджет первого захода для режима. «Точный» — закон дома (default)."""
    mode = MODES[name if name is not None else active()]
    return int(mode["gen"]) if mode["gen"] is not None else int(default)


def command(lowq: str) -> str:
    """Тело чат-команд режима: «режим …». Возвращает честный текст."""
    target = COMMANDS.get(lowq, "?")
    if target is None:
        return render()
    if target == "?":
        return ("режимы речи: «режим быстрый», «режим точный», "
                "«режим творческий», «режим речи» — покажу, как живём")
    prev = active()
    text = set_mode(target)
    if prev != active():
        prev_title = MODES[prev]["title"] if prev in MODES else "?"
        text += " Прежде жила: %s." % prev_title
    return text


def render() -> str:
    """«режим речи» — картина одним ответом."""
    name = active()
    lines = ["РЕЖИМЫ РЕЧИ (Ф186):"]
    for key, mode in MODES.items():
        mark = "→" if key == name else "·"
        lines.append("  %s %s — %s" % (mark, mode["title"], mode["about"]))
    lines.append("сменить: «режим быстрый», «режим точный», "
                 "«режим творческий» — режимы правят только разговором, "
                 "дневник и аналитика остаются на законе")
    return "\n".join(lines)
