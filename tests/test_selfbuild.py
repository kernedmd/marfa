# -*- coding: utf-8 -*-
# Тесты круга 55: движок самостройки (зоны, лимиты, вето, стоп-слово,
# лог, отчёт, урок, слабые места, дневник, цикл). Без фикстур —
# работают и под pytest, и под раннером круга 53.
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import selfbuild as sb


def _tmp():
    d = tempfile.TemporaryDirectory()
    return d, Path(d.name) / "data", Path(d.name) / "logs"


# ---- зоны ----
def test_zone_green():
    assert sb.zone_of("data/x.json") == "зелёная"
    assert sb.zone_of("journal/lessons.json") == "зелёная"
    assert sb.zone_of("core/customtools/camera.py") == "зелёная"
    assert sb.zone_of("scripts/helper.py") == "зелёная"
    assert sb.zone_of("data") == "зелёная"


def test_zone_yellow():
    assert sb.zone_of("core/agent.py") == "жёлтая"
    assert sb.zone_of("web/app.py") == "жёлтая"
    assert sb.zone_of("sensors/mic.py") == "жёлтая"
    assert sb.zone_of("evolution/lessons.py") == "жёлтая"


def test_zone_red_files():
    for f in sb.RED_FILES:
        assert sb.zone_of(f) == "красная", f


def test_zone_red_safety_and_installers():
    assert sb.zone_of("safety/guard.py") == "красная"
    assert sb.zone_of("safety/anything.py") == "красная"
    assert sb.zone_of("scripts/install_all.py") == "красная"
    assert sb.zone_of("scripts/setup_дом.py") == "красная"


def test_zone_unknown_is_red():
    assert sb.zone_of("C:/Windows/system32/x.py") == "красная"
    assert sb.zone_of("взятка/деньги.py") == "красная"
    assert sb.zone_of("") == "красная"


def test_zone_backslashes_and_absolute():
    assert sb.zone_of("core\\identity.py") == "красная"
    assert sb.zone_of(str(sb.HOME / "core" / "config.py")) == "красная"
    assert sb.zone_of(str(sb.HOME / "data" / "x.json")) == "зелёная"


# ---- вето ----
def test_veto_red():
    ask, reason = sb.veto("core/config.py")
    assert ask and "красная" in reason


def test_veto_green_yellow():
    assert sb.veto("data/report.json") == (False, "")
    assert sb.veto("core/agent.py") == (False, "")


# ---- тихий час ----
def test_quiet_hours():
    assert sb.quiet_now(datetime(2026, 12, 23, 2, 0))
    assert sb.quiet_now(datetime(2026, 12, 23, 1, 30))
    assert sb.quiet_now(datetime(2026, 12, 23, 6, 59))
    assert not sb.quiet_now(datetime(2026, 12, 23, 7, 0))
    assert not sb.quiet_now(datetime(2026, 12, 23, 1, 29))
    assert not sb.quiet_now(datetime(2026, 12, 23, 15, 0))


# ---- лимиты ----
def test_can_start_fresh():
    d, data, logs = _tmp()
    try:
        assert sb.can_start(datetime(2026, 12, 23, 12, 0), data_dir=data) == (True, "")
    finally:
        d.cleanup()


def test_can_start_stopflag():
    d, data, logs = _tmp()
    try:
        sb.set_stopped(True, data_dir=data)
        ok, why = sb.can_start(datetime(2026, 12, 23, 12, 0), data_dir=data)
        assert not ok and "стоп" in why
        sb.set_stopped(False, data_dir=data)
        assert sb.can_start(datetime(2026, 12, 23, 12, 0), data_dir=data)[0]
    finally:
        d.cleanup()


def test_can_start_quiet_and_critical():
    d, data, logs = _tmp()
    try:
        ok, why = sb.can_start(datetime(2026, 12, 23, 3, 0), data_dir=data)
        assert not ok and "тихий" in why
        assert sb.can_start(datetime(2026, 12, 23, 3, 0), critical=True, data_dir=data)[0]
    finally:
        d.cleanup()


def test_cooldown_two_hours():
    d, data, logs = _tmp()
    try:
        sb.register_start("цель", datetime(2026, 12, 23, 10, 0, 0), data)
        ok, why = sb.can_start(datetime(2026, 12, 23, 11, 0), data_dir=data)
        assert not ok and "перерыв" in why
        assert sb.can_start(datetime(2026, 12, 23, 12, 0, 1), data_dir=data)[0]
    finally:
        d.cleanup()


def test_daily_limit_three():
    d, data, logs = _tmp()
    try:
        for t in (10, 12, 14):
            sb.register_start("цель", datetime(2026, 12, 23, t, 1, 0), data)
        ok, why = sb.can_start(datetime(2026, 12, 23, 16, 30), data_dir=data)
        assert not ok and "лимит" in why
        ok2, why2 = sb.can_start(datetime(2026, 12, 24, 9, 0), data_dir=data)
        assert ok2, why2
    finally:
        d.cleanup()


# ---- стоп-слово ----
def test_stop_start_words():
    assert sb.is_stop_command("Стоп самостройка!")
    assert sb.is_stop_command("стоп самостройку")
    assert not sb.is_stop_command("старт самостройка")
    assert sb.is_start_command("СТАРТ САМОСТРОЙКА")
    assert not sb.is_stop_command("как погода?")
    assert not sb.is_start_command("стоп самостройка")


# ---- лог ----
def test_log_event_jsonl():
    d, data, logs = _tmp()
    try:
        sb.log_event("начало", goal="цель", detail="core/x.py", logs_dir=logs)
        sb.log_event("отчёт", goal="цель", result="готово", logs_dir=logs)
        p = logs / "selfbuild.jsonl"
        lines = p.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 2
        rec = json.loads(lines[0])
        assert rec["событие"] == "начало" and rec["цель"] == "цель" and rec["ts"]
    finally:
        d.cleanup()


# ---- отчёт ----
def test_write_report():
    d, data, logs = _tmp()
    try:
        name = sb.write_report("нашла", "сделала", "сработало", "урок",
                               ["data/patches/0001"], "цель", data_dir=data)
        assert name.startswith("selfbuild_") and name.endswith(".json")
        rep = json.loads((data / "reports" / name).read_text(encoding="utf-8"))
        assert rep["цель"] == "цель"
        assert rep["что_нашла"] == "нашла"
        assert rep["артефакты"] == ["data/patches/0001"]
    finally:
        d.cleanup()


# ---- слабые места ----
def test_weak_spots():
    d, data, logs = _tmp()
    try:
        sb.add_weak_spot("repeat_guard мешает", "старый гарда", 1, data)
        sb.add_weak_spot("read_file спотыкается", "кодировка", 3, data)
        assert len(sb.open_weak_spots(data_dir=data)) == 2
        top = sb.claim_top_weak_spot(data_dir=data)
        assert top["слабое_место"] == "read_file спотыкается"
        assert sb.close_weak_spot(top["id"], data_dir=data)
        assert len(sb.open_weak_spots(data_dir=data)) == 1
    finally:
        d.cleanup()


def test_claim_top_empty():
    d, data, logs = _tmp()
    try:
        assert sb.claim_top_weak_spot(data_dir=data) is None
    finally:
        d.cleanup()


# ---- дневник ----
def test_diary_line():
    d, data, logs = _tmp()
    try:
        name = sb.diary_line("починила батарею", datetime(2026, 12, 23, 14, 5), data)
        assert name == "2026-12-23.md"
        body = (data / "diary" / name).read_text(encoding="utf-8")
        assert "- 14:05 — починила батарею" in body
    finally:
        d.cleanup()


# ---- урок-адаптер ----
def test_lesson_list_format():
    d, data, logs = _tmp()
    try:
        journal = data.parent / "journal"
        journal.mkdir(parents=True, exist_ok=True)
        (journal / "lessons.json").write_text(
            json.dumps([{"kind": "старый", "text": "было", "ts": "2026-12-01 10:00:00"}],
                       ensure_ascii=False), encoding="utf-8")
        entry = sb.write_lesson("самостройка", "урок круга 55", data)
        assert set(entry) == {"kind", "text", "ts"}
        items = json.loads((journal / "lessons.json").read_text(encoding="utf-8"))
        assert len(items) == 2 and items[-1]["text"] == "урок круга 55"
    finally:
        d.cleanup()


def test_lesson_dict_format():
    d, data, logs = _tmp()
    try:
        journal = data.parent / "journal"
        journal.mkdir(parents=True, exist_ok=True)
        (journal / "lessons.json").write_text(
            json.dumps({"lessons": []}, ensure_ascii=False), encoding="utf-8")
        sb.write_lesson("самостройка", "урок", data)
        obj = json.loads((journal / "lessons.json").read_text(encoding="utf-8"))
        assert len(obj["lessons"]) == 1
    finally:
        d.cleanup()


def test_lesson_missing_file():
    d, data, logs = _tmp()
    try:
        sb.write_lesson("самостройка", "первый урок", data)
        items = json.loads((data.parent / "journal" / "lessons.json").read_text(encoding="utf-8"))
        assert isinstance(items, list) and len(items) == 1
    finally:
        d.cleanup()


# ---- цикл ----
def test_begin_cycle_ok():
    d, data, logs = _tmp()
    try:
        ok, why = sb.begin_cycle("починить батарею", "core/agent.py",
                                 datetime(2026, 12, 23, 12, 0), data, logs)
        assert ok, why
        st = sb.load_state(data)
        assert st["цель"] == "починить батарею" and st["последний_старт"]
        lines = (logs / "selfbuild.jsonl").read_text(encoding="utf-8").splitlines()
        assert any(json.loads(x)["событие"] == "начало" for x in lines)
    finally:
        d.cleanup()


def test_begin_cycle_veto():
    d, data, logs = _tmp()
    try:
        ok, why = sb.begin_cycle("тронуть конфиг", "core/config.py",
                                 datetime(2026, 12, 23, 12, 0), data, logs)
        assert not ok and "опасен" in why and "Продолжить?" in why
        lines = (logs / "selfbuild.jsonl").read_text(encoding="utf-8").splitlines()
        assert any(json.loads(x)["событие"] == "вето" for x in lines)
        assert "последний_старт" not in sb.load_state(data)
    finally:
        d.cleanup()


def test_finish_cycle():
    d, data, logs = _tmp()
    try:
        sb.begin_cycle("цель", "core/agent.py", datetime(2026, 12, 23, 12, 0), data, logs)
        rep = sb.finish_cycle("цель", "нашла", "сделала", "сработало", "урок",
                              ["data/patches/0001"], data, logs)
        assert (data / "reports" / rep).exists()
        lessons = json.loads((data.parent / "journal" / "lessons.json").read_text(encoding="utf-8"))
        assert lessons[-1]["text"] == "урок"
        lines = (logs / "selfbuild.jsonl").read_text(encoding="utf-8").splitlines()
        assert any(json.loads(x)["событие"] == "отчёт" for x in lines)
    finally:
        d.cleanup()
