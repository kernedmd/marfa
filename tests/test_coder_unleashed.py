# -*- coding: utf-8 -*-
r"""tests/test_coder_unleashed.py — УКАЗ СОЗДАТЕЛЯ 08.12 «КОДЕР БЕЗ ПОТОЛКА 250».

Правила указа (заперты этими тестами):
- файлы ЛЮБОГО размера: до 500 строк — целиком (app.py ~350 — сама),
  больше 500 — режим БЛОКОВ (найти фрагмент → заменить / добавить блок);
- py_compile после любой правки, брак — исправить самой (один ретрай);
- файл >250 строк — бэкап перед правкой, при провале — откат;
- сложная правка (больше трёх изменений) — по одному блоку,
  синтаксис после КАЖДОГО шага;
- отчёт: «Изменено N строк в файле X. Синтаксис: OK. Резервная копия: …».

Швы: _ask_coder — подменяется, реальный сервер не нужен.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import config, repair  # noqa: E402


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(config, "PATCHES_DIR", tmp_path / "data" / "patches")
    monkeypatch.setattr(config, "REPAIR_LOG_FILE",
                        tmp_path / "logs" / "repair_log.jsonl")
    monkeypatch.setattr(config, "GUARD_LOG_FILE",
                        tmp_path / "logs" / "guard_log.jsonl")
    monkeypatch.setattr(config, "CANARIES_FILE",
                        tmp_path / "data" / "canaries.json")
    monkeypatch.setattr(repair, "ensure_server",
                        lambda wait_secs=None: (True, "кодер на посту (шов)"))
    monkeypatch.setattr(repair, "release", lambda: "кодер лёг (шов)")
    return tmp_path


def _big_module(n_funcs=170):
    """Файл заметно длиннее 500 строк — режим БЛОКОВ по указу."""
    parts = ["import os\n\n"]
    for i in range(n_funcs):
        parts.append("def f_%d():\n    return %d\n\n" % (i, i))
    return "".join(parts)


def _block_answer(find, repl):
    return "```python\n### 1 заменить\nНАЙТИ:\n%s\nЗАМЕНИТЬ:\n%s\n```" % (
        find, repl)


# ---------- закон: 300 строк — сама; 500+ — блоками ----------

def test_config_unleashed_law():
    assert config.CODER_FULL_FILE_LINES == 500
    assert config.CODER_BACKUP_LINES == 250
    assert not hasattr(config, "CODER_MAX_FILE_LINES")


def test_outline_maps_top_level_defs():
    src = "import os\n\n\ndef a():\n    return 1\n\n\nclass B:\n    pass\n"
    ol = repair._outline(src)
    # строки 1-базные, как их видит ast: def a — строки 4-5, class B — 8-9
    assert (ol[0][0], ol[0][1], ol[0][2][:5]) == (4, 5, "def a")
    assert ol[1][2] == "class B"


# ---------- режим БЛОКОВ: большой файл правится точечно ----------

def test_big_file_goes_block_mode(home, monkeypatch):
    target = home / "core" / "bigmod.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    src = _big_module(170)                       # ~512 строк
    assert len(src.splitlines()) > config.CODER_FULL_FILE_LINES
    target.write_text(src, encoding="utf-8")

    calls = []

    def fake_coder(prompt, max_tokens=None):
        calls.append(prompt)
        if "Какие блоки смотреть" in prompt:     # шаг 1: выбор по контуру
            assert "блок 3: строки" in prompt    # контур с номерами строк
            return "3"                           # кодер выбрал блок 3
        return _block_answer("def f_2():\n    return 2",
                             "def f_2():\n    return 22")

    monkeypatch.setattr(repair, "_ask_coder", fake_coder)
    out = repair.make_patch("core/bigmod.py", "исправь f_2")
    assert "ГОТОВ" in out, out
    assert "режим БЛОКОВ" in out and "применено блоков: 1" in out
    d = home / "data" / "patches" / "0001"
    patched = (d / "bigmod.py").read_text(encoding="utf-8")
    # точечная замена: одна функция поменялась, остальной файл нетронут
    assert "def f_2():\n    return 22" in patched
    assert "def f_1():\n    return 1" in patched
    assert "def f_169():\n    return 169" in patched
    assert len(patched.splitlines()) >= len(src.splitlines())
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert meta["mode"] == "blocks" and meta["src_lines"] > 500


def test_block_broken_syntax_one_selffix_retry(home, monkeypatch):
    r"""«Если есть ошибки — исправить самой»: сломанный блок уходит кодеру
    обратно (один ретрай), исправленный — в патч."""
    target = home / "core" / "bigmod.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_big_module(170), encoding="utf-8")
    state = {"n": 0}

    def fake_coder(prompt, max_tokens=None):
        if "Какие блоки смотреть" in prompt:
            return "3"
        state["n"] += 1
        if state["n"] == 1:                       # брак: синтаксис сломан
            return _block_answer("def f_2():\n    return 2",
                                 "def f_2(:\n    return 22")
        return _block_answer("def f_2():\n    return 2",  # исправление
                             "def f_2():\n    return 22")

    monkeypatch.setattr(repair, "_ask_coder", fake_coder)
    out = repair.make_patch("core/bigmod.py", "исправь f_2")
    assert "ГОТОВ" in out, out
    patched = ((home / "data" / "patches" / "0001" / "bigmod.py")
               .read_text(encoding="utf-8"))
    assert "return 22" in patched
    assert state["n"] == 2                        # был ровно один ретрай


# ---------- пошаговый закон: синтаксис после КАЖДОГО шага ----------

def test_apply_blocks_stepwise_all_good():
    src = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"
    blocks = [
        ("заменить", "def a():\n    return 1", "def a():\n    return 11"),
        ("конец", None, "Z = 3"),
        ("начало", None, "W = 0"),
        ("заменить", "def b():\n    return 2", "def b():\n    return 22"),
    ]
    new, n = repair._apply_blocks(src, blocks, "t.py")
    assert n == 4
    assert new.startswith("W = 0") and "return 11" in new
    assert "return 22" in new and "Z = 3" in new


def test_apply_blocks_stops_on_broken_step():
    src = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"
    blocks = [
        ("заменить", "def a():\n    return 1", "def a():\n    return 11"),
        ("заменить", "def b():\n    return 2", "def b(:\n    return 22"),
        ("конец", None, "Z = 3"),
    ]
    with pytest.raises(ValueError) as ei:
        repair._apply_blocks(src, blocks, "t.py")
    assert "блок 2" in str(ei.value) and "синтаксис" in str(ei.value)


def test_apply_blocks_anchor_laws():
    src = "def a():\n    return 1\n"
    # якорь не найден — честный отказ, не молчаливая порча
    with pytest.raises(ValueError) as e1:
        repair._apply_blocks(src, [("заменить", "нет такого", "x = 1")], "t")
    assert "не найден" in str(e1.value)
    # двусмысленный якорь (встречается дважды) — отказ
    twice = "x = 1\nx = 1\n"
    with pytest.raises(ValueError) as e2:
        repair._apply_blocks(twice, [("заменить", "x = 1", "y = 2")], "t")
    assert "2 раз" in str(e2.value)


def test_parse_blocks_format_errors():
    with pytest.raises(ValueError):
        repair._parse_blocks("```python\nнет заголовков\n```")
    with pytest.raises(ValueError):
        repair._parse_blocks(
            "```python\n### 1 заменить\nНАЙТИ без разделителей\n```")


# ---------- py_compile + бэкап + отчёт указа при ПРИМЕНЕНИИ ----------

def test_apply_reports_ukaz_and_backup(home, monkeypatch):
    target = home / "scripts" / "calc.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("OLD = 1\n", encoding="utf-8")
    monkeypatch.setattr(repair, "_ask_coder",
                        lambda prompt, max_tokens=None:
                        "```python\nNEW = 2\n```")
    repair.make_patch("scripts/calc.py", "обнови файл")
    out = repair.apply_patch(1)
    assert "ПРИМЕНЁН" in out
    # отчёт указа: строки, синтаксис, резервная копия
    assert "Изменено" in out and "строк в файле calc.py" in out
    assert "Синтаксис: OK" in out
    assert "Резервная копия:" in out
    backup = home / "data" / "patches" / "0001" / "backup_calc.py"
    assert backup.read_text(encoding="utf-8") == "OLD = 1\n"


def test_apply_red_syntax_rolls_back(home, monkeypatch):
    r"""Красный py_compile после записи = красная броня: автоОткат,
    старый файл на месте (закон один для тестов и синтаксиса)."""
    target = home / "scripts" / "calc.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("OLD = 1\n", encoding="utf-8")
    monkeypatch.setattr(repair, "_ask_coder",
                        lambda prompt, max_tokens=None:
                        "```python\nNEW = 2\n```")
    repair.make_patch("scripts/calc.py", "обнови файл")
    monkeypatch.setattr(repair, "_py_compile",
                        lambda path: (False, "SyntaxError: broken"))
    out = repair.apply_patch(1)
    assert "НЕ ПРИМЕНЁН" in out and "синтаксис" in out
    assert "я вернула на место" in out
    assert target.read_text(encoding="utf-8") == "OLD = 1\n"


def test_mid_size_file_full_mode_backup(home, monkeypatch):
    r"""Файл 300 строк (как app.py) — целиком; бэкап перед правкой —
    закон (файл длиннее 250)."""
    target = home / "core" / "app.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join("x = %d" % i for i in range(300)) + "\n"
    target.write_text(body, encoding="utf-8")
    monkeypatch.setattr(repair, "_ask_coder",
                        lambda prompt, max_tokens=None:
                        "```python\n" + body + "NEW = 1\n```")
    out = repair.make_patch("core/app.py", "добавь NEW = 1")
    assert "ГОТОВ" in out and "режим БЛОКОВ" not in out
    assert repair.apply_patch(1).startswith("патч №1 ПРИМЕНЁН")
    backup = home / "data" / "patches" / "0001" / "backup_app.py"
    assert backup.read_text(encoding="utf-8") == body
    assert "NEW = 1" in target.read_text(encoding="utf-8")
