# -*- coding: utf-8 -*-
"""core/kladovaya.py — Ф218 «КЛАДОВАЯ» (круг 47): недосказанное — в файл.

Голод хвоста лечится не диетой, а кладовой (решение Создателя, круг 47).
Диета хвоста (_fit_turn_context, круг 40 №464) режет люксы с конца —
срезанное прежде ПРОПАДАЛО (урок «контекст-диета» — и всё). Теперь
срезанное кладётся в кладовую, а СЛЕДУЮЩИМ ходом дом ДОЧИТЫВАЕТ его
мозгу — блоком сразу после состояния: недосказанное не душит хвост и
не теряется, оно приезжает следующим рейсом.

Родословная: фишка №2 пристройки архитектора (круг 46 объявил флигель;
кладовая — его вторая комната после круга-46-доставки). Дом уже
наполовину так умеет — дневник пишет вечер, смысловая память помнит
суть; кладовая доезжает до недосказанного: то, что не влезло в ход,
— тоже память, просто на один рейс позже.

ЗАКОН КЛАДОВОЙ (против свалки — урок ночи 05.12: Конституция v3.1
умерла, когда хвост стал архивом):
  - суть, не черновики: хранится уже урезанное диетой, повторно не
    жирнеет (потолок записи KLADOVAYA_ENTRY_MAX_CHARS);
  - TTL KLADOVAYA_TTL_DAYS: недочитанное старше трёх дней — мусор,
    не кладь;
  - не больше KLADOVAYA_MAX_TRIES рейсов без доставки: хвост, голодный
    всегда, важнее запаса — запись выбывает с уроком;
  - потолок запаса KLADOVAYA_MAX_ENTRIES: старейшие выбывают первыми;
  - НЕТ ПЕТЛИ: блок кладовой сам в кладовую не кладётся (BLOCK_MARK) —
    если хвост голоден так, что режет и её, записи остаются
    непрочитанными до следующего рейса, а не плодятся;
  - дубликаты не складываются: тот же ключ за сутки — не запись
    (хронически голодный хвост резал бы один и тот же шрам каждый ход).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from core import config

# Сентинел блока дочтения: диета и put_cut узнают его без догадок.
BLOCK_MARK = "[КЛАДОВАЯ"

# Ключ дедупа: столько символов срезанного текста делают запись той же.
_DEDUPE_CHARS = 80
# Дубликаты глухи к доставке: сутки — окно, где повтор не записывается.
_DEDUPE_WINDOW_SEC = 24 * 3600

# Идентификаторы записей последнего рейса — кого подтверждать дочитанным.
_PENDING: set = set()


def _file() -> Path:
    return Path(config.DATA_DIR) / "kladovaya.json"


def _load() -> list:
    """Прочитать записи; нет файла или битый — пустая кладовая (не ЧП)."""
    try:
        raw = _file().read_text(encoding="utf-8")
        data = json.loads(raw)
        entries = data.get("entries", []) if isinstance(data, dict) else []
        return [e for e in entries if isinstance(e, dict) and e.get("id")]
    except Exception:
        return []


def _save(entries: list) -> bool:
    """Атомарная запись (tmp+os.replace); не вышло — False, не ЧП."""
    try:
        _file().parent.mkdir(parents=True, exist_ok=True)
        tmp = _file().with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"v": 1, "entries": entries},
                       ensure_ascii=False, indent=1),
            encoding="utf-8")
        os.replace(tmp, _file())
        return True
    except Exception:
        return False


def _lesson(text: str) -> None:
    """Урок той же дверью, что и агент (Ф96) — никогда не рвёт ход."""
    try:
        from evolution.journal import log_lesson
        log_lesson("кладовая", text)
    except Exception:
        pass


def _cleanup(entries: list) -> list:
    """Закон кладовой: TTL, потолок запаса, рейсы без доставки."""
    now = time.time()
    ttl = int(config.KLADOVAYA_TTL_DAYS) * 86400
    kept, evicted = [], []
    for e in entries:
        try:
            ts = float(e.get("ts", 0))
        except (TypeError, ValueError):
            ts = 0.0
        if not e.get("read") and now - ts > ttl:
            evicted.append("старше %d дней: %s"
                           % (config.KLADOVAYA_TTL_DAYS,
                              str(e.get("head", ""))[:50]))
            continue
        if (not e.get("read")
                and int(e.get("tries", 0)) > int(config.KLADOVAYA_MAX_TRIES)):
            evicted.append("%d рейсов без доставки: %s"
                           % (int(e.get("tries", 0)),
                              str(e.get("head", ""))[:50]))
            continue
        kept.append(e)
    while len(kept) > int(config.KLADOVAYA_MAX_ENTRIES):
        evicted.append("потолок запаса: %s"
                       % str(kept[0].get("head", ""))[:50])
        kept.pop(0)
    if evicted:
        _lesson("записи выбыли по закону: " + "; ".join(evicted))
    return kept


def put_cut(text: str) -> bool:
    """Положить срезанное диетой. Возвращает True, если легло.

    НЕТ ПЕТЛИ: блок самой кладовой не кладётся. Дубликаты (тот же ключ
    за сутки) не складываются. Потолок записи — сверху: диета уже
    урезала, кладовая не жирнеет.
    """
    body = (text or "").strip()
    if not body or body.startswith(BLOCK_MARK):
        return False
    if len(body) > int(config.KLADOVAYA_ENTRY_MAX_CHARS):
        body = (body[:int(config.KLADOVAYA_ENTRY_MAX_CHARS) - 1]
                + "…")
    entries = _load()
    now = time.time()
    key = body[:_DEDUPE_CHARS]
    for e in entries:
        if (not e.get("read")
                and str(e.get("key", "")) == key
                and now - float(e.get("ts", 0) or 0) < _DEDUPE_WINDOW_SEC):
            return False          # тот же срез — не запись
    head = body.splitlines()[0][:60]
    entries.append({"id": "%d-%06d" % (time.time_ns() % 10**15,
                                       len(entries) % 10**6),
                    "ts": now, "key": key, "head": head,
                    "text": body, "read": False, "tries": 0})
    return _save(_cleanup(entries))


def unread_block() -> str:
    """Блок дочтения для следующего хода — или пустота.

    Записи едут старейшими вперёд, потолок блока —
    KLADOVAYA_BLOCK_MAX_CHARS (хвост и так голоден: кладовая не смеет
    отъедать у состояния). Каждый рейс + попытка доставить; кто едет —
    запоминается для mark_read.
    """
    entries = _cleanup(_load())
    fresh = [e for e in entries if not e.get("read")]
    if not fresh:
        _PENDING.clear()
        return ""
    for e in fresh:
        e["tries"] = int(e.get("tries", 0)) + 1
    _save(entries)
    cap = int(config.KLADOVAYA_BLOCK_MAX_CHARS)
    lines, riding, used = [], [], 0
    for e in fresh:
        piece = ("- [%s] %s" % (_age(e["ts"]), str(e.get("text", "")).strip()))
        if used + len(piece) > cap and riding:
            break
        lines.append(piece)
        riding.append(e["id"])
        used += len(piece) + 1
    _PENDING.clear()
    _PENDING.update(riding)
    if not lines:
        return ""
    return (BLOCK_MARK + " ДОЧИТАЙ — в прошлый ход не влезло в контекст,\n"
            "учитывай, отвечай Создателю, не блоку]:\n" + "\n".join(lines))


def mark_read() -> None:
    """Доставлено целиком — записи прочитаны (решает агент по выживанию)."""
    if not _PENDING:
        return
    entries = _load()
    for e in entries:
        if e.get("id") in _PENDING:
            e["read"] = True
    _PENDING.clear()
    _save(entries)


def _age(ts: float) -> str:
    """Возраст записи глазами Создателя: «2 ч», «1 д», старше — днями."""
    hours = max(0, (time.time() - float(ts or 0)) / 3600)
    if hours < 1:
        return "%d мин" % max(1, int(hours * 60))
    if hours < 24:
        return "%d ч" % int(hours)
    return "%d д" % int(hours / 24)


def report() -> str:
    """«кладовая» — что лежит: непрочитанное вперёд, честная пустота."""
    entries = _cleanup(_load())
    fresh = [e for e in entries if not e.get("read")]
    done = [e for e in entries if e.get("read")]
    if not entries:
        return ("Кладовая пуста — хвост влезал в бюджет целиком, "
                "недосказанного не было (Ф218: срезанное диетой "
                "дочитываю следующим ходом).")
    lines = ["Кладовая — недосказанное, срезанное бюджетом хода "
             "(дочитываю следующим рейсом, Ф218):"]
    for e in fresh:
        lines.append("  - [%s, не дочитано] %s"
                     % (_age(e["ts"]), str(e.get("text", "")).strip()))
    for e in done:
        lines.append("  - [%s, дочитано] %s"
                     % (_age(e["ts"]), str(e.get("head", ""))))
    return "\n".join(lines)
