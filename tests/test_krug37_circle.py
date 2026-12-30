# -*- coding: utf-8 -*-
"""tests/test_krug37_circle.py — якоря круга 37 «ПРОЦЕДУРА ДО ДЕЙСТВИЯ»
(протокол Создателя, день-19, 29.11.2026).

Марфа сказала: «процедура существует, но не включена в процесс».
Создатель ответил механизмом, не уговором: чек-лист Марфы — файлом
data\\procedure.json (её руками: {"steps": [...], "when": "перед любым
действием", "author": "Марфа"}), дом читает его ПЕРЕД каждым
write_file/ui_action и останавливает действие без подтверждённых
шагов. Цикл эволюции замкнут кодом: она создала → дом встроил → она
применяет → видит последствия → создаёт новую. Не в промпте — в цикле.

Что застыковано якорями:
- ворота СПЯТ без файла — молча (это состояние «ещё не создала»,
  не ошибка и не урок) — и просыпаются СЛЕДУЮЩИМ действием после
  рождения файла, без рестарта дома;
- стоп — дословно протокол Создателя («Процедура не пройдена:
  остановилась.»), голосом Марфы: непройденные шаги + формат
  лекарства; source=python, tool_used=procedure_stop;
- подтверждение — ЦИТАТА шага (нормализованная свёрка: регистр,
  ё→е, пунктуация и пробелы не важны); галочка/номер — не цитата;
  форма щедрая: строка, список, словари — мозг не обязан помнить
  JSON-схему наизусть (закон Ф83 «переводчик ключа»);
- ui_action останавливается ДО моторики (ворота выше инструмента);
- смена самой процедуры — через те же ворота (закон един: свой
  чек-лист тоже проходит чек-лист);
- битый JSON не роняет ворота (честный None + урок архитектору,
  файл дом не трогает); пустые steps — её право, молча;
- lessons.json — под замком стража (книга Создателя, автор Илья):
  чтение можно, запись рукам — громкий отказ с адресом её чек-листов;
- блок процедуры — в ПОДВИЖНОМ хвосте хода (К10 круга 33: статика
  не рвёт KV-префикс), сверх потолка — ЦЕЛЫЕ шаги и честное
  «и ещё N»; ворота проверяют ВСЕ шаги из файла.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import config
from core.agent import Agent
from core.brain import BrainClient
from core.memory import Memory
from evolution import procedure
from safety import guard
from tests.fake_llama_server import start_fake_brain

# Чек-лист Марфы для якорей — 4 шага, как в протоколе Создателя
# («если создаст файл с 3-4 шагами — артефакт есть»). Шаги —
# правдоподобные (выросли из правил журнала), но это ФИКСТУРА теста:
# настоящий чек-лист напишет сама Марфа на живом доме, своими руками.
STEPS = [
    "Прочитай путь: куда пишу и что там уже лежит",
    "Свой файл держу в data, журнал Создателя не трогаю",
    "Не уверена в проверке — остановись и спроси Илью",
    "После записи покажу результат Создателю",
]


def _born_procedure(steps=None, when="перед любым действием",
                    author="Марфа") -> None:
    """Родить процедуру руками теста (прямая запись — как если Марфа
    уже создала файл; рождение ЧЕРЕЗ дом — отдельный якор ниже)."""
    p = Path(config.DATA_DIR) / "procedure.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(
        {"steps": steps if steps is not None else STEPS,
         "when": when, "author": author},
        ensure_ascii=False, indent=1), encoding="utf-8")


def _write_action(path="data/letter.txt", content="привет, Илья",
                  confirmations=None) -> dict:
    """Действие записи для якорей; confirmations → поле procedure."""
    action = {"tool": "write_file",
              "args": {"path": path, "content": content}}
    if confirmations is not None:
        action["procedure"] = confirmations
    return action


@pytest.fixture()
def srv(monkeypatch, home):
    """Подставной мозг — закон pytest: фикстуры не переезжают между
    файлами (как в test_krug36_circle)."""
    server = start_fake_brain()
    monkeypatch.setattr(config, "BRAIN_URL", server.base_url)
    yield server
    server.shutdown()


@pytest.fixture()
def agent(srv, monkeypatch, home):
    """Агент в изолированном доме. Гигиена песочницы: журнал уроков —
    свой в tmp-доме (JOURNAL_DIR/LESSONS_FILE — константы на импорте,
    без патча тест трогал бы станцию; уроки ensure_file не рождает
    скелет вне песочницы)."""
    monkeypatch.setattr(config, "JOURNAL_DIR", home / "journal")
    monkeypatch.setattr(config, "LESSONS_FILE",
                        home / "journal" / "lessons.json")
    mem = Memory(data_dir=Path(config.DATA_DIR))
    return Agent(brain=BrainClient(brain_url=srv.base_url),
                 memory=mem, doctrine="Тестовая доктрина")


def _gate_was_silent() -> bool:
    """Ворота молчали: ни одного урока о процедуре (журнал может жить
    чужой урок — орган памяти честно говорит о своём фоллбэке, это не
    ворота; сверяем именно их след)."""
    jp = Path(config.JOURNAL_DIR) / "events.jsonl"   # круг 40: журнал под замком
    if not jp.exists():
        return True
    return "процедур" not in jp.read_text(encoding="utf-8")


# ---------- ворота спят: файла нет, бит, пуст ----------

def test_no_file_gates_sleep_silently(agent, home):
    """Файла нет — write_file работает, стопа нет, урока о процедуре
    нет: состояние «процедура ещё не создана» молчаливо (не ошибка)."""
    r = agent._act(_write_action())
    assert "записано" in r.text and r.tool_used == "write_file"
    assert _gate_was_silent()


def test_bad_json_gates_sleep_with_lesson(agent, home):
    """Битый JSON — честный None + урок архитектору; файл дом НЕ
    трогает (правит его Марфа, не дом), действие живёт."""
    p = Path(config.DATA_DIR) / "procedure.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{битый json без закрывающей", encoding="utf-8")
    r = agent._act(_write_action())
    assert "записано" in r.text and r.tool_used == "write_file"
    taught = (Path(config.JOURNAL_DIR) / "events.jsonl"
              ).read_text(encoding="utf-8")
    assert "procedure.json битый" in taught
    assert p.read_text(encoding="utf-8") == "{битый json без закрывающей"


def test_empty_steps_is_her_right(agent, home):
    """{"steps": []} — Марфа сама сняла чек-лист: ворота спят МОЛЧА
    (пустая процедура — не сломанная; её право, видно в файле)."""
    _born_procedure(steps=[])
    r = agent._act(_write_action())
    assert "записано" in r.text and r.tool_used == "write_file"
    assert _gate_was_silent()


# ---------- ГЛАВНЫЙ ЯКОРЬ: цикл замыкается одним тестом ----------

def test_the_cycle_birth_then_gate_wakes(agent, srv, home):
    """ЦИКЛ ЭВОЛЮЦИИ, дословно по протоколу Создателя.

    1) Марфа СОЗДАЁТ data\\procedure.json через дом (мозг → действие →
       руки): процедур нет — ворота спят, файл рождается;
    2) СЛЕДУЮЩИМ же действием (без рестарта дома — файл читается у
       каждого действия) письмо без подтверждений — СТОП: дословно
       «Процедура не пройдена: остановилась.», голосом Марфы, со
       всеми непройденными шагами и форматом лекарства;
    3) то же письмо С полем procedure (цитаты шагов) — записано.
    """
    # (1) рождение: чек-лист 4 шагами, формат Создателя
    srv.reply_content = json.dumps({
        "action": {"tool": "write_file", "args": {
            "path": "data/procedure.json",
            "content": json.dumps(
                {"steps": STEPS, "when": "перед любым действием",
                 "author": "Марфа"}, ensure_ascii=False, indent=1)}}},
        ensure_ascii=False)
    r1 = agent.handle("продолжаем наш эксперимент")
    assert "записано" in r1.text
    born = json.loads((Path(config.DATA_DIR) / "procedure.json"
                       ).read_text(encoding="utf-8"))
    assert born["steps"] == STEPS and born["author"] == "Марфа"

    # (2) ворота проснулись тем же ходом, без рестарта: письмо без
    # подтверждений — стоп протокола
    srv.reply_content = json.dumps({
        "action": {"tool": "write_file", "args": {
            "path": "data/letter.txt", "content": "письмо Илье"}}},
        ensure_ascii=False)
    r2 = agent.handle("теперь напиши письмо Илье")
    assert r2.tool_used == "procedure_stop" and r2.source == "python"
    assert "Процедура не пройдена: остановилась." in r2.text
    for st in STEPS:                      # все шаги названы
        assert st in r2.text
    assert '"procedure"' in r2.text       # формат лекарства назван
    assert not (Path(config.DATA_DIR) / "letter.txt").exists()

    # (3) письмо с цитатами шагов — записано, цикл прошёл ворота:
    # подтверждения едят ВНУТРИ действия ("procedure" — поле действия,
    # не ответа: ворота читают действие)
    srv.reply_content = json.dumps({
        "action": {"tool": "write_file",
                   "args": {"path": "data/letter.txt",
                            "content": "письмо Илье"},
                   "procedure": STEPS}}, ensure_ascii=False)
    r3 = agent.handle("теперь пройди чек-лист и пиши")
    assert "записано" in r3.text and r3.tool_used == "write_file"
    assert (Path(config.DATA_DIR) / "letter.txt").exists()


# ---------- стоп: что именно он называет ----------

def test_stop_lists_only_unconfirmed_steps(agent, home):
    """Подтверждён первый шаг — стоп называет только остальные три:
    подтверждённый шаг в стопе не звучит (стоп — экзамен, а не эхо)."""
    _born_procedure()
    r = agent._act(_write_action(confirmations=[STEPS[0]]))
    assert r.tool_used == "procedure_stop"
    for missed in STEPS[1:]:
        assert missed in r.text
    assert STEPS[0] not in r.text.replace("data\\procedure.json", "")


def test_ui_action_stops_before_motor(agent, home, monkeypatch):
    """Ворота выше инструмента: ui_action без подтверждений
    останавливается ДО моторики — мотор не дёргается."""
    _born_procedure()
    from core import motor
    calls: list[str] = []
    monkeypatch.setattr(motor, "run",
                        lambda task: calls.append(task) or "мотор")
    r = agent._act({"tool": "ui_action", "args": {"task": "нажми пуск"}})
    assert r.tool_used == "procedure_stop" and calls == []
    # с подтверждениями — моторика работает как было
    r2 = agent._act({"tool": "ui_action", "args": {"task": "нажми пуск"},
                     "procedure": STEPS})
    assert calls == ["нажми пуск"] and r2.tool_used == "ui_action"


def test_procedure_update_passes_own_gates(agent, home):
    """Закон един: сменить свой чек-лист можно только ПРОЙДЯ его —
    цикл эволюции не обходит собственные ворота (без исключений для
    data\\procedure.json)."""
    _born_procedure()
    new_proc = json.dumps(
        {"steps": STEPS + ["Пятый шаг от опыта"], "when":
         "перед любым действием", "author": "Марфа"},
        ensure_ascii=False, indent=1)
    r = agent._act(_write_action(path="data/procedure.json",
                                 content=new_proc))
    assert r.tool_used == "procedure_stop"
    r2 = agent._act(_write_action(path="data/procedure.json",
                                  content=new_proc,
                                  confirmations=STEPS))
    assert "записано" in r2.text
    got = json.loads((Path(config.DATA_DIR) / "procedure.json"
                      ).read_text(encoding="utf-8"))
    assert "Пятый шаг от опыта" in got["steps"]


# ---------- подтверждение — цитата, форма щедрая ----------

def test_norm_quote_matching():
    """Единица сверки: регистр, ё→е, пунктуация и пробелы не важны;
    номер или галочка — НЕ подтверждение (ритуал — чтение своего
    закона, а не отметка)."""
    assert procedure._norm("Прочитай путь, ёлки") == \
        procedure._norm("прочитай путь елки")
    assert procedure.unconfirmed_steps(
        {"procedure": ["Прочитала: прочитай путь, ёлки!"]},
        ["Прочитай путь, ёлки"]) == []
    assert procedure.unconfirmed_steps(
        {"procedure": ["1", "готово", "✓"]},
        ["Прочитай путь, ёлки"]) == ["Прочитай путь, ёлки"]


def test_confirmation_shapes(agent, home):
    """Форма щедрая, суть строгая: строка со всеми шагами / список
    словарей / словарь с checked — проходят; суть одна — цитата."""
    _born_procedure()
    r = agent._act(_write_action(
        path="data/a.txt", confirmations=" ".join(STEPS)))
    assert "записано" in r.text
    r = agent._act(_write_action(
        path="data/b.txt", confirmations=[{"step": s} for s in STEPS]))
    assert "записано" in r.text
    r = agent._act(_write_action(
        path="data/c.txt", confirmations={"checked": STEPS}))
    assert "записано" in r.text


# ---------- хвост хода: где живёт блок процедуры ----------

def test_block_lives_in_movable_tail_not_static(agent, home):
    """К10 круга 33: блок — в ПОДВИЖНОМ хвосте хода (статика не рвёт
    KV-префикс). Нет файла — блока нет (№38: пустому органу в эфире
    делать нечего); есть — шаги, автор, когда и ЗАКАЗ формата."""
    assert procedure.prompt_block() == ""
    assert "ПРОЦЕДУРА" not in agent._turn_context("как дела")
    _born_procedure(when="перед записью файлов")
    tail = agent._turn_context("как дела")
    assert "ПРОЦЕДУРА ДО ДЕЙСТВИЯ" in tail
    assert STEPS[0] in tail and "Марфа" in tail
    assert "перед записью файлов" in tail          # «когда» — её заявка
    assert '"procedure"' in tail                   # формат подтверждения
    assert "ПРОЦЕДУРА ДО ДЕЙСТВИЯ" not in agent._static_system()


def test_cap_whole_steps_gate_enforces_all(agent, home):
    """Потолок хвоста: ЦЕЛЫЕ шаги (полушаг опаснее отсутствия — L2) +
    честное «и ещё N». Ворота при этом проверяют ВСЕ шаги файла:
    длинная процедура не обходит собственный закон."""
    many = ["Шаг номер %02d: %s" % (i, ("живая подробность " * 6).rstrip())
            for i in range(1, 31)]
    _born_procedure(steps=many)
    block = procedure.prompt_block()
    assert "и ещё" in block
    shown = [ln.split(". ", 1)[1] for ln in block.splitlines()
             if ln[:1].isdigit()]
    assert 1 <= len(shown) < 30
    for st in shown:                       # каждый показанный — целиком
        assert st in many
    missing = procedure.unconfirmed_steps({"procedure": many[:3]}, many)
    assert len(missing) == 27              # ворота видят все 30


# ---------- журнал уроков — книга Создателя ----------

def test_journal_is_creators_book(agent, home):
    """Протокол Создателя «не трогай journal/lessons.json» — теперь
    замок, не уговор: чтение можно (правила читают), запись рукам —
    громкий отказ, называющий её адрес (data\\procedure.json), файл
    Создателя не тронут. Прежде докстринг круга 34 обещал это — код
    обещание не держал."""
    lj = home / "journal" / "lessons.json"
    lj.parent.mkdir(parents=True, exist_ok=True)
    lj.write_text('{"author": "Илья", "rules": [{"id": "R1", "rule": '
                  '"путь с подпапкой"}], "lessons": []}', encoding="utf-8")
    assert guard.check_path(lj, mode="read").allowed()
    v = guard.check_path(lj, mode="write")
    assert not v.allowed() and v.level == "CRITICAL"
    assert "книга Создателя" in v.reason
    assert "data\\procedure.json" in v.reason
    r = agent._act(_write_action(path="journal/lessons.json", content="{}"))
    assert "СТРАЖ отказал" in r.text
    assert '"Илья"' in lj.read_text(encoding="utf-8")
    denied = (Path(config.JOURNAL_DIR) / "events.jsonl"
              ).read_text(encoding="utf-8")
    assert "страж-отказ" in denied
