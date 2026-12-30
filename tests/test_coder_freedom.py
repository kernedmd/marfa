# -*- coding: utf-8 -*-
r"""tests/test_coder_freedom.py — УКАЗ СОЗДАТЕЛЯ 08.12 «ТРИ СВОБОДЫ КОДЕРА».

Три свободы, запертые этими тестами:
- (1) НОВЫЕ МОДУЛИ: Марфа создаёт сама — до 150 строк, при ЧЁТКОМ ТЗ
  Архитектора; после создания — py_compile, копия создания живёт в
  песочнице патча (data\patches\000N\<файл>), применение — той же
  бронёй, откат убирает файл (дом как до рождения, С5);
- (2) СТАРТ-ПРОВЕРКА: после любой правки — python -m py_compile, потом
  python web\app.py на 10 секунд (дом обязан стартовать); упал —
  автоОткат + отчёт Архитектору; живая панель держит порт — вторая
  копия старт-проверки встаёт на свободный порт переменной среды;
- (3) core/config.py: правится БЕЗ согласования (порты, пути,
  параметры модели — ЗНАЧЕНИЯ), но API — набор имён верхнего уровня —
  неприкосновенен: новое имя или убежавшее — архитектурное решение,
  не правка.

Швы: _ask_coder / ensure_server / release / _py_compile /
_spawn_web_smoke — подменяются, реальный сервер не нужен.
"""
import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import agent, config, repair  # noqa: E402

TZ = "орган живого голоса: say(text) — строка для панели, без файлов"
GOOD_MODULE = '"""core/voice.py — пробный орган."""\n\n\ndef say(text):\n    return text\n'


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Изолированный дом: ремонт не трогает файлы станции, слуга на посту."""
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


def _coder_answer(monkeypatch, code):
    monkeypatch.setattr(repair, "_ask_coder",
                        lambda prompt, max_tokens=None:
                        "```python\n" + code + "```")


def _raw_patch_dir(n, target, code, req="смена значения"):
    """Песочница вручную (как audit-3): патч N с честной подписью."""
    d = config.PATCHES_DIR / ("%04d" % n)
    d.mkdir(parents=True, exist_ok=True)
    (d / target.name).write_bytes(code.encode("utf-8"))
    meta = {
        "target": str(target), "file_name": target.name,
        "requirement": req, "applied": False,
        "sha256": hashlib.sha256(code.encode("utf-8")).hexdigest()}
    (d / "meta.json").write_bytes(json.dumps(meta, ensure_ascii=False).encode("utf-8"))
    return d


# ---------- закон указа: константы и снятие config.py с неприкосновенных

def test_config_freedom_law():
    r"""Три свободы — числами закона: 150 строк новому модулю, 20 символов
    чёткости ТЗ, 10 секунд старт-проверки, порт — переменной среды.
    core/config.py больше НЕ в REPAIR_IMMUTABLE — граница теперь API."""
    assert config.CODER_NEW_MODULE_LINES == 150
    assert config.CODER_TZ_MIN_CHARS == 20
    assert config.CODER_STARTUP_CHECK_SEC == 10
    assert config.CODER_SMOKE_PORT_ENV == "MARFA_SMOKE_PORT"
    assert "core/config.py" not in repair.REPAIR_IMMUTABLE
    for still in ("safety/", "core/repair.py", "core/hands.py",
                  "core/creator_gate.py", "tests/"):
        assert still in repair.REPAIR_IMMUTABLE, still


# ---------- свобода 1: НОВЫЕ МОДУЛИ (create_module) ----------

def test_create_module_happy_path(home, monkeypatch):
    r"""ТЗ → кодер → страж → песочница. py_compile — ПОСЛЕ создания,
    файлом в песочнице (буквально указ); копия создания = бэкап нового
    модуля; дом не тронут до «примени патч»."""
    seen, compiled = [], []

    def fake_ask(prompt, max_tokens=None):
        seen.append(prompt)
        return "```python\n" + GOOD_MODULE + "```"

    monkeypatch.setattr(repair, "_ask_coder", fake_ask)
    monkeypatch.setattr(repair, "_py_compile",
                        lambda path: (compiled.append(path), (True, "OK"))[1])
    out = repair.create_module("core/voice.py", TZ)
    assert "модуль написан" in out, out
    assert "строк из 150" in out
    assert "Синтаксис: OK (py_compile)" in out
    assert "Резервная копия создания" in out
    assert "ГОТОВ" in out and "примени патч 0001" in out
    d = home / "data" / "patches" / "0001"
    assert (d / "voice.py").read_text(encoding="utf-8") == GOOD_MODULE
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert meta["new_file"] is True and meta["new_module"] is True
    assert meta["mode"] == "new" and meta["requirement"] == TZ
    # py_compile — ровно один раз, и это файл песочницы (после создания)
    assert compiled == [d / "voice.py"]
    # кодер видел путь и ТЗ
    assert ("core/voice.py" in seen[0] or "core\\voice.py" in seen[0]) and TZ in seen[0]
    # главный закон: цель не тронута — патч ждёт в песочнице
    assert not (home / "core" / "voice.py").exists()


def test_create_module_line_boundary(home, monkeypatch):
    r"""150 строк — можно ровно; 151 — честный отказ: потолок новых
    модулей держит границу, больший орган — работа Архитектора."""
    exact = "\n".join("X_%d = %d" % (i, i) for i in range(150)) + "\n"
    _coder_answer(monkeypatch, exact)
    out = repair.create_module("core/voice.py", TZ)
    assert "модуль написан: 150 строк из 150" in out, out
    big = "\n".join("X_%d = %d" % (i, i) for i in range(151)) + "\n"
    _coder_answer(monkeypatch, big)
    out2 = repair.create_module("core/second.py", TZ)
    assert "потолок новых модулей 150" in out2
    assert "151" in out2
    assert not (home / "core" / "second.py").exists()


def test_create_module_vague_tz_refused(home):
    r"""«Чёткое ТЗ» — не заглушка: короче CODER_TZ_MIN_CHARS — честный
    отказ, кодер не пишет по двум словам."""
    out = repair.create_module("core/voice.py", "сделай голос")
    assert "ТЗ нечёткое" in out and "не пишет" not in out
    assert not (home / "core" / "voice.py").exists()


def test_create_module_empty_hint(home):
    out = repair.create_module("", "")
    assert "создать какой модуль?" in out and "Формат" in out


def test_create_module_existing_file_is_repair(home):
    r"""Файл уже есть — это правка, не создание: совет исполнимый,
    «почини core/voice.py: …» (Ф184 — совет дома тоже команда)."""
    target = home / "core" / "voice.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("X = 1\n", encoding="utf-8")
    out = repair.create_module("core/voice.py", TZ)
    assert "уже есть" in out and "почини core/voice.py" in out
    assert target.read_text(encoding="utf-8") == "X = 1\n"


def test_create_module_non_py_refused(home):
    out = repair.create_module("core/voice.txt", TZ)
    assert ".py-файл" in out and "voice.txt" in out


def test_create_module_immutable_refused(home):
    r"""Ядро дома — не место рождения новых модулей: тесты и страж
    остаются за Архитектором (К11)."""
    out = repair.create_module("tests/voice.py", TZ)
    assert "ядро дома" in out
    out2 = repair.create_module("safety/voice.py", TZ)
    assert "ядро дома" in out2


def test_create_module_broken_code_rejected(home, monkeypatch):
    _coder_answer(monkeypatch, "def broken(:\n")
    out = repair.create_module("core/voice.py", TZ)
    assert "забракован" in out
    assert not (home / "data" / "patches").exists() or not any(
        (home / "data" / "patches").iterdir())


def test_create_module_apply_and_rollback(home, monkeypatch):
    r"""Рождение модуля — той же бронёй: старт-проверка в отчёте
    применения, честный бэкап нового файла, откат убирает файл
    (дом как до рождения — С5)."""
    _coder_answer(monkeypatch, GOOD_MODULE)
    repair.create_module("core/voice.py", TZ)
    out = repair.apply_patch(1)
    assert "ПРИМЕНЁН" in out, out
    assert "Старт web\\app.py:" in out          # свобода 2 живёт в отчёте
    assert "не нужна — файл новый" in out
    assert (home / "core" / "voice.py").read_text(encoding="utf-8") \
        == GOOD_MODULE
    out2 = repair.rollback_patch(1)
    assert "убран" in out2
    assert not (home / "core" / "voice.py").exists()


# ---------- свобода 2: СТАРТ-ПРОВЕРКА (python web\app.py, 10 c) ----------

class _FakeProc:
    """Фальшивый процесс старт-проверки: rc=None — жив, иначе — упал."""

    def __init__(self, rc=None, out=""):
        self.returncode = rc
        self.pid = 4242
        self.stdout = io.StringIO(out) if rc is not None else None

    def poll(self):
        return self.returncode


def _with_web_dir(home):
    (home / "web").mkdir(parents=True, exist_ok=True)
    (home / "web" / "app.py").write_text("# панель\n", encoding="utf-8")


def test_startup_check_green_alive(home, monkeypatch):
    r"""Дожил до конца окна — зелёный, дерево гасится: задача старт-проверки
    — старт, не служба."""
    _with_web_dir(home)
    killed = []
    monkeypatch.setattr(repair, "_spawn_web_smoke",
                        lambda port: _FakeProc(rc=None))
    monkeypatch.setattr(repair, "_kill_tree", lambda p: killed.append(p))
    monkeypatch.setattr(config, "CODER_STARTUP_CHECK_SEC", 0)
    ok, msg = repair._startup_check()
    assert ok and "зелёная" in msg
    assert len(killed) == 1                     # погасили после окна


def test_startup_check_red_dies(home, monkeypatch):
    r"""Панель упала на старте — красный с хвостом вывода: Создатель видит
    ПРИЧИНУ (импорт, исключение), не «что-то не так»."""
    _with_web_dir(home)
    monkeypatch.setattr(repair, "_spawn_web_smoke",
                        lambda port: _FakeProc(rc=1, out=(
                            "Traceback (most recent call last):\n"
                            "ImportError: сломан импорт core/voice.py\n")))
    monkeypatch.setattr(repair, "_kill_tree", lambda p: None)
    ok, msg = repair._startup_check()
    assert not ok
    assert "умер на старте (код 1" in msg
    assert "ImportError" in msg                 # хвост — в отчёте


def test_startup_check_skips_without_web(home):
    r"""Тестовые дома без web\app.py — честный пропуск, не тишина: старт
    смотрят оставшиеся проверки (тесты модуля)."""
    ok, msg = repair._startup_check()
    assert ok and "пропущена" in msg


def test_startup_check_spawn_failure_is_red(home, monkeypatch):
    r"""Не смогла запустить САМА проверка — тоже красный: консервативный
    закон (непроверенный старт = не применённый патч), броня не
    молчит, когда не смогла посмотреть."""
    _with_web_dir(home)

    def boom(port):
        raise OSError("нет питона")

    monkeypatch.setattr(repair, "_spawn_web_smoke", boom)
    ok, msg = repair._startup_check()
    assert not ok and "не смогла запуститься" in msg
    assert "архитектору" in msg


def test_spawn_web_smoke_passes_port_and_cwd(home, monkeypatch):
    r"""«python web\app.py» из корня дома; порт — переменной среды
    (живая панель держит свой); shell — нет (закон спавна)."""
    calls = {}

    class _P:
        def __init__(self, args, cwd=None, env=None, **kw):
            calls["args"], calls["cwd"], calls["env"] = args, cwd, env
            calls.update(kw)
            self.pid = 1
            self.stdout = None

        def poll(self):
            return 0

    monkeypatch.setattr(repair.subprocess, "Popen", _P)
    repair._spawn_web_smoke(12345)
    assert calls["args"] == [sys.executable, "web/app.py"]
    assert calls["cwd"] == str(config.HOME_DIR)
    assert calls["env"][config.CODER_SMOKE_PORT_ENV] == "12345"
    assert not calls.get("shell")                # без shell — всегда


def test_apply_red_startup_rolls_back(home, monkeypatch):
    r"""Старт красный после правки — автоОткат + отчёт Архитектору:
    старый файл на месте, причина и совет — в одном ответе."""
    target = home / "scripts" / "calc.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("OLD = 1\n", encoding="utf-8")
    _coder_answer(monkeypatch, "NEW = 2\n")
    repair.make_patch("scripts/calc.py", "обнови файл")
    monkeypatch.setattr(repair, "_startup_check",
                        lambda: (False, "web\\app.py умер на старте "
                                       "(код 1):\nImportError: сломан импорт"))
    out = repair.apply_patch(1)
    assert "НЕ ПРИМЕНЁН" in out
    assert "старт дома после правки красный" in out
    assert "ImportError" in out                  # что сказала проверка
    assert "архитектору" in out                  # отчёт Архитектору
    assert "я вернула на место" in out
    assert target.read_text(encoding="utf-8") == "OLD = 1\n"


def test_self_apply_red_startup_rolls_back(home, monkeypatch):
    r"""Зеркало для себя: самовнедрение с красным стартом — тот же
    автоОткат (броня одна для всех, Ф75)."""
    target = home / "core" / "some_mod.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("X = 1\n", encoding="utf-8")
    _raw_patch_dir(1, target, "X = 2\n", req="смена значения")
    repair.allow_self_write()
    monkeypatch.setattr(repair, "_startup_check",
                        lambda: (False, "web\\app.py умер на старте (код 1)"))
    out = repair.self_apply(1)
    assert "НЕ ВНЕДРЁН" in out
    assert "старт дома после правки красный" in out
    assert target.read_text(encoding="utf-8") == "X = 1\n"


def test_web_app_port_env_override(home, monkeypatch):
    r"""Порт старт-проверки — переменной среды: вторая копия панели не
    спорит с живой за адрес (указ 08.12); без переменной панель живёт
    на config.PORT_WEB — контракт и API не меняются."""
    import importlib
    import web.app as web_app
    monkeypatch.setenv(config.CODER_SMOKE_PORT_ENV, "7777")
    importlib.reload(web_app)
    try:
        assert web_app.PORT_WEB == 7777
    finally:
        monkeypatch.delenv(config.CODER_SMOKE_PORT_ENV, raising=False)
        importlib.reload(web_app)                # вернуть как было
    assert web_app.PORT_WEB == config.PORT_WEB == 5001


# ---------- свобода 3: core/config.py — значения можно, API — нет ----------

def _make_config(home, body="PORT_WEB = 5001\nMODEL_NAME = 'qwen'\n"):
    cfg = home / "core" / "config.py"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(body, encoding="utf-8")
    return cfg


def test_config_value_change_allowed(home, monkeypatch):
    r"""Порты/пути/параметры — ЗНАЧЕНИЯ: правка без согласования
    проходит конвейер от «почини» до «ПРИМЕНЁН»."""
    cfg = _make_config(home)
    _coder_answer(monkeypatch,
                  "PORT_WEB = 5002\nMODEL_NAME = 'qwen'\n")
    out = repair.make_patch("core/config.py",
                            "подними порт панели до 5002")
    assert "ГОТОВ" in out, out
    assert "ядро дома" not in out                 # старый замок снят
    out2 = repair.apply_patch(1)
    assert "ПРИМЕНЁН" in out2, out2
    assert "PORT_WEB = 5002" in cfg.read_text(encoding="utf-8")


def test_config_api_new_name_refused(home, monkeypatch):
    r"""Новая константа — уже другой дом: архитектурное решение, не
    правка. Отказ на этапе письма — песочница даже не родилась."""
    _make_config(home)
    _coder_answer(monkeypatch,
                  "PORT_WEB = 5001\nMODEL_NAME = 'qwen'\nNEW_KEY = 1\n")
    out = repair.make_patch("core/config.py", "добавь NEW_KEY")
    assert "меняет API" in out
    assert "архитектурное решение" in out
    assert "NEW_KEY" in out                       # причина называет имена
    assert not (home / "data" / "patches").exists() or not any(
        (home / "data" / "patches").iterdir())


def test_config_api_gone_name_refused(home, monkeypatch):
    r"""Убежавшая константа — та же граница: дом, который импортирует
    config.PORT_WEB, не обязан падать от «правки значений»."""
    _make_config(home)
    _coder_answer(monkeypatch, "PORT_WEB = 5001\n")   # MODEL_NAME ушёл
    out = repair.make_patch("core/config.py", "убери MODEL_NAME")
    assert "меняет API" in out and "MODEL_NAME" in out


def test_config_api_checked_again_at_apply(home):
    r"""Закон API — и на ПРИМЕНЕНИИ тоже: патч, собранный вчера с чужим
    набором имён (или подменённый), не ложится в дом сегодня."""
    cfg = _make_config(home)
    _raw_patch_dir(1, cfg, "PORT_WEB = 5001\nMODEL_NAME = 'qwen'\nEXTRA = 2\n")
    out = repair.apply_patch(1)
    assert "не применяется" in out
    assert "меняет API" in out
    assert "EXTRA" not in cfg.read_text(encoding="utf-8")


# ---------- диспетчер: «создай модуль <файл>: <ТЗ>» ----------

class FakeBrain:
    def __init__(self):
        self.calls = 0

    def ask_json(self, *a, **k):
        self.calls += 1
        return {"answer": "ок"}


class FakeMemory:
    def remember(self, *a, **k):
        pass

    def recall(self, query, top_k=3):
        return []


def test_agent_module_create_dispatch(home, monkeypatch):
    r"""Живой приказ доходит до create_module без мозга; заказ без ТЗ —
    подсказка на месте (закон №18: не молчать)."""
    a = agent.Agent(brain=FakeBrain(), memory=FakeMemory())
    got = {}
    monkeypatch.setattr(repair, "create_module",
                        lambda path, tz: got.update(path=path, tz=tz)
                        or "модуль написан (шов)")
    r = a.handle("создай модуль core/emotions.py: орган чувств по "
                 "фактам дома, feelings() — строка состояния")
    assert r.tool_used == "module_create"
    assert got["path"] == "core/emotions.py"
    assert "feelings()" in got["tz"]
    assert a.brain.calls == 0                     # быстрый трек, мозг молчит
    r2 = a.handle("создай модуль")
    assert r2.tool_used == "module_create" and "какой модуль?" in r2.text
    assert a.brain.calls == 0


def test_agent_module_create_steward_refusal(home, monkeypatch):
    r"""Голое имя (без подпапки) — диагноз стража с исполнимой формой,
    не тихий крах хода (урок дня-18 — тот же, что у «почини»)."""
    a = agent.Agent(brain=FakeBrain(), memory=FakeMemory())
    r = a.handle("создай модуль emotions.py: орган чувств, feelings()")
    assert r.tool_used == "module_create"
    assert a.brain.calls == 0
    assert "СТРАЖ" in r.text and "подпапкой" in r.text
