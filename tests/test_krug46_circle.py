# -*- coding: utf-8 -*-
r"""tests/test_krug46_circle.py — КРУГ 46 «ПРИСТРОЙКА»: ШЕСТЬ КОМНАТ
ФЛИГЕЛЯ, 30 ФИШЕК АРХИТЕКТОРА (Ф188–Ф217).

Резолюция Создателя: «мы строим революцию, не забывай от себя фишки,
сейчас делаем сумасшедшую глобальную пристройку и добавляем от тебя
30 фишек». Прецедент — круг 24 («добавляем своих 30 суперфишек» =
6 органов по 5 фишек): флигель строится так же — ХОР (консилиум
органов), ДОГАДКА (гипотезы с пометкой), ОБЕЩАНИЕ (слово Марфы),
ТАЙНА (замок печати), ПИСЬМО (капсулы времени), УГАДАЙКА (игра из
живой памяти). Все — рефлексы: мозг молчит, каждая комната — из
живых данных, честная пустота — с путём лечения.

ЯКОРЯ (по комнате — 5, плюс манифест и закон):
- манифест: 30 фишек пронумерованы Ф188–Ф217, все имена в группах,
  диета держит (slim ≤ 2100), ядро не раздуло закон (тревога молчит);
- ХОР: один голос органа из живых данных, консилиум не выдумывает,
  «главный по теме» — из каталога, а не догадка; маршруты через
  калитку;
- ДОГАДКА: мост помечен «не факт», опоры цитируются, пустота честна;
- ОБЕЩАНИЕ: анти-гора (7 живых максимум), вердикт — за Создателем,
  история не стирается; маршруты через калитку;
- ТАЙНА: замок маскирует печать, дубль не дублируется, снятие —
  по слову Создателя, сбой комнаты не роняет печать;
- ПИСЬМО: из фактов или честный отказ, вручение ТОЛЬКО в срок,
  письмо себе, срок ближайшей капсулы;
- УГАДАЙКА: слово спрятано маской, «это <слово>» — маршрут только
  при живой загадке, подсказки конечны, счёт честный.
"""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import config  # noqa: E402
from core import chorus, insight, promise, secret, letter, riddle  # noqa: E402
from core.agent import Agent  # noqa: E402
from core.brain import BrainClient  # noqa: E402
from core.identity import (COMMAND_GROUPS, CORE_COMMANDS, FAST_COMMANDS,  # noqa: E402
                           manifest_slim)
from tests.fake_llama_server import start_fake_brain  # noqa: E402


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "BRAIN_LOG_FILE",
                        tmp_path / "logs" / "brain_log.jsonl")
    monkeypatch.setattr(config, "DOCTRINE_FILE",
                        tmp_path / "data" / "creator_doctrine.json")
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
                 doctrine="Тестовая доктрина круга 46.")


class FakeMemory:
    """Живая память для якорей: заранее известные записи."""

    def __init__(self, records):
        self._records = records

    def recall(self, query, top_k=5):
        q = str(query or "").lower()
        return [{"text": r} for r in self._records
                if not q or q in r.lower()][:top_k]


# ---------------------------------------------------------------
# МАНИФЕСТ ПРИСТРОЙКИ: фишки пронумерованы, этажи целы, диета жива
# ---------------------------------------------------------------

def test_annex_thirty_features_numbered_in_manifest():
    """30 фишек Ф188–Ф217 — каждая названа в манифесте (Ф206 — закон
    печати в коде, не команда: его номер живёт в аннотации тайны)."""
    blob = " ".join(FAST_COMMANDS)
    missing = [n for n in range(188, 218)
               if ("Ф%d" % n) not in blob]
    assert not missing, "фишки без имени в манифесте: %s" % missing


def test_annex_names_covered_by_groups_and_core():
    """Каждая новая команда — в своей комнате (группе), ядро видимых
    команд — настоящее и покрытое (закон этажей круга 41)."""
    fast = {e.split(" — ")[0].strip() for e in FAST_COMMANDS}
    grouped = {n for _, names in COMMAND_GROUPS for n in names}
    for n in CORE_COMMANDS:
        assert n in fast and n in grouped, "ядро без группы: %r" % n
    annex_groups = {t for t, _ in COMMAND_GROUPS
                    if t in ("хор: голоса органов", "догадки и связи",
                             "обещания", "тайны между нами",
                             "письма и капсулы", "угадайка")}
    assert len(annex_groups) == 6, "комнаты флигеля потерялись"


def test_annex_diet_holds_and_alarm_silent():
    """Диета манифеста пережила пристройку (slim ≤ 2100) и ядро не
    раздуло закон: система без доктрины + преамбула < 95% потолка —
    тревога роста №481 молчит (урок круга 41: реветь на рестарте —
    шум)."""
    slim_tok = config.token_estimate(manifest_slim())
    assert slim_tok <= 2100, "стройный манифест разъелся: %d" % slim_tok
    sys_tok = config.token_estimate(
        BrainClient.PREAMBLE + "\n" + Agent._static_core())
    assert sys_tok * 20 < config.PROMPT_BUDGET_TOKENS * 19, (
        "тревога роста воет: система %d из %d" % (
            sys_tok, config.PROMPT_BUDGET_TOKENS))


def test_annex_affinity_finds_rooms():
    """Родство находит комнаты живыми словами: «поиграем» — угадайка,
    «секрет» — тайны, «консилиум» — хор; ложный промах опаснее
    ложного попадания (закон этажа 2)."""
    from core.identity import catalog_affinity
    matched, _q = catalog_affinity("поиграем со мной")
    assert "угадайка" in matched
    matched, _q = catalog_affinity("это наш секрет, никому")
    assert "тайны между нами" in matched
    matched, _q = catalog_affinity("собери консилиум о здоровье")
    assert "хор: голоса органов" in matched


# ---------------------------------------------------------------
# ХОР (Ф188–Ф192): голоса из живых данных
# ---------------------------------------------------------------

def test_chorus_single_voice_by_root(home, monkeypatch):
    """Ф188: «что говорит память о X» — ОДИН голос из своих данных;
    орган узнаётся по корню, чужое имя — честно, не фантазия."""
    monkeypatch.setattr(
        "core.memory.Memory",
        lambda *a, **k: FakeMemory(["Илья любит чай с молоком"]))
    text = chorus.render_organ("память", "чай")
    assert "ПАМЯТЬ." in text and "чай с молоком" in text
    unknown = chorus.render_organ("телепат", "")
    assert "в хоре нет" in unknown


def test_chorus_consilium_honest_empty_and_full(home):
    """Ф189: консилиум собирает голоса; память без данных честно
    говорит «воспоминаний нет» — не выдумывает от лица органов."""
    text = chorus.render_consilium("работа")
    assert "КОНСИЛИУМ" in text
    assert any(name in text for name in ("ПАМЯТЬ", "ГЛАЗА", "УШИ"))
    assert "воспоминаний нет" in text      # честная пустота голоса


def test_chorus_who_owns_by_catalog_not_by_guess(home):
    """Ф190: «кто в доме главный по <теме>» — из каталога команд
    (маршрутизатор), а не из догадки; тема без группы — честно."""
    text = chorus.render_who_owns("память")
    assert "главные группы" in text and "память" in text.lower()
    far = chorus.render_who_owns("квантовая хромодинамика")
    assert "генерал не назначен" in far


def test_chorus_voices_and_opinion(home):
    """Ф191/Ф192: «голоса дома» — поимённо; «мнение дома» — сводка по
    голосам, каждая строка — орган, вывод — за Создателем."""
    voices = chorus.render_voices()
    assert "ГОЛОСА ДОМА" in voices
    opinion = chorus.render_opinion("неделя")
    assert "МНЕНИЕ ДОМА" in opinion and "за тобой" in opinion


def test_chorus_routes_through_the_gate(agent):
    """ХОР через калитку: «что говорит память о работе» и «консилиум»
    не доезжают до мозга — рефлекс 0 сек, инструмент комнаты назван."""
    r1 = agent.handle("что говорит память о работе")
    assert r1.source == "python" and r1.tool_used == "chorus"
    r2 = agent.handle("собери консилиум")
    assert r2.tool_used == "chorus" and "КОНСИЛИУМ" in r2.text


# ---------------------------------------------------------------
# ДОГАДКА (Ф193–Ф197): гипотезы честно помечены
# ---------------------------------------------------------------

def test_insight_guess_marked_not_fact(home):
    """Ф193: догадка всегда говорит «не факт»; фактов меньше двух —
    дом честно молчит (мост из одного столба — не мост)."""
    empty = insight.render_guess()
    assert "не из чего" in empty
    diary = Path(config.DATA_DIR) / "diary"
    diary.mkdir(parents=True, exist_ok=True)
    (diary / (dt.date.today().isoformat() + ".md")).write_text(
        "Илья весь день паял слугу голоса\n"
        "- вечер принёс первый живой диалог\n", encoding="utf-8")
    guess = insight.render_guess()
    assert "ДОГАДКА" in guess and "не факт" in guess


def test_insight_link_quotes_both_pillars(home, monkeypatch):
    """Ф194: «свяжи X и Y» — опоры цитируются дословно; пустая опора
    честно названа, мост не фантазирует из пустоты."""
    monkeypatch.setattr(
        "core.memory.Memory",
        lambda *a, **k: FakeMemory(["работа: пайка слуги горла",
                                    "сон: легли в четвёртом часу"]))
    text = insight.render_link("работа", "сон")
    assert "МОСТ-ДОГАДКА" in text and "опора" in text
    monkeypatch.setattr(
        "core.memory.Memory",
        lambda *a, **k: FakeMemory(["работа: только про работу",
                                    "работа: и ещё раз про неё"]))
    one_side = insight.render_link("работа", "сон")
    assert "на одной стороне" in one_side


def test_insight_delta_and_patterns_honest(home):
    """Ф195/Ф196: дельта без данных — честная; закономерность требует
    повторов (порог 2), тема недели — без выдуманного веса."""
    empty_delta = insight.render_delta(7)
    assert "сравнивать нечего" in empty_delta
    empty_pattern = insight.render_pattern()
    assert "пустоте" in empty_pattern or "не из чего" in empty_pattern


def test_insight_week_theme_from_real_days(home):
    """Ф197: тема недели — из живых дневников; тишина — честная."""
    diary = Path(config.DATA_DIR) / "diary"
    diary.mkdir(parents=True, exist_ok=True)
    for day in (dt.date.today(), dt.date.today() - dt.timedelta(days=2)):
        (diary / (day.isoformat() + ".md")).write_text(
            "день прошёл в пайка-часу\nснова пайка, и пайка удалась\n",
            encoding="utf-8")
    theme = insight.render_week_theme()
    assert "ТЕМА НЕДЕЛИ" in theme and "пайка" in theme


def test_insight_routes_through_the_gate(agent):
    """ДОГАДКА через калитку: «какая у тебя догадка» и «свяжи X и Y» —
    рефлексы; память теста пуста — мост честно говорит об этом, не
    выдумывает опоры (закон опоры)."""
    r1 = agent.handle("какая у тебя догадка")
    assert r1.source == "python" and r1.tool_used == "insight"
    r2 = agent.handle("свяжи работу и сон")
    assert r2.tool_used == "insight"
    assert "МОСТ-ДОГАДКА" in r2.text
    assert "молчит" in r2.text        # честная пустота, не выдумка


# ---------------------------------------------------------------
# ОБЕЩАНИЕ (Ф198–Ф202): слово Марфы — живой счёт
# ---------------------------------------------------------------

def test_promise_add_and_list_with_age(home):
    """Ф198/Ф199: обещание записывается с датой и живёт в списке;
    пустое «пообещай» — честный вопрос, не пустая запись."""
    empty = promise.add("")
    assert "пообещать что" in empty
    ok = promise.add("звонить Илье по вечерам")
    assert "обещаю" in ok and "записала" in ok
    listed = promise.render_list()
    assert "звонить Илье" in listed and "ЖИВЫЕ ОБЕЩАНИЯ" in listed


def test_promise_anti_mountain(home):
    """Ф198 (закон меры): живых не больше семи — восьмое честно
    отвергается с числом: дом, обещавший всё, не выполнит ничего."""
    for i in range(7):
        promise.add("обещание номер %d" % (i + 1))
    eighth = promise.add("обещание восьмое")
    assert "не обещает гору" in eighth
    assert len(promise.alive()) == 7


def test_promise_verdict_belongs_to_creator(home):
    """Ф200: «сдержала ли» — дом помнит, но вердикт не выдумывает;
    закрытие — только словом Создателя (сдержано/нарушено)."""
    promise.add("быть нежнее")
    check = promise.render_check()
    assert "решаешь ты" in check and "не выдумываю" in check
    closed = promise.resolve("kept")
    assert "закрыто твоим словом" in closed and "сдержано" in closed


def test_promise_release_and_count_keep_history(home):
    """Ф201/Ф202: снятие — своим словом, запись живёт в истории;
    счёт считает живых и всю историю (ничего не удалено, M9)."""
    promise.add("первое обещание")
    promise.add("второе обещание")
    promise.resolve("broken")
    released = promise.release()
    assert "снято твоим словом" in released
    count = promise.render_count()
    assert "истории дома" in count
    raw = json.loads((Path(config.DATA_DIR) / "promises.json")
                     .read_text(encoding="utf-8"))
    assert len(raw) == 2, "снятые и закрытые обязаны остаться в истории"


def test_promise_routes_through_the_gate(agent):
    """ОБЕЩАНИЕ через калитку: «пообещай: …» записывает, «что ты
    обещала» показывает, «обещание сдержано» закрывает."""
    r1 = agent.handle("пообещай: беречь наш дом")
    assert r1.tool_used == "promise" and "обещаю" in r1.text
    r2 = agent.handle("что ты обещала")
    assert r2.tool_used == "promise" and "беречь наш дом" in r2.text
    r3 = agent.handle("обещание сдержано")
    assert r3.tool_used == "promise" and "закрыто" in r3.text


# ---------------------------------------------------------------
# ТАЙНА (Ф203–Ф207): «между нами» — замок печати
# ---------------------------------------------------------------

def test_secret_mark_list_release(home):
    """Ф203/Ф204/Ф205: тайна закрывается, дубликат не плодит записи,
    снятие — по слову Создателя, запись живёт в истории."""
    closed = secret.mark("у Ильи стресс на новой работе")
    assert "закрыла" in closed
    again = secret.mark("у Ильи стресс на новой работе")
    assert "уже под замком" in again
    listed = secret.render_list()
    assert "МЕЖДУ НАМИ" in listed and "у Ильи стресс" in listed
    released = secret.release("стресс на новой работе")
    assert "сняла" in released
    raw = json.loads((Path(config.DATA_DIR) / "secrets.json")
                     .read_text(encoding="utf-8"))
    assert raw and raw[0]["status"] == "released", "история тайн не стёрта"


def test_secret_count_without_text(home):
    """Ф207: счёт тайн — число и возраст, текст не раскрывается
    счётом (закон счёта)."""
    secret.mark("личная просьба Ильи о тишине")
    counted = secret.render_count()
    assert "1 тайн" in counted and "просьба" not in counted


def test_secret_law_of_print_masks_export(home):
    """Ф206, ГЛАВНЫЙ ТАЙНЫ: закон печати — вхождения закрытых тайн
    уезжают в экспорт МАСКОЙ, не текстом; пустота лгала бы
    умолчанием (что реплики пропали) — маска честна."""
    from core import dialogexport
    secret.mark("проект Марфы под кодовым словом Заря")
    turn = ("Создатель: у меня проект Марфы под кодовым словом Заря, "
            "не рассказывай никому")
    printed = dialogexport._turn_text_printable(turn)
    assert secret.MASK in printed
    assert "Заря" not in printed
    assert "не рассказывай никому" in printed   # хвост реплики жив


def test_secret_failure_does_not_break_the_print(home, monkeypatch):
    """Ф206 (броня): сбой комнаты тайн не роняет печать — текст
    уезжает как был (закон №10 р3: страховка не ломает печать)."""
    from core import dialogexport

    def _boom(*a, **k):
        raise RuntimeError("комната тайн упала")

    monkeypatch.setattr("core.secret.mask_for_export", _boom)
    text = "обычная реплика без тайн"
    assert dialogexport._turn_text_printable(text) == text


def test_secret_routes_through_the_gate(agent):
    """ТАЙНА через калитку: «это между нами: …» закрывает, «что между
    нами» показывает список замков."""
    r1 = agent.handle("это между нами: наш разговор о деньгах")
    assert r1.tool_used == "secret" and "закрыла" in r1.text
    r2 = agent.handle("что между нами")
    assert r2.tool_used == "secret" and "МЕЖДУ НАМИ" in r2.text


# ---------------------------------------------------------------
# ПИСЬМО (Ф208–Ф212): капсулы времени
# ---------------------------------------------------------------

def _write_diary_day():
    diary = Path(config.DATA_DIR) / "diary"
    diary.mkdir(parents=True, exist_ok=True)
    (diary / (dt.date.today().isoformat() + ".md")).write_text(
        "утро принесло первую живую пробу голоса\n"
        "- вечер собрал урок о терпении\n", encoding="utf-8")


def test_letter_honest_refusal_without_facts(home):
    """Ф208 (закон фактов): письмо без фактов дня — честный отказ с
    путём лечения, а не выдуманное послание."""
    empty = letter.write(1)
    assert "не из чего родиться" in empty


def test_letter_sealed_until_due(home):
    """Ф208/Ф210 (закон срока): письмо запечатано из фактов, вручается
    ТОЛЬКО в срок — раньше спит с честной датой пробуждения."""
    _write_diary_day()
    sealed = letter.write(3)
    assert "запечатала" in sealed
    early = letter.read_due()
    assert "ещё рано" in early
    items = json.loads((Path(config.DATA_DIR) / "letters.json")
                       .read_text(encoding="utf-8"))
    items[0]["due"] = dt.date.today().isoformat()
    (Path(config.DATA_DIR) / "letters.json").write_text(
        json.dumps(items, ensure_ascii=False), encoding="utf-8")
    delivered = letter.read_due()
    assert "ПИСЬМО" in delivered and "пробу голоса" in delivered


def test_letter_list_and_next_due(home):
    """Ф209/Ф212: спящие с датой, вручённые — в истории; срок
    ближайшей капсулы зовётся честно."""
    _write_diary_day()
    letter.write(2)
    listed = letter.render_list()
    assert "СПЯЩИЕ ПИСЬМА" in listed
    when = letter.render_next_due()
    assert "проснётся" in when


def test_letter_to_self(home):
    """Ф211: письмо СЕБЕ — от меня-сегодняшней мне-будущей, из фактов
    дня; перечитать — значит сверить рост."""
    _write_diary_day()
    to_self = letter.write(7, to="self")
    assert "запечатала" in to_self and "себе-будущей" in to_self
    items = json.loads((Path(config.DATA_DIR) / "letters.json")
                       .read_text(encoding="utf-8"))
    assert items[0]["to"] == "self"


def test_letter_routes_through_the_gate(agent):
    """ПИСЬМО через калитку: «напиши письмо в завтра» — рефлекс;
    «есть ли письма мне» — список капсул."""
    r1 = agent.handle("напиши письмо в завтра")
    assert r1.tool_used == "letter"
    r2 = agent.handle("есть ли письма мне")
    assert r2.tool_used == "letter" and "писем" in r2.text


# ---------------------------------------------------------------
# УГАДАЙКА (Ф213–Ф217): игра из живой памяти
# ---------------------------------------------------------------

@pytest.fixture()
def with_memory(home, monkeypatch):
    """Живая память для игры: известные воспоминания."""
    monkeypatch.setattr(
        "core.memory.Memory",
        lambda *a, **k: FakeMemory(
            ["мы пили чай с мёдом и говорили о море",
             "Илья чинил уши дома весь вечер"]))


def test_riddle_word_hidden_by_mask(with_memory):
    """Ф213: слово спрятано МАСКОЙ в живом воспоминании — игра честная:
    угадывай по контексту; счёт «загадано» растёт."""
    text = riddle.start()
    assert "ЗАГАДКА" in text and "…" in text
    assert "мёдом" in text or "море" in text or "чинил" in text
    data = json.loads((Path(config.DATA_DIR) / "riddle.json")
                      .read_text(encoding="utf-8"))
    assert data["score"]["made"] == 1 and data["current"]["answer"]


def test_riddle_guess_warm_cold_and_win(with_memory):
    """Ф216: точный ответ — победа и счёт; длинная речь — не ответ;
    «почти» не засчитывается победой (угадывай честно)."""
    riddle.start()
    data = json.loads((Path(config.DATA_DIR) / "riddle.json")
                      .read_text(encoding="utf-8"))
    answer = data["current"]["answer"]
    wrong = riddle.guess("неверное слово совсем")
    assert "холодно" in wrong
    speech = riddle.guess("длинная речь вместо слова" * 10)
    assert "речь" in speech
    win = riddle.guess(answer.upper().replace("Ё", "Е"))
    assert "ДА" in win
    data = json.loads((Path(config.DATA_DIR) / "riddle.json")
                      .read_text(encoding="utf-8"))
    assert data["score"]["guessed"] == 1


def test_riddle_hints_finite_and_give_up(with_memory):
    """Ф214/Ф215: подсказки конечны (три — потолок), «сдаюсь» честно
    открывает ответ и растит счёт сдач."""
    riddle.start()
    h1 = riddle.hint()
    assert "первая буква" in h1
    riddle.hint()
    h3 = riddle.hint()
    assert "воспоминание" in h3
    h4 = riddle.hint()
    assert "кончились" in h4
    surrendered = riddle.give_up()
    assert "сдаюсь" not in surrendered and "это «" in surrendered
    data = json.loads((Path(config.DATA_DIR) / "riddle.json")
                      .read_text(encoding="utf-8"))
    assert data["score"]["given_up"] == 1


def test_riddle_honest_refusal_without_memory(home):
    """Ф213 (закон игры): память пуста — честный отказ, а не загадка
    из воздуха."""
    empty = riddle.start()
    assert "загадывать нечего" in empty


def test_riddle_route_only_when_live(agent, monkeypatch):
    """Ф216/калитка: «это <слово>» — маршрут ТОЛЬКО при живой загадке;
    обычная речь («это хорошо!») живёт своей жизнью — мимо игры."""
    monkeypatch.setattr(
        "core.memory.Memory",
        lambda *a, **k: FakeMemory(["мы пили чай с мёдом и говорили о море"]))
    agent.handle("загадай")
    assert riddle.has_live()
    data = json.loads((Path(config.DATA_DIR) / "riddle.json")
                      .read_text(encoding="utf-8"))
    answer = data["current"]["answer"]
    guess = agent.handle("это %s" % answer)
    assert guess.tool_used == "riddle" and "ДА" in guess.text
    # загадка решена — «это …» больше не маршрут игры
    plain = agent.handle("это хорошо")
    assert plain.tool_used != "riddle"
    score = agent.handle("счёт угадаек")
    assert score.tool_used == "riddle" and "СЧЁТ" in score.text


# ---------------------------------------------------------------
# ПРИСТРОЙКА ЦЕЛИКОМ: шесть комнат в статике не рвут закон
# ---------------------------------------------------------------

def test_annex_statics_stay_within_the_law():
    """Система с пристройкой в манифесте — в законе и с запасом:
    преамбула + ядро + запасная доктрина круга 43 << потолка;
    чердак спит (будильник 97% L0 не задет)."""
    sys_tok = config.token_estimate(
        BrainClient.PREAMBLE + "\n" + Agent._static_core())
    budget_l0 = (config.PROMPT_BUDGET_TOKENS
                 - config.token_estimate(BrainClient.PREAMBLE))
    assert sys_tok < budget_l0 * 0.97, (
        "чердак доктрины проснётся на первом старте: %d из L0 %d"
        % (sys_tok, budget_l0))
