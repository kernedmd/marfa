# -*- coding: utf-8 -*-
"""МАРФА — помощники живого диалога (ТЗ, круг 54).

Чистые функции над историей-списком словарей; хранение остаётся за Диалогом.
Контракт сообщения (ключи русские, как весь дом):
  номер: int          — 1, 2, 3...; next_number даёт следующий
  тип: "сообщение" | "прогресс"
  автор: "создатель" | "марфа"
  текст: str
  родитель: int|None  — номер сообщения, на которое отвечаем (reply-to)
  задача: str|None    — привязка прогресс-события к задаче
  время: "ГГГГ-ММ-ДД ЧЧ:ММ:СС"
"""

from datetime import datetime

NUMBER_KEY = "номер"
TYPE_KEY = "тип"
PARENT_KEY = "родитель"
TASK_KEY = "задача"
TEXT_KEY = "текст"
TYPE_MESSAGE = "сообщение"
TYPE_PROGRESS = "прогресс"


def _num(m, key):
    """Номер сообщения или None (строчные цифры тоже принимает)."""
    v = m.get(key) if isinstance(m, dict) else None
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v)
    return None


def next_number(messages, key=NUMBER_KEY):
    """Следующий номер: max+1. Пустая история -> 1."""
    mx = 0
    for m in messages or []:
        n = _num(m, key)
        if n and n > mx:
            mx = n
    return mx + 1


def find_message(messages, number, key=NUMBER_KEY):
    """Найти сообщение по номеру или None."""
    for m in messages or []:
        if _num(m, key) == number:
            return m
    return None


def validate_reply(messages, parent, key=NUMBER_KEY):
    """Ответ можно дать только на существующее сообщение."""
    if parent is None:
        return True
    return find_message(messages, parent, key) is not None


def make_message(text, author, messages=None, parent=None,
                 mtype=TYPE_MESSAGE, task=None, key=NUMBER_KEY):
    """Новое сообщение с номером; родитель проверяется по истории."""
    messages = messages or []
    if parent is not None and not validate_reply(messages, parent, key):
        raise KeyError("сообщения №" + str(parent) + " нет — ответить нельзя")
    return {
        NUMBER_KEY: next_number(messages, key),
        TYPE_KEY: mtype,
        "автор": author,
        TEXT_KEY: text,
        PARENT_KEY: parent,
        TASK_KEY: task,
        "время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def make_progress(text, task=None, parent=None, messages=None, key=NUMBER_KEY):
    """Прогресс-событие: тип=прогресс, привязка к задаче и родителю."""
    return make_message(text, "марфа", messages=messages, parent=parent,
                        mtype=TYPE_PROGRESS, task=task, key=key)


def quote(message, width=40):
    """Строка-цитата для рендера ответа: » №12: начало текста…"""
    txt = " ".join(str(message.get(TEXT_KEY, "")).split())
    if len(txt) > width:
        txt = txt[:width - 1] + "…"
    return "» №" + str(message.get(NUMBER_KEY, "?")) + ": " + txt


def thread_tail(messages, parent, key=NUMBER_KEY):
    """Ветка: сообщение-родитель и все прямые ответы на него, по номерам."""
    root = find_message(messages, parent, key)
    if root is None:
        return []
    root_n = _num(root, key)
    out = [root]
    for m in messages or []:
        n = _num(m, key)
        if (isinstance(m, dict) and m.get(PARENT_KEY) == parent
                and n is not None and n != root_n):
            out.append(m)
    out.sort(key=lambda m: (_num(m, key) or 0))
    return out
