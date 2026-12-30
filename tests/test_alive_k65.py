# -*- coding: utf-8 -*-
# КРУГ65 «ОЖИВЛЕНИЕ» — золотой якорь: противоядие, панель, кнопки, режим.
"""Тесты круга 65: живое имя хвоста 59, панель без мёртвой ветки,
кнопки на месте, автоправка включена, парсеры перезапуска честны."""
import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ДОМ = Path(__file__).resolve().parent.parent


def _client():
    from web.app import app
    return app.test_client()


@contextmanager
def _песочница_самостройки(tmp_path):
    from core import selfbuild
    старый = selfbuild._state_path

    def _новый(data_dir=None):
        return tmp_path / "selfbuild_state.json"

    selfbuild._state_path = _новый
    try:
        yield
    finally:
        selfbuild._state_path = старый


@contextmanager
def _подменённый_файл(путь):
    from core import tasks
    старый = tasks.TASKS_FILE
    tasks.TASKS_FILE = str(путь)
    try:
        yield
    finally:
        tasks.TASKS_FILE = старый


# ---------- 1: противоядие — мёртвое имя ожило ----------

def test_противоядие_имя_живое():
    from core import tasks
    assert callable(getattr(tasks, "_прочитать", None)), \
        "имя хвоста 59 всё ещё мёртво — противоядие круга 65 не стоит"
    данные = tasks._прочитать()
    assert isinstance(данные, dict) and isinstance(данные.get("задачи"), list), \
        "противоядие говорит не на языке круга 59"


def test_противоядие_карточки_честные(tmp_path):
    from core import tasks
    файл = tmp_path / "tasks.json"
    with _подменённый_файл(файл):
        tasks.start("оживление-к65", ["шаг раз", "шаг два"])
        задачи = tasks._прочитать()["задачи"]
        названия = [str(з.get("название")) for з in задачи]
        assert "оживление-к65" in названия, задачи
        карточка = [з for з in задачи if з["название"] == "оживление-к65"][0]
        assert карточка["шаги"] == ["шаг раз", "шаг два"], карточка
    assert json.loads(файл.read_text(encoding="utf-8"))["tasks"], "движок жив"


def test_открытые_на_любом_движке():
    from core import tasks
    assert callable(getattr(tasks, "открытые", None)), \
        "«открытые()» круга 60/65 нет даже после ремонта"


# ---------- 2: панель — мёртвая ветка вынута навсегда ----------

def test_панель_задач_чистая():
    src = (ДОМ / "web" / "app.py").read_text(encoding="utf-8")
    assert "_прочитать" not in src, "мёртвое имя круга 59 вернулось в панель"
    assert "КРУГ62" in src and "КРУГ65" in src


def test_панель_задач_живая(tmp_path):
    from core import tasks
    c = _client()
    файл = tmp_path / "tasks_k65.json"
    with _подменённый_файл(файл):
        tasks.start("панель-к65", ["шаг"])
        d = c.get("/api/tasks").get_json()
        assert "error" not in d, d
        названия = [str(з.get("название")) for з in d.get("задачи", [])]
        assert "панель-к65" in названия, d


# ---------- 3: кнопки = слова; режим — автоправка ----------

def test_кнопки_стоп_старт(tmp_path):
    from core import selfbuild
    c = _client()
    with _песочница_самостройки(tmp_path):
        r = c.post("/api/selfbuild/stop")
        d = r.get_json()
        assert r.status_code == 200 and d.get("ok") is True, d
        assert d.get("стоп") is True, d
        r = c.post("/api/selfbuild/start")
        d = r.get_json()
        assert d.get("ok") is True and d.get("стоп") is False, d
        assert selfbuild.load_state().get("стоп") is False


def test_кнопка_режима(tmp_path):
    c = _client()
    with _песочница_самостройки(tmp_path):
        r = c.post("/api/selfbuild/mode", json={"автоправка": True})
        d = r.get_json()
        assert r.status_code == 200 and d.get("ok") is True, d
        g = c.get("/api/selfbuild").get_json()
        assert g.get("автоправка") is True, g


def test_автоправка_включена_в_доме():
    """Резолюция Создателя кругов 63 и 65: состояние дома — автоправка."""
    from core import selfbuild
    st = selfbuild.load_state()
    assert st.get("автоправка") is True, st


# ---------- 4: страница живая ----------

def test_страница_с_кнопками():
    c = _client()
    html = c.get("/chat").get_data(as_text=True)
    for ключ in ("function sbPower", "onclick=\"sbPower(",
                 "Стоп самостройки", "Старт самостройки",
                 "Включить автоправку", ".sp-actions", ".sp-btn.stop",
                 ".sp-btn.go", "/api/selfbuild/stop",
                 "/api/selfbuild/start", "/api/selfbuild/mode",
                 "sbMode"):
        assert ключ in html, ключ


# ---------- 5: парсеры перезапуска — честные на любом выхлопе ----------

def _ремонт():
    п = ДОМ / "marfa_repair_19.py"
    if not п.exists():
        return None
    spec = importlib.util.spec_from_file_location("marfa_repair_19", п)
    мод = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(мод)
    return мод


def test_парсер_netstat():
    м = _ремонт()
    if м is None:
        return
    фейк = ("\r\n  TCP    127.0.0.1:5001    0.0.0.0:0    LISTENING    4712\r\n"
            "  TCP    127.0.0.1:5001    127.0.0.1:51111  ESTABLISHED  4712\r\n"
            "  TCP    127.0.0.1:8082    0.0.0.0:0    LISTENING    9001\r\n")
    пиды = м._пиды_из_netstat(фейк, 5001)
    assert пиды == [4712], пиды


def test_парсер_цифр_служб():
    м = _ремонт()
    if м is None:
        return
    фейк = ("ProcessId\r\n"
            "4712\r\n"
            "5100\r\n")
    пиды = м._пиды_из_цифр(фейк)
    assert пиды == [4712, 5100], пиды
    assert м._пиды_из_цифр("") == []


def test_парсер_wmic_полного():
    м = _ремонт()
    if м is None:
        return
    фейк = ("CommandLine"
            "                                              ProcessId\r\n"
            "venv\\Scripts\\python.exe -m core.drive --service     4712\r\n"
            "venv\\Scripts\\python.exe -m flask --app web.app      5100\r\n"
            "\r\n")
    пиды = м._пиды_из_wmic_полного(фейк, "core.drive")
    assert пиды == [4712], пиды
    assert м._пиды_из_wmic_полного(фейк, "web.app") == [5100], пиды
