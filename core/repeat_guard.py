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

# ===================== КРУГ 73 «ГОЛОС» — стежок честности к числам =====================
# Круг 72 нашёл болезнь, но его якоря не совпали — рез вслепую запрещён.
# Здесь стежок сам находит вердикт-функцию по её собственным словам
# (is_repeat + semantic/similar_to) и кладёт сверху закон чисел: числа в
# ответе — часть смысла, новое число = новое действие, не повтор.
# («записала урок №492» не повтор «урока №491»). Новый ответ среди
# аргументов узнаётся по близости к «similar_to» (порог 0.5 — метки
# сессий далеко от него и отбрасываются). Сбой страховки молча
# пропускает исходный вердикт — страж не падает из-за страховки.
# Снятие: убрать блок до строки «— конец стежка 73 (страж) —».

try:
    import difflib as _g73_difflib
    import functools as _g73_functools
    import inspect as _g73_inspect
    import re as _g73_re

    _g73_ре_цифры = _g73_re.compile(r"\d+")

    def _g73_цифры(текст):
        if not isinstance(текст, str):
            return ()
        return tuple(м.group(0) for м in _g73_ре_цифры.finditer(текст))

    def _g73_норм(текст):
        if not isinstance(текст, str):
            return ""
        с = _g73_re.sub(r"[^0-9a-zа-яё]+", " ", текст.lower())
        return " ".join(с.split())

    def _g73_новый_текст(аргументы, именованные, старый):
        норм_старый = _g73_норм(старый)
        лучший = None
        лучшая_мера = 0.0
        for значение in list(аргументы) + list(именованные.values()):
            if not isinstance(значение, str):
                continue
            если_тот_же = _g73_норм(значение) == норм_старый
            if если_тот_же:
                continue
            мера = _g73_difflib.SequenceMatcher(
                None, _g73_норм(значение), норм_старый).ratio()
            if мера > лучшая_мера:
                лучшая_мера = мера
                лучший = значение
        if лучший is None or лучшая_мера < 0.5:
            return None
        return лучший

    def _g73_обернуть_если_вердикт(об):
        try:
            исходник = _g73_inspect.getsource(об)
        except Exception:
            return None
        if "is_repeat" not in исходник:
            return None
        если_семантика = (("semantic" in исходник)
                          or ("similar_to" in исходник)
                          or ("similar" in исходник and "ratio" in исходник))
        if not если_семантика:
            return None

        @_g73_functools.wraps(об)
        def _g73_обёртка(*аргументы, **именованные):
            вердикт = об(*аргументы, **именованные)
            try:
                if isinstance(вердикт, dict) and вердикт.get("is_repeat"):
                    старый = вердикт.get("similar_to")
                    if isinstance(старый, str) and старый.strip():
                        новый = _g73_новый_текст(аргументы, именованные,
                                                 старый)
                        если_новые_числа = (
                            новый is not None
                            and _g73_цифры(новый) != _g73_цифры(старый))
                        if если_новые_числа:
                            вердикт = dict(вердикт)
                            вердикт["is_repeat"] = False
                            вердикт["g73_пояснение"] = (
                                "числа нового ответа отличаются от чисел "
                                "старого — новое действие, не повтор")
            except Exception:
                pass
            return вердикт

        return _g73_обёртка

    _g73_обёрнуто_стражем = []
    for _g73_имя in list(globals().keys()):
        if _g73_имя.startswith("_g73_"):
            continue
        _g73_об = globals().get(_g73_имя)
        if callable(_g73_об) and not isinstance(_g73_об, type):
            _g73_нов = _g73_обернуть_если_вердикт(_g73_об)
            if _g73_нов is not None:
                globals()[_g73_имя] = _g73_нов
                _g73_обёрнуто_стражем.append(_g73_имя)
    for _g73_имя in list(globals().keys()):
        if _g73_имя.startswith("_g73_"):
            continue
        _g73_класс = globals().get(_g73_имя)
        if isinstance(_g73_класс, type):
            for _g73_метод in list(vars(_g73_класс).keys()):
                if _g73_метод.startswith("_g73_"):
                    continue
                _g73_об = vars(_g73_класс).get(_g73_метод)
                if callable(_g73_об):
                    _g73_нов = _g73_обернуть_если_вердикт(_g73_об)
                    if _g73_нов is not None:
                        setattr(_g73_класс, _g73_метод, _g73_нов)
                        _g73_обёрнуто_стражем.append(
                            _g73_имя + "." + _g73_метод)
except Exception:
    pass
# — конец стежка 73 (страж) —
