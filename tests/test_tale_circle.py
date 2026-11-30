# -*- coding: utf-8 -*-
r"""tests/test_tale_circle.py — ОБЕРЕГ «СКАЗКА — ЭТО ТЕКСТ» И РУССКИЙ
ЯЗЫК РАННЕРА МАСТЕРСКОЙ (день-20, живой лог 29–30.11).

Что случилось в живом доме. Создатель трижды просил «напиши сказку
про Есению, Стефанию и котёнка Тосю» — и трижды получал мусор:

1. мозг видел в манифесте мастерской sozday_instrument («создание
   текста на основе шаблона») и звал ЕГО вместо того, чтобы писать;
2. заглушка честно отвечала «что подать на вход? дай аргумент
   template» — подсказка вместо сказки;
3. ответ раннера ехал в трубу в кодировке локали (cp1251), а дом
   читал utf-8 — Создатель видел «��� …».

Когда Создатель сам сказал «ответь ТЕКСТОМ, не вызывай инструменты» —
сказка родилась за одну генерацию. Это и стало оберегом: творческая
просьба исполняется СЛОВАМИ, инструмент не зовётся вовсе; если мозг
дважды тянется к инструменту — честное признание, а не мусор.

Якоря:
- детектор творческих просьб (живые фразы из лога + не-творчество);
- «сказка → укол → текст без инструмента» через калитку handle;
- «инструмент дважды → честное признание, инструмент не выполнен»;
- «слова мозга + инструмент → слова в чат, инструмент пропущен»;
- env раннера несёт PYTHONIOENCODING=utf-8, раннер reconfigure;
- русский текст проходит настоящую трубу (subprocess) без U+FFFD —
  на больной Windows-машине этот якорь красный ДО патча, этим он
  честен.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import agent, customtools  # noqa: E402
from core.agent import Agent  # noqa: E402


class FakeMemory:
    def recall(self, *a, **kw):
        return []


# ---------------------------------------------------------------
# Детектор: живые фразы из лога 29–30.11
# ---------------------------------------------------------------

def test_creative_detector_hits_the_wound():
    assert agent._is_creative("Напиши детскую сказку на ночь про "
                              "Есению и Стефанию и котенка Тося, "
                              "сказка большая")
    assert agent._is_creative("напиши сказку про Есению, Стефанию "
                              "и котёнка Тосю")
    assert agent._is_creative("ПРидумай")
    assert agent._is_creative("Марфа, сочини колыбельную для Тоси")
    assert agent._is_creative("спой песню о доме")


def test_creative_detector_does_not_shoot_at_life():
    assert not agent._is_creative("что ты видишь в веб камере?")
    assert not agent._is_creative("запиши заметку: молоко")
    assert not agent._is_creative("расскажи, что видишь")
    assert not agent._is_creative("сколько тебе лет?")
    assert not agent._is_creative("")
    assert not agent._is_creative(None)


# ---------------------------------------------------------------
# Оберег в маршруте действия (калитка handle, мозг — шов)
# ---------------------------------------------------------------

class _TaleBrain:
    """Первая попытка — зов инструмента (как в живом логе),
    вторая — текст."""

    def __init__(self):
        self.calls = 0

    def ask_json(self, *a, **kw):
        self.calls += 1
        if self.calls == 1:
            return {"action": {"tool": "sozday_instrument",
                               "args": {"имя": "сказка",
                                        "что делает": "сказка про Тосю"}}}
        return {"answer": "Жили-были две подруги — Есения и Стефания."}


def test_tale_first_tool_then_text(home):
    b = _TaleBrain()
    a = Agent(brain=b, memory=FakeMemory(), doctrine="Тест")
    r = a.handle("напиши сказку про Есению и котёнка Тосю", history=[])
    assert b.calls == 2, "один переспрос с уколом — и текст"
    assert "Есения" in r.text
    assert "подать на вход" not in r.text


def test_tale_tool_twice_is_honest_never_executed(home, monkeypatch):
    executed = []
    monkeypatch.setattr(customtools, "call",
                        lambda name, args: executed.append(name) or "x")

    class Stubborn:
        def ask_json(self, *a, **kw):
            return {"action": {"tool": "sozday_instrument",
                               "args": {"имя": "сказка"}}}

    a = Agent(brain=Stubborn(), memory=FakeMemory(), doctrine="Тест")
    r = a.handle("сочини сказку на ночь про Тосю", history=[])
    assert executed == [], "инструмент на творческой просьбе не зовётся"
    assert "словами" in r.text
    assert "ответь текстом" in r.text


def test_tale_words_beat_tool_on_second_try(home, monkeypatch):
    executed = []
    monkeypatch.setattr(customtools, "call",
                        lambda name, args: executed.append(name) or "x")

    class Waffler:
        def __init__(self):
            self.calls = 0

        def ask_json(self, *a, **kw):
            self.calls += 1
            if self.calls == 1:
                return {"action": {"tool": "sozday_instrument", "args": {}}}
            return {"answer": "Вот сказка, готова.",
                    "action": {"tool": "sozday_instrument",
                               "args": {"имя": "сказка"}}}

    a = Agent(brain=Waffler(), memory=FakeMemory(), doctrine="Тест")
    r = a.handle("придумай историю про дом", history=[])
    assert executed == [], "слова сильнее инструмента"
    assert r.text.startswith("Вот сказка")


# ---------------------------------------------------------------
# Мастерская говорит по-русски: труба раннера utf-8
# ---------------------------------------------------------------

def test_runner_env_carries_utf8():
    env = customtools._runner_env()
    assert env.get("PYTHONIOENCODING") == "utf-8"


def test_runner_template_reconfigures_streams():
    assert 'sys.stdout.reconfigure(encoding="utf-8"' \
        in customtools._RUNNER_TEMPLATE
    assert 'sys.stderr.reconfigure(encoding="utf-8"' \
        in customtools._RUNNER_TEMPLATE


def test_russian_survives_the_real_pipe(home):
    """Живая болезнь 30.11: ребёнок печатал русский в cp1251, дом читал
    utf-8 — Создатель видел «��� …». Настоящий subprocess-вызов: русский
    текст доходит целым, без U+FFFD."""
    d = customtools.tools_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / "probe_russian.py").write_text(
        "# -*- coding: utf-8 -*-\n"
        'TOOL_NAME = "probe_russian"\n'
        'TOOL_ABOUT = "проверка трубы: возвращает русский текст"\n'
        "\n"
        "def run(args):\n"
        '    return "что подать на вход? дай аргумент template"\n',
        encoding="utf-8")
    out = customtools.call("probe_russian", {})
    assert out == "что подать на вход? дай аргумент template"
    assert "\ufffd" not in (out or "")
