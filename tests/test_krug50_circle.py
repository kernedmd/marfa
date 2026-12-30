# -*- coding: utf-8 -*-
"""КРУГ 50 «ПЕСОЧНИЦА БЕЗ ДЫР И АВТОРЕМОНТ ДОМА» — якоря.

Болезнь (разбор прогонов дома 14–16.12,
scripts/krug50_house_battery_diagnosis на станции): два слоя.
(1) ДЫРА ИЗОЛЯЦИИ: автопесочница conftest патчила РУЧНОЙ список
импорт-констант, круг 49 добавил перехватчик с картой
(config.INTERCEPTOR_MAP_FILE) — мимо списка; классификатор
(core/intent.py) и перехватчик (core/interceptor.py) читали карту
из НАСТОЯЩЕГО dev-дома (копил состояние Создателя с 30.11), и батарея
дома красилась состоянием живого дома: 389/384 павших из 2382 при
зелёном эталоне станции 2457+6; обратный засев станции ядом
{"что ты любишь": restart_service} ронял РОВНО живые якоря
маршрутизации — яма доказана End-to-End.
(2) КНОПКА 80 v3.9 роняла петлю ЦЕЛИКОМ на первом же неприятном
bundle (goto :fail после :import_bundle), не проверяла связку до
вскрытия и не подметала tmp_pack-обрезки мёртвого fetch — так
застрял krug49-polnyi (14.12): приём умер посреди записи,
tmp_pack_yhbOPK (584 КБ) держал следующий, бандл остался в incoming.

Законы круга, проверяемые здесь:
- ПЕСОЧНИЦА БЕЗ ДЫР: все константы-пути состояния, вычисленные на
  импорте от настоящего дома, в тесте живут в tmp_path ЭТОГО теста
  (исключение — CORE_DIR: код — канон, не состояние);
- КАНарейка ОТРАВЛЕННОГО ДОМА: яд, физически лежащий в настоящем
  dev-доме, НЕ ВИДИМ батарее — карта читается из песочницы, где её нет;
- КНОПКА 80 v3.10: проверка bundle ДО вскрытия, подметание tmp_pack,
  сбой одного bundle не роняет петлю, llama_cuda/ в игноре, сверка
  дерева с головой бандла после приёма (анти-гибрид);
- КНОПКА 98 «АВТОРЕМОНТ»: приём + батарея + пуш канона + ответный
  бандл одним нажатием, с тем же стражем одной петли (общий замок с
  кнопкой 80) и голосом упавшего шага — законы кругов 21/28 живы.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import conftest as ct  # noqa: E402  (tests/ — на sys.path у pytest)
from core import config, interceptor  # noqa: E402

BAT80 = ROOT / "scripts" / "80_sync_github.bat"
BAT98 = ROOT / "scripts" / "98_авторемонт.bat"
PROTOCOL = ROOT / "docs" / "SYNC_PROTOCOL_v1.md"


def _t(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


# ------------------- закон 1: песочница без дыр -------------------

_STATE_CONSTANTS = (
    # круг 49 — доказанная дыра разбора 16.12
    "INTERCEPTOR_MAP_FILE",
    # ядро состояния, жившее на списке «пусть патчит тест сам»
    "DOCTRINE_FILE", "NOTES_FILE", "MUSINGS_FILE", "DREAMS_FILE",
    "RULES_FILE", "QUESTIONS_FILE", "SCHEDULE_STATE_FILE",
    "ROUTER_JOURNAL_FILE", "SELFCARE_JOURNAL_FILE", "SEALS_FILE",
    "DRIVE_STATUS_FILE", "DOCTOR_STATE_FILE", "LIVE_VOICE_FILE",
    "THROAT_STATUS_FILE", "EARS_STATUS_FILE", "CANARIES_FILE",
    "MONITOR_STATUS_FILE", "QUIET_FILE", "HANDS_LOG_FILE",
    "VOICE_LOG_FILE", "VOICE_STATUS_FILE",
    # каталоги-корни состояния
    "HOME_DIR", "DATA_DIR", "LOGS_DIR", "MODELS_DIR", "JOURNAL_DIR",
    "EVOLUTION_DIR", "DIARY_DIR",
)


@pytest.mark.parametrize("name", _STATE_CONSTANTS)
def test_state_constants_live_in_sandbox(tmp_path, name):
    """Внутри теста импорт-константа состояния живёт в ЭТОЙ песочнице.

    КРУГ 50: до закона conftest патчил ручной список, и каждая новая
    константа сразу становилась дырой (круг 49 — живой случай). Теперь
    переезд идёт ПО КОРНЮ настоящего дома; список здесь — якорь,
    закон — общий.
    """
    val = getattr(config, name)
    assert isinstance(val, Path), name
    assert val.is_relative_to(tmp_path), (
        "%s смотрит мимо песочницы: %s" % (name, val))


def test_core_dir_is_canon_not_sandbox(tmp_path):
    """CORE_DIR — код, не состояние: остаётся на живом дереве модулей.

    Прецедент круга 35: фикстура home никогда не пересаживала CORE_DIR —
    переезд сломал бы органы (исполнение модулей, пути инструментов).
    """
    val = config.CORE_DIR
    assert isinstance(val, Path)
    assert not val.is_relative_to(tmp_path), "код — канон, не состояние"
    assert val == ct._REAL_HOME / "core"


def test_poisoned_real_home_map_does_not_paint_battery(tmp_path):
    """КАНАРейка ОТРАВЛЕННОГО ДОМА — главный якорь круга 50.

    Опыт разбора 16.12 (обратный засев станции): живая карта
    {"что ты любишь": {"tool": "restart_service"}} в НАСТОЯЩЕМ dev-доме
    роняла живые якоря маршрутизации — перехватчик читал её по
    импорт-константе мимо автопесочницы. Теперь: яд физически лежит в
    настоящем доме, а _map_hit его НЕ ВИДИТ — карта читается из
    песочницы этого теста, где её нет. Восстановление файла — честно:
    что было — то назад, чего не было — убрано.
    """
    real_data = ct._REAL_HOME / "data"
    real_data.mkdir(parents=True, exist_ok=True)
    poison = real_data / "interceptor_map.json"
    was = poison.read_text(encoding="utf-8") if poison.exists() else None
    try:
        poison.write_text(json.dumps(
            {"что ты любишь": {"tool": "restart_service", "args": {}}},
            ensure_ascii=False), encoding="utf-8")
        assert poison.is_file(), "канарейка обязана кусать живой файл"
        assert config.INTERCEPTOR_MAP_FILE.is_relative_to(tmp_path)
        assert interceptor._map_hit("что ты любишь") is None, (
            "отравленная карта настоящего дома видна батарее — дыра жива")
    finally:
        if was is None:
            poison.unlink(missing_ok=True)
        else:
            poison.write_text(was, encoding="utf-8")


# ------------------- закон 2: кнопка 80 v3.10 -------------------

def test_button80_body_is_v310():
    """Живой маркер тела — v3.10 (запускник заморожен, Ф110 не тронут)."""
    t = _t(BAT80)
    assert "rem ТЕЛО КНОПКИ 3.10" in t
    assert t.index("rem ТЕЛО КНОПКИ 3.10") > t.index("\n:run")


def test_button80_verifies_bundle_before_fetch():
    """ЗАКОН «ПРОВЕРКА ДО ВСКРЫТИЯ»: verify ДО fetch, честный отказ.
    Сверяю КОМАНДЫ: комментарий урока бандла-1930 тоже упоминает
    fetch — команды точнее слов из легенды."""
    t = _t(BAT80)
    sub = t[t.index(":import_bundle"):]
    assert "git bundle verify %1" in sub
    assert sub.index("git bundle verify %1") < sub.index("git fetch %1 main")
    assert "не проходит проверку целостности" in sub


def test_button80_sweeps_tmp_pack():
    """Подметание обрезков мёртвого fetch (урок krug49 14.12:
    tmp_pack_yhbOPK держал приём полнотельной связки).
    Сверяю КОМАНДЫ, не комментарии: подметание — раньше проверки."""
    t = _t(BAT80)
    sub = t[t.index(":import_bundle"):]
    assert 'for %%p in (".git\\objects\\pack\\tmp_pack_*")' in sub
    assert sub.index('for %%p in (".git\\objects\\pack\\tmp_pack_*")') \
        < sub.index("git bundle verify %1")
    assert 'del /q "%%~p"' in sub


def test_button80_one_bad_bundle_does_not_kill_loop():
    """ЗАКОН «СБОЙ ОДНОГО — НЕ СМЕРТЬ ПЕТЛИ»: неприятие одного bundle
    едет к следующему; застрявший krug49 (14.12) — живой урок."""
    t = _t(BAT80)
    assert "не принят — еду к следующему" in t
    # старая смертельная связка из шага приёма удалена
    assert "call :import_bundle \"incoming\\%%b\"\n    if errorlevel 1 goto :fail" not in t


def test_button80_llama_cuda_ignored():
    """llama_cuda/ (сборка хирургии 14.12) — в игноре кнопки."""
    t = _t(BAT80)
    sub = t[t.index(":ensure_gitignore"):]
    assert '"llama_cuda/"' in sub


def test_button80_tree_matches_bundle_head():
    """ЗАКОН «ЧЕСТНОЕ ЗЕРКАЛО ПРИЁМА»: после приёма дерево сверяется
    с головой бандла по канон-каталогам — расхождение громко, гибрид
    тихим не бывает (подозрение разбора 16.12: 2382 против 2463)."""
    t = _t(BAT80)
    assert "git diff --stat FETCH_HEAD" in t
    assert "гибрида нет" in t


# ------------------- закон 3: кнопка 98 «авторемонт» -------------------

def test_button98_exists():
    assert BAT98.is_file(), "кнопка scripts/98_авторемонт.bat пропала"


def test_button98_full_pipeline_one_press():
    """Один прогон до конца: сохранение -> гигиена -> приём -> батарея
    -> коммит -> пуш канона -> ответный бандл -> подъём дома."""
    t = _t(BAT98)
    assert "точка сохранения" in t
    assert "tmp_pack_" in t
    assert "git bundle verify" in t
    assert "не принят — еду к следующему" in t
    assert "git diff --stat FETCH_HEAD" in t
    assert "-m pytest" in t and "tests_last.txt" in t
    assert "push --force origin main" in t
    assert "git bundle create" in t
    assert "start_marfa.py" in t
    # порядок фаз: сохранение раньше пуша, приём раньше батареи
    assert t.index("точка сохранения") < t.index("git push origin main")
    assert t.index("call :import_bundle") < t.index("-m pytest")


def test_button98_shares_one_loop_guard_with_80():
    """Страж одной петли — ОБЩИЙ замок с кнопкой 80 (marfa_sync.pid):
    авторемонт и автосинк не дерутся на одном .git (закон круга 21)."""
    t = _t(BAT98)
    assert "marfa_sync.pid" in t
    assert "Прогон уже идёт" in t


def test_button98_laws_of_28_live_here():
    """Голос упавшего шага, git представляется первым, коммит под
    контролем — законы круга 28 не зависят от номера кнопки."""
    t = _t(BAT98)
    assert "Упал шаг: %STEP%" in t
    assert "git --version" in t
    assert "не создалась — покажи архитектору" in t


def test_button98_temp_copy_launcher_krug19():
    """Работаю с временной копии — слияние может обновить кнопку
    на ходу (закон круга 19: работающий файл не трогаем никогда)."""
    t = _t(BAT98)
    assert "%TEMP%\\marfa_98_run.bat" in t
    assert t.count("cmd /c \"\"%TEMP%\\marfa_98_run.bat\" %*\"") == 1


def test_button98_no_tokens_in_chat():
    """СТРАЖ Ф105: токены не печатаются — ссылка на лекарство без секрета."""
    t = _t(BAT98)
    assert "Ф105" in t
    assert "GITHUB_PUSH.md" in t


# ------------------- протокол v1.14 -------------------

def test_protocol_names_v1_14_laws():
    """Протокол называет законы круга 50 — книга не молчит
    (урок круга 17: закон без причины в книге — забытость).
    Продление круга 51: титул стал v1.15 (круг 51 «ЛЁГКИЙ ДОМ»),
    история v1.14 осталась в книге — якорь следует живому титулу.
    Переносы цитаты разворачиваются — закон не рвётся строкой."""
    doc = _t(PROTOCOL)
    flat = doc.replace("\n> ", " ")            # цитата перенесена — разворачиваю
    assert "ПРОТОКОЛ СИНХРОНИЗАЦИИ v1.15" in doc
    assert "v1.14" in doc                     # история круга 50 не вытерта
    assert "ПРОВЕРКА ДО ВСКРЫТИЯ" in flat
    assert "СБОЙ ОДНОГО — НЕ СМЕРТЬ ПЕТЛИ" in flat
    assert "авторемонт" in flat.lower()
