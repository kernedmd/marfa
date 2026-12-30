# -*- coding: utf-8 -*-
"""Тесты контура самостройки (круг 57): tick() и щадящий режим.

Без фикстур: временные дома через tempfile, время — явное (now=...),
чтобы лимиты, перерыв и тихий час проверялись честно и одинаково.
"""
import json
import tempfile
from datetime import datetime
from pathlib import Path

from core import selfbuild


def _tick(data, root, when):
    return selfbuild.tick(data_dir=data, logs_dir=root / "logs", now=when)


def test_tick_first_cycle_writes_artifacts():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        status, text = _tick(data, root, datetime(2026, 12, 24, 12, 0))
        assert status == "цикл", text
        reports = list((data / "reports").glob("selfbuild_*.json"))
        assert reports, "отчёт-артефакт не написан"
        rep = json.loads(reports[0].read_text(encoding="utf-8-sig"))
        assert rep["цель"] == "щадящее наблюдение дома"
        assert (root / "journal" / "lessons.json").exists(), "урок не написан"
        assert (root / "logs" / "selfbuild.jsonl").exists(), "лог не написан"
        assert list((data / "diary").glob("*.md")), "дневник не написан"


def test_tick_gentle_mode_defers_implant():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        _tick(data, root, datetime(2026, 12, 24, 12, 0))
        rep_file = list((data / "reports").glob("selfbuild_*.json"))[0]
        rep = json.loads(rep_file.read_text(encoding="utf-8-sig"))
        assert any("отложено" in str(x) for x in rep["что_сделала"]), rep["что_сделала"]


def test_tick_respects_cooldown():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        s1, _ = _tick(data, root, datetime(2026, 12, 24, 8, 0))
        s2, why2 = _tick(data, root, datetime(2026, 12, 24, 8, 5))
        assert s1 == "цикл"
        assert s2 == "отказ" and "перерыв" in why2, why2


def test_tick_daily_limit_three():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        times = [datetime(2026, 12, 24, 8, 0), datetime(2026, 12, 24, 10, 30),
                 datetime(2026, 12, 24, 13, 0), datetime(2026, 12, 24, 15, 30)]
        statuses = [_tick(data, root, t)[0] for t in times]
        assert statuses == ["цикл", "цикл", "цикл", "отказ"], statuses


def test_tick_quiet_hour():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        status, why = _tick(data, root, datetime(2026, 12, 24, 2, 0))
        assert status == "отказ" and "тихий час" in why, why


def test_tick_stop_word_silences():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        selfbuild.set_stopped(True, data_dir=data)
        status, why = _tick(data, root, datetime(2026, 12, 24, 12, 0))
        assert status == "отказ" and "стоп-слово" in why, why


def test_tick_takes_top_weak_spot():
    with tempfile.TemporaryDirectory(prefix="sb_tick_") as _t:
        root = Path(_t)
        data = root / "data"
        data.mkdir(exist_ok=True)
        selfbuild.add_weak_spot("шаткая ступень", "для проверки выбора",
                                priority=5, data_dir=data)
        status, text = _tick(data, root, datetime(2026, 12, 24, 12, 0))
        assert status == "цикл", text
        rep_file = list((data / "reports").glob("selfbuild_*.json"))[0]
        rep = json.loads(rep_file.read_text(encoding="utf-8-sig"))
        assert rep["цель"] == "недуг №1: шаткая ступень", rep["цель"]
