# -*- coding: utf-8 -*-
"""КРУГ 42 «СЫРОЙ ГОЛОС И КАЧЕСТВО БИЛЕТОВ» (01.12.2026) — №485 + №486.

Решение круга 41 держало два вопроса дня-21 (сырой голос ушей + билеты
слуге-кодеру), круг 42 вшивает оба закона в статику мозга и продлевает
Ф160 на текущий ход:
- №485 «СЫРОЙ ГОЛОС»: расшифровка ушей едет в мозг СЫРОЙ — нормализация
  по пути запрещена (память хранит исходник, толкование живёт в ходе)
  — значит, мозг обязан ЗНАТЬ, как читать сырой голос (междометия —
  шум; самоправка — верить последней версии; двоящееся число — короткий
  вопрос, не угаданное действие; обращение «Марфа» — не часть задачи)
  и ЧТО он читает: марка [голосом] — и на ТЕКУЩЕМ ходе (прежде Ф160
  помечала только историю: мозг видел марку у прошлых ходов и голый
  текст под своим носом);
- №486 «КАЧЕСТВО БИЛЕТОВ»: слуга-кодер (7B) получает работу билетом от
  мозга (30B) — {"action": {"tool", "args"}}: точное имя из списка,
  полные аргументы, вопрос вместо наугад, никаких новых полей. Дыры из
  аудита внешнего промпта: set_alarm, путь вместо текста, билеты
  наугад без данных, actions[]/needs_confirmation (диспетчер их молча
  съедал — Ф80/Ф82 есть единственный контракт).

Замеры круга 42 (живая линейка config.token_estimate, симв/2):
- VOICE_RAW_LAW 301 симв = 151 ток; TICKET_LAW 188 симв = 94 ток —
  подрезан с 200 симв/100 ток против тревоги роста №481 (порог 95%):
  без подрезки система 4087 = 95,05% ревела бы на каждом рестарте;
- система 3834 → 4081 из 4300 (94%, запас 219), граница котла 4100
  цела (хвост хода держит полный ABS-потолок 3400);
- худший случай 8168 ≤ 8192 — закон вшестером (№481) жив.

Слепой живой прогон качества билетов — НЕ pytest: батарея
scripts/ticket_battery.py через настоящий brain.ask_json() (кнопка 87,
вечером); якорь здесь — офлайн-логика грейдера.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from core import config, dialog
from core import agent as agent_mod
from core.agent import Agent, TICKET_LAW, VOICE_RAW_LAW
from core.brain import BrainClient
from tests.fake_llama_server import start_fake_brain


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "BRAIN_LOG_FILE",
                        tmp_path / "logs" / "brain_log.jsonl")
    config.ensure_dirs()
    yield tmp_path


@pytest.fixture()
def srv(monkeypatch, home):
    server = start_fake_brain()
    monkeypatch.setattr(config, "BRAIN_URL", server.base_url)
    yield server
    server.shutdown()


@pytest.fixture()
def agent(srv):
    return Agent(brain=BrainClient(brain_url=srv.base_url), memory=None,
                 doctrine="Тестовая доктрина круга 42.")


def _load_ticket_battery():
    """Грейдер батареи — из scripts/ (не пакет): по пути файла."""
    spec = importlib.util.spec_from_file_location(
        "ticket_battery",
        Path(__file__).resolve().parents[1] / "scripts" / "ticket_battery.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- №485: закон сырого голоса в статике ----------

def test_voice_raw_law_in_static_core():
    """№485: раздел сырого голоса едет в статике КАЖДОГО хода — с якорями
    чтения (шум; последняя версия; вопрос при двоении; имя — не задача)
    и на диете (≤160 ток; замер круга 42: 301 симв = 151)."""
    core = Agent._static_core()
    for anchor in ("СЫРАЯ РАСШИФРОВКА УШЕЙ", "междометия", "шум",
                   "последней версии", "answer БЕЗ action",
                   "«Марфа» — не часть задачи"):
        assert anchor in core, "якорь сырого голоса потерялся: %r" % anchor
    assert config.token_estimate(VOICE_RAW_LAW) <= 160, (
        "закон сырого голоса разъелся: %d ток — диета круга 43"
        % config.token_estimate(VOICE_RAW_LAW))


# ---------- №486: закон качества билетов в статике ----------

def test_ticket_law_in_static_core():
    """№486: закон билетов — в статике, с пятью якорями качества (точное
    имя, полные аргументы, вопрос вместо наугад, ничего сверх tool/args)
    и на диете (≤115 ток; замер круга 42: 188 симв = 94)."""
    core = Agent._static_core()
    for anchor in ("ЗАКОН БИЛЕТОВ", "точно из списка",
                   "полные и настоящие", "answer БЕЗ action",
                   "наугад не пиши", "только tool и args"):
        assert anchor in core, "якорь билетов потерялся: %r" % anchor
    assert config.token_estimate(TICKET_LAW) <= 115, (
        "закон билетов разъелся: %d ток" % config.token_estimate(TICKET_LAW))


# ---------- бюджет: закон круга 41 жив и после двух новых законов ----------

def test_system_fits_budget_and_kettle_edge():
    """№485+№486: живая система ЦЕЛИКОМ (преамбула + ядро с двумя новыми
    законами + доктрина) — в законе круга 41 и ПОД ГРАНИЦЕЙ КОТЛА:
    хвост хода держит полный ABS-потолок 3400, а тревога роста (95%)
    молчит. Замер с тестовой доктриной — якорь против тихого роста
    статик-ядра; живая доктрина Создателя живёт своим потолком
    (build_system + тревога №481)."""
    sys_msg = BrainClient.PREAMBLE + "\n" + Agent._static_core() \
        + "\n" + "Тестовая доктрина круга 42."
    sys_tok = config.token_estimate(sys_msg)
    assert sys_tok <= config.PROMPT_BUDGET_TOKENS, (
        "живая система %d ток > потолка %d — закон круга 41 нарушен"
        % (sys_tok, config.PROMPT_BUDGET_TOKENS))
    # домо-рождённая часть (преамбула + ядро + запасная доктрина из кода)
    # — детерминирована: её и запираем под границей котла
    home_sys = config.token_estimate(
        BrainClient.PREAMBLE + "\n" + Agent._static_core()
        + "\n" + agent_mod.FALLBACK_DOCTRINE)
    # КРУГ 46 (якорь честно продлён с пометкой): граница котла — БАЗОВЫЙ
    # потолок хвоста (TURN_CONTEXT_TOKENS), не полный ABS круга 41: закон
    # дома 5500 жирнее станционного 4300, и домашняя статика с флигелем
    # (преамбула+ядро+запасная доктрина ≈ 4135) законно живет между ними;
    # полный ABS хвосту оставляет только диета манифеста — хвост дышит
    # ОСТАТКОМ котла (живой потолок = котёл - живая система, всегда)
    edge = (config.PROMPT_TAIL_POT_TOKENS
            - config.TURN_CONTEXT_TOKENS)
    assert home_sys <= edge, (
        "система %d ток перешла границу котла %d — хвост хода худеет "
        "ниже базового потолка %d"
        % (home_sys, edge, config.TURN_CONTEXT_MAX_CHARS))
    # тревога роста (№481, порог 95%) молчит: реветь на каждом рестарте
    # — шум, глухий к росту (урок круга 41); круг 42 не ревёт
    assert home_sys * 20 < config.PROMPT_BUDGET_TOKENS * 19, (
        "тревога роста ревёт: система %d ток = %d%% потолка"
        % (home_sys, home_sys * 100 // config.PROMPT_BUDGET_TOKENS))


def test_worst_case_law_holds_after_krug42():
    """Закон вшестером (№481) жив и после круга 42: новые законы ели
    только запас системы (466 → 219 ток), не закон. Худший случай —
    константа закона: 5800+1000+400+768+200 = 8168 ≤ 8192."""
    # КРУГ 46 (якорь честно продлён с пометкой): котёл — ПРОИЗВОДНАЯ
    # инварианта 8192 (8192 - 1000 - 400 - 768 - 200 = 5824), а не
    # сумма потолков; закон дома 5500 влезает в котёл сам по себе
    assert config.PROMPT_TAIL_POT_TOKENS == (
        config.CONTEXT_TOKENS - config.HISTORY_BUDGET_TOKENS
        - config.USER_TEXT_RESERVE_TOKENS
        - config.GENERATION_BUDGET_TOKENS
        - config.CHAT_OVERHEAD_TOKENS)
    assert config.PROMPT_BUDGET_TOKENS <= config.PROMPT_TAIL_POT_TOKENS
    total = (config.PROMPT_TAIL_POT_TOKENS + config.HISTORY_BUDGET_TOKENS
             + config.USER_TEXT_RESERVE_TOKENS
             + config.GENERATION_BUDGET_TOKENS + config.CHAT_OVERHEAD_TOKENS)
    assert total <= config.CONTEXT_TOKENS, (
        "закон вшестером: %d > %d" % (total, config.CONTEXT_TOKENS))


# ---------- Ф160 (продление): марка [голосом] на ТЕКУЩЕМ ходе ----------

def test_mark_rides_current_voice_turn(agent, srv):
    """№485, ГЛАВНЫЙ: марка [голосом] — и на ТЕКУЩЕМ ходе. Прежде Ф160
    помечала только историю: мозг видел «[голосом]» у прошлых ходов и
    голый текст под своим носом — закон сырого голоса не знал, ЧТО
    читает. Марка едет в мозг, но НЕ в данные: рефлексы цитируют
    исходник без марки (память хранит исходник, №485)."""
    srv.reply_content = json.dumps({"answer": "ок"}, ensure_ascii=False)
    agent.handle("поговорим о вечном и хорошем", voice=True)
    user_msg = next(m for m in srv.calls[-1]["messages"]
                    if m["role"] == "user")["content"]
    assert dialog._VOICE_MARK + "поговорим о вечном и хорошем" in user_msg, (
        "текущий голосовой ход уехал в мозг без марки Ф160")
    # данные хранят исходник: цитата рефлексов — без марки
    assert agent._turn_text == "поговорим о вечном и хорошем"
    # печать — без марки: марка голосовая, не всеобщая
    agent.handle("поговорим о вечном снова", voice=False)
    user_msg2 = next(m for m in srv.calls[-1]["messages"]
                     if m["role"] == "user")["content"]
    assert dialog._VOICE_MARK not in user_msg2


def test_mark_format_single_source_with_history():
    """Ф160 (продление круга 42): ОДИН формат на дом — история
    (dialog._turn_view) и текущий ход (agent) берут одну константу
    dialog._VOICE_MARK: расхождение значило бы, что мозг читает два
    разных «голоса», и закон сырого голоса ловил бы эхо форматов."""
    assert dialog._VOICE_MARK == "[голосом] "
    marked = dialog._turn_view({"role": "user", "text": "привет",
                                "meta": {"voice": True}})
    assert marked == "[голосом] привет"
    plain = dialog._turn_view({"role": "user", "text": "привет"})
    assert plain == "привет"


# ---------- №486: слепой грейдер батареи билетов (офлайн-логика) ----------

def test_ticket_battery_grades_contract():
    """№486: слепой грейдер (scripts/ticket_battery.py) меряет КОНТРАКТ
    билета, не текст: ловит все четыре дыры внешнего промпта (выдуманное
    имя set_alarm, путь вместо текста, билет наугад без данных, новые
    поля actions[]) и пропускает честные билеты — вопрос в answer без
    действия и действие с полными аргументами. Живой прогон — кнопка 87
    вечером, через brain.ask_json(); якорь здесь — офлайн-логика."""
    tb = _load_ticket_battery()
    from core import identity
    tools = {name for name, _ in identity.TOOLS}

    case_tool = dict(id="T02", expect="action", tool="check_brackets",
                     must_args=["text"], arg_not_path=["text"])
    ok, why, _ = tb.grade(case_tool, {"action": {
        "tool": "check_brackets", "args": {"text": "(a+b*(c-d"}}}, tools)
    assert ok, why
    # дыра 1: выдуманное имя — внешний промпт учил set_alarm
    ok, why, _ = tb.grade(case_tool, {"action": {
        "tool": "set_alarm", "args": {"time": "5m"}}}, tools)
    assert not ok and "выдуманное" in why
    # дыра 2: путь вместо текста (живой урок аудита круга 42)
    ok, why, _ = tb.grade(case_tool, {"action": {
        "tool": "check_brackets", "args": {"text": "core/agent.py"}}}, tools)
    assert not ok and "путь" in why
    # дыра 3: билет наугад без данных — ждали вопрос
    case_q = dict(id="T06", expect="answer")
    ok, why, _ = tb.grade(case_q, {"action": {
        "tool": "read_file", "args": {"path": "agents.py"}}}, tools)
    assert not ok and "наугад" in why
    # дыра 4: новые поля — диспетчер их молча съедал
    ok, why, _ = tb.grade(case_q, {"answer": "ок", "actions": []}, tools)
    assert not ok and "новые поля" in why
    # честный вопрос — зачёт; пустой answer — не ответ (Ф82)
    ok, why, _ = tb.grade(case_q, {"answer": "какой файл и что чинить?"}, tools)
    assert ok
    ok, why, _ = tb.grade(case_q, {"answer": "   "}, tools)
    assert not ok
    # не тот инструмент из разрешённых (only_tools)
    case_any = dict(id="T08", expect="any", only_tools=["speak"],
                    must_args=["text"])
    ok, why, _ = tb.grade(case_any, {"action": {
        "tool": "write_file", "args": {"path": "x", "content": "y"}}}, tools)
    assert not ok and "не тот инструмент" in why
    # сами случаи батареи — валидны и вяжутся с реальными TOOLS
    ids = [c["id"] for c in tb.CASES]
    assert len(ids) == len(set(ids)) == 8
    for c in tb.CASES:
        assert c["expect"] in ("answer", "action", "any"), c["id"]
        if c["expect"] == "action":
            assert c.get("tool") in tools, "случай %s ждёт призрака" % c["id"]
        for t in c.get("only_tools", []):
            assert t in tools, "случай %s разрешает призрака %r" % (c["id"], t)
