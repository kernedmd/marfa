# -*- coding: utf-8 -*-
"""МАРФА — золотой якорь круга 64 «ДОДЕЛАЙ ОТВЕТ» (24.12.2026).

Жалоба Создателя: «марфа недоделывает, она пишет минуту и прекращает
диалог в чате». Круг лечит три корня:
  1) СПАСАТЕЛЬ ОБРЫВА (brain): ответ, обрезанный по бюджету печати
     (finish_reason=length), больше не умирает на «мозг не дал
     валидный JSON за 2 попытки» — недописанная строка «answer»
     спасается и едет Создателю с честной меткой («скажи „продолжи“»);
  2) ДОКУМЕНТ ЦЕЛИКОМ (agent): длинная реплика Создателя сохраняется
     домом в data/inbox/ и доезжает до мозга честной справкой (путь,
     размер, начало и конец); инструмент save_document кладёт документ
     в файл ЦЕЛИКОМ — без минуты пересказа и без обрезки;
  3) ЧЕСТНАЯ ИСТОРИЯ (dialog): сверхбюджетный ход в истории живёт
     головой и хвостом с честным «…», а не «первой фразой» в 100 симв.
Плюс: живой черновик без JSON-скафандра и живой кламп пятого члена
закона контекста (слова Создателя).
"""
from pathlib import Path

import pytest

import core.agent as agent_module
import core.brain as brain_module
import core.dialog as dialog_module
from core import config
from core.agent import Agent
from core.brain import (BrainClient, BrainError, BRAIN_CUT_NOTE,
                        _finish_reason, _preview_clean,
                        _salvage_cut_answer)
from core.dialog import DialogStore


def _обрезанный_мозг(тело):
    """Фальшивый мозг: всегда возвращает JSON, обрезанный по length."""
    мозг = BrainClient(brain_url="")

    def _post(path, payload):
        return {"choices": [{"message": {"role": "assistant",
                                         "content": тело},
                             "finish_reason": "length"}],
                "usage": {"prompt_tokens": 100,
                          "completion_tokens": 320}}
    мозг._post = _post
    return мозг


# ---------- 1: спасатель обрыва ----------

def test_спасатель_обрыва_диалог_не_умирает():
    """Минута письма не летит в корзину: обрезанный ответ доезжает."""
    мозг = _обрезанный_мозг(
        '{"answer": "Создатель, я прочитала протокол и уже проверила '
        'файл: первая часть совпадает, хвост надо дописать')
    out = мозг.ask_json("сохрани протокол")
    assert isinstance(out, dict)
    assert out.get("обрезан") is True
    assert "прочитала протокол" in (out.get("answer") or "")
    assert "продолжи" in out["answer"]        # путь лечения — в метке
    assert out.get("action") is None          # действие не выдумываем


def test_мусор_не_спасается_и_не_выдаёт_себя_за_ответ():
    """Не всякий брак — обрыв: честный BrainError остаётся честным."""
    мозг = BrainClient(brain_url="")

    def _post(path, payload):
        return {"choices": [{"message": {"role": "assistant",
                                         "content": "просто текст без JSON"},
                             "finish_reason": "stop"}]}
    мозг._post = _post
    with pytest.raises(BrainError):
        мозг.ask_json("проверь")


def test_юнит_спасателя():
    assert _salvage_cut_answer(
        '{"answer": "Привет, Создатель') == "Привет, Создатель"
    assert _salvage_cut_answer('{"action": {"tool": "write_fi') == ""
    a = _salvage_cut_answer(
        '{"answer": "весь ответ целиком", "action": {"tool": "wr')
    assert a == "весь ответ целиком"    # ответ закрылся — резали хвост
    assert _salvage_cut_answer("мусор без скобки") == ""
    assert _salvage_cut_answer('{"ответ": "русский ключ') == "русский ключ"


def test_метка_обрыва_говорит_путь_лечения():
    assert "продолжи" in BRAIN_CUT_NOTE


# ---------- 2: живой черновик без скафандра ----------

def test_превью_без_json_скафандра():
    assert _preview_clean('{"answer": "Привет, как дела?') \
        == "Привет, как дела?"
    assert _preview_clean('{"answer": "весь ответ"}') == "весь ответ"
    assert _preview_clean("Обычный текст без JSON") == "Обычный текст без JSON"
    assert _preview_clean("") == ""


def test_finish_reason_честен():
    assert _finish_reason(
        {"choices": [{"finish_reason": "length"}]}) == "length"
    assert _finish_reason({"choices": [{}]}) == ""
    assert _finish_reason({}) == ""
    assert _finish_reason("мусор") == ""


# ---------- 3: документ целиком ----------

def test_документ_целиком_в_файл_а_не_в_контекст(tmp_path):
    было = config.DATA_DIR
    config.DATA_DIR = tmp_path
    try:
        агент = Agent.__new__(Agent)
        длинный = ("МАРФА — ПРОТОКОЛ СИНХРОНИЗАЦИИ v1.15\n"
                   + "пункт номер один. " * 400)
        справка = агент._turn_document_fit(длинный)
        assert "data/inbox/" in справка
        assert "save_document" in справка
        assert len(справка) <= 1000      # резерв слов (закон 0.3) дышит
        файлы = list((tmp_path / "inbox").glob("документ_*.txt"))
        assert len(файлы) == 1
        assert файлы[0].read_text(encoding="utf-8") == длинный   # ЦЕЛИКОМ
        assert агент._turn_document == "data/inbox/" + файлы[0].name
        # короткая реплика не тронута — живой чат не знает о законе
        assert агент._turn_document_fit("привет") == "привет"
        assert агент._turn_document == ""
    finally:
        config.DATA_DIR = было


def test_save_document_кладёт_целиком(tmp_path):
    было = config.DATA_DIR
    цель = Path(config.HOME_DIR) / "data" / "k64_тест_копия.md"
    try:
        агент = Agent.__new__(Agent)
        config.DATA_DIR = tmp_path
        тело = "МАРФА — ПРОТОКОЛ v1.15\n" + "раз. " * 900
        агент._turn_document_fit(тело)
        ответ = агент._act({"tool": "save_document",
                            "args": {"path": "data/k64_тест_копия.md"}})
        assert "записано" in ответ.text
        assert "целиком" in ответ.text
        # ЦЕЛИКОМ, не обрезок в 320 токенов:
        assert цель.read_text(encoding="utf-8") == тело
    finally:
        config.DATA_DIR = было
        try:
            цель.unlink(missing_ok=True)
        except Exception:
            pass


def test_save_document_без_пути_говорит_честно():
    агент = Agent.__new__(Agent)
    агент._turn_document = "data/inbox/документ_x.txt"
    ответ = агент._act({"tool": "save_document", "args": {}})
    assert "args.path" in ответ.text


def test_save_document_чужой_источник_не_читается(tmp_path):
    """Полка data/inbox — единственный источник: выход за полку — отказ."""
    было = config.DATA_DIR
    config.DATA_DIR = tmp_path
    try:
        агент = Agent.__new__(Agent)
        агент._turn_document = ""
        ответ = агент._act({"tool": "save_document",
                            "args": {"source": "core/agent.py",
                                     "path": "data/k64_тест_2.md"}})
        assert "не смогла прочитать" in ответ.text
        assert not (Path(config.HOME_DIR) / "data" / "k64_тест_2.md").exists()
    finally:
        config.DATA_DIR = было


# ---------- 4: честная история ----------

def test_история_сверхбюджетного_хода_головой_и_хвостом():
    длинный = ("А" * 400) + " СЕРЕДИНА " + ("Б" * 4600)
    ходы = [{"role": "user", "text": длинный}]
    сообщения = DialogStore.render_messages(ходы, budget=1000)
    assert len(сообщения) == 1
    текст = сообщения[0]["content"]
    assert "середина хода сокращена" in текст
    assert текст.lstrip().startswith("А" * 50)      # голова жива
    assert текст.rstrip().endswith("Б" * 50)        # хвост с просьбой жив
    assert config.token_estimate(текст) <= 1100     # диета Ф53 цел (+метка)


# ---------- 5: закон дышит — слова Создателя клампятся ----------

def test_закон_дышит_слова_создателя_клампятся():
    мозг = BrainClient(brain_url="")
    увидели = []

    def _post(path, payload):
        увидели.append(payload)
        return {"choices": [{"message": {
            "role": "assistant",
            "content": "{\"answer\": \"ок\"}"},
            "finish_reason": "stop"}]}
    мозг._post = _post
    длинный = "в" * 12000
    out = мозг.ask_json(длинный,
                        history=[{"role": "user", "content": "и" * 3000},
                                 {"role": "assistant", "content": "ы" * 3000}])
    assert out == {"answer": "ок"}
    последнее = увидели[-1]["messages"][-1]["content"]
    assert "середина сообщения сокращена законом" in последнее
    assert len(последнее) < 12000


# ---------- 6: швы круга в файлах дома (и идемпотентность) ----------

def test_швы_круга_64_в_файлах_дома():
    корень = Path(brain_module.__file__).resolve().parent.parent
    мозг = (корень / "core" / "brain.py").read_text(encoding="utf-8-sig")
    агент = (корень / "core" / "agent.py").read_text(encoding="utf-8-sig")
    диалог = (корень / "core" / "dialog.py").read_text(encoding="utf-8-sig")
    assert "КРУГ64" in мозг and "BRAIN_CUT_NOTE" in мозг
    assert "_salvage_cut_answer" in мозг
    assert "_preview_clean" in мозг
    assert "_turn_document_fit(user_text)" in агент
    assert "save_document" in агент
    assert 'decision.get("обрезан")' in агент   # обрезок не в кэш ответов
    assert "_cap_head_tail" in диалог
    assert "середина сообщения сокращена законом" in мозг
