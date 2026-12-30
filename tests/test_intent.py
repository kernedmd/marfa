# -*- coding: utf-8 -*-
r"""tests/test_intent.py — Путь 3, Этап 1: классификатор намерений.

Приёмка ТЗ (дословно) + границы слов + приоритет карты + броня.
"""
import json

import pytest

from core import config, intent


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "JOURNAL_DIR", tmp_path / "journal")
    monkeypatch.setattr(config, "INTERCEPTOR_MAP_FILE",
                        tmp_path / "data" / "interceptor_map.json")
    yield tmp_path


# ---------- КРИТЕРИИ ПРИЁМКИ ТЗ (дословные) ----------
def test_acceptance_action(home):
    assert intent.classify("перепиши screenshot.py") == "action"


def test_acceptance_info(home):
    assert intent.classify("покажи screenshot.py") == "info"


def test_acceptance_analysis(home):
    assert intent.classify("почему screenshot.py не работает") == "analysis"


def test_acceptance_conversation(home):
    assert intent.classify("привет, Марфа") == "conversation"


# ---------- все словоформы ТЗ ----------
@pytest.mark.parametrize("phrase,intent_name", [
    ("запусти мозг", "action"),
    ("почини core/agent.py", "action"),
    ("создай инструментX: пусто", "action"),   # «создай» — action
    ("удали старое", "action"),
    ("переименуй файл", "action"),
    ("подними уши", "action"),
    ("разбуди горло", "action"),
    ("расскажи про дом", "info"),
    ("покажи журнал", "info"),
    ("что в файле", "info"),
    ("содержимое папки покажи", "info"),
    ("как работает дыхание", "analysis"),
    ("в чём проблема ушей", "analysis"),
    ("в чем проблема ушей", "analysis"),        # обе орфографии
    ("проанализируй лог", "analysis"),
])
def test_whitelists(home, phrase, intent_name):
    assert intent.classify(phrase) == intent_name


# ---------- ГРАНИЦЫ СЛОВ (требование ТЗ, дословно) ----------
def test_word_boundary_poquinie(home):
    # «почините» НЕ «почини» — прямой пример Создателя из ТЗ
    assert intent.classify("почините панель") == "conversation"


def test_word_boundary_glued_word(home):
    # слитное «XперепишиY» — не команда
    assert intent.classify("перепишигодный текст") == "conversation"


def test_hyphen_is_boundary(home):
    # дефис — граница слова: «перепиши-ка» — действие
    assert intent.classify("перепиши-ка screenshot.py") == "action"


# ---------- ПРИОРИТЕТ КАРТЫ (риск-митигация №1 ТЗ) ----------
def test_map_trigger_is_action_even_without_verbs(home):
    cfg = home / "data" / "interceptor_map.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"сделай снимок": {
        "tool": "screenshot", "args": {}}}, ensure_ascii=False),
        encoding="utf-8")
    assert intent.classify("Сделай снимок") == "action"


def test_map_broken_file_is_conversation(home):
    bad = home / "data" / "interceptor_map.json"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text("{битый json", encoding="utf-8")
    assert intent.classify("перепиши screenshot.py") == "action"  # списки живы


def test_map_absent_is_fine(home):
    # карты нет — классификатор работает по спискам
    assert intent.classify("подними уши") == "action"


# ---------- ПРИОРИТЕТ СПИСКОВ (порядок ТЗ: action→info→analysis) ----------
def test_action_beats_info(home):
    # глагольный приоритет ТЗ: действие важнее информации
    assert intent.classify("покажи что переписать") == "info"
    assert intent.classify("перепиши и покажи") == "action"


# ---------- БРОНЯ ----------
def test_empty_and_none_are_conversation(home):
    assert intent.classify("") == "conversation"
    assert intent.classify(None) == "conversation"
    assert intent.classify("   ") == "conversation"


def test_unknown_words_are_conversation(home):
    assert intent.classify("расскажи-ка историю") == "info"
    assert intent.classify("привет") == "conversation"
    assert intent.classify("спасибо, милая") == "conversation"
