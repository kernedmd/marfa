# -*- coding: utf-8 -*-
"""Тесты Ф75 «расписание» + Эволюционер v0 «журнал уроков» (Круг Д).

Расписание: daily/weekly/interval, идемпотентность (один день — один
запуск), падение работы не роняет тик, состояние переживает рестарт.
Журнал: запись/чтение/дайджест, проводы агента в уроки.
"""
import datetime as dt
import json

import pytest

from core import config
from core.schedule import Scheduler, job
from evolution import journal


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "SCHEDULE_STATE_FILE", tmp_path / "data" / "schedule_state.json")
    monkeypatch.setattr(config, "EVOLUTION_DIR", tmp_path / "data" / "evolution")
    # КРУГ 40 (№479): журнал событий переехал из data\evolution (мозг
    # мог затереть его write_file'ом) под замок стража — в journal\
    monkeypatch.setattr(config, "JOURNAL_DIR", tmp_path / "journal")
    monkeypatch.setattr(config, "EARS_LOG_FILE", tmp_path / "logs" / "ears_log.jsonl")
    config.ensure_dirs()
    yield tmp_path


@pytest.fixture()
def sched(home):
    return Scheduler()


# ---------- расписание ----------

def test_daily_job_runs_once_per_day(sched):
    ran = []
    j = job("t", "daily", at="08:00", what="тест", run=lambda: ran.append(1))
    at8 = dt.datetime(2026, 11, 21, 8, 0)
    assert sched.due(at8, [j]) == [j]              # пора
    res = sched.tick(at8, [j])
    assert res[0]["ok"] and len(ran) == 1
    assert sched.due(dt.datetime(2026, 11, 21, 9, 30), [j]) == []   # второй раз — нет
    assert sched.due(dt.datetime(2026, 11, 22, 8, 1), [j]) == [j]   # завтра — снова


def test_daily_job_not_due_before_slot(sched):
    j = job("t", "daily", at="08:00", what="тест", run=lambda: None)
    assert sched.due(dt.datetime(2026, 11, 21, 7, 59), [j]) == []
    # но вчерашний незапущенный — догоняет сегодня
    assert sched.due(dt.datetime(2026, 11, 21, 12, 0), [j]) == [j]


def test_interval_job(sched):
    calls = []
    j = job("t", "interval", every=60, what="тест", run=lambda: calls.append(1))
    t0 = dt.datetime(2026, 11, 21, 10, 0, 0)
    sched.tick(t0, [j])
    assert len(calls) == 1
    assert sched.due(t0 + dt.timedelta(seconds=30), [j]) == []
    assert sched.due(t0 + dt.timedelta(seconds=61), [j]) == [j]


def test_weekly_job_only_on_day(sched):
    j = job("t", "weekly", weekday="sun", at="23:00", what="тест",
            run=lambda: None)
    # 21.11.2026 — суббота. Состояния нет: ближайшее прошлое вс 23:00 (15.11)
    # не отработано — честный догон, работа пора.
    sat = dt.datetime(2026, 11, 21, 12, 0)
    assert sched.due(sat, [j]) == [j]
    sched.tick(sat, [j])
    # новое вхождение — завтра вс 22.11 23:00: до него тишина
    assert sched.due(dt.datetime(2026, 11, 22, 22, 59), [j]) == []
    assert sched.due(dt.datetime(2026, 11, 22, 23, 1), [j]) == [j]
    sched.tick(dt.datetime(2026, 11, 22, 23, 1), [j])
    # всю следующую неделю — не пора
    assert sched.due(dt.datetime(2026, 11, 27, 23, 1), [j]) == []
    assert sched.due(dt.datetime(2026, 11, 29, 23, 1), [j]) == [j]  # следующее вс


def test_failing_job_does_not_break_tick(sched):
    def boom():
        raise RuntimeError("хлопок")

    ok_ran = []
    jobs = [job("bad", "interval", every=60, what="падает", run=boom),
            job("good", "interval", every=60, what="живёт",
                run=lambda: ok_ran.append(1))]
    res = sched.tick(dt.datetime(2026, 11, 21, 10, 0), jobs)
    by_id = {r["id"]: r for r in res}
    assert by_id["bad"]["ok"] is False and "хлопок" in by_id["bad"]["error"]
    assert by_id["good"]["ok"] is True and len(ok_ran) == 1


def test_state_survives_restart(sched, home):
    calls = []
    j = job("t", "daily", at="08:00", what="тест", run=lambda: calls.append(1))
    sched.tick(dt.datetime(2026, 11, 21, 8, 0), [j])
    # новый объект (рестарт службы) — читает то же состояние
    sched2 = Scheduler()
    assert sched2.due(dt.datetime(2026, 11, 21, 10, 0), [j]) == []
    assert len(calls) == 1


def test_broken_state_file_is_fresh_start(sched, home):
    config.SCHEDULE_STATE_FILE.write_text("{битый", encoding="utf-8")
    j = job("t", "interval", every=60, what="тест", run=lambda: None)
    assert sched.due(dt.datetime(2026, 11, 21, 10, 0), [j]) == [j]


def test_job_with_now_gets_tick_time(sched, home):
    """Урок 22.11: работа с параметром now живёт во времени ТИКА, а не
    реальных часов. План, построенный по сегодняшним часам в момент
    фиктивного «вчера», — работа из другого дня; тест, зелёный только
    в свою дату, — не тест (та же болезнь, что и с портами 21.11)."""
    seen = []

    def careful(now):
        seen.append(now)

    j = job("t-now", "daily", at="08:00", what="видит время тика",
            run=careful)
    tick_at = dt.datetime(2026, 11, 21, 9, 0)
    sched.tick(tick_at, [j])
    assert seen == [tick_at]

    plain = []
    j2 = job("t-plain", "interval", every=60, what="без now — как раньше",
             run=lambda: plain.append(1))
    sched.tick(tick_at, [j2])
    assert plain == [1]


# ---------- журнал уроков ----------

def test_lesson_written_and_read(home):
    assert journal.log_lesson("мозг-недоступен", "таймаут 120 с") is True
    recs = journal.recent()
    assert recs and recs[-1]["kind"] == "мозг-недоступен"
    assert "таймаут" in recs[-1]["text"]
    assert recs[-1]["ts"].startswith("20")


def test_unknown_kind_is_kept_normalized(home):
    """КРУГ 40 (№445): сорта ОТКРЫТЫ. Прежде закрытый KINDS из 8 имён
    сваливал ~30 живых сортов в безликое «прочее» — метрика эволюции
    была слепа. Теперь незнакомый сорт живёт под своим именем, а
    « Страж-Отказ » и «страж-отказ» — один сорт (нормализация)."""
    journal.log_lesson("пришельцы", "нечто")
    assert journal.recent()[-1]["kind"] == "пришельцы"
    journal.log_lesson("  Страж-Отказ  ", "путь")
    assert journal.recent()[-1]["kind"] == "страж-отказ"
    journal.log_lesson("", "пустой сорт")
    assert journal.recent()[-1]["kind"] == "прочее"   # пусто — честное «прочее»


def test_real_house_kinds_survive(home):
    """№445: живые сорта дома (агент/ремонт/руки/моторика/мастерская)
    больше не стираются в «прочее» — digest различает болезни."""
    for kind in ("сенсор-упал", "быстрая-упала", "кодер-брак",
                 "руки-не-видят", "мастерская-завис", "мозг-попугай"):
        assert journal.log_lesson(kind, "живой сорт") is True
    d = journal.digest(days=7)
    for kind in ("сенсор-упал", "быстрая-упала", "кодер-брак",
                 "руки-не-видят", "мастерская-завис", "мозг-попугай"):
        assert d.get(kind) == 1, "сорт съело «прочее»: " + kind
    assert d.get("прочее") is None


def test_repeat_cooldown_brakes_twins(home, monkeypatch):
    """КРУГ 40 (№455): близнец в течение часа не пишется — упавший
    сенсор не раздувает журнал тысячами одинаковых строк."""
    monkeypatch.setattr(journal, "_last_seen", {})   # чистый тормоз
    assert journal.log_lesson("сенсор-упал", "глаза: беда") is True
    assert journal.log_lesson("сенсор-упал", "глаза: беда") is False  # близнец
    assert journal.log_lesson("сенсор-упал", "глаза: другая беда") is True
    assert len(journal.recent()) == 2


def test_recent_bounds_are_honest(home):
    """КРУГ 40 (№456): recent(0) прежде отдавал ВЕСЬ журнал ([-0:] —
    ловушка среза). Теперь: 0 — пусто, None — норма, мусор — норма."""
    journal.log_lesson("страж-отказ", "а")
    journal.log_lesson("страж-отказ", "б")
    assert journal.recent(0) == []
    assert journal.recent(-5) == []
    assert len(journal.recent(None)) == 2
    assert len(journal.recent(1)) == 1


def test_digest_days_validated_and_iso_parsed(home):
    """КРУГ 40 (№469/470): days<=0 не молчит загадочно (клампится к 1);
    штампы с микросекундами и часовым поясом раньше выпадали из окна —
    теперь даты парсятся честно."""
    import datetime as dt
    journal.log_lesson("страж-отказ", "в окне")
    # запись с микросекундами и смещением — прежний лексикографический
    # подсчёт её терял
    rec = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(),
           "kind": "ошибка-глаз", "text": "живая микросекунда"}
    from core import loghygiene
    loghygiene.append_line(journal.journal_path(),
                           json.dumps(rec, ensure_ascii=False) + "\n")
    d = journal.digest(days=0)      # 0 — не «горизонт сейчас», а 1 день
    assert d.get("страж-отказ") == 1
    assert d.get("ошибка-глаз") == 1
    assert journal.digest(days=-7).get("ошибка-глаз") == 1


def test_writer_goes_through_rotation_door(home, monkeypatch):
    """КРУГ 40 (№454, Ф96): журнал — копилка, пишет через ЕДИНУЮ дверь
    loghygiene.append_line: дороже порога — закрывается в архив, как у
    brain/ears/monitor/repair/hands. Прежде — единственный писатель
    дома мимо двери, рост без потолка."""
    monkeypatch.setattr(config, "LOG_ROTATE_BYTES", 200)
    for i in range(12):
        journal.log_lesson("прочее", "строка номер %d для ротации" % i)
    p = journal.journal_path()
    assert p.name == "events.jsonl"
    from core import loghygiene
    arcs = loghygiene.recent_paths(p)
    assert any(".1." in a.name for a in arcs), "ротация не случилась — журнал мимо двери Ф96"
    # и «сегодня» читается через Ф98: recent видит свежие записи
    assert journal.recent(3), "читатель ослеп после ротации"


def test_events_migrated_from_data_evolution(home, monkeypatch):
    r"""КРУГ 40 (№479): старый data\evolution\journal.jsonl (мозго-стираемый)
    переезжает под замок journal\events.jsonl при первом касании —
    история ошибок не теряется."""
    legacy = config.EVOLUTION_DIR / "journal.jsonl"
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text(json.dumps(
        {"ts": "2026-11-01T10:00:00", "kind": "страж-отказ",
         "text": "история переживает переезд"}, ensure_ascii=False) + "\n",
        encoding="utf-8")
    monkeypatch.setattr(journal, "_migrated", False)   # переезд — в этом доме
    assert journal.log_lesson("прочее", "первая запись на новом месте") is True
    new = journal.journal_path()
    assert new.is_file() and not legacy.exists()
    texts = [r["text"] for r in journal.recent(50)]
    assert any("переезд" in t for t in texts), "старая история потерялась"
    assert any("новом месте" in t for t in texts)


def test_guard_denies_writing_events_journal(home):
    """КРУГ 40 (№479): journal/ — неприкосновенен (круг 37): мозг не
    может затереть историю собственных ошибок write_file'ом."""
    from safety import guard
    v = guard.check_path(journal.journal_path(), mode="write")
    assert not v.allowed() and v.rule == "path.immutable"


def test_digest_counts_by_kind(home):
    journal.log_lesson("страж-отказ", "путь вне дома")
    journal.log_lesson("страж-отказ", "снова путь")
    journal.log_lesson("мозг-недоступен", "спит")
    d = journal.digest(days=7)
    assert d.get("страж-отказ") == 2 and d.get("мозг-недоступен") == 1


def test_repeated_groups_feed_the_bridge(home, monkeypatch):
    """КРУГ 40 (№446): repeated() — топливо моста «событие → правило»:
    три близнеца за окно = системная беда, не шум."""
    import datetime as dt
    monkeypatch.setattr(journal, "_last_seen", {})
    # тормоз не пускает близнецов подряд — пишем «вручную» три штампа
    # в один час (сбой реальный: рестарты процесса сбрасывают тормоз)
    from core import loghygiene
    for i in range(3):
        loghygiene.append_line(
            journal.journal_path(),
            json.dumps({"ts": dt.datetime.now().isoformat(timespec="seconds"),
                        "kind": "сенсор-упал", "text": "глаза: одна и та же беда"},
                       ensure_ascii=False) + "\n")
    groups = journal.repeated(window_hours=24, min_count=3)
    assert any(g["kind"] == "сенсор-упал" and g["count"] == 3
               for g in groups)
    assert journal.repeated(window_hours=24, min_count=4) == []


def test_agent_brain_failure_is_a_lesson(home):
    """Мозг упал — урок записан, дом ответил честно, не упал."""
    from core.agent import Agent

    class DeadBrain:
        def ask_json(self, *a, **k):      # noqa: ANN002, ANN003
            raise RuntimeError("нет ответа от 8082")

    agent = Agent(brain=DeadBrain(), memory=None, doctrine="")
    reply = agent.handle("расскажи о законах дома")
    assert "мозг недоступен" in reply.text
    kinds = [r["kind"] for r in journal.recent()]
    assert "мозг-недоступен" in kinds


def test_agent_unknown_tool_is_a_lesson(home):
    from core.agent import Agent

    class WeirdBrain:
        def ask_json(self, *a, **k):      # noqa: ANN002, ANN003
            return {"action": {"tool": "телепорт", "args": {}}}

    agent = Agent(brain=WeirdBrain(), memory=None, doctrine="")
    reply = agent.handle("перенеси меня")
    assert "неизвестный инструмент" in reply.text
    kinds = [r["kind"] for r in journal.recent()]
    assert "неизвестный-инструмент" in kinds
