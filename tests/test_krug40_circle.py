# -*- coding: utf-8 -*-
"""КРУГ 40 «КОНСТИТУЦИЯ, ЭВОЛЮЦИЯ И ЧЕСТНОЕ ЗЕРКАЛО» — якоря аудита
Создателя (день-19, 29.11.2026, части 10-12, №441-480).

Разобраны identity.py + evolution/lessons.py + evolution/journal.py.
БЛОК 0 (№441-444) — артефакты рендера 4/4 (хвостовые пробелы KINDS,
ключей скелета, имён TOOLS и stats_line): код не болел — болел текст
выгрузки; закрыты проверкой по живому коду (седьмой файл того же
почерка). Починенное здесь: №445-485, закрытые проверкой: №449 (круг 39
уже перевёл мастерскую на AST-скан и subprocess), №450-история (бомба
истории обезврежена кругом 36 — двойной потолок ask_json), №478
(context="" и так был пуст), часть №448 (journal/ под замком стража с
круга 37) и часть №452 (pyperclip в белом списке аптечки с круга 39).
"""
import json
from pathlib import Path

import pytest

from core import config
from core.agent import Agent
from core.identity import (FAST_COMMANDS, TOOLS, capabilities_report,
                           bridge_note, camera_note, coder_note,
                           hands_note, manifest_slim)


# ---------- заглушки ----------

class _NoBrain:
    """Мозг-заглушка: быстрые команды не должны будить 30B."""

    def ask_json(self, *a, **kw):
        raise AssertionError("тест не должен будить мозг")


class _ActionBrain:
    """Мозг, который сразу зовёт инструмент."""

    def __init__(self, tool):
        self.tool = tool

    def ask_json(self, *a, **kw):
        return {"action": {"tool": self.tool, "args": {}}}


class _Mem:
    def recall(self, query, top_k=3):
        return []

    def remember(self, text):
        pass


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MARFA_HOME", str(tmp_path))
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


# ---------- №451/453: каталог догнал роутер ----------

def test_self_inspect_in_own_catalog():
    """№451: «изучи себя» — в собственном каталоге команд (прежде
    упоминалась только прозой в конце манифеста)."""
    assert "изучи себя" in " | ".join(FAST_COMMANDS)


def test_personality_circle_visible_to_brain():
    """№453: тридцать рефлексов личности (круг 24) — в каталоге, и мозг
    их ВИДИТ: КРУГ 41 (№482) — два этажа: статикой (ядро команд) или
    по родству (группы каталога доставляют точные имена в хвост хода,
    когда слова Создателя о том). Мозг видит их и подсказывает
    дословно, а не фантазирует."""
    corpus = " | ".join(FAST_COMMANDS)
    for name in ("чего ты не знаешь", "спроси меня о чём-нибудь",
                 "что тебе интересно", "что было впервые", "что навсегда",
                 "с чем связано", "дежавю", "наши ритмы", "чего ты ждёшь",
                 "что ты любишь", "что я люблю", "какая ты",
                 "пора отдохнуть", "позаботься обо мне", "вехи",
                 "чего ты хочешь", "что для тебя важно",
                 "самый памятный день", "запомни навсегда"):
        assert name in corpus, "нет в каталоге: " + name
    slim = manifest_slim()
    from core import identity
    group_corpus = " | ".join(n for _, names in identity.COMMAND_GROUPS
                              for n in names)
    for name in ("изучи себя", "чему ты учишься", "проверь модуль",
                 "дежавю", "вехи", "какая ты"):
        assert name in slim or name in group_corpus, \
            "мозг слеп к команде (нет ни в статике, ни в группах): " + name


def test_learning_command_is_real(home):
    """№446: «чему ты учишься» — живая команда: журнал оживает (сорта
    за неделю), мост строит предложения; мозг молчит."""
    r = _agent().handle("чему ты учишься")
    assert r.source == "python" and r.tool_used == "learning"
    assert "ЧЕМУ Я УЧУСЬ" in r.text


def test_check_module_advice_is_executable_now(home, monkeypatch):
    """№452, ГЛАВНЫЙ: совет «проверь модуль pyperclip» (его дают руки и
    агент при отказе буфера) — теперь команда, а не ложное обещание:
    быстрый трек ловит её ДО мозга; диагноз — от аптечки. Вторая
    половина пункта закрыта проверкой: pyperclip в белом списке с
    круга 39 (замок лжи №435 держит)."""
    assert "pyperclip" in config.APTEKA_PINNED
    from core import selfcare

    def fake_ensure(name, timeout=None):
        return {"ok": False, "already": False, "version": None, "secs": 0.0,
                "import_name": name, "pkg": name, "rc": None, "tail": "",
                "why": "not_whitelisted", "status": "absent"}
    monkeypatch.setattr(selfcare, "ensure_module", fake_ensure)
    r = _agent().handle("проверь модуль pyperclip")
    assert r.source == "python" and r.tool_used == "module_check"
    assert "не знаком" in r.text or "whitelist" in r.text.lower()
    # камера — по-прежнему своей ветвью (живой тест сенсором и кадром)
    r2 = _agent().handle("проверь модуль камеры")
    assert r2.tool_used == "camera_selftest"


# ---------- №457: speak — в TOOLS, меню без ручной дописки ----------

def test_speak_in_tools_and_menu_once(home):
    """№457: speak — родной инструмент в TOOLS (VOICE_TOOL_NOTE велит
    звать его с круга 23); меню при ошибке больше не дописывает его
    руками — источник истины один."""
    names = [n for n, _ in TOOLS]
    assert "speak" in names
    assert "speak" in ", ".join(names)
    r = _agent(_ActionBrain("filesystem")).handle("изучи свои файлы")
    assert "неизвестный инструмент: filesystem" in r.text
    assert r.text.count("speak") >= 1
    assert ", speak, speak" not in r.text   # ручная дописка умерла


def test_run_python_described_as_border_not_sandbox():
    """№463: описание инструмента — модель угроза для мозга: «песочницы»
    нет (hands: ГРАНИЦА — AST-белый список, отдельный процесс)."""
    desc = dict(TOOLS)["run_python"]
    assert "песочниц" not in desc.lower()
    assert "границ" in desc.lower()


# ---------- №458: «ЧЕГО НЕ УМЕЮ» не отрицает живое горло ----------

def test_limits_section_tells_voice_truth():
    """№458: горло silero поднято (Ф121), тембры меняются — зеркало
    больше не обещает «свой голос появится, когда Создатель наймёт
    TTS-модель». Честные границы остаются (петь, копировать голоса)."""
    r = capabilities_report(memory=None, eyes_ok=False, ears_ok=False)
    low = r.lower()
    assert "silero" in low and "бая" in low          # живое горло названо
    assert "наймёт" not in low and "наймет" not in low
    assert "не умею" in low                           # границы честно есть
    assert "петь" in low


def test_manifest_dead_third_catalog_removed():
    """№459: мёртвый manifest() удалён (никем не вызывался, а в тексте
    жила мина «Рта у меня нет — не обещай озвучить»). Полное зеркало
    одно — «изучи себя»."""
    import core.identity as identity
    assert not hasattr(identity, "manifest")


# ---------- №460-462: зеркало судит по живым источникам ----------

def test_camera_note_one_source_any_illness(monkeypatch):
    """№460: камера — eyes.camera_module_ok (кэш глаз), не свой импорт
    cv2; битый cv2 (НЕ-ImportError) не роняет заметку."""
    from core import eyes as _eyes

    def broken():
        raise OSError("DLL load failed")     # не ImportError!
    monkeypatch.setattr(_eyes, "camera_module_ok", broken)
    note = camera_note()
    assert "не готова" in note               # честная строка, не крах
    monkeypatch.setattr(_eyes, "camera_module_ok", lambda: True)
    assert "готова" in camera_note()


def test_bridge_note_listens_to_heartbeat_first(monkeypatch):
    """№461: мост — по СЕРДЦЕБИЕНИЮ службы (как состояние дома), файлы —
    уточнение: «построен» при мёртвой службе больше не говорится."""
    from sensors import ear_bridge

    monkeypatch.setattr(ear_bridge, "state_line", lambda: "мост ушей: жив")
    assert "жив" in bridge_note()
    monkeypatch.setattr(ear_bridge, "state_line", lambda: "")  # пульса нет
    monkeypatch.setattr(ear_bridge, "find_whisper_model", lambda: None)
    monkeypatch.setattr(ear_bridge, "find_whisper_server",
                        lambda: None)
    note = bridge_note()
    assert "построен" not in note.split("и жив")[0] or "и жив" not in note
    assert "модели whisper нет" in note


def test_hands_note_states_fact_not_creators_will(tmp_path, monkeypatch):
    """№462: «ВКЛЮЧЕНА резолюцией Создателя» — приписывание воли по
    одному файлу (файл умеет создавать и сам дом). Теперь — факт + честная
    оговорка; сухой режим — без изменений."""
    monkeypatch.setattr(config, "HANDS_ENABLED_FILE",
                        tmp_path / "нет_резолюции.json")
    assert "сухой режим" in hands_note()
    gate = tmp_path / "hands_enabled.json"
    gate.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(config, "HANDS_ENABLED_FILE", gate)
    note = hands_note()
    assert "ВКЛЮЧЕНА" in note
    assert "резолюцией Создателя" not in note   # воля не приписана
    assert "не проверяю" in note                # честная оговорка есть


def test_coder_note_public_api_and_honest_states(monkeypatch):
    """№471: кодер — по публичному API repair (model_present +
    server_alive), без приватной щели _find_model; «слуга по вызову»
    отличается от «сервер поднят»."""
    from core import repair

    monkeypatch.setattr(repair, "model_present", lambda: False)
    assert "нечем" in coder_note()
    monkeypatch.setattr(repair, "model_present", lambda: True)
    monkeypatch.setattr(repair, "server_alive", lambda: False)
    note = coder_note()
    assert "по вызову" in note and "спит" in note
    monkeypatch.setattr(repair, "server_alive", lambda: True)
    assert "поднят" in coder_note()


def test_apteka_line_from_single_source():
    """№472: список аптечки — из config.APTEKA_PINNED (единый источник),
    а не «и другие из requirements.txt» (обещание шире замка)."""
    r = capabilities_report(memory=None, eyes_ok=False, ears_ok=False)
    assert "белый список" in r
    for key in config.APTEKA_PINNED:
        assert key in r, "в зеркале нет модуля аптечки: " + key
    assert "requirements.txt" not in r


def test_slim_manifest_admits_broken_workshop_scan(monkeypatch):
    """№473: скан мастерской упал — промпт честно говорит «инструменты
    могут быть, но не видны» (прежде молчание лгало умолчанием: _act
    зовёт их, а манифест делал вид, что их нет)."""
    from core import customtools

    def boom():
        raise RuntimeError("скан упал")
    monkeypatch.setattr(customtools, "prompt_line", boom)
    slim = manifest_slim()
    assert "скан упал" in slim
    assert "архитектору" in slim


def test_report_notes_are_armored(monkeypatch):
    """№475: каждый орган диагноза — в своей броне: упавший орган говорит
    о себе, а не роняет весь «изучи себя» (руки прежде были вне брони)."""
    import core.identity as identity

    def boom():
        raise RuntimeError("орган упал")
    monkeypatch.setattr(identity, "hands_note", boom)
    r = capabilities_report(memory=None, eyes_ok=False, ears_ok=False)
    assert "Изучила себя" in r            # отчёт жив
    assert "архитектору" in r             # орган честно сказал о себе


def test_self_inspect_reports_progress_in_ether(home, monkeypatch):
    """№475: «изучи себя» собирает живые органы (секунды!) — эфир
    говорит, что происходит, а не молчит."""
    from core import progress
    seen = []
    monkeypatch.setattr(progress, "stage",
                        lambda text: seen.append(text))
    r = _agent().handle("изучи себя")
    assert r.source == "python" and seen, "эфир промолчал"


# ---------- №464: заповеди неприкосновенны в хвосте хода ----------

def test_constitution_reserved_in_fat_tail(home, monkeypatch):
    """№464, ГЛАВНЫЙ: толстое состояние прежде съедало ПЕРВЫЕ заповеди
    посреди строки (хвост режется с головы, блок стоял вторым). Теперь
    заповеди — последними и целиком: сборка сама диетит люксы, потолок
    хвоста держится, полузаконов нет."""
    import core.agent as agent_mod
    fat_state = "Состояние дома. Часы, RAM, квант и прочее. " * 90  # ~4К
    monkeypatch.setattr(agent_mod, "_house_state", lambda: fat_state)
    a = _agent()
    tail = a._turn_context("привет")
    assert len(tail) <= int(config.TURN_CONTEXT_MAX_CHARS)
    assert "R13:" in tail                       # девятка доехала целиком
    assert "R0:" in tail
    assert tail.rstrip().endswith("шум.") or "R13" in tail[-400:]
    # и никакая заповедь не разрезана: строки блока — целые правила
    block = tail.split("ПРАВИЛА УРОКОВ ДОМА")[-1]
    lines = [l for l in block.splitlines() if l.startswith("- ")]
    assert len(lines) == 9, "заповеди потерялись в диете: %d" % len(lines)


def test_promptweight_sees_real_static_core():
    """№476: «вес промпта» показывает НАСТОЯЩУЮ статику — сам
    _static_core() агента (прежде ручная сборка молчала о трёх законах,
    ~540 ток кругов 23-29, и зеркало веса занижало)."""
    from core import promptweight
    layers = promptweight._layers()
    static = [v for title, v in layers if "статичный префикс" in title]
    real = len(_agent()._static_core())
    assert static and static[0] == real
    titles = " ".join(t for t, _ in layers)
    assert "ГОЛОС" in titles and "ФАКТ" in titles


def test_promptweight_sees_the_doctrine_and_lessons_truth(home):
    """№476 (продолжение): слои подписаны правдой — уроки в хвосте с
    резервацией круга 40."""
    from core import promptweight
    titles = " ".join(t for t, _ in promptweight._layers())
    assert "резервирует" in titles
