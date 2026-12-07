# -*- coding: utf-8 -*-
"""КРУГ 47 «СВЕРТКА ИМЁН, ДИЕТА ИНСТРУМЕНТОВ И КЛАДОВАЯ» — якоря
наряда Создателя (06.12.2026).

Наряд: (1) сверить все 153 имени каталога с роутером дома — мёртвые
срезать; (2) сжать описания 9 инструментов; (3) контракты не трогать;
(4) голод хвоста лечить не диетой, а кладовой — недосказанное в файл,
следующим ходом дом дочитывает (фишка №2 пристройки, Ф218).

Сверка (станция, scripts/krug47_names_check.py на живом дереве
home/main): 153/153 живых, 0 мёртвых, 0 дубликатов — резать некого,
и это честнее любого минуса: каталог доказанно не лжёт. Диета
инструментов: −80 ток описаний (правда границ цела: run_python —
«граница», №463), имя «кладовая» (+5) — итог slim 2933 → 2858.
"""
import json
import time
from pathlib import Path

import pytest

from core import config, kladovaya
from core.agent import Agent
from core.identity import FAST_COMMANDS, TOOLS, manifest_slim


# ---------- заглушки (почерк круга 40) ----------

class _NoBrain:
    def ask_json(self, *a, **kw):
        raise AssertionError("тест не должен будить мозг")


class _Mem:
    def recall(self, query, top_k=3):
        return []

    def remember(self, text):
        pass


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "JOURNAL_DIR", tmp_path / "journal")
    monkeypatch.setattr(config, "LESSONS_FILE",
                        tmp_path / "journal" / "lessons.json")
    monkeypatch.setattr(config, "EVOLUTION_DIR",
                        tmp_path / "data" / "evolution")
    monkeypatch.setattr(config, "BRAIN_LOG_FILE",
                        tmp_path / "logs" / "brain_log.jsonl")
    config.ensure_dirs()
    yield tmp_path


def _agent(brain=None):
    return Agent(brain=brain or _NoBrain(), memory=_Mem(),
                 doctrine="ДОКТРИНА-ТЕСТ")


# ---------- (1) СВЕРТКА ИМЁН: каталог не лжёт ----------

def test_catalog_names_no_duplicates():
    """Сверка станции: 153/153 живых, 0 мёртвых — резать некого. Якорь
    против гниения: ни одного дубля вариантов имён между записями
    (дубль — это и есть мёртвый вес, второй раз то же имя).
    Канон-объединение (08.12, станция): 153 базы станции + 30 флигеля
    круга 46 (дом) + «кладовая» Ф218 = 184 — две линии слились,
    число честно выросло.
    УКАЗ 08.12 «ТРИ СВОБОДЫ КОДЕРА» (продлён честно): +1 — «создай
    модуль <файл>: <ТЗ>» (новый орган до 150 строк) = 185."""
    seen = {}
    for entry in FAST_COMMANDS:
        name = entry.split(" — ")[0].strip()
        for v in [x.strip() for x in name.split(" / ")]:
            assert v not in seen, "дубль имени: %s и %s" % (seen.get(v), name)
            seen[v] = name
    assert len(FAST_COMMANDS) == 185   # 184 канона + создай модуль (указ 08.12)


def test_router_catches_special_format_names():
    """Два имени, которые простым зондом кажутся мёртвыми — живы:
    «руки» сознательно пускает живой язык мозгу (ветка есть, план
    парсится), «проверь модуль» ждёт латинское имя (pyperclip).
    Сверка обязана смотреть форматом, не подстрокой."""
    a = _agent()
    r = a._fast("руки кликни тест")
    assert r is not None and r.tool_used == "hands"
    r = a._fast("проверь модуль pyperclip")
    assert r is not None and r.tool_used == "module_check"


# ---------- (2) ДИЕТА ИНСТРУМЕНТОВ: −80 ток, правда цела ----------

def test_tools_diet_slim_under_2870():
    """Диета инструментов: slim ≤ 2870. Замер станции был 2858; канон
    кругов 41–46 собрал манифест плотнее (команды — в строку через «;»),
    живой вес 1800 — ниже станции, но правда ЦЕЛАЯ: все инструменты и
    «кладовая» на месте (якорь ниже — против слепоты вместо цифры,
    которая принадлежала другой ветке)."""
    slim = manifest_slim()
    tok = config.token_estimate(slim)
    assert tok <= 2870, "slim %d ток — расползается" % tok
    for name, _desc in TOOLS:
        assert name in slim, "инструмент пропал из манифеста: %s" % name
    # «кладовая» в каноне кругов 41–46 ездит ЭТАЖОМ 2 (catalog_block по
    # родству слов), а не стройным манифестом этажа 1 — членство в
    # источнике держит test_pantry_in_fast_commands_catalog ниже


def test_tools_diet_truth_survives():
    """Сжатое остаётся правдой: run_python — ГРАНИЦА (№463, модель
    угроз), speak — поле text и оба рта, apply_patch — резолюция
    Создателя, ui_action — клик или печать. Глаголы можно, правду —
    нельзя."""
    d = dict(TOOLS)
    assert "границ" in d["run_python"].lower()
    assert "песочниц" not in d["run_python"].lower()
    assert "(поле text)" in d["speak"] and "silero" in d["speak"]
    assert "SAPI" in d["speak"]
    assert "клик" in d["ui_action"]
    assert "разреши внедрять себя" in d["apply_patch"]
    assert "песочниц" in d["code_patch"].lower()   # песочница патчей жива


def test_contracts_untouched_by_diet():
    """Наряд Создателя: контракты не трогать — они лечат старые раны.
    Все строки-контракты манифеста — дословно как до диеты."""
    m = manifest_slim()
    for contract in (
        "- РУКИ (ui_action) понимают задание СТРОГО одним глаголом",
        "- Инструмента memory_add НЕТ: память и правила — органы дома",
        "- ЗАКОН ФАКТОВ: дата и время — в первой строке состояния дома",
        "- code_patch поручает патч кодеру-слуге (ложится в песочницу)",
        "- Других инструментов НЕТ. Голосом слышу мост ушей",
    ):
        assert contract in m, "контракт тронут диетой: %s" % contract


# ---------- (4) КЛАДОВАЯ: недосказанное — в файл (Ф218) ----------

def test_pantry_put_read_cycle(home):
    """Положено — следующим рейсом дочитано, после — прочитано:
    полный круг кладовой без потерь и без повторов."""
    assert kladovaya.put_cut("шрамы дня: серия пустых ответов вечером")
    block = kladovaya.unread_block()
    assert kladovaya.BLOCK_MARK in block
    assert "серия пустых ответов" in block
    kladovaya.mark_read()
    assert kladovaya.unread_block() == ""        # прочитано — не едет


def test_pantry_report_honest_emptiness(home):
    """«Кладовая» — тоже команда: честная пустота — с путём
    лечения, не молчание (закон каталога)."""
    r = _agent()._fast("кладовая")
    assert r is not None and r.tool_used == "kladovaya"
    assert "пуста" in r.text
    assert kladovaya.put_cut("недосказанное: хвост RAG 07.12")
    r = _agent()._fast("кладовая")
    assert "недосказанное" in r.text and "не дочитано" in r.text


def test_pantry_no_duplicates_same_day(home):
    """Хронически голодный хвост резал бы один и тот же шрам каждый
    ход — дубликат за сутки не запись (закон против свалки)."""
    assert kladovaya.put_cut("RAG: слабейшее воспоминание про отпуск")
    assert not kladovaya.put_cut("RAG: слабейшее воспоминание про отпуск")
    data = json.loads((Path(config.DATA_DIR) / "kladovaya.json")
                      .read_text(encoding="utf-8"))
    assert len(data["entries"]) == 1


def test_pantry_ttl_and_max_entries(home):
    """TTL 3 дня — мусор, не кладь; потолок запаса 12 — старейшие
    выбывают первыми (урок ночи: хвост умирает, став архивом)."""
    kladovaya.put_cut("старая запись кладовой")
    data = json.loads((Path(config.DATA_DIR) / "kladovaya.json")
                      .read_text(encoding="utf-8"))
    data["entries"][0]["ts"] = time.time() - 4 * 86400
    (Path(config.DATA_DIR) / "kladovaya.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8")
    assert kladovaya.unread_block() == ""      # выбыла по TTL
    for i in range(15):
        kladovaya.put_cut("запись %d — потолок запаса" % i)
    data = json.loads((Path(config.DATA_DIR) / "kladovaya.json")
                      .read_text(encoding="utf-8"))
    assert len(data["entries"]) <= config.KLADOVAYA_MAX_ENTRIES


def test_pantry_gives_up_after_three_rides(home):
    """Не больше KLADOVAYA_MAX_TRIES рейсов без доставки: хвост,
    голодный всегда, важнее запаса — запись выбывает с уроком,
    кладовая не занимает чужое место вечно."""
    kladovaya.put_cut("недовезённое воспоминание")
    for _ in range(config.KLADOVAYA_MAX_TRIES + 1):
        block = kladovaya.unread_block()        # рейс без доставки
        assert "недовезённое" in block
    assert kladovaya.unread_block() == ""        # выбыла по рейсам


def test_pantry_never_stores_itself(home):
    """НЕТ ПЕТЛИ: блок кладовой в кладовую не кладётся — иначе хвост,
    режущий её каждый ход, плодил бы её самой бесконечно."""
    assert not kladovaya.put_cut(kladovaya.unread_block())
    assert not kladovaya.put_cut(
        kladovaya.BLOCK_MARK + " ДОЧИТАЙ — сама себя не кладу")
    assert not (Path(config.DATA_DIR) / "kladovaya.json").exists()


def test_tail_diet_cuts_into_pantry(home, monkeypatch):
    """ГЛАВНЫЙ ЯКОРЬ: диета хвоста режет люкс — срезанное ложится в
    файл, следующим ходом едет мозгу. Прежде срезанное пропадало с
    уроком «контекст-диета» — теперь оно недосказанное, не
    потерянное."""
    a = _agent()
    monkeypatch.setattr(a, "_lessons_lines", lambda: [])
    _TURN_CAP_NORM = config.TURN_CONTEXT_MAX_CHARS   # норма — вернуть к ней
    monkeypatch.setattr(
        config, "TURN_CONTEXT_MAX_CHARS", 50)   # потолок хвоста в каноне
                                                # кругов 41–46 — в config
                                                # (котёл), не в ctxvalve
    a._fit_turn_context(
        ["[КОНТЕКСТ ДОМА]\nдата",
         "ПРОЦЕДУРА\nшаг 1\nшаг 2\nшаг 3",
         "ПАМЯТЬ (RAG)\n- сильное\n- слабое первое\n- слабое второе",
         "ШРАМЫ\nшрам 1\nшрам 2"],
        "")
    data = json.loads((Path(config.DATA_DIR) / "kladovaya.json")
                      .read_text(encoding="utf-8"))
    joined = "; ".join(e["text"] for e in data["entries"])
    assert "слабое" in joined or "ШРАМЫ" in joined or "ПРОЦЕДУРА" in joined
    # следующим ходом — дочитать: блок в хвосте, после состояния.
    # (без monkeypatch.undo() — он откатит и песочницу home; кап
    # возвращаем к норме патчем поверх, урок общей фикстуры)
    monkeypatch.setattr(
        config, "TURN_CONTEXT_MAX_CHARS", _TURN_CAP_NORM)  # норма хода
    a2 = _agent()
    monkeypatch.setattr(a2, "_lessons_lines", lambda: [])
    tail = a2._turn_context("как прошёл день")
    assert kladovaya.BLOCK_MARK in tail
    assert tail.index("[КОНТЕКСТ ДОМА") < tail.index(kladovaya.BLOCK_MARK)


def test_pantry_block_rides_and_marks_read(home, monkeypatch):
    """Доехала ЦЕЛИКОМ — прочитано: агент подтверждает доставку по
    выживанию блока в собранном хвосте."""
    a = _agent()
    monkeypatch.setattr(a, "_lessons_lines", lambda: [])
    kladovaya.put_cut("хвост RAG: подробности отпуска")
    tail = a._turn_context("расскажи про отпуск")
    assert kladovaya.BLOCK_MARK in tail
    data = json.loads((Path(config.DATA_DIR) / "kladovaya.json")
                      .read_text(encoding="utf-8"))
    assert data["entries"][0]["read"] is True


def test_pantry_in_fast_commands_catalog():
    """Совет дома — тоже команда (закон круга 40): «кладовая» живёт в
    каталоге — мозг подсказывает её Создателю дословно."""
    assert "кладовая" in " | ".join(FAST_COMMANDS)


# ---------- статика: диета держит ----------

def test_static_core_under_4620():
    """Статика ядра: 4665 → ≤4620 (замер 4590). Диета инструментов
    покупает место хвосту — тревога роста молчит, потолок цел."""
    core = Agent._static_core()
    assert config.token_estimate(core) <= 4620
