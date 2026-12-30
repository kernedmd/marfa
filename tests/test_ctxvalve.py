# -*- coding: utf-8 -*-
"""tests/test_ctxvalve.py — якоря Ф185 «КРАН» (круг 31 «Живая правда»).

Кран спрашивает у сервера его живой контекст (/props) и пересчитывает
потолок хвоста хода от НАСТОЯЩЕЙ статики (честный остаток №481). Сервер
не назвал правду — дом живёт по закону молча (регрессий нет).
"""
from __future__ import annotations

import json

import pytest

from core import config, ctxvalve
from tests.fake_llama_server import start_fake_brain

# Автопесочница conftest (круг 59) глушит probe заглушкой ради скорости
# чата. Тесты, проверяющие САМ probe, возвращают настоящую функцию
# (закон песочницы: патч теста позже — значит главнее). Снимок на
# импорте — до фикстур, пока probe настоящий.
_REAL_PROBE = ctxvalve.probe


# ---------------------------------------------------------------
# probe: сервер называет правду
# ---------------------------------------------------------------

def test_probe_reads_n_ctx_from_props(tmp_path, monkeypatch):
    monkeypatch.setattr(ctxvalve, "probe", _REAL_PROBE)
    srv = start_fake_brain()
    try:
        rec = ctxvalve.probe(srv.base_url)
    finally:
        srv.shutdown()
    assert rec["ok"] is True
    assert rec["n_ctx"] == 8192
    # кэш записан — лениво от DATA_DIR (закон песочницы)
    cached = json.loads((tmp_path / "data" / "brain_ctx.json")
                        .read_text(encoding="utf-8"))
    assert cached["n_ctx"] == 8192 and cached["ok"] is True


def test_probe_old_build_without_props_is_honest(tmp_path):
    srv = start_fake_brain()
    srv.n_ctx = None          # старая сборка: /props отвечает 404
    try:
        rec = ctxvalve.probe(srv.base_url)
    finally:
        srv.shutdown()
    assert rec["ok"] is False
    assert rec["reason"]      # честная причина по-русски, не пустота


def test_probe_dead_server_is_honest():
    rec = ctxvalve.probe("http://127.0.0.1:1")   # порт 1 — никто не слушает
    assert rec["ok"] is False
    assert rec["reason"]


# ---------------------------------------------------------------
# turn_cap_chars: сердце №481 — потолок от настоящей статики
# ---------------------------------------------------------------

def _fresh_cache(n_ctx: int) -> None:
    """Свежая правда в кэше — как будто кран только что спросил сервер."""
    import time as _t
    ctxvalve._save({"ok": True, "n_ctx": n_ctx, "ts": _t.time(),
                    "wall": "20:44"})


def test_cap_at_healthy_server_keeps_law_cap():
    _fresh_cache(8192)
    # статика 2250 ток: котёл 5824 (производная 8192, КРУГ 46) минус
    # статика = 3574 ток → 7148 символов → потолок зажимается ЗАКОНОМ
    # 3400 (ABS) — здоровому дому ничего
    # не меняется (регрессии нет)
    cap, ll = ctxvalve.turn_cap_chars(2250)
    assert cap == 3400
    assert ll["source"] == "props" and ll["n_ctx"] == 8192


def test_cap_shrinks_when_static_grew():
    _fresh_cache(8192)
    # статика располнела до 5000 ток: котёл 5824 - 5000 = 824 ток →
    # 1648 символов — КРУГ 46 (якорь честно продлён с пометкой): было 2448
    # — прежняя формула крана не резервировала СЛОВА Создателя (400 ток,
    # закон круга 41 №481); теперь один закон на дом: котёл минус статика
    # диета ест ЛЮКСЫ хвоста, а не ЯДРО (№481 закрыт)
    cap, _ll = ctxvalve.turn_cap_chars(5000)
    assert cap == 1648


def test_cap_floor_protects_meaning():
    _fresh_cache(8192)
    # статика 6500 ток: остаток отрицательный — ниже MIN_TURN_CHARS не
    # режем: смысл хвоста живёт, узость станет диагнозом, не тихим обрезом
    cap, _ll = ctxvalve.turn_cap_chars(6500)
    assert cap == 900


def test_cap_no_truth_uses_law():
    # кэша нет, сервер мёртв — котёл ПРОИЗВОДНАЯ инварианта 8192 (5824).
    # КРУГ 46 (якорь честно продлён с пометкой): прежде — слепая база
    # 3000; производный котёл ДОКАЗАН безопасным без сервера (5824 +
    # 1000 + 400 + 768 + 200 = 8192 ровно) — хвост дышит до ABS 3400.
    # Кран не лжёт о незнании: источник — честный «закон», не «props»
    cap, ll = ctxvalve.turn_cap_chars(2250)
    assert cap == 3400
    assert ll["source"] == "закон" and ll["n_ctx"] is None


def test_cap_ignores_stale_cache():
    import time as _t
    ctxvalve._save({"ok": True, "n_ctx": 8192, "ts": _t.time() - 700,
                    "wall": "18:00"})
    # кэш протух (10 минут) — для ПОТОЛКА не верим: производная котла
    # (КРУГ 46, якорь честно продлён с пометкой: было 3000 — слепая
    # база), а не старьё; живая_правда честно зовёт старьё старьём
    cap, ll = ctxvalve.turn_cap_chars(2250)
    assert cap == 3400
    assert ll["source"] == "кэш" and ll["stale"] is True


def test_cap_narrow_server_floors_and_warns(tmp_path):
    _fresh_cache(4096)
    cap, ll = ctxvalve.turn_cap_chars(2250)
    # остаток 4096-2250-1000-768-200 = -122 — пол 900 держит смысл хвоста
    assert cap == 900
    assert ll["n_ctx"] == 4096
    # (событие «мозг-узок» пишет probe(), см. следующий якорь)


def test_narrow_server_writes_brain_narrow_lesson(tmp_path, monkeypatch):
    monkeypatch.setattr(ctxvalve, "probe", _REAL_PROBE)
    # тормоз повторов журнала живёт час на сорт+текст: этот якорь —
    # ЕДИНСТВЕННЫЙ, кто проверяет запись события
    _fresh_cache(4096)
    ctxvalve.live_limit()      # кэш свежий — probe не зовётся...
    # ...поэтому зовём probe руками против спящего порта, кэш уже узкий:
    # живой путь события — probe с УЗКИМ ответом сервера
    srv = start_fake_brain()
    srv.n_ctx = 4096
    try:
        rec = ctxvalve.probe(srv.base_url)
    finally:
        srv.shutdown()
    assert rec["ok"] is True and rec["n_ctx"] == 4096
    events = (config.JOURNAL_DIR / "events.jsonl")
    assert events.exists(), "узкий сервер обязан стать событием журнала"
    assert any("мозг-узок" in line
               for line in events.read_text(encoding="utf-8").splitlines())


# ---------------------------------------------------------------
# truth_line: одна строка правды для людей
# ---------------------------------------------------------------

def test_truth_line_happy_path():
    _fresh_cache(8192)
    line = ctxvalve.truth_line()
    assert "8192" in line and "/props" in line


def test_truth_line_warns_narrow():
    _fresh_cache(4096)
    line = ctxvalve.truth_line()
    assert "УЗКОМ" in line and "перезапусти дом" in line


def test_truth_line_no_truth_names_law():
    # гарантируем отсутствие кэша в песочнице и мёртвый сервер
    (config.DATA_DIR / "brain_ctx.json").unlink(missing_ok=True)
    line = ctxvalve.truth_line()
    assert "не знаю" in line and "8192" in line


def test_truth_line_stale_cache_is_honest(tmp_path):
    import time as _t
    ctxvalve._save({"ok": True, "n_ctx": 4096, "ts": _t.time() - 700,
                    "wall": "18:00"})
    line = ctxvalve.truth_line()
    assert "по кэшу" in line and "18:00" in line


def test_props_parser_accepts_alternate_shapes():
    assert ctxvalve._n_ctx_from_props({"n_ctx": 4096}) == 4096
    assert ctxvalve._n_ctx_from_props({"total_ctx": 2048}) == 2048
    assert ctxvalve._n_ctx_from_props({"мусор": 1}) is None
    assert ctxvalve._n_ctx_from_props("не словарь") is None
