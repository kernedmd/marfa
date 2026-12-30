# -*- coding: utf-8 -*-
"""tests/test_benchlog.py — якоря Ф187 «ЗАМЕР» (круг 31).

Скорость мозга — честными цифрами: ток/с только из usage сервера,
медиана и p95 — чистая математика, журнал через единую дверь писателя,
понедельничная сводка Q4-vs-Q6 — по порогу развилки ТЗ §7 (2×).
"""
from __future__ import annotations

import json

import pytest

from core import benchlog, config
from tests.fake_llama_server import start_fake_brain


# ---------------------------------------------------------------
# чистая математика
# ---------------------------------------------------------------

def test_median_basic():
    assert benchlog.median([3.0, 1.0, 2.0]) == 2.0
    assert benchlog.median([4.0, 1.0, 2.0, 3.0]) == 2.5


def test_p95_nearest_rank():
    xs = [float(i) for i in range(1, 21)]   # 1..20: p95 = 19-й по рангу
    assert benchlog.p95(xs) == 19.0
    with pytest.raises(ValueError):
        benchlog.p95([])


# ---------------------------------------------------------------
# промпты и квант: честные файлы песочницы
# ---------------------------------------------------------------

def test_ensure_prompts_creates_defaults(tmp_path):
    ps = benchlog.ensure_prompts()
    assert len(ps) == 10 and all(isinstance(p, str) for p in ps)
    saved = json.loads((tmp_path / "data" / "bench_prompts.json")
                       .read_text(encoding="utf-8"))
    assert len(saved) == 10


def test_custom_prompts_are_respected(tmp_path):
    f = benchlog.prompts_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(["один", "два"], ensure_ascii=False),
                 encoding="utf-8")
    assert benchlog.ensure_prompts() == ["один", "два"]


def test_quant_tag_reads_last_quant(tmp_path):
    assert benchlog.quant_tag() == ""      # сервер не подписывался
    qf = benchlog.quant_file()
    qf.parent.mkdir(parents=True, exist_ok=True)
    qf.write_text("q4km\n", encoding="utf-8")
    assert benchlog.quant_tag() == "q4km"


# ---------------------------------------------------------------
# живой прогон против фейкового мозга
# ---------------------------------------------------------------

def test_run_against_fake_brain(tmp_path):
    srv = start_fake_brain()
    srv.reply_content = "abcdefghij"       # 10 симв → usage 3 ток
    try:
        entry = benchlog.run(n=3, brain_url=srv.base_url)
    finally:
        srv.shutdown()
    assert entry["ok"] == 3 and entry["prompts"] == 3
    assert len(entry["tps"]) == 3
    assert entry["median_tps"] > 0 and entry["p95_tps"] >= entry["median_tps"]
    assert entry["ram_pct"] is None or 0 < entry["ram_pct"] <= 100
    # журнал через единую дверь: одна строка jsonl в песочнице
    log = (tmp_path / "data" / "bench_log.jsonl").read_text("utf-8")
    assert len(log.strip().splitlines()) == 1
    assert json.loads(log)["ok"] == 3


def test_run_honest_about_usage_lies(tmp_path):
    srv = start_fake_brain()
    srv.usage_extra = {"completion_tokens": 0}   # сервер не понёс расхода
    try:
        entry = benchlog.run(n=1, brain_url=srv.base_url)
    finally:
        srv.shutdown()
    assert entry["ok"] == 0 and entry["errors"]
    assert "честного расхода" in entry["errors"][0]


def test_run_survives_dead_server(tmp_path):
    entry = benchlog.run(n=2, brain_url="http://127.0.0.1:1")
    assert entry["ok"] == 0 and len(entry["errors"]) == 2
    # ошибки в журнале честнее выдуманных нулей — запись всё равно легла
    assert (tmp_path / "data" / "bench_log.jsonl").exists()


# ---------------------------------------------------------------
# показ Создателю: «замер» в чате
# ---------------------------------------------------------------

def test_render_last_empty_is_honest():
    text = benchlog.render_last()
    assert "не было" in text and "97_Замер" in text


def test_render_last_with_run(tmp_path):
    srv = start_fake_brain()
    srv.reply_content = "abcdefghij"
    try:
        benchlog.run(n=2, brain_url=srv.base_url)
    finally:
        srv.shutdown()
    text = benchlog.render_last()
    assert "ЗАМЕР" in text and "медиана" in text and "p95" in text


# ---------------------------------------------------------------
# понедельничная сводка: развилка квантизации решается цифрами
# ---------------------------------------------------------------

def _entry(quant: str, tps: float) -> dict:
    return {"ts": "2026-11-30 20:44:00", "quant": quant,
            "gen_tokens": 96, "prompts": 10, "ok": 10, "errors": [],
            "median_tps": tps, "p95_tps": tps * 1.1, "tps": [tps],
            "ram_pct": 50.0}


def test_compare_quants_within_threshold(tmp_path):
    log = benchlog.log_file()
    log.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(e, ensure_ascii=False) + "\n"
             for e in (_entry("q4km", 12.0), _entry("q6km", 6.5))]
    log.write_text("".join(lines), encoding="utf-8")
    out = benchlog.compare_quants()
    assert len(out) == 1 and "q4km" in out[0] and "пределе развилки" in out[0]


def test_compare_quants_no_go(tmp_path):
    log = benchlog.log_file()
    log.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(e, ensure_ascii=False) + "\n"
             for e in (_entry("q4km", 12.0), _entry("q6km", 5.0))]
    log.write_text("".join(lines), encoding="utf-8")
    out = benchlog.compare_quants()
    assert "НО GO" in out[0]       # медленнее 2× — порог ТЗ §7


def test_compare_quants_silent_with_single_quant(tmp_path):
    log = benchlog.log_file()
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(_entry("q4km", 12.0)) + "\n", encoding="utf-8")
    assert benchlog.compare_quants() == []   # один квант — выдумывать нечего
