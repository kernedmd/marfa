# -*- coding: utf-8 -*-
"""tests/test_speech_mode.py — якоря Ф186 «РЕЖИМЫ РЕЧИ» (круг 31).

Режимы правят ТОЛЬКО чат-треком: «точный» — закон дома как был
(нулевая регрессия), «быстрый»/«творческий» — явное распоряжение
Создателя, перекрывающее характер доктрины.
"""
from __future__ import annotations

import json

from core import brain as _brain_mod
from core import config, speechmode
from core.brain import BrainClient
from tests.fake_llama_server import start_fake_brain


# ---------------------------------------------------------------
# файл режима: ленивый путь, дефолт, честные отказы
# ---------------------------------------------------------------

def test_default_mode_is_accurate():
    assert speechmode.active() == "accurate"


def test_set_mode_writes_file_and_sticks():
    text = speechmode.set_mode("creative")
    assert "творческий" in text
    assert speechmode.active() == "creative"
    saved = json.loads((config.DATA_DIR / "speech_mode.json")
                       .read_text(encoding="utf-8"))
    assert saved["mode"] == "creative"


def test_broken_file_falls_to_default():
    speechmode.set_mode("fast")
    p = speechmode.mode_file()
    p.write_text("{это не json", encoding="utf-8")
    assert speechmode.active() == "accurate"   # полумеры опаснее дефолта


def test_unknown_mode_is_honest_refusal():
    text = speechmode.set_mode("обеденный")
    assert "не знаю" in text and "точный" in text
    assert speechmode.active() == "accurate"   # прежний режим не тронут


# ---------------------------------------------------------------
# сэмплинг и бюджет: точный = ноль изменений
# ---------------------------------------------------------------

def test_sampling_accurate_is_empty():
    assert speechmode.sampling() == {}


def test_sampling_fast_and_creative():
    # быстрый ставит и top_p 0.8 (как закон) — явно, без намёков
    assert speechmode.sampling("fast") == {"temperature": 0.5, "top_p": 0.8}
    assert speechmode.sampling("creative") == {"temperature": 0.9,
                                               "top_p": 0.95}


def test_gen_tokens_boundaries():
    assert speechmode.gen_tokens(320) == 320                 # точный — закон
    assert speechmode.gen_tokens(320, "fast") == 240
    assert speechmode.gen_tokens(320, "creative") == 768


# ---------------------------------------------------------------
# команды чата
# ---------------------------------------------------------------

def test_commands_registered():
    for cmd in ("режим быстрый", "режим точный", "режим творческий",
                "режим речи", "какой режим", "режим"):
        assert cmd in speechmode.COMMANDS


def test_command_switches_and_remembers_previous():
    speechmode.set_mode("accurate")
    text = speechmode.command("режим творческий")
    assert "творческий" in text and "Прежде жила: точный" in text
    assert speechmode.active() == "creative"


def test_command_status_renders():
    text = speechmode.command("режим речи")
    assert "РЕЖИМЫ РЕЧИ" in text and "точный" in text


def test_command_unknown_word_gives_hint():
    text = speechmode.command("режим неслыханный")
    assert "режимы речи" in text


# ---------------------------------------------------------------
# слияние в мозге: режим сильнее характера доктрины
# ---------------------------------------------------------------

def test_brain_payload_takes_explicit_sampling():
    srv = start_fake_brain()
    client = BrainClient(srv.base_url)
    try:
        client.ask_json("привет", sampling={"temperature": 0.9})
    finally:
        srv.shutdown()
    assert srv.calls[0]["temperature"] == 0.9


def test_brain_payload_without_sampling_keeps_law():
    srv = start_fake_brain()
    client = BrainClient(srv.base_url)
    try:
        client.ask_json("привет", sampling={})   # точный режим — {} 
    finally:
        srv.shutdown()
    # характер доктрины в песочнице пуст — закон дома 0.7
    assert srv.calls[0]["temperature"] == _brain_mod.DEFAULT_TEMPERATURE


def test_explicit_mode_beats_doctrine_mood(tmp_path, monkeypatch):
    # характер доктрины говорит 0.6, явный режим — 0.9: режим сильнее
    doctrine = tmp_path / "creator_doctrine.json"
    doctrine.write_text(json.dumps(
        {"doctrine": "х", "mood": {"temperature": 0.6, "top_p": 0.8}},
        ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(config, "DOCTRINE_FILE", doctrine)
    srv = start_fake_brain()
    client = BrainClient(srv.base_url)
    try:
        client.ask_json("привет", sampling=speechmode.sampling("creative"))
    finally:
        srv.shutdown()
    assert srv.calls[0]["temperature"] == 0.9
    assert srv.calls[0]["top_p"] == 0.95
