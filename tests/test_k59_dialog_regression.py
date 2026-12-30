# -*- coding: utf-8 -*-
"""КРУГ 59: «разговор одного сообщения» закрыт и заякорен тестами."""
from core.agent import Agent, Reply


def test_diaryday_does_not_hijack_last_thought():
    r = Agent()._fast("что было последним, о чём ты думала перед перезапуском?")
    assert r is None, "рефлекс перехватил: %r" % str(getattr(r, "text", r))[:120]


def test_diaryday_still_answers_explicit_date():
    r = Agent()._fast("что было вчера")
    assert r is not None, "diaryday потерял явную дату — перегнул в другую сторону"
    assert getattr(r, "source", "") == "python", getattr(r, "source", r)


def test_repeat_guard_skips_fallback(monkeypatch):
    import web.app as app
    seen = []
    monkeypatch.setattr(app, "check_repeat",
                        lambda *a, **k: seen.append(1) or {"is_repeat": False})
    app._complete_turn("k59-fb", "привет",
                       Reply("мозг недоступен: тьма", "fallback", ""), 0.1)
    assert seen == [], "fallback прошёл в repeat_guard"


def test_history_filter_strips_reflex_stubs(monkeypatch):
    import web.app as app
    sess = "k59-filter"
    for t_ in ("не разобрала дату «Х»", "патч №17 НЕ ПРИМЕНЁН: старт красный",
               "СТРАЖ не пустил: путь", "живой ответ"):
        app.DIALOGS.append(sess, "assistant", t_)
    seen = {}
    monkeypatch.setattr(app, "check_repeat",
                        lambda *a, **k: seen.update(history=list(a[-1]))
                        or {"is_repeat": False})
    app._complete_turn(sess, "привет", Reply("ответ", "brain", ""), 0.1)
    assert seen.get("history") == ["живой ответ"], seen.get("history")


def test_narrates_intent_detected():
    """«Пойду смотреть логи» с пустым action — обещание, не дело:
    детектор ловит будущее намерение, прошедшее/обычный ответ — мимо."""
    from core.agent import _narrates_intent
    assert _narrates_intent(
        "Сейчас пойду смотреть логи за последний час — brain_log и web_panel.")
    assert _narrates_intent("Хорошо, сейчас проверю по органам дома.")
    assert _narrates_intent("Давай гляну, что там в логах.")
    assert _narrates_intent("Начинаю с чтения структуры слуха. Иду смотреть файлы.")
    assert not _narrates_intent("Я посмотрела логи: за час 12 ходов, пустых нет.")
    assert not _narrates_intent("Привет! Я Марфа.")
    assert not _narrates_intent("Как дела?")


def test_narrated_intent_gets_continuation():
    """«Пойду смотреть логи» с пустым action не финал: укол заставляет
    мозг продолжить ход и вернуться с результатом (нет «не вернулась»)."""
    calls = []

    class _Brain:
        last_usage = None
        last_raw = ""

        def ask_json(self, text, **kw):
            calls.append(text)
            if len(calls) == 1:
                return {"answer": "Сейчас пойду смотреть логи за последний час.",
                        "action": None}
            return {"answer": "Готово: в brain_log за час 12 ходов, пустых нет.",
                    "action": None}

    a = Agent(brain=_Brain(), memory=None, doctrine="")
    r = a.handle("что было последним, о чём ты думала перед перезапуском?")
    assert len(calls) == 2, "не было продолжения после обещания: %d" % len(calls)
    assert "Готово" in r.text, r.text
    assert "пойду смотреть" not in r.text
    assert "ЗАКОН ДОДЕЛКИ" in calls[1], "укол не доехал до мозга"


def test_posmotri_logov_not_screen_glance(monkeypatch):
    """«посмотри логи/журнал» — не взгляд на экран (объект не экранный):
    маршрутизация в мозг, а голый «посмотри»/«что на экране» — глаза."""
    import core.eyes as eyes
    monkeypatch.setattr(eyes, "describe_text", lambda *a, **k: "экран")
    a = Agent()
    assert a._fast("посмотри свои логи за последний час") is None
    assert a._fast("посмотри журнал ошибок") is None
    r = a._fast("посмотри")
    assert r is not None and r.tool_used == "eyes"
    assert a._fast("что на экране").tool_used == "eyes"


def test_do_command_runs_step_chain(monkeypatch):
    """Закон доделки: одна команда «сделать» — цепочка шагов за один ход:
    мозг видит результат шага в уколе и продолжает, итог несёт все шаги."""
    calls = []

    class _Brain:
        last_usage = None
        last_raw = ""

        def ask_json(self, text, **kw):
            calls.append(text)
            n = len(calls)
            if n == 1:
                return {"answer": "Начинаю с чтения слуха.",
                        "action": {"tool": "read_file",
                                   "args": {"path": "core/ears.py"}}}
            if n == 2:
                return {"answer": "",
                        "action": {"tool": "create_module",
                                   "args": {"path": "core/voice_id.py",
                                            "requirement": "ECAPA-отпечаток"}}}
            return {"answer": "Готово: модуль создан и проверен.",
                    "action": None}

    a = Agent(brain=_Brain(), memory=None, doctrine="")
    acted = []
    monkeypatch.setattr(
        a, "_act",
        lambda act: acted.append(act)
        or Reply("результат шага: ok", "python", act.get("tool")))
    r = a.handle("сделать voice_id от начала до конца")
    assert len(acted) == 2, "цепочка не пошла: шагов %d" % len(acted)
    assert len(calls) == 3, "мозг не продолжил после шага: %d" % len(calls)
    assert "шаг 1/4 сделан" in calls[1], "результат шага 1 не доехал до мозга"
    assert "шаг 2/4 сделан" in calls[2], "результат шага 2 не доехал до мозга"
    assert "шаг 1" in r.text and "шаг 2" in r.text and "Готово" in r.text


def test_do_command_auto_applies_patch(monkeypatch):
    """Круг 74: команда «сделать» после code_patch сама внедряет патч
    (self_apply) в том же ходе — не кончается обещанием «применяю сама»."""
    import core.repair as repair
    applied = []
    monkeypatch.setattr(repair, "self_apply",
                        lambda n: applied.append(n) or "патч №%d внедрён" % n)

    calls = []

    class _Brain:
        last_usage = None
        last_raw = ""

        def ask_json(self, text, **kw):
            calls.append(text)
            if len(calls) == 1:
                return {"answer": "",
                        "action": {"tool": "code_patch",
                                   "args": {"path": "core/customtools/x74.py",
                                            "requirement": "функция hello"}}}
            return {"answer": "Готово: модуль внедрён и проверен.",
                    "action": None}

    a = Agent(brain=_Brain(), memory=None, doctrine="")
    monkeypatch.setattr(
        a, "_act",
        lambda act: Reply("патч №999 ГОТОВ: core/customtools/x74.py",
                          "brain", "code_patch"))
    r = a.handle("сделать модуль x74 от начала до конца")
    assert applied == [999], "авто-внедрение не сработало: %s" % applied
    assert "[внедрено в ходе]" in r.text and "внедрён" in r.text


def test_create_module_fastpath_auto_applies(monkeypatch):
    """Круг 74: быстрый путь «создай модуль <файл>: <ТЗ>» тоже внедряет
    патч в том же ходе, а не оставляет его в песочнице обещанием."""
    import core.repair as repair
    applied = []
    monkeypatch.setattr(repair, "create_module",
                        lambda p, r: "патч №998 ГОТОВ: %s" % p)
    monkeypatch.setattr(repair, "self_apply",
                        lambda n: applied.append(n) or "патч №%d внедрён" % n)
    a = Agent()
    r = a.handle("создай модуль core/customtools/y74.py: функция hello")
    assert applied == [998], "быстрый путь не внедрил: %s" % applied
    assert "[внедрено в ходе]" in r.text


def test_path_anchor_corrects_mistarget(monkeypatch):
    """Круг 74 (1-live): команда называет файл — code_patch целится в него,
    даже если мозг промахнулся и указал соседний путь."""
    import core.repair as repair
    seen = []
    monkeypatch.setattr(repair, "self_apply", lambda n: "внедрён")

    class _Brain:
        last_usage = None
        last_raw = ""

        def ask_json(self, text, **kw):
            return {"answer": "Готово.",
                    "action": {"tool": "code_patch",
                               "args": {"path": "core/emotion.py",
                                        "requirement": "отчёт"}}}

    a = Agent(brain=_Brain(), memory=None, doctrine="")
    monkeypatch.setattr(
        a, "_act",
        lambda act: seen.append(act) or Reply("патч №997 ГОТОВ", "brain",
                                              "code_patch"))
    a.handle("сделать модуль core/customtools/z74.py: функция report")
    assert seen and seen[0]["args"]["path"] == "core/customtools/z74.py", \
        "якорь пути не поправил промах: %s" % seen


def test_read_loop_guard_nudges_once(monkeypatch):
    """Круг 74 (1-live): повторный идентичный read_file — укол «не
    перечитывай», а не бесконечное чтение."""
    calls = []

    class _Brain:
        last_usage = None
        last_raw = ""

        def ask_json(self, text, **kw):
            calls.append(text)
            if len(calls) <= 2:
                return {"answer": "",
                        "action": {"tool": "read_file",
                                   "args": {"path": "core/voice_id.py"}}}
            return {"answer": "Двигаюсь дальше: создаю тест.", "action": None}

    a = Agent(brain=_Brain(), memory=None, doctrine="")
    monkeypatch.setattr(a, "_act",
                        lambda act: Reply("содержимое файла", "brain",
                                          "read_file"))
    r = a.handle("сделать voice_id до конца")
    assert any("не перечитывай" in c for c in calls), "укол не доехал"
    assert "Двигаюсь дальше" in r.text


def test_question_stays_single_step(monkeypatch):
    """Вопрос (не команда) остаётся одношаговым: первое действие — финал."""
    calls = []

    class _Brain:
        last_usage = None
        last_raw = ""

        def ask_json(self, text, **kw):
            calls.append(text)
            return {"answer": "", "action": {"tool": "read_file",
                                            "args": {"path": "logs/brain_log.jsonl"}}}

    a = Agent(brain=_Brain(), memory=None, doctrine="")
    acted = []
    monkeypatch.setattr(
        a, "_act",
        lambda act: acted.append(act)
        or Reply("результат шага: ok", "python", act.get("tool")))
    r = a.handle("что было последним, о чём ты думала перед перезапуском?")
    assert len(acted) == 1 and len(calls) == 1, "вопрос ушёл в цепочку шагов"
    assert "результат шага" in r.text
