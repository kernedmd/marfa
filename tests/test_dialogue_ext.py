# -*- coding: utf-8 -*-
# Тесты круга 54: помощники диалога (номера, reply-to, прогресс, ветка).
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import dialogue_ext as de


def test_next_empty():
    assert de.next_number([]) == 1
    assert de.next_number(None) == 1


def test_next_sequential():
    assert de.next_number([{"номер": 1}, {"номер": 2}]) == 3


def test_next_gap():
    assert de.next_number([{"номер": 1}, {"номер": 5}]) == 6


def test_next_digits_string():
    assert de.next_number([{"номер": "7"}]) == 8


def test_next_ignores_non_numbers():
    junk = [{"текст": "нет номера"}, {"номер": True}, 42, "просто строка"]
    assert de.next_number(junk) == 1


def test_make_minimal():
    m = de.make_message("привет", "создатель")
    assert m["номер"] == 1
    assert m["тип"] == "сообщение"
    assert m["автор"] == "создатель"
    assert m["родитель"] is None
    assert m["задача"] is None
    assert m["время"]


def test_make_with_history():
    hist = [{"номер": 1}, {"номер": 2}]
    m = de.make_message("ответ", "марфа", messages=hist, parent=1)
    assert m["номер"] == 3
    assert m["родитель"] == 1


def test_reply_missing_raises():
    raised = False
    try:
        de.make_message("x", "марфа", messages=[{"номер": 1}], parent=99)
    except KeyError:
        raised = True
    assert raised


def test_progress_shape():
    hist = [{"номер": 1, "тип": "сообщение"}]
    p = de.make_progress("шаг 1: камера", task="t1", parent=1, messages=hist)
    assert p["номер"] == 2
    assert p["тип"] == "прогресс"
    assert p["автор"] == "марфа"
    assert p["задача"] == "t1"
    assert p["родитель"] == 1


def test_find_message():
    hist = [{"номер": 1}, {"номер": 2}]
    assert de.find_message(hist, 2)["номер"] == 2
    assert de.find_message(hist, 5) is None


def test_validate_reply():
    hist = [{"номер": 1}, {"номер": 2}]
    assert de.validate_reply(hist, 1)
    assert de.validate_reply(hist, None)
    assert not de.validate_reply(hist, 9)


def test_quote_truncate():
    m = {"номер": 12, "текст": "глаза   не отвечают\nуже долго"}
    q = de.quote(m, width=10)
    assert q.startswith("» №12:")
    assert q.endswith("…")
    assert len(q) < 25


def test_quote_short():
    m = {"номер": 3, "текст": "камера ок"}
    q = de.quote(m)
    assert q == "» №3: камера ок"


def test_thread_tail():
    hist = [
        {"номер": 1, "текст": "корень"},
        {"номер": 2, "родитель": 1},
        {"номер": 3},
        {"номер": 4, "родитель": 1},
        {"номер": 5, "родитель": 2},
    ]
    tail = de.thread_tail(hist, 1)
    assert [m["номер"] for m in tail] == [1, 2, 4]


def test_thread_missing():
    assert de.thread_tail([{"номер": 1}], 9) == []
