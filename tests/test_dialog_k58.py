# -*- coding: utf-8 -*-
"""Тесты круга 58 «Живой диалог»: номера, ответ-на, прогресс задач.

Без фикстур: сессии — свои имена, панель — flask test_client,
временные хранилища — tmp_path. В конце тесты убирают за собой
тестовые сессии и контексты дома.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dialog import DialogStore


def test_append_assigns_sequential_numbers(tmp_path):
    store = DialogStore(data_dir=tmp_path)
    u = store.append("s1", "user", "вопрос один")
    a = store.append("s1", "assistant", "ответ один")
    assert u["номер"] == 1 and a["номер"] == 2
    u2 = store.append("s1", "user", "вопрос два")
    assert u2["номер"] == 3


def test_numbers_survive_reload(tmp_path):
    store = DialogStore(data_dir=tmp_path)
    store.append("s1", "user", "раз")
    store.append("s1", "assistant", "два")
    store2 = DialogStore(data_dir=tmp_path)
    t3 = store2.append("s1", "user", "три")
    assert t3["номер"] == 3


def _client():
    from web.app import app
    return app.test_client()


def _cleanup(*sids):
    from web.app import DIALOGS
    for sid in sids:
        try:
            DIALOGS._path(sid).unlink()
        except Exception:
            pass
        try:
            (Path("data") / "context" / (sid + ".json")).unlink()
        except Exception:
            pass


def test_chat_roundtrip_numbers_and_reply_to():
    c = _client()
    try:
        r1 = c.post("/api/chat", json={"text": "первый вопрос",
                                       "session": "test_k58_a"})
        d1 = r1.get_json()
        assert r1.status_code == 200, d1
        assert d1["номер_вопроса"] == 1 and d1["номер_ответа"] == 2, d1
        r2 = c.post("/api/chat", json={"text": "второй — ответ на первый",
                                       "session": "test_k58_a",
                                       "reply_to": 1})
        d2 = r2.get_json()
        assert d2["родитель"] == 1, d2
        assert d2["номер_вопроса"] == 3 and d2["номер_ответа"] == 4, d2
        from core import agent
        assert agent.LAST["reply_to"] == 1, agent.LAST
        assert "[ОТВЕТ-НА №1:" in agent.LAST["текст"], agent.LAST["текст"]
    finally:
        _cleanup("test_k58_a")


def test_invalid_reply_to_is_ignored():
    c = _client()
    try:
        r = c.post("/api/chat",
                   json={"text": "вопрос с битым ответом-на",
                         "session": "test_k58_b", "reply_to": 999})
        d = r.get_json()
        assert r.status_code == 200, d
        assert d["родитель"] is None, d
        from core import agent
        assert agent.LAST["reply_to"] is None, agent.LAST
        assert "ОТВЕТ-НА" not in str(agent.LAST["текст"])
    finally:
        _cleanup("test_k58_b")


def test_api_dialog_exposes_fields():
    c = _client()
    try:
        c.post("/api/chat", json={"text": "вопрос про поля",
                                  "session": "test_k58_c"})
        c.post("/api/chat", json={"text": "ответ-на вопрос",
                                  "session": "test_k58_c", "ответ_на": 1})
        r = c.get("/api/dialog/test_k58_c")
        turns = r.get_json()["turns"]
        assert turns[0]["номер"] == 1 and turns[0]["тип"] == "сообщение", turns[0]
        assert turns[2]["родитель"] == 1, turns[2]
    finally:
        _cleanup("test_k58_c")


def test_stream_final_carries_numbers():
    c = _client()
    try:
        r = c.post("/api/chat/stream",
                   json={"text": "стрим-вопрос", "session": "test_k58_d"})
        body = r.get_data(as_text=True)
        assert "final" in body, body[-400:]
        assert "номер_ответа" in body, body[-400:]
    finally:
        _cleanup("test_k58_d")


def test_tasks_write_progress_into_live_dialog():
    c = _client()
    try:
        c.post("/api/chat", json={"text": "живой диалог для задач",
                                  "session": "test_k58_e"})
        from core import tasks
        card = tasks.start("тест-задача-к58", ["шаг раз", "шаг два"])
        assert isinstance(card, dict)
        turns = c.get("/api/dialog/test_k58_e").get_json()["turns"]
        prog = [t for t in turns if t.get("тип") == "прогресс"]
        assert prog and "тест-задача-к58" in prog[0]["задача"], turns
        assert "начата" in prog[0]["text"]
        assert tasks.step_done("тест-задача-к58", "шаг раз") is True
        assert tasks.finish("тест-задача-к58", "проверка моста") is not None
        turns2 = c.get("/api/dialog/test_k58_e").get_json()["turns"]
        progs = [t["text"] for t in turns2 if t.get("тип") == "прогресс"]
        assert any("шаг «шаг раз» готов" in x for x in progs), progs
        assert any("закрыта" in x for x in progs), progs
    finally:
        _cleanup("test_k58_e")


def test_api_tasks_cards():
    c = _client()
    from core import tasks
    try:
        tasks.start("карточка-к58", ["шаг"])
        r = c.get("/api/tasks")
        d = r.get_json()
        names = [str(z.get("название")) for z in d.get("задачи", [])]
        assert "карточка-к58" in names, d
    finally:
        tasks.finish("карточка-к58", "уборка за тестом")


def test_api_selfbuild_state():
    c = _client()
    r = c.get("/api/selfbuild")
    d = r.get_json()
    assert d.get("жива") is True, d
    assert isinstance(d.get("щадящий_режим"), bool), d


def test_chat_page_served_patched():
    c = _client()
    html = c.get("/chat").get_data(as_text=True)
    for key in ("function decorateMsg", "reply-chip", "tasks-btn",
                "body.reply_to", ".mnum {", "addProgressCard"):
        assert key in html, key
