# -*- coding: utf-8 -*-
"""core/night_reflection.py — ночная рефлексия (КРУГ 49).

Сон = анализ дня + добрые воспоминания.
go_to_bed() зовёт reflect_now(), morning_text() читает last_reflection().
"""
import datetime as dt
from pathlib import Path
from typing import Optional

from core import config, diary


REFLECTIONS_FILE = Path(config.DATA_DIR) / "night_reflections.md"


def _load_reflections() -> list[dict]:
    """Последние 10 ночных анализов."""
    if not REFLECTIONS_FILE.exists():
        return []
    entries = []
    current = {}
    for line in REFLECTIONS_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if current:
                entries.append(current)
            current = {"date": line[3:].strip(), "text": ""}
        elif current:
            current["text"] += line + "\n"
    if current:
        entries.append(current)
    return entries[-10:]


def _save_reflection(date_str: str, text: str) -> None:
    """Добавить анализ в файл."""
    REFLECTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(REFLECTIONS_FILE, "a", encoding="utf-8") as f:
        f.write(f"\n## {date_str}\n{text}\n")


def reflect_now(brain=None, now: Optional[dt.datetime] = None) -> str:
    """Ночная рефлексия: анализ дня + добрые воспоминания.
    
    Вызывается из sleep.go_to_bed() перед укладыванием.
    Возвращает текст анализа (для morning_text) или пустую строку.
    """
    now = now or dt.datetime.now()
    
    # 1. Собираем факты дня
    facts = []
    
    # Дневник за сегодня
    try:
        d = diary.Diary()
        last = d.last_diary()
        if last:
            facts.append("ДНЕВНИК:\n" + last.get("text", "")[:2000])
    except Exception:
        pass
    
    # Последние записи памяти
    try:
        from core.memory import Memory
        mem = Memory()
        recent = mem.recent(limit=10)
        if recent:
            facts.append("ПАМЯТЬ (последние записи):\n" + 
                        "\n".join(f"- {r['text'][:200]}" for r in recent[:10]))
    except Exception:
        pass
    
    if not facts:
        return ""  # нечего анализировать
    
    # 2. Промпт для мозга
    prompt = (
        "Ты — Марфа, домашний ИИ-организм. Проанализируй свой день.\n\n"
        "ФАКТЫ ДНЯ:\n" + "\n\n".join(facts) + "\n\n"
        "ЗАДАЧА:\n"
        "1. Выдели 3 главных события дня (кратко).\n"
        "2. Выдели 1 урок или вывод.\n"
        "3. Выдели 2 добрых/тёплых момента (что порадовало, что было приятно).\n\n"
        "ФОРМАТ:\n"
        "СОБЫТИЯ:\n"
        "- ...\n"
        "- ...\n"
        "- ...\n\n"
        "УРОК:\n"
        "...\n\n"
        "ДОБРЫЕ МОМЕНТЫ:\n"
        "- ...\n"
        "- ...\n\n"
        "Пиши кратко, своими словами, без фантазий. Если чего-то не было — так и скажи."
    )
    
    # 3. Отправляем мозгу
    if brain is None:
        try:
            from core.brain import BrainClient
            brain = BrainClient()
        except Exception:
            return ""
    
    try:
        response = brain.chat(prompt, max_tokens=500)
        text = response.get("answer", "") if isinstance(response, dict) else str(response)
    except Exception:
        return ""
    
    if not text.strip():
        return ""
    
    # 4. Сохраняем
    date_str = now.strftime("%d.%m.%Y %H:%M")
    _save_reflection(date_str, text)
    
    return text


def last_reflection() -> Optional[str]:
    """Последний ночной анализ (для morning_text)."""
    entries = _load_reflections()
    if not entries:
        return None
    return entries[-1]["text"].strip()


def render_reflections() -> str:
    """«что ты анализировала ночью» — список последних анализов."""
    entries = _load_reflections()
    if not entries:
        return "ночных анализов ещё не было — я только учусь спать по-настоящему"
    
    lines = ["ПОСЛЕДНИЕ НОЧНЫЕ АНАЛИЗЫ:"]
    for e in entries[-5:]:
        lines.append(f"\n{e['date']}:")
        lines.append(e["text"][:300])
    return "\n".join(lines)
