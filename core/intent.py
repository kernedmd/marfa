# -*- coding: utf-8 -*-
r"""core/intent.py — КЛАССИФИКАТОР НАМЕРЕНИЙ (Путь 3, Этап 1; ТЗ 14.12).

ЗАЧЕМ: Марфа была реактивным агентом — точные триггеры, ноль понимания
мета-инструкций. Путь 3 делает её проактивной, и намерение решает КОД,
не вероятность LLM — ключевой принцип Создателя из ТЗ: «логика должна
работать на уровне кода, а не полагаться на то, что LLM „захочет“
выполнить инструкцию. Никаких вероятностных решений в критических
точках».

ЗАКОНЫ ЭТАПА 1 (ТЗ, дословно):
- Whitelist глаголов действия: перепиш|запусти|почини|создай|удали|
  переименуй|подними|разбуди — ТОЧНЫЕ словоформы с ГРАНИЦАМИ СЛОВ:
  «почините» НЕ матчится как «почини» (требование ТЗ: границы слов
  обязательны) — форма либо совпала целиком, либо её нет. «перепиши-ка»
  совпадает (дефис — граница слова), «XперепишиY» — нет;
- Whitelist информации: покажи|расскажи + фразы «что в», «содержимое»;
- Whitelist анализа: почему|как работает|в чём проблема|проанализируй
  (обе орфографии «в чём/в чем» — русский язык шире одной буквы ё);
- ПРИОРИТЕТ КАРТЫ: точное совпадение ФРАЗЫ ЦЕЛИКОМ с триггером из
  data\interceptor_map.json (config.INTERCEPTOR_MAP_FILE) — сразу
  action, глагольные списки не читаются вовсе (риск-митигация №1 ТЗ:
  классификатор не ломает старые кнопки Создателя);
- ПРИОРИТЕТ СПИСКОВ: action → info → analysis — порядок перечисления ТЗ;
  совпадений нет — conversation, и разговор честно уезжает в мозг.

БРОНЯ: classify не падает и не выдумывает — пустота, битый текст,
битая или отсутствующая карта → conversation; орган не имеет права
уронить ход (урок калитки: исключение органа — не смерть чата).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

INTENT_ACTION = "action"          # команда к действию (ТЗ)
INTENT_INFO = "info"              # запрос информации (ТЗ)
INTENT_ANALYSIS = "analysis"      # запрос анализа (ТЗ)
INTENT_CONVERSATION = "conversation"  # обычный разговор — в мозг (ТЗ)

# ТЗ Этап 1: ТОЧНЫЕ словоформы (границы \b обязательны). «почините»
# здесь НЕЖЕЛАТЕЛЬНО отсутствует — не в списке ТЗ, и Создатель прямо
# велел: границы слов, чтобы «почините» не становилось «почини».
# Нужна форма — одна строка в кортеже, без правки логики.
_ACTION_WORDS = (
    "перепиши", "запусти", "почини", "создай", "удали",
    "переименуй", "подними", "разбуди",
)
_INFO_WORDS = ("покажи", "расскажи")
_INFO_PHRASES = ("что в", "содержимое")
_ANALYSIS_PHRASES = (
    "почему", "как работает", "в чём проблема", "в чем проблема",
    "проанализируй",
)


def _norm(text: str) -> str:
    """Нормализация сравнения: нижний регистр, пробелы схлопнуты.
    Пунктуацию НЕ трогаем — границы слов (\b) справляются сами, а
    «что в» внутри «что-в» и не должно совпадать вовсе."""
    return " ".join(str(text or "").lower().split())


def _has_word(text_norm: str, word: str) -> bool:
    """Совпадение с границами слов: \bсправа и слева. Русская буква —
    словесный символ в re (re.UNICODE — умолчание), «почините» не
    совпадает с \bпочини\b: после «почини» идёт «т», а не граница."""
    return bool(re.search(r"\b%s\b" % re.escape(word), text_norm))


def _map_hit(text_norm: str) -> bool:
    """Триггер карты Создателя: ФРАЗА ЦЕЛИКОМ, не подстрока.

    Риск-митигация №1 ТЗ: старые кнопки важнее классификатора — карта
    читается ДО глагольных списков. Битый/отсутствующий файл — мимо
    (fail-тихо: карта — данные Создателя, дом не выдумывает кнопок).
    """
    from core import config
    try:
        data = json.loads(
            Path(config.INTERCEPTOR_MAP_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    for trigger in data:
        if _norm(trigger) == text_norm:
            return True
    return False


def classify(user_text: str) -> str:
    """Намерение хода: 'action' | 'info' | 'analysis' | 'conversation'.

    Критерии приёмки Этапа 1 (ТЗ, дословно):
        classify("перепиши screenshot.py")       -> "action"
        classify("покажи screenshot.py")         -> "info"
        classify("почему screenshot.py не работает") -> "analysis"
        classify("привет, Марфа")                -> "conversation"
    """
    text_norm = _norm(user_text)
    if not text_norm:
        return INTENT_CONVERSATION
    if _map_hit(text_norm):
        return INTENT_ACTION          # карта Создателя выше списков (ТЗ)
    for word in _ACTION_WORDS:
        if _has_word(text_norm, word):
            return INTENT_ACTION
    for word in _INFO_WORDS:
        if _has_word(text_norm, word):
            return INTENT_INFO
    for phrase in _INFO_PHRASES:
        if _has_word(text_norm, phrase):
            return INTENT_INFO
    for phrase in _ANALYSIS_PHRASES:
        if _has_word(text_norm, phrase):
            return INTENT_ANALYSIS
    return INTENT_CONVERSATION
