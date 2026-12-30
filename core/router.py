# -*- coding: utf-8 -*-
r"""core/router.py — МАРШРУТИЗАТОР ИНСТРУМЕНТОВ (Путь 3, Этап 2; ТЗ 14.12).

Жёсткие правила без LLM (ТЗ): intent + факты текста -> (tool, args)
или None (отправить в мозг). Формат ТЗ: ToolCall = (tool_name, args).

Правила маршрутизации ТЗ (дословно) + два закона безопасности,
рождённых в каноне при сборке:

1) СЛУЖБА РАНЬШЕ ФАЙЛА (ТЗ-порядок правил): «подними уши» не должен
   уезжать в ремонт из-за случайного файла в фразе — служба конкретнее.
   ТЗ Этапа 2: action + имя службы (brain/eyes/panel/ears) ->
   restart_service(service=...); русские имена равноправны с латиницей
   («подними уши» == restart_service(service="ears") — приёмка «restart_ears»).

2) РЕМОНТ — ТОЛЬКО РЕМОНТНЫМИ ГЛАГОЛАМИ: repair-глаголы (перепиши,
   почини, создай, переименуй) ведут файл в конвейер ремонта. «запусти X»
   и «удали X» намеренно НЕ маршрутизируются в ремонт: запуск — не
   починка (кривой маршрут поднимал бы кодера на рабочий файл),
   удаление по М9 живёт только руками Создателя (git помнит всё, rm
   мозга не существует). classify их знает (action), маршрут — нет:
   такие ходы честно уезжают в мозг, который ответит по законам дома.
   «запусти» + СЛУЖБА — работает: «запусти уши» -> restart_service.

3) ИНФА И АНАЛИЗ — ТОЛЬКО С ФАЙЛОМ: «покажи X.py» -> read_file,
   «почему X.py не работает» -> analyze_file; без файла — None (мозг):
   «покажи журнал» не должен тыкаться в файловую систему наугад.

Файл распознаётся по реальному набору расширений дома: «радиус 3.14»
файлом не становится — py/txt/json/md/bat/ps1/html/... (whitelist
расширений, а не «любые 1-4 символа»).

БРОНЯ: route не падает и не выдумывает: пустой текст — None.
"""
from __future__ import annotations

import re
from typing import Optional, Tuple

from core import intent

ToolCall = Tuple[str, dict]

# ТЗ Этап 2: службы brain/eyes/panel/ears. Русские имена равноправны.
SERVICE_ALIASES = {
    "brain": "brain", "мозг": "brain",
    "eyes": "eyes", "глаза": "eyes",
    "panel": "panel", "панель": "panel",
    "ears": "ears", "уши": "ears", "ухо": "ears",
}

# Файлы дома: реальный набор расширений — числа и версии файлами не бывают
FILE_EXTS = (
    "py", "txt", "json", "md", "bat", "ps1", "vbs", "html", "htm",
    "js", "css", "yaml", "yml", "ini", "cfg", "toml", "log", "csv",
    "xml", "sh", "spec", "rst",
)
_FILE_RE = re.compile(
    r"\b(?:[A-Za-z0-9_\-]+[/\\])*[A-Za-z0-9_\-]+\.(?:%s)\b"
    % "|".join(FILE_EXTS),
    re.IGNORECASE)

# Ремонтные глаголы — ПОДМНОЖЕСТВО action-списка ТЗ Этапа 1.
# «создай» НЕ здесь: «создай модуль X: ТЗ» — орган module_create
# (УКАЗ Создателя 08.12 «ТРИ СВОБОДЫ КОДЕРА»), «создай инструмент X: Y» —
# мастерская Ф161: у этих органов свои законы, перехватчик их не отбирает
# (тот же принцип, что с картой: старые органы не ломает классификатор).
REPAIR_VERBS = ("перепиши", "почини", "переименуй")

# Потолок требования кодеру: длинные лекции — в журнал, не в песочницу
REQUIREMENT_CAP = 400


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _has_word(text_norm: str, word: str) -> bool:
    return bool(re.search(r"\b%s\b" % re.escape(word), text_norm))


def _service(text_norm: str) -> Optional[str]:
    """Служба из фразы: длинные алиасы раньше коротких («уши» до «ухо»)."""
    for alias in sorted(SERVICE_ALIASES, key=len, reverse=True):
        if _has_word(text_norm, alias):
            return SERVICE_ALIASES[alias]
    return None


def _file(text_norm: str) -> Optional[str]:
    r"""Файл из фразы: имя с расширением дома, опционально с подпапкой.
    «screenshot.py», «core/agent.py», «web/templates/chat.html»."""
    m = _FILE_RE.search(text_norm)
    return m.group(0) if m else None


def _requirement(user_text: str, file_name: str) -> str:
    """Требование кодеру: текст после «:» ИЛИ « — », СТОЯЩИХ ПОСЛЕ имени
    файла — законы рефлекса «почини <файл>: <что>» / «почини <файл> — <что>».

    Двоеточие ДО файла (диск «C:») требованием не становится — точка
    отсчёта конец имени файла, не начало фразы. Нет разделителя — нет
    требования (честно: кодер не пишет вслепую)."""
    raw = str(user_text or "")
    hay = raw.lower()
    needle = str(file_name or "").lower()
    pos = hay.find(needle)
    if pos < 0:
        return ""
    start = pos + len(needle)
    for sep in (":", " — ", " – ", " - "):
        idx = raw.find(sep, start)
        if idx >= 0:
            tail = raw[idx + len(sep):].strip()
            if tail:
                return tail[:REQUIREMENT_CAP]
    return ""


def route(intent_name: str, user_text: str) -> Optional[ToolCall]:
    """Жёсткий маршрут: (tool, args) или None (в мозг). Решение — код.

    Приёмка Этапа 2 (ТЗ, дословно):
        route: «перепиши screenshot.py» -> repair (а не старый скриншот)
        route: «подними уши»             -> restart ears
        «привет»                        -> None, управление в мозг
    """
    t = _norm(user_text)
    if not t:
        return None

    if intent_name == intent.INTENT_ACTION:
        sid = _service(t)
        if sid:
            return ("restart_service", {"service": sid})
        file_name = _file(t)
        if file_name and any(_has_word(t, v) for v in REPAIR_VERBS):
            return ("repair", {"file": file_name,
                               "requirement": _requirement(user_text,
                                                           file_name)})
        return None                      # «удали X», «разбуди X» — в мозг

    if intent_name == intent.INTENT_INFO:
        file_name = _file(t)
        if file_name:
            return ("read_file", {"path": file_name})
        return None                      # «покажи журнал» — в мозг

    if intent_name == intent.INTENT_ANALYSIS:
        file_name = _file(t)
        if file_name:
            return ("analyze_file", {"path": file_name})
        return None                      # «почему ты грустишь» — в мозг

    return None                          # conversation — всегда мозг
