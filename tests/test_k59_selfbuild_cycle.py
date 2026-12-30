# -*- coding: utf-8 -*-
'КРУГ 59: рабочий контур автоправки — очередь переезжает в конвейер.'
import json
from datetime import datetime
from pathlib import Path

import core.selfbuild as sb


def _свежая_песочница(tmp_path):
    data = tmp_path / "data"
    logs = tmp_path / "logs"
    data.mkdir(exist_ok=True)
    logs.mkdir(exist_ok=True)
    sb.save_state({"автоправка": True}, data)
    return data, logs


def test_queue_finding_becomes_real_edit(tmp_path, monkeypatch):
    data, logs = _свежая_песочница(tmp_path)
    номер = sb._queue_add("scripts/k59_demo.py: добавить функцию привет", data)
    assert номер is not None
    monkeypatch.setattr(sb, "_аспект_дело", lambda *a, **k: [])
    monkeypatch.setattr(sb, "veto", lambda п: (False, ""))
    monkeypatch.setattr(sb, "begin_cycle", lambda *a, **k: (True, "ок"))
    monkeypatch.setattr(sb, "close_weak_spot", lambda *a, **k: None)
    monkeypatch.setattr("core.repair.self_write_resolution",
                        lambda: {"enabled": True})
    monkeypatch.setattr("core.repair.make_patch",
                        lambda цель, треб: "патч №42 ГОТОВ: песочница")
    monkeypatch.setattr("core.repair.self_apply",
                        lambda n: "патч №%d ВНЕДРЁН мною" % n)
    итог = sb.tick_work(datetime(2026, 12, 28, 12, 0), data_dir=data,
                        logs_dir=logs)
    assert isinstance(итог, str), итог
    items = json.loads(sb._queue_file(data).read_text(encoding="utf-8-sig"))
    assert items[0]["статус"] == "сделано", items[0]
    журнал = (Path(logs) / "selfbuild.jsonl").read_text(encoding="utf-8")
    assert "ВНЕДРЁН" in журнал, журнал[-400:]


def test_red_patch_does_not_close_case(tmp_path, monkeypatch):
    data, logs = _свежая_песочница(tmp_path)
    sb._queue_add("scripts/k59_demo2.py: добавить функцию прощай", data)
    monkeypatch.setattr(sb, "_аспект_дело", lambda *a, **k: [])
    monkeypatch.setattr(sb, "veto", lambda п: (False, ""))
    monkeypatch.setattr(sb, "begin_cycle", lambda *a, **k: (True, "ок"))
    monkeypatch.setattr("core.repair.self_write_resolution",
                        lambda: {"enabled": True})
    monkeypatch.setattr("core.repair.make_patch",
                        lambda цель, треб: "патч №43 ГОТОВ: x")
    monkeypatch.setattr("core.repair.self_apply",
                        lambda n: "патч №%d не внедряется: старт красный" % n)
    sb.tick_work(datetime(2026, 12, 28, 12, 0), data_dir=data, logs_dir=logs)
    items = json.loads(sb._queue_file(data).read_text(encoding="utf-8-sig"))
    assert items[0]["статус"] == "открыто", items[0]
    журнал = (Path(logs) / "selfbuild.jsonl").read_text(encoding="utf-8")
    assert "не внедряется" in журнал, журнал[-400:]
