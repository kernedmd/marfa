# -*- coding: utf-8 -*-
"""Круг 52 — тесты движка задач (ТЗ «Живой диалог, задачи и ответы», 3.2 и 3.4).

Проверяют каноны: файл в data/, запись сразу, одна активная задача,
отчёт всегда, R11, черновики, чекпоинт, бюджет контекста.
"""
import json

import pytest

from core import tasks


@pytest.fixture
def store(tmp_path, monkeypatch):
    f = tmp_path / "tasks.json"
    monkeypatch.setattr(tasks, "TASKS_FILE", str(f))
    return f


def test_file_lives_in_data_zone(monkeypatch):
    monkeypatch.setattr(tasks, "TASKS_FILE", None)
    p = tasks._tasks_file()
    assert p.name == "tasks.json"
    assert "data" in [part.lower() for part in p.parts]


def test_start_sets_first_step_current_and_saves(store):
    res = tasks.start("проверить глаза и камеру", ["health", "camera", "отчёт"])
    assert res["ok"]
    t = res["task"]
    assert t["status"] == "in_work"
    assert t["steps"][0]["status"] == "current"
    assert t["steps"][1]["status"] == "pending"
    assert store.exists()          # запись — сразу, до тяжёлых действий
    on_disk = json.loads(store.read_text(encoding="utf-8"))
    assert on_disk["tasks"][0]["id"] == t["id"]


def test_new_task_cancels_previous_with_report(store):
    a = tasks.start("задача А", ["шаг"])["task"]
    b = tasks.start("задача Б", ["шаг"])["task"]
    a2 = tasks.get(a["id"])
    assert a2["status"] == "cancelled"
    assert a2["report"]["status"] == "cancelled"
    assert "Вытеснена" in a2["report"]["summary"]
    assert tasks.active()["id"] == b["id"]


def test_continue_resumes_from_current_step_not_from_scratch(store):
    tasks.start("проверить глаза и камеру", ["health", "camera", "отчёт"])
    tasks.step_done(0, note="health ок")
    res = tasks.continue_active()
    assert res["ok"]
    assert res["step_index"] == 1
    assert res["step"]["name"] == "camera"
    assert res["task"]["steps"][0]["status"] == "done"


def test_pause_resume_checkpoint_survives_restart(store):
    tasks.start("проверить глаза и камеру", ["health", "camera", "отчёт"])
    tasks.step_done(0)
    r = tasks.pause("жду подтверждения")
    assert r["ok"] and r["task"]["status"] == "paused"
    # «рестарт панели» — это просто новый вызов: файл и есть память
    r2 = tasks.resume()
    assert r2["ok"]
    assert r2["checkpoint"]["step_index"] == 1
    res = tasks.continue_active()
    assert res["step_index"] == 1        # с чекпоинта, не с нуля


def test_finish_done_without_artifacts_is_failed_r11(store):
    tasks.start("проверить камеру", ["camera"])
    r = tasks.finish("готово")
    assert r["report"]["status"] == "failed"
    assert "R11" in r["report"]["summary"]
    assert tasks.active() is None


def test_finish_done_with_artifact(store):
    tasks.start("проверить камеру", ["camera"])
    tasks.step_done(0, artifact="logs/camera_check.log")
    r = tasks.finish("камера отвечает")
    assert r["report"]["status"] == "done"
    assert r["report"]["artifacts"] == ["logs/camera_check.log"]


def test_cancel_gives_report(store):
    tasks.start("что-то", ["шаг"])
    r = tasks.cancel("не надо")
    assert r["ok"]
    assert r["report"]["status"] == "cancelled"
    assert tasks.active() is None


def test_draft_inbox_limit_five(store):
    for i in range(5):
        assert tasks.draft("надо бы №%d" % i)["ok"]
    r6 = tasks.draft("шестой")
    assert not r6["ok"]
    assert "инбокс" in r6["reason"]
    assert len(tasks.drafts()) == 5
    did = tasks.drafts()[0]["id"]
    r = tasks.take_draft(did, steps=["сделать"])
    assert r["ok"] and r["task"]["status"] == "in_work"
    assert len(tasks.drafts()) == 4


def test_progress_line_single_line_snapshot_three_fields(store):
    tasks.start("проверить камеру", ["health", "camera", "отчёт"])
    line = tasks.progress_line()
    assert line and "\n" not in line
    snap = tasks.snapshot_for_context()
    assert len(snap) == 3
    assert set(snap.keys()) == {"task", "goal", "step"}


def test_atomic_write_leaves_no_tmp(store):
    tasks.start("а", ["шаг"])
    tasks.step_done(0)
    tasks.pause("тише")
    leftovers = [p.name for p in store.parent.iterdir() if p.name.endswith(".tmp")]
    assert leftovers == []


def test_step_failed_and_retry(store):
    tasks.start("проверить", ["health", "camera"])
    r = tasks.step_failed(0, reason="глаза не отвечают")
    assert r["task"]["steps"][0]["status"] == "failed"
    assert "глаза" in r["task"]["steps"][0]["note"]
    r2 = tasks.retry_step(0)
    assert r2["task"]["steps"][0]["status"] == "current"


def test_stale_minutes_defined(store):
    tasks.start("висим", ["шаг"])
    m = tasks.stale_minutes()
    assert m is not None and m >= 0
