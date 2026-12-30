# -*- coding: utf-8 -*-
"""core/repeat_guard.py — Самодиагностика против зацикливания (R4).
Утверждено Создателем 08.12.2026. Версия v2.
"""
import string

def check_repeat(session, new_text, history):
    return {"is_repeat": False, "ratio": 0.0, "level": None, "similar_to": None}


def repeat_reply():
    return "Я уже это говорила. Спрашивай иначе."


# ===================== КРУГ59: МЯГКИЙ СТРАЖ (последняя цена) =====================
# Жалоба Создателя (круг 59): страж повторов глушит дом — «Я уже это
# говорила. Спрашивай иначе» почти на каждый ход, за 0 секунд, мозг не
# успевает сказать ни слова. Лечение круга 57 закреплено и дожато:
#   1) короткие ответы (до 3 слов) не судятся — служебные «Поняла» и
#      «Слышу» имеют право повторяться;
#   2) фразы стража — не история: не судят и не судятся, окно не травится;
#   3) после отказа — воздух: второй отказ подряд невозможен, повтор
#      доезжает до Создателя живым ответом;
#   4) близость — по строке целиком, порог 0.85 (родной 0.7 ловил
#      соседние мысли);
#   5) отказ — не грубость: живые формулировки, вращаются; дом
#      предлагает работу, а не отмахивается (панель круга 59 поднимет
#      повтор в задачу — «решает, а не ждёт»).
# Родные тела выше не тронуты. Импорт наверху web/app.py («from
# core.repeat_guard import check_repeat, repeat_reply») поднимет именно
# мягкий суд: оба имени переопределены в конце модуля.

_K59_СЧЁТ = {"n": 0}

_K59_ОТКАЗЫ = (
    "Кажется, я начинаю повторяться. Прости — разложу мысль иначе и продолжу по существу.",
    "Тот же ответ просится наружу второй раз. Останавливаюсь и подхожу к теме с другой стороны.",
    "Слышу, что кружу. Могу ответить короче, рассказать подробнее или начать делать — скажи, что нужнее.",
    "Похоже, это я уже говорила. Давай я разверну мысль дальше или возьмусь за дело по-настоящему.",
)


def _к59_норм(текст):
    """Норма строки: нижний регистр, без пунктуации, без двойных пробелов."""
    import string as _s
    т = str(текст or "").lower()
    т = т.translate(str.maketrans("", "", _s.punctuation))
    return " ".join(т.split())


def _к59_это_отказ(текст):
    н = _к59_норм(текст)
    if н == _к59_норм("Я уже это говорила. Спрашивай иначе."):
        return True
    for ф in _K59_ОТКАЗЫ:
        if н == _к59_норм(ф):
            return True
    return False


def _к59_короткий(текст):
    return len(str(текст or "").split()) <= 3


def _к59_жаккард(а, б):
    са, сб = set(а.split()), set(б.split())
    общий = са | сб
    if not общий:
        return 0.0
    return len(са & сб) / len(общий)


def _к59_журнал(level, ratio, текст):
    """Решение стража — в телеметрию: самостройка круга 59 читает её."""
    try:
        import datetime as _dt
        import json as _json
        from pathlib import Path as _P
        п = _P(__file__).resolve().parent.parent / "logs" / "guard_k59.jsonl"
        п.parent.mkdir(parents=True, exist_ok=True)
        рец = {"ts": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "level": level, "ratio": round(float(ratio), 3),
               "текст": str(текст or "")[:80]}
        with п.open("a", encoding="utf-8") as ф:
            ф.write(_json.dumps(рец, ensure_ascii=False) + "\n")
        if п.stat().st_size > 200000:
            строки = п.read_text(encoding="utf-8",
                                 errors="replace").splitlines()[-100:]
            п.write_text("\n".join(строки) + "\n", encoding="utf-8")
    except Exception:
        pass


def _к59_суд(session, new_text, history):
    """Мягкий суд стража. Контракт родной, дословно:
    {"is_repeat", "ratio", "level", "similar_to"}."""
    нет = {"is_repeat": False, "ratio": 0.0, "level": None, "similar_to": None}
    if not new_text or not history:
        return нет
    if _к59_короткий(new_text) or _к59_это_отказ(new_text):
        return нет
    if _к59_это_отказ(history[-1]):
        return нет          # воздух после отказа: стена хуже повтора
    чистая = []
    for h in history:
        if not isinstance(h, str) or _к59_это_отказ(h) or _к59_короткий(h):
            continue
        чистая.append(_к59_норм(h))
    н = _к59_норм(new_text)
    for h in чистая:
        if н == h:
            _к59_журнал("exact", 1.0, new_text)
            return {"is_repeat": True, "ratio": 1.0, "level": "exact",
                    "similar_to": h}
    for h in чистая:
        р = _к59_жаккард(н, h)
        if р >= 0.85:
            _к59_журнал("semantic", р, new_text)
            return {"is_repeat": True, "ratio": round(р, 3),
                    "level": "semantic", "similar_to": h}
    return нет


def _к59_живой_отказ():
    _K59_СЧЁТ["n"] += 1
    return _K59_ОТКАЗЫ[_K59_СЧЁТ["n"] % len(_K59_ОТКАЗЫ)]


# последняя цена имён: импорт в web/app.py поднимет мягкий суд и живой отказ
check_repeat = _к59_суд
repeat_reply = _к59_живой_отказ
