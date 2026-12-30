# -*- coding: utf-8 -*-
r"""core/chorus.py — Ф188–Ф192 «ХОР» (круг 46 «ПРИСТРОЙКА»): консилиум
органов — голоса дома одной сводкой.

ДОКТРИНА ОРГАНА. В доме сто органов, но Создатель разговаривает с
одной Марфой. Когда он спрашивает «что говорит память?» или «мнение
дома о моей неделе» — прежде отвечал мозг-фантазёр: выдумывал от лица
органов, которых не читал. ХОР — комната, где органы говорят САЗМИ:
каждый голос — ТОЛЬКО из своих живых данных (память вспоминает,
глаза/уши/горло докладывают статус, дневник называет факты дня), и
каждый честно молчит, когда его данных нет.

ЗАКОН ХОРА: голос органа — из его ЖИВОГО органа, не из воображения
мозга. Орган без данных — честное «не знаю» своего рода. Консилиум
не сочиняет вывод: он собирает голоса, вывод делает Создатель.

ЗАКОН ГЛАВНОГО: «кто в доме главный по <теме>» отвечает маршрутизатор
дома (группы команд), а не догадка: главный по теме — тот орган, чьи
команды живут в родственной группе каталога.

Честность: ни одного органа живого — консилиум говорит об этом
прямо, с путём лечения («скажи что-нибудь — будет чему расти»).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from core import config


# ---------------------------------------------------------------
# голоса органов: каждый — из своих живых данных
# ---------------------------------------------------------------

def _read_status(path: Path) -> dict:
    """Живой статус службы: битый/отсутствующий файл — пустой словарь."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _age_line(ts) -> str:
    """Возраст статуса человеческими словами (закон lifeclock — коротко)."""
    try:
        seen = float(ts)
    except (TypeError, ValueError):
        return "сердце статуса молчит"
    gap = time.time() - seen
    if gap < 120:
        return "сердце бьётся только что"
    if gap < 7200:
        return "сердце билось %d мин назад" % (gap // 60)
    if gap < 172800:
        return "сердце билось %.1f ч назад" % (gap / 3600)
    return "сердце билось %d дн назад" % (gap // 86400)


def _voice_memory(topic: str) -> str:
    """Голос памяти: живые воспоминания по теме — или честная пустота."""
    try:
        from core.memory import Memory
        found = Memory().recall(topic, top_k=3) if topic else []
    except Exception:
        found = []
    found = [r for r in (found or [])
             if isinstance(r, dict) and r.get("text")]
    if not found:
        return ("память: по теме «%s» воспоминаний нет — скажи или "
                "запомни, и голос появится" % (topic or "—"))
    lines = ["память вспоминает:"]
    for r in found[:3]:
        text = str(r["text"]).strip().replace("\n", " ")
        if len(text) > 90:
            text = text[:90].rsplit(" ", 1)[0] + "…"
        lines.append("  · «%s»" % text)
    return "\n".join(lines)


def _voice_eyes() -> str:
    try:
        from core import eyes
        alive = eyes.health_cached()
    except Exception:
        alive = False
    return ("глаза: сервер зрения жив, смотрю по зову"
            if alive else
            "глаза: сервер зрения спит — «проверь камеру» расскажет подробнее")


def _voice_ears() -> str:
    rec = _read_status(getattr(config, "EARS_STATUS_FILE", ""))
    if not rec:
        return "уши: статус молчит — служба не поднималась или спит"
    state = str(rec.get("state") or rec.get("status") or "").strip()
    note = ("уши: сторож имени %s (%s)"
            % (state or "жив", _age_line(rec.get("ts") or rec.get("seen"))))
    err = str(rec.get("error") or "").strip()
    return note + (": %s" % err[:80] if err else "")


def _voice_throat() -> str:
    rec = _read_status(getattr(config, "THROAT_STATUS_FILE", ""))
    if not rec:
        return ("горло: статус молчит — «проверь голос» проверит "
                "живым прогоном")
    state = str(rec.get("state") or "").strip().lower()
    if state in ("ok", "alive", "жив", "живо"):
        return "горло: слуга silero жив, могу говорить"
    return ("горло: слуга %s (%s) — «разбуди горло» поднимет"
            % (state or "спит", _age_line(rec.get("ts") or rec.get("seen"))))


def _voice_diary() -> str:
    try:
        import datetime as dt
        from core.diary import Diary
        facts = Diary().collect_facts(dt.date.today())
        n = sum(1 for v in facts.values() if v)
    except Exception:
        n = 0
    if not n:
        return ("дневник: фактов дня пока нет — «подведи день» запишет "
                "первое")
    return "дневник: %d живых факта(ов) дня уже собрано" % n


def _voices(topic: str) -> list[tuple[str, str]]:
    """Все голоса по теме: (имя органа, честная строка). Броня на каждом —
    упавший орган молчит своей строкой, но не ронит хор."""
    out: list[tuple[str, str]] = []
    try:
        out.append(("ПАМЯТЬ", _voice_memory(topic)))
    except Exception:
        pass
    try:
        out.append(("ГЛАЗА", _voice_eyes()))
    except Exception:
        pass
    try:
        out.append(("УШИ", _voice_ears()))
    except Exception:
        pass
    try:
        out.append(("ГОРЛО", _voice_throat()))
    except Exception:
        pass
    try:
        out.append(("ДНЕВНИК", _voice_diary()))
    except Exception:
        pass
    return out


# ---------------------------------------------------------------
# renders — голоса Создателю
# ---------------------------------------------------------------

def render_organ(organ: str, topic: str) -> str:
    """Ф188 «что говорит <орган> (о X)»: ОДИН голос — из своих живых
    данных; орган по корню слова (памят/глаз/уш/горл/дневник), чужое
    имя — честно не домысливаем, зовём консилиум."""
    root = str(organ or "").strip().lower()
    topic = (topic or "").strip()
    if root.startswith("памят"):
        return "ПАМЯТЬ. " + _voice_memory(topic)
    if root.startswith("глаз"):
        return "ГЛАЗА. " + _voice_eyes()
    if root.startswith("уш"):
        return "УШИ. " + _voice_ears()
    if root.startswith("горл"):
        return "ГОРЛО. " + _voice_throat()
    if root.startswith("дневник"):
        return "ДНЕВНИК. " + _voice_diary()
    return ("органа «%s» в хоре нет; есть: память, глаза, уши, горло, "
            "дневник — или спроси «консилиум» целиком" % (organ or "—"))


def render_consilium(topic: str) -> str:
    """Ф189 «консилиум <тема>»: каждый орган — своей строкой, из своих
    данных. Вывод — за Создателем: хор не решает, хор поёт."""
    topic = (topic or "").strip()
    voices = _voices(topic)
    if not voices:
        return ("ни один орган не отозвался — дом живёт, но все службы "
                "молчат; скажи что-нибудь, и консилиум соберётся")
    head = ("КОНСИЛИУМ ДОМА" + (" — тема «%s»" % topic if topic else "")
            + " (каждый голос — только из своих живых данных):")
    return head + "\n" + "\n".join(
        "%s. %s" % (name, line) for name, line in voices)


def render_opinion(topic: str) -> str:
    """Ф192 «мнение дома о <теме>»: короткая сводка — один орган, одна
    строка; слово «мнение» не даёт права выдумывать: мнение = сумма
    голосов, пустые голоса честно пусты."""
    topic = (topic or "").strip()
    voices = _voices(topic)
    if not voices:
        return ("мнение дома собрать не из кого — органы молчат; "
                "скажи что-нибудь, будет чему расти")
    lines = ["МНЕНИЕ ДОМА о «%s» — по голосам, без выдумки:" % (topic or "—")]
    for name, line in voices:
        short = line.split("\n")[0]
        if len(short) > 110:
            short = short[:110].rsplit(" ", 1)[0] + "…"
        lines.append("· %s: %s" % (name, short))
    lines.append("(мнение = сумма голосов; вывод — за тобой)")
    return "\n".join(lines)


def render_who_owns(topic: str) -> str:
    """Ф190 «кто в доме главный по <теме>»: маршрутизатор отвечает
    именами групп команд — главный по теме тот, чьи команды в ней живут.
    Тема не знакома ни одной группе — честное «генерал не назначен»."""
    topic = (topic or "").strip()
    if not topic:
        return ("главный по чему? назови тему: «кто в доме главный по "
                "памяти» — и я назову орган")
    try:
        from core import identity
        matched, _question = identity.catalog_affinity(topic)
    except Exception:
        matched = []
    if not matched:
        return ("по теме «%s» генерал не назначен — ни одна группа "
                "команд дома не живёт рядом; спроси консилиум: «консилиум "
                "%s»" % (topic, topic))
    titles = "; ".join(matched)
    return ("по теме «%s» в доме главные группы: %s — их команды и есть "
            "руки дома в этом деле (точные имена: «что ты умеешь»)"
            % (topic, titles))


def render_voices() -> str:
    """Ф191 «голоса дома»: сколько органов отозвалось живым голосом —
    хор поимённо, молчащие честно молчат, дом не приписывает жизни."""
    voices = _voices("")
    if not voices:
        return ("дом живёт, но голосов нет — все службы молчат; "
                "«доктор» расскажет подробнее")
    lines = ["ГОЛОСА ДОМА (%d живых голосов):" % len(voices)]
    for name, line in voices:
        short = line.split("\n")[0]
        if len(short) > 100:
            short = short[:100].rsplit(" ", 1)[0] + "…"
        lines.append("· %s — %s" % (name, short))
    return "\n".join(lines)
