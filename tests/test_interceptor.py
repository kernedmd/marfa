# -*- coding: utf-8 -*-
r"""tests/test_interceptor.py — Путь 3, Этап 4: жёсткий перехватчик.

Приёмка ТЗ (дословно):
- старые триггеры (карта) продолжают работать;
- новые мета-инструкции («перепиши X») работают через интерсептор;
- обычный разговор идёт в мозг без задержек.
+ якорь вставки в agent.py (перехватчик ДО рефлексов и ДО мозга).
"""
import json
from pathlib import Path

import pytest

from core import config, doctor, interceptor
from core.agent import Agent
from core.brain import BrainClient
from core.memory import Memory
from safety import guard
from tests.fake_llama_server import start_fake_brain


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "JOURNAL_DIR", tmp_path / "journal")
    monkeypatch.setattr(config, "GUARD_LOG_FILE",
                        tmp_path / "logs" / "guard_log.jsonl")
    monkeypatch.setattr(config, "CANARIES_FILE",
                        tmp_path / "data" / "canaries.json")
    monkeypatch.setattr(config, "INTERCEPTOR_MAP_FILE",
                        tmp_path / "data" / "interceptor_map.json")
    monkeypatch.setattr(config, "ROUTER_JOURNAL_FILE",
                        tmp_path / "journal" / "router.jsonl")
    monkeypatch.setattr(config, "EARS_STATUS_FILE",
                        tmp_path / "data" / "ears_status.json")
    monkeypatch.setattr(config, "DRIVE_STATUS_FILE",
                        tmp_path / "data" / "drive_status.json")
    monkeypatch.setattr(config, "DOCTOR_STATE_FILE",
                        tmp_path / "data" / "doctor_state.json")
    monkeypatch.setattr(config, "BRAIN_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(doctor, "START_CONFIG_FILE",
                        tmp_path / "start_marfa.json")
    monkeypatch.setattr(doctor, "_spawn", lambda cmd: None)
    monkeypatch.setattr(guard, "_LOG", None)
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
    mem = Memory(data_dir=Path(config.DATA_DIR))
    return Agent(brain=BrainClient(brain_url=srv.base_url),
                 memory=mem, doctrine="Тестовая доктрина")


def _map(home, **entries):
    p = home / "data" / "interceptor_map.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")


# ---------- ПРИЁМКА ТЗ: старые триггеры карты работают ----------
def test_map_exact_trigger_wins(home):
    _map(home, **{"сделай снимок": {"tool": "screenshot", "args": {}}})
    assert interceptor.try_intercept("Сделай снимок") == (
        "screenshot", {})            # нормализация регистра ТЗ


def test_map_substring_does_not_fire(home):
    # «скриншот» в карте, но фраза «сделай скриншот» — НЕ триггер:
    # подстроки не срабатывают (приёмка: «перепиши screenshot.py» —
    # это ремонт, не старый скриншот)
    _map(home, **{"скриншот": {"tool": "screenshot", "args": {}}})
    assert interceptor.try_intercept("сделай скриншот") == (None, None)
    got = interceptor.try_intercept("перепиши screenshot.py")
    assert got[0] == "repair"       # ремонт, не скриншот (ТЗ)


def test_map_not_a_dict_entry_is_ignored(home):
    _map(home, **{"замусоренная": "не словарь"})
    assert interceptor.try_intercept("замусоренная") == (None, None)


# ---------- ПРИЁМКА ТЗ: мета-инструкции через интерсептор ----------
def test_rewrite_calls_repair_not_screenshot(home):
    got = interceptor.try_intercept("перепиши screenshot.py")
    assert got == ("repair", {"file": "screenshot.py", "requirement": ""})


def test_restart_ears(home):
    assert interceptor.try_intercept("подними уши") == (
        "restart_service", {"service": "ears"})


def test_show_file(home):
    assert interceptor.try_intercept("покажи config.py") == (
        "read_file", {"path": "config.py"})


def test_analysis_file(home):
    got = interceptor.try_intercept("почему core/agent.py не работает")
    assert got == ("analyze_file", {"path": "core/agent.py"})


# ---------- ПРИЁМКА ТЗ: разговор — в мозг без задержек ----------
def test_conversation_goes_to_brain(home):
    assert interceptor.try_intercept("привет, Марфа") == (None, None)
    assert interceptor.try_intercept("расскажи про закат") == (None, None)
    assert interceptor.try_intercept("") == (None, None)


# ---------- журнал маршрутизатора (риск-митигация №2 ТЗ) ----------
def test_router_journal_written(home):
    interceptor.try_intercept("подними уши")
    p = home / "journal" / "router.jsonl"
    rec = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
    assert rec["intent"] == "action"
    assert rec["tool"] == "restart_service"
    assert "уши" in rec["text"]


def test_router_journal_silent_when_none(home):
    interceptor.try_intercept("привет, Марфа")
    assert not (home / "journal" / "router.jsonl").exists()


# ---------- ИСПОЛНЕНИЕ: органы, не фантазии ----------
def test_execute_restart_service(home):
    (home / "start_marfa.json").write_text(json.dumps(
        {"ears_cmd": "venv\\Scripts\\python.exe sensors\\ears.py --service"},
        ensure_ascii=False), encoding="utf-8")
    out = interceptor.execute("restart_service", {"service": "ears"})
    assert "уши" in out and "поднимаю" in out


def test_execute_restart_unknown_service(home):
    out = interceptor.execute("restart_service", {"service": "хвост"})
    assert "не знаю службы" in out


def test_execute_read_file(home):
    d = home / "data"
    d.mkdir(parents=True, exist_ok=True)
    (d / "notes.txt").write_text("живой текст дома", encoding="utf-8")
    assert interceptor.execute("read_file", {"path": "data/notes.txt"}) \
        == "живой текст дома"


def test_execute_read_file_asks_path(home):
    assert "какой файл" in interceptor.execute("read_file", {})


def test_execute_repair_without_requirement_asks(home):
    out = interceptor.execute("repair", {"file": "core/x.py"})
    assert "Скажи ЧТО именно сделать" in out


def test_execute_repair_calls_conveyor(home, monkeypatch):
    from core import repair
    monkeypatch.setattr(repair, "make_patch",
                        lambda path, req: "патч готов: %s / %s"
                        % (path, req))
    out = interceptor.execute(
        "repair", {"file": "core/x.py", "requirement": "убери дубль"})
    assert out == "патч готов: core/x.py / убери дубль"


def test_execute_repair_guard_refusal_is_honest(home, monkeypatch):
    from core import repair
    def boom(path, req):
        raise PermissionError("путь вне дома")
    monkeypatch.setattr(repair, "make_patch", boom)
    out = interceptor.execute("repair", {"file": "C:/Windows/x.py",
                                        "requirement": "сделай"})
    assert "СТРАЖ не пустил" in out


def test_execute_analyze_file_facts(home):
    d = home / "data"
    d.mkdir(parents=True, exist_ok=True)
    (d / "broken.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
    out = interceptor.execute("analyze_file", {"path": "data/broken.py"})
    assert "строк: 2" in out
    assert "компиляция: ОШИБКА" in out
    assert "SyntaxError" in out       # диагноз с хвостом ошибки компилятора


def test_execute_unknown_tool_honest_refusal(home):
    out = interceptor.execute("нет_такого_инструмента", {})
    assert "не найден" in out


def test_execute_custom_tool_via_masterkaya(home):
    # полный путь «карта -> имя -> мастерская Ф161»: инструмент-файл
    # в core/customtools исполняется отдельным процессом
    d = home / "core" / "customtools"
    d.mkdir(parents=True, exist_ok=True)
    (d / "screenshot.py").write_text(
        'TOOL_NAME = "screenshot"\n'
        'TOOL_ABOUT = "снимок экрана (тест)"\n\n\n'
        'def run(args: dict) -> str:\n'
        '    return "снимок сделан (тест)"\n',
        encoding="utf-8")
    out = interceptor.execute("screenshot", {})
    assert "снимок сделан" in out


# ---------- ИНТЕГРАЦИЯ: вставка в _dispatch ----------
def test_agent_intercepts_before_fast_and_brain(agent, srv, monkeypatch):
    monkeypatch.setattr(interceptor, "try_intercept",
                        lambda text: ("restart_service",
                                      {"service": "panel"}))
    monkeypatch.setattr(interceptor, "execute",
                        lambda tool, args: "панель: поднимаю (мок)")
    def _fast_must_not_run(self, text, _depth=0):
        raise AssertionError("перехватчик обязан сработать ДО _fast")
    monkeypatch.setattr(Agent, "_fast", _fast_must_not_run)
    r = agent.handle("подними панель")
    assert "панель: поднимаю" in r.text
    assert r.tool_used == "restart_service"
    assert srv.calls == []            # мозг молчал: 0 сек, 0 токенов


def test_agent_crashed_interceptor_falls_through(agent, srv, monkeypatch):
    # крах перехватчика — не смерть хода: урок, и ход прежним трактом
    def boom(text):
        raise RuntimeError("битый перехватчик")
    monkeypatch.setattr(interceptor, "try_intercept", boom)
    srv.reply_content = '{"answer": "жива"}'
    r = agent.handle("расскажи про закат")
    assert r.source == "brain" and "жива" in r.text


# ---------- ЯКОРЬ ВСТАВКИ: перехватчик ДО _fast и ДО мозга ----------
def test_agent_source_anchor_interceptor_before_fast():
    src = Path("core/agent.py").read_text(encoding="utf-8")
    i_intercept = src.index("_path3.try_intercept(user_text)")
    i_fast = src.index("self._fast(user_text)")
    assert i_intercept < i_fast, (
        "перехватчик Путь 3 обязан стоять в _dispatch ДО рефлексов (ТЗ: "
        "«вызывается ДО _fast() и ДО отправки в мозг»)")
    # fail-open броня на месте: урок улетает архитектору
    assert "перехватчик-упал" in src
