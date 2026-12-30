# -*- coding: utf-8 -*-
"""КРУГ 41 «ЗАКОН С ХВОСТОМ ВНУТРИ» (01.12.2026) — №481 + №482.

Аудит круга 40 оставил два вывода в следующий круг:
- №481: худший случай закона 5500+1000+1700+768+200 = 9168 > 8192 —
  держался только на том, что живая статика ниже потолка; хвост хода
  (Ф77, до 3400 симв) и слова Создателя жили в законе без имени;
- №482: диета манифеста разъелась — slim вырос 1588 (круг 13) → 2933
  ток (круг 40): каталог рос кругами, никто не пересматривал; резать
  имена — слепить мозг (№451/453).

Решение круга 41 — ГРУППИРОВАТЬ, а не резать:
- закон честен ВШЕСТЕРОМ с КОТЛОМ: котёл (система+хвост) + история +
  слова Создателя + генерация + оверхед ≤ 8192 (4300+1500+1000+400+
  768+200 = 8168); система считается ЦЕЛИКОМ — с преамбулой мозга
  (прежде ~550 оценки жили поверх ядра незамеченными);
- ДВА ЭТАЖА МАНИФЕСТА: этаж 1 — контракты + ядро видимых команд
  (CORE_COMMANDS); этаж 2 — остальные имена едут в хвост хода ПО
  РОДСТВУ слов Создателя (identity.catalog_block): мозг видит точные
  имена ровно в тот ход, когда они нужны;
- РЕТРАЙ ТОЖЕ ЧЛЕН ЗАКОНА: плохой ответ + укор прежде ездили сверх
  сообщений — теперь платит история, потом цитата плохого ответа;
- ТРЕВОГА РОСТА: система у 95% потолка — урок архитектору, один на
  случай (№482 больше не подкрадывается тихо);
- хвосту — ПОТОЛОК ИЗ КОТЛА: диета системы покупает место хвосту
  (живой потолок = котёл − живая система, кламп в [база, ABS]).
"""
import json
from pathlib import Path

import pytest

from core import config
from core.agent import Agent
from core.brain import BrainClient
from core.identity import (CORE_COMMANDS, COMMAND_GROUPS, FAST_COMMANDS,
                           catalog_affinity, catalog_block, manifest_slim)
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
                 doctrine="Тестовая доктрина круга 41.")


# ---------- №481: закон вшестером с котлом ----------

def test_law_six_members_with_pot():
    """№481, ГЛАВНЫЙ: котёл (система+хвост) + история + слова Создателя
    + генерация + оверхед ≤ 8192. Прежний закон (вчетвером) молчал о
    хвосте и словах Создателя: худший случай 9168 держался на удаче —
    живая статика была ниже потолка, и закон молчал, пока она росла."""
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
    assert total <= config.CONTEXT_TOKENS, \
        "закон вшестером: %d > 8192" % total
    assert config.TURN_CONTEXT_ABS_MAX_CHARS >= config.TURN_CONTEXT_MAX_CHARS


def test_real_system_fits_law_with_preamble():
    """№481: ЖИВОЙ дом (преамбула + ядро + стройный манифест + законы +
    доктрина) влезает в потолок системы ЦЕЛИКОМ. Прежде преамбула мозга
    (~550 оценки) жила поверх ядра незамеченной — build_system мерил
    только ядро. Это якорь против тихого роста: следующий круг,
    раздувший систему, увидит здесь свой крах, а не «вдруг»."""
    sys_msg = BrainClient.PREAMBLE + "\n" + Agent._static_core() \
        + "\n" + "Тестовая доктрина круга 41."
    sys_tok = config.token_estimate(sys_msg)
    assert sys_tok <= config.PROMPT_BUDGET_TOKENS, (
        "живая система %d ток > потолка %d — диета №482 разъелась снова"
        % (sys_tok, config.PROMPT_BUDGET_TOKENS))


def test_ask_json_locks_whole_system(srv):
    """№481: замок brain.ask_json стоит на ГОТОВОМ сообщении системы
    (преамбула + system_extra): чужой вызывающий с жирным system_extra
    получает честный BrainError, а не молчаливый перелив за 8192."""
    client = BrainClient(brain_url=srv.base_url)
    fat = "жир " * 3000      # ~3000 ток: преамбула+жир > потолка системы
    with pytest.raises(Exception) as ei:
        client.ask_json("вопрос", system_extra=fat)
    assert "закон контекста" in str(ei.value)


def test_tail_ceiling_from_pot(agent):
    """№481: ПОТОЛОК ХВОСТА — ИЗ КОТЛА. Система у потолка — хвост на
    базе; система на диете — хвост дышит до ABS. Диета манифеста (№482)
    напрямую покупает место состоянию и RAG — и наоборот: жирная
    система сужает хвост тем же законом, без надрыва."""
    fat_parts = ["состояние-строка %d: %s" % (i, "деталь " * 40)
                 for i in range(20)]
    # система у потолка (4300 оценки = 8600 симв): хвост на базе
    fat_sys = "с " * config.PROMPT_BUDGET_TOKENS
    tail = agent._fit_turn_context(list(fat_parts), "",
                                   system_text=fat_sys)
    assert len(tail) <= int(config.TURN_CONTEXT_MAX_CHARS)
    # система на диете (~3000 оценки): хвост дышит до ABS
    slim_sys = "д " * 3000
    tail2 = agent._fit_turn_context(list(fat_parts), "",
                                    system_text=slim_sys)
    assert len(tail2) <= int(config.TURN_CONTEXT_ABS_MAX_CHARS)
    assert len(tail2) > int(config.TURN_CONTEXT_MAX_CHARS)
    # без сметы (system_text пуст) — консервативная база
    tail3 = agent._fit_turn_context(list(fat_parts), "")
    assert len(tail3) <= int(config.TURN_CONTEXT_MAX_CHARS)


def test_brain_clamps_tail_by_pot(srv):
    """№481: второй замок brain.ask_json — тоже из котла: потолок
    хвоста = котёл минус живая система (не слепая база круга 36)."""
    client = BrainClient(brain_url=srv.base_url)
    srv.reply_content = '{"answer": "ок"}'
    # прицельно в щель между котлом и потолком системы: живая система
    # чуть ниже потолка (4300) — хвосту из котла МЕНЬШЕ ABS, но больше
    # базы: кламп по котлу, а не по базе и не по ABS
    pre_tok = config.token_estimate(BrainClient.PREAMBLE)
    target = (config.PROMPT_TAIL_POT_TOKENS
              - config.TURN_CONTEXT_ABS_MAX_CHARS // 2
              + config.PROMPT_BUDGET_TOKENS) // 2        # ~4200: (4100+4300)/2
    sys_extra = "ж " * max(0, target - pre_tok)
    ctx = "СТАРЫЙ-ГОЛОВА " + "д" * 5000 + "\nСВЕЖИЙ-ХВОСТ: батарея"
    client.ask_json("вопрос", system_extra=sys_extra, turn_context=ctx)
    sent = srv.calls[-1]["messages"][-1]["content"]
    sys_tok = config.token_estimate(BrainClient.PREAMBLE + "\n" + sys_extra)
    assert sys_tok <= config.PROMPT_BUDGET_TOKENS   # в законе, замок молчит
    pot_chars = (config.PROMPT_TAIL_POT_TOKENS - sys_tok) \
        * config.CHARS_PER_TOKEN_EST
    assert pot_chars < int(config.TURN_CONTEXT_ABS_MAX_CHARS)  # щель жива
    assert "СВЕЖИЙ-ХВОСТ" in sent
    assert "обрезано" in sent
    assert len(sent) < int(pot_chars) + 400, (
        "хвост не влез в котёл: %d симв при потолке %d" % (len(sent),
                                                            pot_chars))


# ---------- №481: ретрай — тоже член закона ----------

def test_retry_pays_history_not_the_law(srv, monkeypatch):
    """№481: плохой ответ + укор прежде ездили СВЕРХ исходных сообщений
    (до ~800 ток) — повтор уходил за 8192 в слепую урезку сервера
    (ADR-005). Теперь платит ИСТОРИЯ: режем старые ходы, пока ретрай
    не влез в закон; вопрос и система неприкосновенны."""
    monkeypatch.setattr(config, "CONTEXT_TOKENS", 3000)   # тесный закон
    client = BrainClient(brain_url=srv.base_url)
    bad = "не-json-брак " * 200           # ~1300 ток плохого ответа
    srv.script = [bad, '{"answer": "второй раз — чисто"}']
    history = [{"role": "user", "content": "старый ход %d: %s" % (i, "х" * 300)}
               for i in range(6)]
    client.ask_json("вопрос", history=history)
    assert len(srv.calls) == 2                # был ретрай
    retry = srv.calls[-1]["messages"]
    roles = [m["role"] for m in retry]
    assert roles[-1] == "user"               # укор доехал
    assert roles[-2] == "assistant"           # плохой ответ для починки
    # ИСТОРИЯ ЗАПЛАТИЛА: старых ходов меньше, чем нёс первый заход,
    # (платит самое старое и только сколько нужно), а вопрос и система
    # живы — не закон и не вопрос режутся
    first = srv.calls[0]["messages"]
    assert len(retry) < len(first)
    old_left = sum(1 for m in retry if "старый ход" in m.get("content", ""))
    old_was = sum(1 for m in first if "старый ход" in m.get("content", ""))
    assert old_left < old_was, "ретрай не заплатил историей"
    assert any("валидным JSON" in m["content"] for m in retry
               if m["role"] == "user")
    # и весь ретрай влез в тесный закон (минус генерация и оверхед)
    room = 3000 - config.GENERATION_BUDGET_TOKENS - config.CHAT_OVERHEAD_TOKENS
    total = sum(config.token_estimate(m.get("content", "")) + 2
                for m in retry)
    assert total <= room


def test_retry_echo_trimmed_when_history_empty(srv, monkeypatch):
    """№481: история кончилась — платит цитата плохого ответа: края
    живы (для починки JSON нужны начало и конец), середина — балласт."""
    monkeypatch.setattr(config, "CONTEXT_TOKENS", 2000)
    client = BrainClient(brain_url=srv.base_url)
    bad = "брак-начало " + "середина " * 800 + " конец-брак"
    srv.script = [bad, '{"answer": "починено"}']
    client.ask_json("вопрос")
    retry = srv.calls[-1]["messages"]
    echoed = [m for m in retry if m["role"] == "assistant"]
    assert echoed, "цитата плохого ответа не доехала"
    assert "сокращена бюджетом ретрая" in echoed[0]["content"]
    assert "брак-начало" in echoed[0]["content"]     # голова жива
    assert "конец-брак" in echoed[0]["content"]      # хвост жив
    room = 2000 - config.GENERATION_BUDGET_TOKENS - config.CHAT_OVERHEAD_TOKENS
    total = sum(config.token_estimate(m.get("content", "")) + 2
                for m in retry)
    assert total <= room


def test_preamble_is_named_and_lean():
    """№481: преамбула — КОНСТАНТА модуля (прежде литерал внутри
    ask_json: закон и «вес промпта» её не видели) и НА ДИЕТЕ: контракт
    тот же (организм, JSON-форматы, ключ answer латиницей и непустой
    (Ф82), инструмент по явной просьбе (Ф80)), вес — вдвое меньше."""
    pre = BrainClient.PREAMBLE
    assert "ИИ-организм" in pre          # не «ассистент» живого лога
    assert "{\"answer\"" in pre
    assert "латиницей" in pre
    assert "ЯВНО" in pre
    assert config.token_estimate(pre) <= 300, (
        "преамбула разъелась: %d ток" % config.token_estimate(pre))


# ---------- №482: два этажа манифеста ----------

def test_groups_cover_every_command_exactly_once():
    """№482, ГЛАВНЫЙ ЯКОРЬ: источник имён один — FAST_COMMANDS. Каждая
    команда ровно в одной группе (ни одна не потерялась — мозг не
    слепнет ни в одной теме), ни одного имени-призрака (группа не
    обещает того, чего роутер не умеет — урок зеркала круга 40)."""
    fast = set()
    for entry in FAST_COMMANDS:
        name = entry.split(" — ")[0].strip()
        if name:
            fast.add(name)
    seen = {}
    for title, names in COMMAND_GROUPS:
        for n in names:
            assert n in fast, "имя-призрак в группе «%s»: %r" % (title, n)
            assert n not in seen, (
                "команда в двух группах: %r (%s и %s)" % (n, seen.get(n), title))
            seen[n] = title
    lost = fast - set(seen)
    assert not lost, "команды потерялись между этажами: %s" % sorted(lost)


def test_core_commands_are_real_and_covered():
    """№482: ядро видимых команд (этаж 1) — настоящие имена из
    FAST_COMMANDS, и каждая живёт в какой-то группе: этажи не
    расходятся в показаниях."""
    fast = {e.split(" — ")[0].strip() for e in FAST_COMMANDS}
    grouped = {n for _, names in COMMAND_GROUPS for n in names}
    for n in CORE_COMMANDS:
        assert n in fast, "ядро обещает несуществующую команду: %r" % n
        assert n in grouped, "имя ядра без группы: %r" % n


def test_slim_diet_holds_and_mirror_stays_full():
    """№482: диета манифеста — с якорем: slim ≤ 2100 ток оценки (замер
    круга 41: ~1814; прежний — 2933; якорь ловит ТИХОЕ разъедание —
    то, чего не случилось за круги 14-40). Полное зеркало живёт
    целиком для «изучи себя» — диета не рвёт его."""
    slim_tok = config.token_estimate(manifest_slim())
    assert slim_tok <= 2100, (
        "стройный манифест разъелся до %d ток (диета круга 41: ~1814)"
        % slim_tok)
    assert "МОИ ВОЗМОЖНОСТИ" in manifest_slim()
    assert "КОМАНДЫ ДОМА" in manifest_slim()      # указатель на этаж 2
    assert "изучи себя" in manifest_slim()        # зеркало на месте
    assert "memory_add" in manifest_slim().lower()


def test_catalog_affinity_feeds_exact_names():
    """№482, сердце этажа 2: слова Создателя похожи на команду — блок
    приносит ТОЧНЫЕ имена (будильник → «напомни через <N минут>: <что>»;
    №451/453: имена — то, чем мозг подсказывает). Свободный разговор —
    блока нет: диета не платит за то, что ходу не нужно."""
    block = catalog_block("поставь будильник на двадцать минут")
    assert "напомни через <N минут>: <что>" in block
    assert "напоминай каждый день в ЧЧ:ММ" in block
    # свободный разговор — без блока
    assert catalog_block("поговорим о вечном и хорошем") == ""
    # траты — имена группы быта
    block2 = catalog_block("сколько мы потратили на хлеб")
    assert "расход: <сумма> <что>" in block2 or "расходы" in block2


def test_question_mode_shows_map_not_everything():
    """№482: вопрос о возможностях — КАРТА (заголовки групп с числом),
    не все имена: полный список — зеркало «изучи себя», каждый ход
    платить за него нечем (хвост дорог — урок диеты)."""
    block = catalog_block("что ты умеешь?")
    assert "КАТАЛОГ КОМАНД ДОМА" in block
    assert "изучи себя" in block
    # карта, не каталог целиком: редкие имена не едут в вопросе
    assert "пропись <целое>" not in block
    assert len(block) < 1500, "карта групп раздулась: %d симв" % len(block)


def test_catalog_rides_in_turn_context(agent, srv):
    """№482, в бою: родственный ход несёт блок каталога в хвосте —
    мозг ВИДИТ точные имена в тот самый ход, когда они нужны (маршрут:
    _turn_context → brain.ask_json → сообщение Создателя)."""
    srv.reply_content = '{"answer": "скажи: напомни через 20 минут"}'
    r = agent.handle("поставь будильник на двадцать минут")
    assert r.source == "brain"
    user_msg = next(m for m in srv.calls[-1]["messages"]
                   if m["role"] == "user")["content"]
    assert "КОМАНДЫ ДОМА" in user_msg
    assert "напомни через <N минут>: <что>" in user_msg
    # а неродственный ход — без блока: диета платит только по делу
    srv.reply_content = '{"answer": "ок"}'
    agent.handle("поговорим о вечном")
    user_msg2 = next(m for m in srv.calls[-1]["messages"]
                     if m["role"] == "user")["content"]
    assert "КОМАНДЫ ДОМА" not in user_msg2


def test_catalog_outlives_rag_in_tail_diet(agent, monkeypatch):
    """№482: имена команд важнее свежих воспоминаний — в диете хвоста
    RAG и шрамы умирают РАНЬШЕ каталога (диета ест с конца). Толстый
    RAG не съедает имена, ради которых блок приехал (№451/453).

    КРУГ 66 (приоритет честно учтён): в подвижный хвост приехал
    ЗАКОН ДОДЕЛКИ (FINISH_LAW) и объявлен «умирающим последним из
    подвижных» — на ЭКСТРЕМАЛЬНОМ ходу каталог уступает ему, но
    заповеди неприкосновенны, а RAG всё равно умирает первым.
    Порядок №482 (каталог > RAG) жив; абсолютное выживание каталога
    на любом ходу — нет (это приоритет круга 66, не баг)."""
    import core.agent as agent_mod
    fat_rag = ["жирное воспоминание %d: %s" % (i, "деталь " * 300)
               for i in range(3)]
    monkeypatch.setattr(agent, "_rag_lines", lambda text: fat_rag)

    # 1) умеренное состояние + толстый RAG: каталог с точными именами
    #    едет, RAG срезан целиком, заповеди целы (№482: имена > память)
    monkeypatch.setattr(agent_mod, "_house_state",
                        lambda: "Состояние дома. Часы, RAM, квант.")
    tail = agent._turn_context("поставь будильник на ужин",
                               system_text="с " * 1500)
    assert "КОМАНДЫ ДОМА" in tail
    assert "напомни через <N минут>: <что>" in tail   # имена живы
    assert "R13:" in tail                             # заповеди живы
    assert "жирное воспоминание" not in tail          # RAG заплатил

    # 2) инвариант порядка №482 на толстых ходах: каталог умирает НЕ
    #    РАНЬШЕ RAG (нет каталога — RAG тем более нет); заповеди
    #    неприкосновенны. Круг 66: на экстремуме каталог уступает
    #    ЗАКОНУ ДОДЕЛКИ — это приоритет круга 66, не баг диеты.
    for fat in (10, 30, 50):
        monkeypatch.setattr(agent_mod, "_house_state",
                            lambda f=fat: "Состояние дома. Часы, RAM, квант. " * f)
        t = agent._turn_context("поставь будильник на ужин",
                                system_text="с " * 4000)
        assert "R13:" in t                            # заповеди неприкосновенны
        if "КОМАНДЫ ДОМА" not in t:
            assert "жирное воспоминание" not in t     # RAG умер раньше каталога


# ---------- №481: тревога роста системы ----------

def test_growth_alarm_fires_once_and_resets(agent, monkeypatch):
    """№481: система у 95% потолка — урок архитектору ОДИН раз на
    случай (гистерезис): №482 подкрался тихо — 10 кругов роста никто
    не замечал. Вернулась на диету — тревога взводится снова.

    КРУГ 42 (продление якоря): вбитый потолок 3950 жил под систему
    круга 41 (~3834); законы круга 42 вырастили её до ~4081 — жёсткий
    потолок стал ЗАКОННЫМ ЧП (ядро не влезает — ValueError до тревоги).
    Потолок теперь ОТ ЖИВОЙ СИСТЕМЫ: влезает и ≥95% — окно живёт,
    якорь меряет тревогу, а не вчерашнее число."""
    import core.agent as agent_mod
    seen = []
    monkeypatch.setattr(agent_mod, "_lesson",
                        lambda kind, text: seen.append((kind, text)))
    # тесный потолок — ОТ ЖИВОЙ СИСТЕМЫ: влезает с запасом 5 ток
    # (build_system молчит) и ≥95% (тревога обязана сработать)
    live = config.token_estimate(
        BrainClient.PREAMBLE + "\n" + agent._static_system())
    tight = live + 5
    assert tight * 19 <= live * 20, "потолок не дотянул до 95%"
    monkeypatch.setattr(config, "PROMPT_BUDGET_TOKENS", tight)
    agent._static_system()
    assert seen, "тревога роста промолчала"
    assert seen[0][0] == "система-растёт"
    agent._static_system()      # второй ход — тишина (один урок на случай)
    assert len([s for s in seen if s[0] == "система-растёт"]) == 1
    # вернулась на диету — тревога взводится снова.
    # КРУГ 46 (якорь честно продлён с пометкой): «диета» — закон дома
    # 5500 (было 4300 круга 41: манифест флигеля отъел 55 ток, и
    # станционный потолок стал законным ЧП до тревоги — тот же урок,
    # что и круг 42: потолок — ОТ ЖИВОЙ СИСТЕМЫ, не вчерашнее число)
    monkeypatch.setattr(config, "PROMPT_BUDGET_TOKENS", 5500)
    agent._static_system()
    assert agent.__class__._system_fat_warned is False
    monkeypatch.setattr(config, "PROMPT_BUDGET_TOKENS", tight)
    agent._static_system()
    assert len([s for s in seen if s[0] == "система-растёт"]) == 2


# ---------- №481: вес промпта — картина вшестером ----------

def test_promptweight_reports_six_members():
    """№481: «вес промпта» показывает ЗАКОН ЦЕЛИКОМ: котёл, история,
    слова Создателя, генерация, оверхед — и живой потолок хвоста из
    котла. Прежний отчёт молчал о двух членах и лечил медленность по
    неполной цифре."""
    from core import promptweight
    out = promptweight.render()
    assert "котёл (система+хвост) %d" % config.PROMPT_TAIL_POT_TOKENS in out
    assert "слова Создателя %d" % config.USER_TEXT_RESERVE_TOKENS in out
    assert "хвост хода: потолок из котла" in out
    assert "преамбула мозга" in out
