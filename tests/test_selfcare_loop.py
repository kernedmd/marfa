# -*- coding: utf-8 -*-
r"""tests/test_selfcare_loop.py — Путь 3, Этап 3: цикл самоинициации.

Приёмка ТЗ (дословно):
- уши упали -> через 5-10 минут они перезапускаются автоматически;
- в журнале эволюционера появляется
  {"ts": "...", "event": "heal", "service": "ears", "result": "ok"};
- мозг не перезапускается чаще раза в 30 минут.
"""
import datetime as dt
import json

import pytest

from core import config, doctor, selfcare_loop

T0 = dt.datetime(2026, 12, 14, 10, 0, 0)


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(config, "EARS_STATUS_FILE",
                        tmp_path / "data" / "ears_status.json")
    monkeypatch.setattr(config, "DRIVE_STATUS_FILE",
                        tmp_path / "data" / "drive_status.json")
    monkeypatch.setattr(config, "DOCTOR_STATE_FILE",
                        tmp_path / "data" / "doctor_state.json")
    monkeypatch.setattr(config, "JOURNAL_DIR", tmp_path / "journal")
    monkeypatch.setattr(config, "SELFCARE_JOURNAL_FILE",
                        tmp_path / "journal" / "selfcare.jsonl")
    monkeypatch.setattr(config, "EVOLUTION_DIR",
                        tmp_path / "data" / "evolution")
    monkeypatch.setattr(config, "BRAIN_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(doctor, "START_CONFIG_FILE",
                        tmp_path / "start_marfa.json")
    # спавн мочим: живых процессов в тестах не поднимаем
    monkeypatch.setattr(doctor, "_spawn", lambda cmd: None)
    config.ensure_dirs()
    # команды лечения есть — лечить ЕСТЬ ЧЕМ (start_marfa.json дом.)
    (tmp_path / "start_marfa.json").write_text(json.dumps({
        "ears_cmd": "venv\\Scripts\\python.exe sensors\\ears.py --service",
        "brain_cmd": "llama-server --port 8082",
    }, ensure_ascii=False), encoding="utf-8")
    yield tmp_path


def _dead_ears(home):
    home.joinpath("data").mkdir(parents=True, exist_ok=True)
    home.joinpath("data", "ears_status.json").write_text(
        json.dumps({"ts": (T0 - dt.timedelta(hours=2)).isoformat(
            timespec="seconds")}), encoding="utf-8")


def _journal(home):
    p = home / "journal" / "selfcare.jsonl"
    if not p.exists():
        return []
    return [json.loads(line) for line in
            p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _journal_for(home, service):
    return [e for e in _journal(home) if e["service"] == service]


# ---------- ПРИЁМКА ТЗ: уши поднялись сами, запись в журнале ----------
def test_ears_heal_themselves_and_journal(home):
    _dead_ears(home)
    # тик 1 (10:00): первый осмотр — «сначала убедимся», без лечения
    note1 = selfcare_loop.tick(now=T0)
    assert _journal_for(home, "ears") == []
    # тик 2 (10:05): второй осмотр мёртвых ушей — ЛЕЧЕНИЕ (5-10 мин ТЗ)
    selfcare_loop.tick(now=T0 + dt.timedelta(minutes=5))
    events = _journal_for(home, "ears")
    assert len(events) == 1
    rec = events[0]
    assert rec["event"] == "heal"
    assert rec["service"] == "ears"
    assert rec["result"] == "ok"            # команда ears_cmd есть
    assert rec["ts"].startswith("2026-12-14T10:05")
    # запись МАШИНОЧИТАЕМАЯ, формат ТЗ: 4 поля на месте
    assert set(rec) == {"ts", "event", "service", "result"}


def test_service_without_command_is_no_command(home, monkeypatch):
    # глаза/панель мертвы, но команд им в start_marfa.json не вписали:
    # лечение назначено, а журнал честен — «no_command», не «ok».
    # Живой дом может держать глаза/панель живыми — осмотр делаем
    # герметичным: forcing их мёртвыми (лечить нечем — команд нет).
    def _dead_check(now=None):
        checks = {sid: {"ok": True, "level": "warn"}
                  for sid in doctor._service_ids()}
        checks["eyes"] = {"ok": False, "level": "warn"}
        checks["panel"] = {"ok": False, "level": "crit"}
        return {"ts": "", "ok": False, "checks": checks}
    monkeypatch.setattr(doctor, "check_all", _dead_check)
    selfcare_loop.tick(now=T0)
    selfcare_loop.tick(now=T0 + dt.timedelta(minutes=5))
    for sid in ("eyes", "panel"):
        recs = _journal_for(home, sid)
        assert len(recs) == 1
        assert recs[0]["result"] == "no_command"


# ---------- ПРИЁМКА ТЗ: кулдаун — мозг не чаще раза в 30 минут ----------
def test_brain_cooldown_30_min(home):
    # мозг мёртв (порт 1): лечение только тех, у кого есть команда
    for minutes in (0, 5):
        selfcare_loop.tick(now=T0 + dt.timedelta(minutes=minutes))
    healed_at_min = 5                     # первый heal-штамп мозга
    assert [e["result"] for e in _journal_for(home, "brain")] == ["ok"]
    # тики в пределах кулдауна — мозг НЕ перезапускается (ТЗ: не чаще 30 мин)
    for minutes in (10, 15, 20, 25):
        selfcare_loop.tick(now=T0 + dt.timedelta(minutes=minutes))
    assert len(_journal_for(home, "brain")) == 1
    # кулдаун прошёл (30 мин после лечения) — снова лечит
    selfcare_loop.tick(
        now=T0 + dt.timedelta(minutes=healed_at_min + 30))
    brain_events = _journal_for(home, "brain")
    assert len(brain_events) == 2
    assert brain_events[-1]["result"] == "ok"


# ---------- ОДИН ЛЕКАРЬ: cycle делегирует doctor.tick_auto ----------
def test_tick_is_doctor_tick_with_voice(home):
    _dead_ears(home)
    selfcare_loop.tick(now=T0)
    selfcare_loop.tick(now=T0 + dt.timedelta(minutes=5))
    # память доктора хранит лечение (единый кулдаун, не два стейта)
    state = json.loads((home / "data" / "doctor_state.json").read_text(
        encoding="utf-8"))
    assert "ears" in state.get("healed", {})


# ---------- журнал не роняет цикл ----------
def test_broken_journal_does_not_kill_tick(home, monkeypatch):
    _dead_ears(home)
    monkeypatch.setattr(config, "SELFCARE_JOURNAL_FILE",
                        home / "запрещённый" / "путь" / "selfcare.jsonl")
    selfcare_loop.tick(now=T0)
    note = selfcare_loop.tick(now=T0 + dt.timedelta(minutes=5))
    assert "поднято" in note          # лечение прошло, журнал молчит в честный отказ


def test_broken_doctor_state_is_silent(home):
    # битая память доктора — не крах цикла: снапшот пуст, лечение живёт
    home.joinpath("data").mkdir(parents=True, exist_ok=True)
    home.joinpath("data", "doctor_state.json").write_text("{битый",
                                                          encoding="utf-8")
    _dead_ears(home)
    selfcare_loop.tick(now=T0)
    note = selfcare_loop.tick(now=T0 + dt.timedelta(minutes=5))
    assert "поднято" in note
