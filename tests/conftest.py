# -*- coding: utf-8 -*-
"""tests/conftest.py — ЗАКОН ПЕСОЧНИЦЫ (день-9, 24.11): каждый тест
живёт в СВОЁМ data/ и logs/, живой дом не течёт в тесты, тесты — в дом.

Урок Ф41 «память ответов»: это орган КАЖДОГО хода, и тест, не патчивший
DATA_DIR, прочитал ответ, сохранённый ЧУЖИМ тестом («Помню — уже
отвечала» вместо свежего хода к мозгу) — протечка шла молча, через
общий файл. Автопесочница закрывает класс проблем разом: ленивые пути
(закон reminders: Path(config.DATA_DIR) / …) следуют за патчем, а
тесты, которым нужен свой путь, патчат его сами — их monkeypatch
ложится ПОВЕРХ автопесочницы (та же фикстура, позже — значит главнее).
"""
import os
import pathlib

import pytest

from core import config, repair

# ЗАКОН КОДИРОВКИ ПОДСОБКИ: подпроцессы батареи (run_python, проверка
# ленивого torch) наследуют окружение. На берегу PYTHONIOENCODING=utf-8
# стоит глобально — на станции Windows его нет (или он cp1251), и «чист»
# приходил cp1251-байтом, роняя utf-8-декодер родителя (живой случай
# Z440 30.11). Ставим жёстко: батарея требует utf-8, это её закон.
os.environ["PYTHONIOENCODING"] = "utf-8"

# КРУГ 50 «ПЕСОЧНИЦА БЕЗ ДЫР» (разбор «389/384 failed» дома, 14–16.12):
# снимок НАСТОЯЩЕГО дома берётся НА ИМПОРТЕ conftest — ДО любых патчей
# (к моменту первой фикстуры HOME_DIR уже могли пересадить). Константа
# состояния, вычисленная на импорте от HOME_DIR, — дыра изоляции ПО
# ОПРЕДЕЛЕНИЮ: ручной список выше кончился (круг 49 добавил
# INTERCEPTOR_MAP_FILE — мимо списка), и батарея дома читала настоящий
# dev-дом, копивший состояние с 30.11: отравленная карта Создателя
# роняла живые якоря маршрутизации при зелёном эталоне станции.
_REAL_HOME = config.HOME_DIR
# Код — канон, не состояние (прецедент круга 35: фикстура home никогда
# не трогала CORE_DIR): живое дерево модулей не пересаживаем.
_REBIND_SKIP = {"CORE_DIR"}


@pytest.fixture(autouse=True)
def _sandbox(tmp_path, monkeypatch):
    """Автопесочница: data/ и logs/ каждого теста — в его tmp_path.

    Только каталоги, о которых дом пишет НА КАЖДОМ ходу (лениво от
    DATA_DIR/LOGS_DIR); константы, вычисленные на импорте (NOTES_FILE
    и родня), тесты патчат явно, как и раньше — у каждого круга своя
    песочница, закон не меняется, только подстилается страховка.

    КРУГ 36 (аудит brain 329): скорость дозвона мозга в тестах —
    ЗДЕСЬ, а не веткой PYTEST_CURRENT_TEST в боевом коде (переменную
    окружения наследуют дочерние процессы run_python — тестовая ветка
    попадала в прод). Батарея не спит 45 с ради симуляции погрузки.
    """
    data = tmp_path / "data"
    logs = tmp_path / "logs"
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "LOGS_DIR", logs)
    monkeypatch.setattr(config, "BRAIN_LOG_FILE", logs / "brain_log.jsonl")
    monkeypatch.setattr(config, "BRAIN_CONNECT_BACKOFF_SEC", 0)
    # КРУГ 59 (ночной сыск 28.12): кран контекста — в заглушку.
    # Windows молча давит SYN на закрытые порты, и каждый ход чата
    # платил три звонка probe() с 5-секундным таймаутом. Сервер «молчит»
    # — закон дома: котёл номинальный, ноль секунд, живой мозг тесты
    # больше не дёргают НИКАКИМИ запросами /props.
    monkeypatch.setattr("core.ctxvalve.probe",
                        lambda *a, **k: {"ok": False,
                                         "reason": "песочница"})
    # КРУГ 59, второй источник висяков: горло (silero). diagnosis хода
    # спрашивает alive()/health() — requests с таймаутом 2–3 с, а
    # Windows на закрытом порту отвечает не мгновенно. Горло «спит» —
    # честный закон эфира: цепь голоса уходит в SAPI, ноль сети.
    # Тесты, которым нужно живое горло, патчат throat сами — позже
    # значит главнее (закон песочницы).
    monkeypatch.setattr("core.throat.alive", lambda: False)
    monkeypatch.setattr("core.throat.health", lambda: None)
    # КРУГ 59, третий источник висяков (замер громких датчиков):
    # TRIАЖ-адрес http://127.0.0.1:9 не мёртв, а «медленно умирающий» —
    # Windows отвечает отказом за ~2 с, и каждый ход к мозгу платил
    # три попытки (закон BRAIN_CONNECT_RETRIES): 6 с за ход. Садим
    # отказ ИНСТАНТНО на самом транспорте — но только к порту 9:
    # фейк-серверы живут на настоящих портах и идут прежним путём
    # (урок ночи: глушить транспорт целиком — ронять test_brain).
    # Отказ — тот же тип, что даёт реальный сокет: is_refusal честно
    # считает его отказом соединения, дозвон кончается мгновенно.
    import core.brain as _brain_mod

    _real_brain_urlopen = _brain_mod._urlopen

    def _fast_refusal(req, timeout=None, *a, **k):
        url = str(getattr(req, "full_url", req))
        if ":9/" in url:
            raise ConnectionRefusedError(10061, "connection refused")
        return _real_brain_urlopen(req, timeout=timeout, *a, **k)

    monkeypatch.setattr(_brain_mod, "_urlopen", _fast_refusal)
    # КРУГ 36: журнал уроков — тоже песочница. EVOLUTION_DIR вычислен на
    # импорте от dev-дома (/home/z/marfa_dev на берегу, C:\Marfa — на
    # станции): БЕЗ этой строки уроки батарей утекали в НАСТОЯЩИЙ
    # журнал, прорастали правилами в состояние дома и рвали чужие
    # якоря диеты (живой случай круга 36: «уроков за сутки: 1263»)
    monkeypatch.setattr(config, "EVOLUTION_DIR", data / "evolution")
    # КРУГ 40 (№479): журнал событий переехал под замок стража —
    # journal/events.jsonl; без патча батареи читали бы и писали бы в
    # НАСТОЯЩИЙ журнал dev-дома (журнал событий и книга заповедей —
    # теперь одна песочница: JOURNAL_DIR + LESSONS_FILE лениво читаются)
    monkeypatch.setattr(config, "JOURNAL_DIR", tmp_path / "journal")
    monkeypatch.setattr(config, "LESSONS_FILE",
                        tmp_path / "journal" / "lessons.json")
    # КРУГ 36: резолюции и файлы органов — тоже песочница. Эти константы
    # вычислены на импорте: тесты калитки/глаз/ремонта писали
    # screen_watch.json, self_write.json и родню в НАСТОЯЩИЙ dev-дом —
    # и состояние дома (которое их читает) росло, рвая чужие якоря
    # диеты. Потребители читают константы лениво — патч ложится
    # поверх, тесты со своими патчами — ещё выше (закон песочницы).
    monkeypatch.setattr(config, "SCREEN_WATCH_FILE", data / "screen_watch.json")
    monkeypatch.setattr(config, "SELF_WRITE_FILE", data / "self_write.json")
    monkeypatch.setattr(config, "HANDS_ENABLED_FILE", data / "hands_enabled.json")
    monkeypatch.setattr(config, "SLEEP_FILE", data / "sleep.json")
    monkeypatch.setattr(config, "GATE_ROTATE_FILE", data / "gate_rotate.json")
    # КРУГ 50: общий переезд — ВСЕ импорт-константы-пути под настоящим
    # домом живут в песочнице ЭТОГО теста, по корню, а не по списку
    # (INTERCEPTOR_MAP_FILE, DOCTRINE_FILE, NOTES_FILE и вся родня —
    # будущие константы тоже). Ручные патчи выше остаются: значения те
    # же, слой — тот же закон; патчи тестов ложатся ПОВЕРХ — позже
    # значит главнее (закон песочницы круга 35 не меняется).
    for _name in dir(config):
        if not _name.isupper() or _name in _REBIND_SKIP:
            continue
        _val = getattr(config, _name)
        if not isinstance(_val, pathlib.Path):
            continue
        try:
            _rel = _val.relative_to(_REAL_HOME)
        except ValueError:
            continue          # путь вне настоящего дома — не состояние
        monkeypatch.setattr(config, _name, tmp_path / _rel)

    # ТРИАЖ 27.12: изоляция от живого мозга и живой панели.
    # 1) BRAIN_URL — мёртвый порт: отказ теперь ИНСТАНТНЫЙ (см. выше —
    #    садим не сеть, а транспорт: попытки не тратят 2 с на SYN).
    # 2) DIALOGS панели создан на импорте от реального дома —
    #    пересадка в песочницу (закон песочницы круга 50).
    monkeypatch.setattr(config, "BRAIN_URL", "http://127.0.0.1:9")
    try:
        monkeypatch.setattr(config, "PORT_BRAIN", 9)
    except Exception:
        pass
    try:
        import web.app as _webapp
        from core.dialog import DialogStore as _DS
        monkeypatch.setattr(_webapp, "DIALOGS",
                            _DS(str(data / "dialog")))
    except Exception:
        pass


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Изолированный дом (круг 35: общий для всех круговых якорей):
    ремонт не трогает файлы станции, слуга «на посту» по шву."""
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
    # слуга всегда «на посту» — реальный сервер не нужен
    monkeypatch.setattr(repair, "ensure_server",
                        lambda wait_secs=None: (True, "кодер на посту (шов)"))
    monkeypatch.setattr(repair, "release", lambda: "кодер лёг (шов)")
    return tmp_path
