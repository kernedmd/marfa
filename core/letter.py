# -*- coding: utf-8 -*-
r"""core/letter.py — Ф208–Ф212 «ПИСЬМО» (круг 46 «ПРИСТРОЙКА»):
капсулы времени — письма, которые дом вручает в срок.

ДОКТРИНА ОРГАНА. Дневник помнит день, память помнит факты — но у дома
нет ни письма завтрашнему Создателю, ни письма себе-будущей. ПИСЬМО —
комната капсул: «напиши письмо в завтра» собирает письмо из ЖИВЫХ
фактов дня (дневник, уроки, настроение) с пожеланием на завтра;
«письмо себе» — Марфа пишет СЕБЕ, и перечитывает рост.

ЗАКОН ФАКТОВ: письмо пишется ТОЛЬКО из живых данных дня — ни одной
выдуманной строки; фактов нет — честный отказ с путём лечения
(«подведи день — и письмо родится»).

ЗАКОН СРОКА: письмо живёт до даты вручения и не вручается раньше —
время — часть подарка; «прочитай письмо» вручает ТОЛЬКО то, чему
пора (дата пришла), остальные спят с честной датой пробуждения.

ЗАКОН ИСТОРИИ: вручённые письма не стираются (M9) — перечитываются:
«есть ли письма мне» показывает и спящие, и вручённые.

Файл — data\\letters.json.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from core import config


def _path() -> Path:
    return Path(config.DATA_DIR) / "letters.json"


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


def _day_facts(day: dt.date) -> list[str]:
    """Живые факты дня: строки дневника + свежие уроки — дословно."""
    facts: list[str] = []
    try:
        base = Path(config.DATA_DIR) / "diary"
        p = base / (day.isoformat() + ".md")
        if p.is_file():
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip().lstrip("-•* ").strip()
                if 15 <= len(line) <= 120 and not line.startswith("#"):
                    facts.append(line)
    except OSError:
        pass
    try:
        from evolution import journal as _j
        for rec in _j.recent(5):
            text = str(rec.get("text") or "").strip()
            if text and len(text) <= 130:
                facts.append("урок: %s" % text)
    except Exception:
        pass
    return facts[:5]


def _human(day_iso: str) -> str:
    try:
        return dt.date.fromisoformat(str(day_iso)[:10]).strftime("%d.%m")
    except ValueError:
        return str(day_iso)[:10]


def _compose(day: dt.date, to: str) -> str:
    """Тело письма из живых фактов — без выдумки, с датой и адресом."""
    facts = _day_facts(day)
    if not facts:
        return ""
    body = "\n".join("· %s" % f for f in facts[:4])
    if to == "self":
        return ("Письмо мне-будущей от %s:\n%s\n"
                "Если читаешь — ты уже другая. Проверь: «что ты "
                "обещала» и «чему ты учишься» — что из этого дожило?"
                % (day.strftime("%d.%m"), body))
    return ("Письмо тебе, от %s:\n%s\n"
            "Сегодня дом дышал вот так. Завтра проверь меня: я "
            "постараюсь быть полезнее, чем сегодня."
            % (day.strftime("%d.%m"), body))


def write(days_ahead: int, to: str = "creator") -> str:
    """Ф208/Ф211 «напиши письмо в завтра / через N дней» + «письмо
    себе»: капсула из фактов, дата вручения — закон срока."""
    try:
        days_ahead = max(1, min(int(days_ahead), 365))
    except (TypeError, ValueError):
        days_ahead = 1
    today = dt.date.today()
    due = today + dt.timedelta(days=days_ahead)
    body = _compose(today, to)
    if not body:
        return ("письму не из чего родиться: фактов дня нет — подведи "
                "день или скажи что-нибудь, и завтрашняя Марфа получит "
                "новости")
    items = _load()
    items.append({"to": to, "body": body[:1200],
                  "created": today.isoformat(),
                  "due": due.isoformat(), "read": False})
    if not _save(items):
        return ("не смогла запечатать письмо (файл не поддался) — "
                "скажи архитектору; текст я подержу в голове")
    who = "себе-будущей" if to == "self" else "тебе"
    when = ("%d.%d, через %d дн" % (due.day, due.month, days_ahead))
    return ("запечатала письмо %s из живых фактов дня — вручу %s "
            "(раньше не открою: время — часть подарка)"
            % (who, when))


def render_list() -> str:
    """Ф209 «есть ли письма мне»: спящие с датой пробуждения и
    вручённые — вся история, ничего не теряется."""
    items = _load()
    if not items:
        return ("писем нет — ни спящих, ни вручённых; «напиши письмо в "
                "завтра» запечатает первое")
    lines = []
    sleeping = [l for l in items if not l.get("read")]
    read = [l for l in items if l.get("read")]
    if sleeping:
        lines.append("СПЯЩИЕ ПИСЬМА (%d):" % len(sleeping))
        for i, l in enumerate(sleeping, 1):
            to = "себе" if l.get("to") == "self" else "тебе"
            lines.append("%d. письмо %s — проснётся %s"
                         % (i, to, _human(l.get("due") or "")))
    else:
        lines.append("спящих писем нет — все вручены")
    if read:
        lines.append("вручённых писем в истории: %d (не стёрты)"
                     % len(read))
    return "\n".join(lines)


def render_next_due() -> str:
    """Ф212 «когда письмо придёт»: ближайшая капсула и сколько ей
    спать — честно, без раскрытия."""
    sleeping = sorted(
        (l for l in _load() if not l.get("read")),
        key=lambda l: str(l.get("due") or ""))
    if not sleeping:
        return ("спящих писем нет — вручать нечего; «напиши письмо в "
                "завтра» запечатает капсулу")
    l = sleeping[0]
    try:
        due = dt.date.fromisoformat(str(l.get("due"))[:10])
        left = (due - dt.date.today()).days
        when = ("сегодня — «прочитай письмо» откроет" if left <= 0
                else "через %d дн (%s)" % (max(left, 0),
                                           _human(l.get("due") or "")))
    except ValueError:
        when = "дата не читается — скажи архитектору"
    return ("ближайшее письмо проснётся %s" % when)


def read_due() -> str:
    """Ф210 «прочитай письмо»: вручает ТОЛЬКО проснувшиеся капсулы
    (дата пришла); молодые спят — закон срока, не жадность."""
    items = _load()
    today = dt.date.today()
    due_now: list = []
    for l in items:
        if l.get("read"):
            continue
        try:
            if dt.date.fromisoformat(str(l.get("due"))[:10]) <= today:
                due_now.append(l)
        except ValueError:
            continue
    if not due_now:
        sleeping = [l for l in items if not l.get("read")]
        if not sleeping:
            return ("писем нет — и спящих тоже; «напиши письмо в "
                    "завтра» запечатает первое")
        return ("письму ещё рано: %d спит(ят) — «когда письмо придёт» "
                "скажет срок; время — часть подарка" % len(sleeping))
    out = []
    for l in due_now:
        l["read"] = True
        l["read_at"] = today.isoformat()
        out.append("ПИСЬМО (%s, запечатано %s):\n%s"
                   % ("мне-будущей" if l.get("to") == "self" else "тебе",
                      _human(l.get("created") or ""),
                      str(l.get("body") or "")))
    if not _save(items):
        return ("письмо открылось, но отметить вручение не смогла "
                "(файл не поддался) — скажи архитектору")
    return "\n\n".join(out)
