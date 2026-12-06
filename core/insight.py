# -*- coding: utf-8 -*-
r"""core/insight.py — Ф193–Ф197 «ДОГАДКА» (круг 46 «ПРИСТРОЙКА»):
гипотезы и связи, которых нет в данных, — но растут из них.

ДОКТРИНА ОРГАНА. Память хранит факты, ассоциации ищут соседей — а
гипотез строить некому: на «какая у тебя догадка?» отвечал мозг либо
отказом, либо выдумкой без опоры. ДОГАДКА — комната, где дом строит
гипотезы ШАБЛОНОМ из живых фактов (дневник, уроки, память): каждый
мост между фактами честно помечен «догадка», а не «факт».

ЗАКОН ПОМЕТКИ: гипотеза ВСЕГДА говорит «это догадка» — дом не
выдаёт домысел за знание. Фактов меньше двух — дом честно молчит:
мост из одного столба — не мост.

ЗАКОН ОПОРЫ: гипотеза опирается ТОЛЬКО на живые данные (записи
дневника, уроки журнала, воспоминания памяти); каждый столб моста
цитируется дословно.

Честность: данных нет — «не из чего строить догадку — скажи
что-нибудь, подведи день, и факты появятся».
"""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter
from pathlib import Path

from core import config

_WORD_RE = re.compile(r"[а-яёa-z]{4,}")
_STOP = {
    "это", "что", "как", "так", "когда", "где", "чтобы", "есть",
    "была", "было", "быть", "мне", "меня", "тебе", "тебя", "себя",
    "свои", "свой", "наш", "наши", "весь", "всё", "все", "день",
    "дня", "дней", "сегодня", "вчера", "завтра", "марфа", "илья",
    "если", "или", "ещё", "уже", "бы", "же", "ли", "за", "из",
    "него", "ней", "них", "мой", "моя", "твой", "твоя",
}


def _diary_days(limit: int = 10) -> list[tuple[str, str]]:
    """Последние дни дневника: (дата, текст) — только существующие
    файлы; дневник не ведётся — список пуст, не выдумка."""
    try:
        base = Path(config.DATA_DIR) / "diary"
        files = sorted(
            (p for p in base.glob("*.md") if p.is_file()),
            key=lambda p: p.name, reverse=True)[:limit]
        return [(p.stem, p.read_text(encoding="utf-8"))
                for p in files]
    except OSError:
        return []


def _recent_lessons(limit: int = 8) -> list[str]:
    """Свежие уроки журнала — текстом, без имён сортов."""
    try:
        from evolution import journal as _j
        out = []
        for rec in _j.recent(limit):
            text = str(rec.get("text") or "").strip()
            if text:
                out.append(text)
        return out
    except Exception:
        return []


def _memory_lines(topic: str, top_k: int = 3) -> list[str]:
    try:
        from core.memory import Memory
        found = Memory().recall(topic, top_k=top_k) if topic else []
    except Exception:
        found = []
    return [str(r["text"]).strip() for r in (found or [])
            if isinstance(r, dict) and r.get("text")]


def _top_words(days: list[tuple[str, str]], top: int = 5) -> list[tuple[str, int]]:
    """Темы дней без стоп-слов — частотами, честно."""
    counter: Counter = Counter()
    for _day, text in days:
        for w in _WORD_RE.findall(str(text or "").lower()):
            if w not in _STOP:
                counter[w] += 1
    return counter.most_common(top)


def _facts_pool() -> list[str]:
    """Столбы для мостов: короткие строки дневника и уроков."""
    pool: list[str] = []
    for _day, text in _diary_days(3):
        for line in str(text or "").splitlines():
            line = line.strip().lstrip("-•* ").strip()
            if 25 <= len(line) <= 140 and not line.startswith("#"):
                pool.append(line)
    pool.extend(l for l in _recent_lessons(6) if len(l) <= 160)
    return pool


# ---------------------------------------------------------------
# renders
# ---------------------------------------------------------------

def render_guess() -> str:
    """Ф193 «какая у тебя догадка»: мост из двух живых столбов —
    честно помечен. Один столб или ноль — дом молчит без драмы."""
    pool = _facts_pool()
    if len(pool) < 2:
        return ("не из чего строить догадку: фактов меньше двух — "
                "подведи день или скажи что-нибудь, и столбы появятся")
    a, b = pool[0], pool[1]
    a = a if len(a) <= 110 else a[:110].rsplit(" ", 1)[0] + "…"
    b = b if len(b) <= 110 else b[:110].rsplit(" ", 1)[0] + "…"
    return ("ДОГАДКА (не факт — проверь меня):\n"
            "я вижу рядом два живых факта:\n"
            "· «%s»\n· «%s»\n"
            "и предполагаю между ними связь: первое, похоже, часть "
            "причины второго — или оба дышат одним днём. Так ли это — "
            "знаешь ты: спроси меня «свяжи первое и второе», и я поищу "
            "мост в памяти." % (a, b))


def render_link(first: str, second: str) -> str:
    """Ф194 «свяжи X и Y»: память ищет опоры по обеим темам, гипотеза
    моста помечена; пустая опора — честно названа, мост не фантазия."""
    first = (first or "").strip()
    second = (second or "").strip()
    if not first or not second:
        return ("связать что с чем? назови обе темы: «свяжи работу и "
                "сон» — и я поищу мост в живых данных")
    left = _memory_lines(first, 2)
    right = _memory_lines(second, 2)
    if not left and not right:
        return ("МОСТ-ДОГАДКА между «%s» и «%s» (помечено: догадка): "
                "память молчит по обеим темам — мосту не на что встать; "
                "запомни что-нибудь про них, и я попробую снова"
                % (first, second))
    lines = ["МОСТ-ДОГАДКА между «%s» и «%s» (помечено: догадка):" % (first, second)]
    if left:
        lines.append("· опора про «%s»: «%s»"
                     % (first, left[0][:110]))
    else:
        lines.append("· опоры про «%s» в памяти нет — мост держится на "
                     "одной стороне" % first)
    if right:
        lines.append("· опора про «%s»: «%s»"
                     % (second, right[0][:110]))
    else:
        lines.append("· опоры про «%s» в памяти нет — мост держится на "
                     "одной стороне" % second)
    if left and right:
        words_a = set(_WORD_RE.findall(" ".join(left).lower())) - _STOP
        words_b = set(_WORD_RE.findall(" ".join(right).lower())) - _STOP
        shared = sorted(words_a & words_b)
        if shared:
            lines.append("· общий камень моста — слова: %s — вероятно, "
                         "темы живут рядом" % ", ".join(shared[:4]))
        else:
            lines.append("· общих слов опоры не нашли — связь, если она "
                         "есть, тоньше слов; это честное «не вижу»")
    return "\n".join(lines)


def render_delta(days: int) -> str:
    """Ф195 «что изменилось за N дней»: дельта по живым данным —
    сколько было записей/уроков тогда, сколько теперь; сравнение
    честное, без выдуманной динамики."""
    try:
        days = max(1, min(int(days), 90))
    except (TypeError, ValueError):
        days = 7
    today = dt.date.today()
    now_days = _diary_days(days)
    before = today - dt.timedelta(days=days * 2)
    try:
        base = Path(config.DATA_DIR) / "diary"
        old_files = [p for p in base.glob("*.md")
                     if (today - dt.timedelta(days=days * 2)
                         <= dt.date.fromisoformat(p.stem)
                         < today - dt.timedelta(days=days))]
    except (OSError, ValueError):
        old_files = []
    lessons_now = len(_recent_lessons(50))
    if not now_days and not old_files:
        return ("за эти дни дневник молчит — сравнивать нечего; "
                "«подведи день» начнёт историю, через неделю здесь "
                "будет первая дельта")
    lines = ["ЧТО ИЗМЕНИЛОСЬ за %d дн (живые данные, не память о них):" % days]
    lines.append("· дневников теперь: %d, раньше было: %d"
                 % (len(now_days), len(old_files)))
    lines.append("· свежих уроков журнала под руками: %d" % lessons_now)
    words = _top_words(now_days, 4)
    if words:
        lines.append("· темы последних дней: %s"
                     % ", ".join(w for w, _c in words))
    else:
        lines.append("· тем: дневники есть, но слова коротки — не "
                     "выдумываю веса")
    return "\n".join(lines)


def render_pattern() -> str:
    """Ф196 «найди закономерность»: частоты тем по дневникам и урокам —
    закономерность = слово, встретившееся чаще brethren; порог честный."""
    days = _diary_days(10)
    lessons = _recent_lessons(30)
    if not days and not lessons:
        return ("найти закономерность не в чем: ни дневников, ни "
                "уроков; дом честно не ищет закономерности в пустоте")
    counter: Counter = Counter()
    for _d, text in days:
        for w in _WORD_RE.findall(str(text or "").lower()):
            if w not in _STOP:
                counter[w] += 1
    for l in lessons:
        for w in _WORD_RE.findall(str(l or "").lower()):
            if w not in _STOP:
                counter[w] += 1
    top = [(w, c) for w, c in counter.most_common(6) if c >= 2]
    if not top:
        return ("слова ещё не повторились дважды — закономерность не "
                "созрела; подведи ещё пару дней")
    return ("ЗАКОНОМЕРНОСТЬ (частоты живых записей, не интуиция):\n"
            + "\n".join("· «%s» — %d раз(а)" % (w, c) for w, c in top)
            + "\nповторяющееся — и есть ритм дома; спроси «свяжи <слово> "
              "и <слово>», и я построю догадку")


def render_week_theme() -> str:
    """Ф197 «тема недели»: главная тема последних 7 дней дневника —
    одно слово и его свита; пустая неделя — честная."""
    today = dt.date.today()
    week = [(d, t) for d, t in _diary_days(7)
            if (today - dt.date.fromisoformat(d)).days <= 7]
    top = _top_words(week, 3)
    if not top:
        return ("неделя тихая: дневник не назвал ни одного слова дважды — "
                "тему не выдумываю; «подведи день» начнёт неделю")
    word, count = top[0]
    tail = ", ".join(w for w, _c in top[1:])
    return ("ТЕМА НЕДЕЛИ — «%s» (%d раз(а) за 7 дней)%s"
            % (word, count,
               "; рядом дышат: %s" % tail if tail else ""))
