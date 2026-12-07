# -*- coding: utf-8 -*-
"""КРУГ 43 «ЧЕРДАК ДОКТРИНЫ» (№488, ЧП дня-23): ядро+доктрина 4150 ток
не влезли в бюджет L0 4078 — Марфа сутки во фоллбэке, «минус 0 на
историю» (история — отдельные сообщения, ни при чём). Уборка — орган
дома (core/doctrine_hygiene.py): будильник >97% бюджета → вынести
старейшие записи на чердак до 85%; записи не удаляются, бэкап — до
первой же записи; mood и прочие ключи файла нетронуты; монолит и
безнадёжный размер — честный отказ (ЧП остаётся ЧП); броня: сбой
уборки не роняет дом.

ГЛАВНЫЙ якорь — test_agent_boots_out_of_fallback: файл доктрины за
порогом (как у Создателя на станции) → Agent грузит её с диска →
дом сам выносит хвост на чердак и влезает в закон — фоллбэк не нужен.
"""
import json
from pathlib import Path

import pytest

from core import config, context, doctrine_hygiene
from core.agent import Agent
from core.brain import BrainClient


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "DOCTRINE_FILE",
                        tmp_path / "data" / "creator_doctrine.json")
    config.ensure_dirs()
    return tmp_path


def _budget() -> int:
    """Бюджет L0 — той же формулой, что agent._static_system."""
    return (config.PROMPT_BUDGET_TOKENS
            - config.token_estimate(BrainClient.PREAMBLE))


def _core() -> str:
    return Agent._static_core()


def _fat_doctrine(records: int = 70) -> str:
    """Доктрина-«станция»: записи-абзацы; хвост помечен — он и уедет."""
    parts = ["Запись №%02d: живое правило дома номер %d — дом помнит "
             "его и применяет каждый день" % (i, i)
             for i in range(1, records + 1)]
    parts.append("Хвост дома: старейшая запись дома")
    return "\n\n".join(parts)


def _write_doctrine(text: str, mood=None) -> Path:
    path = Path(config.DOCTRINE_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"doctrine": text}
    if mood is not None:
        payload["mood"] = mood
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return path


# ---------- тихий дом молчит ----------

def test_healthy_doctrine_stays_silent(home):
    """Ниже будильника — ничего не трогаем: ни текст, ни файлы."""
    d = "Короткая доктрина дома."
    assert doctrine_hygiene.plan_trim(d, _core(), _budget()) is None
    assert doctrine_hygiene.ensure_budget(d, _core(), _budget()) == d
    assert not (Path(config.DATA_DIR) / "doctrine_archive.txt").exists()


# ---------- ЧП: план уборки ----------

def test_chp_doctrine_gets_attic_plan(home):
    """Моделируем день-23: перелив → план, ничего не теряется."""
    core, budget = _core(), _budget()
    d = _fat_doctrine()
    plan = doctrine_hygiene.plan_trim(d, core, budget)
    assert plan is not None
    assert plan["l0_before"] > budget               # было ЧП, как на станции
    # ДОСТАТОЧНОСТЬ: ниже будильника — следующий старт молчит.
    # Цель 85% при полном ядре (3804 ток = 93% бюджета) недостижима
    # в принципе — честный флаг degraded, а не выпотрошение.
    assert plan["l0_after"] <= plan["trigger"]
    assert plan["l0_after"] <= plan["budget"]
    if plan["degraded"]:
        assert plan["l0_after"] > plan["target"]    # цель честно не достигнута
        assert plan["l0_after"] <= plan["trigger"]  # но ниже будильника
    # потолок доктрины (круг 38) уважен
    assert config.token_estimate(plan["keep"]) <= config.PROMPT_BUDGET_TOKENS // 2
    # ничего не потеряно: keep + moved = все записи
    kept = doctrine_hygiene._split_records(plan["keep"])
    assert len(kept) + len(plan["moved"]) == \
        len(doctrine_hygiene._split_records(d))
    # вынесен ХВОСТ (старейшие = последние абзацы, правило 3)
    assert plan["moved"][-1] == "Хвост дома: старейшая запись дома"
    # вынесенное — дословно из доктрины, без искажений
    src = set(doctrine_hygiene._split_records(d))
    assert all(m in src for m in plan["moved"])


def test_duplicates_leave_first(home):
    """Дубликаты — на чердак первыми, в каком бы порядке ни лежала доктрина."""
    core = _core()
    # КРУГ 46: сценарий ЧП строит СВОЙ перевес — бюджет теста не
    # зависит от потолка дома (5500 круга 46 против 4300 круга 41:
    # доктрина дома иная, якорь строит перевес сам, честно и тесно)
    budget = -1
    d = "\n\n".join(
        ["Правило А: не выдумывай", "Правило Б: отвечай кратко"]
        + ["Запись №%d: живое правило дома номер %d" % (i, i)
           for i in range(1, 60)]
        + ["Правило А: не  выдумывай"])          # дубль (пробелы не в счёт)
    budget = config.token_estimate(core) + config.token_estimate(d) // 2
    plan = doctrine_hygiene.plan_trim(d, core, budget)
    assert plan is not None
    assert "Правило А: не выдумывай" in \
        doctrine_hygiene._split_records(plan["keep"])     # первый живёт
    assert "Правило А: не  выдумывай" in plan["moved"]     # дубль — на чердак


def test_monolith_refuses_honestly(home):
    """Один абзац-монолит: резать вслепую нельзя — текст без потерь."""
    core, budget = _core(), _budget()
    d = "Единственный абзац-монолит: " + "живое правило дома " * 400
    assert doctrine_hygiene.plan_trim(d, core, budget) is None
    assert doctrine_hygiene.ensure_budget(d, core, budget) == d


def test_unwinnable_size_refuses(home):
    """Обе записи больше бюджета — план-пустышка лжив, честен None."""
    core, budget = _core(), _budget()
    d = ("Запись А: " + "х" * 9000 + "\n\n" + "Запись Б: " + "у" * 9000)
    assert doctrine_hygiene.plan_trim(d, core, budget) is None


# ---------- запись на диск: чердак, бэкап, mood ----------

def test_apply_attic_backup_and_mood(home):
    """Конец-в-конец: чердак записан, бэкап = оригинал, mood цел,
    закон дома (build_system) прощает подрезанную доктрину."""
    core, budget = _core(), _budget()
    d = _fat_doctrine()
    _write_doctrine(d, mood={"temperature": 0.6, "top_p": 0.8})
    new_d = doctrine_hygiene.ensure_budget(d, core, budget)
    assert new_d != d
    # закон дома прощает: сборка проходит без ValueError
    context.build_system(doctrine=new_d, state_text="", genome_rules=[],
                         core=core, budget=budget)
    # mood и ключи нетронуты (правило 7), доктрина — новая
    data = json.loads(Path(config.DOCTRINE_FILE).read_text(encoding="utf-8"))
    assert data["mood"] == {"temperature": 0.6, "top_p": 0.8}
    assert data["doctrine"] == new_d
    # чердак: заголовок с причиной + вынесенные записи целиком
    attic = (Path(config.DATA_DIR) / "doctrine_archive.txt").read_text(
        encoding="utf-8")
    assert "ЧЕРДАК ДОКТРИНЫ" in attic and "Причина" in attic
    for m in doctrine_hygiene.plan_trim(d, core, budget)["moved"]:
        assert m in attic
    # бэкап = оригинальная доктрина, до первой же записи (правило 1)
    backups = sorted(Path(config.DATA_DIR).glob("doctrine_backup_*.json"))
    assert backups, "бэкап доктрины не записан"
    assert json.loads(backups[-1].read_text(encoding="utf-8"))["doctrine"] == d


def test_second_sweep_silent_and_stale_plan_refused(home):
    """Идемпотентность + честный отказ устаревшему плану."""
    core, budget = _core(), _budget()
    d = _fat_doctrine()
    _write_doctrine(d, mood={"temperature": 0.5})
    new_d = doctrine_hygiene.ensure_budget(d, core, budget)
    # вторая уборка молчит: дом уже влез
    again = doctrine_hygiene.ensure_budget(new_d, core, budget)
    assert again == new_d
    # план от СТАРОЙ доктрины к новому файлу — False, файл не тронут
    stale = doctrine_hygiene.plan_trim(d, core, budget)
    assert stale is not None
    assert doctrine_hygiene.apply_plan(stale) is False
    assert json.loads(Path(config.DOCTRINE_FILE).read_text(
        encoding="utf-8"))["doctrine"] == new_d


def test_archive_appends_not_overwrites(home):
    """Чердак — книга: повторная уборка ДОЗАПИСЫВАЕТ, не затирает."""
    core, budget = _core(), _budget()
    _write_doctrine(_fat_doctrine())
    doctrine_hygiene.ensure_budget(_fat_doctrine(), core, budget)
    attic = Path(config.DATA_DIR) / "doctrine_archive.txt"
    first = attic.read_text(encoding="utf-8").count("ЧЕРДАК ДОКТРИНЫ")
    # доктрина снова разрослась (новые записи поверх) — снова уборка
    regrown = _fat_doctrine(records=90)
    _write_doctrine(regrown)
    doctrine_hygiene.ensure_budget(regrown, core, budget)
    second = attic.read_text(encoding="utf-8").count("ЧЕРДАК ДОКТРИНЫ")
    assert first >= 1 and second == first + 1


def test_backup_rotation_keeps_last_dozen(home):
    """Бэкапы не копятся вечно: держим последние DOCTRINE_BACKUP_KEEP."""
    core, budget = _core(), _budget()
    data_dir = Path(config.DATA_DIR)
    data_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 13):                        # 12 старых бэкапов
        (data_dir / ("doctrine_backup_20260101_%02d00.json" % i)).write_text(
            "{}", encoding="utf-8")
    d = _fat_doctrine()
    _write_doctrine(d)
    doctrine_hygiene.ensure_budget(d, core, budget)
    backups = sorted(data_dir.glob("doctrine_backup_*.json"))
    assert len(backups) == config.DOCTRINE_BACKUP_KEEP
    assert json.loads(backups[-1].read_text(encoding="utf-8"))["doctrine"] == d


# ---------- ГЛАВНЫЙ якорь: агент выходит из фоллбэка сам ----------

def test_agent_boots_out_of_fallback(home):
    """Файл доктрины за порогом (станция, день-23) → Agent грузит её
    с диска → дом сам выносит хвост на чердак и влезает в закон."""
    from core.memory import Memory
    core, budget = _core(), _budget()
    d = _fat_doctrine()
    # до уборки — ровно то самое ЧП
    assert config.token_estimate(core) + config.token_estimate(d) + 1 > budget
    _write_doctrine(d, mood={"temperature": 0.6})
    a = Agent(brain=BrainClient(), memory=Memory(data_dir=Path(config.DATA_DIR)))
    # после — закон прощает, фоллбэк не нужен
    l0 = config.token_estimate(core) + config.token_estimate(a.doctrine) + 1
    assert l0 <= budget
    # одна правда: агент живёт тем, чем записан файл
    assert json.loads(Path(config.DOCTRINE_FILE).read_text(
        encoding="utf-8"))["doctrine"] == a.doctrine
    # чердак записан
    assert (Path(config.DATA_DIR) / "doctrine_archive.txt").exists()
    # и полный путь сборки системы жив
    a._static_system()


# ---------- числа закона ----------

def test_law_numbers_live_in_config():
    """Традиция круга 41: числа — из закона config, не из памяти теста."""
    assert config.DOCTRINE_TRIM_TRIGGER_RATIO == 0.97
    assert config.DOCTRINE_TRIM_TARGET_RATIO == 0.85
    assert config.DOCTRINE_TRIM_TARGET_RATIO < config.DOCTRINE_TRIM_TRIGGER_RATIO
    assert config.DOCTRINE_BACKUP_KEEP >= 5
    # будильник внутри бюджета: 97% бюджета L0 — ниже самого бюджета
    assert int(_budget() * config.DOCTRINE_TRIM_TRIGGER_RATIO) < _budget()
