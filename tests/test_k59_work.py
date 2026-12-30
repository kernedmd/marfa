# -*- coding: utf-8 -*-
# КРУГ59: тесты круга «Марфа работает, а не ждёт» (маркер для откката)
"""Тесты круга 59 «Марфа работает, а не ждёт»: мягкий страж, живые
задачи, рабочая самостройка, стоп-слова, расписание.

Без внешних фикстур: временные дома через tempfile и явное now=...
(как тесты кругов 57/58). Тестовая задача живёт во временном файле —
подменяю tasks.TASKS_FILE (шов родного движка после круга 60/65;
_ФАЙЛ круга 59 — мёртвое имя-переводчик, его подмена не изолирует).
Мост круга 58 глушим рекордером: живой диалог дома не трогаем.
"""
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import repeat_guard

ДЛИННЫЙ = ("Я навела порядок в чулане памяти: разложила факты по полкам, "
           "проверила ярлыки и стёрла пыль с двух старых коробок.")
ДЛИННЫЙ_БЛИЗКО = ("Я навела порядок в чулане памяти: разложила факты по полкам, "
                  "проверила ярлыки и стёрла пыль с трёх старых коробок.")
ДРУГОЙ = ("Совсем другой ответ: сегодня я прочитала две главы книги и думала "
          "о северном сиянии, которое видела на фотографии.")
СТАРАЯ_ФРАЗА = "Я уже это говорила. Спрашивай иначе."


# ---------------- страж круга 59 ----------------

def test_страж_короткий_ответ_не_судится():
    assert repeat_guard.check_repeat("s", "Поняла.", ["Поняла."])["is_repeat"] is False


def test_страж_точный_повтор_ловится():
    в = repeat_guard.check_repeat("s", ДЛИННЫЙ, [ДРУГОЙ, ДЛИННЫЙ])
    assert в["is_repeat"] is True and в["level"] == "exact", в


def test_страж_близкий_ловится_разное_проходят():
    assert repeat_guard.check_repeat("s", ДЛИННЫЙ_БЛИЗКО, [ДЛИННЫЙ])["level"] == "semantic"
    assert repeat_guard.check_repeat("s", ДРУГОЙ, [ДЛИННЫЙ])["is_repeat"] is False


def test_страж_воздух_после_отказа():
    в = repeat_guard.check_repeat("s", ДЛИННЫЙ, [ДЛИННЫЙ, СТАРАЯ_ФРАЗА])
    assert в["is_repeat"] is False, в


def test_страж_отказы_живые_и_вращаются():
    фразы = [repeat_guard.repeat_reply() for _ in range(4)]
    assert len(set(фразы)) >= 3, фразы
    for ф in фразы:
        assert "Спрашивай иначе" not in ф, ф


def test_страж_журнал_телеметрии_пишется():
    from pathlib import Path as P
    repeat_guard.check_repeat("s", ДЛИННЫЙ, [ДЛИННЫЙ])
    п = P(__file__).resolve().parent.parent / "logs" / "guard_k59.jsonl"
    assert п.exists(), "телеметрия стража не пишется"
    последняя = п.read_text(encoding="utf-8", errors="replace").splitlines()[-1]
    assert "exact" in последняя, последняя


# ---------------- задачи круга 59 ----------------

def _временный_дом():
    тмп = tempfile.TemporaryDirectory(prefix="k59_tasks_")
    корень = Path(тмп.name)
    (корень / "dialog").mkdir(exist_ok=True)
    return тмп, корень


def _изоляция(monkeypatch, корень, мозг=None):
    """Временный дом для родного движка: TASKS_FILE, мост-рекордер,
    сон снят, мозг — явный фейк (живой 8082 в тест не ходит)."""
    from core import tasks
    monkeypatch.setattr(tasks, "TASKS_FILE", корень / "tasks.json")
    доклады = []
    monkeypatch.setattr("core.dialog_bridge.записать",
                        lambda текст, задача=None:
                        доклады.append(str(текст)) or True)
    monkeypatch.setattr("core.sleep.is_asleep", lambda *a, **k: False)
    if мозг is not None:
        monkeypatch.setattr("core.brain.BrainClient", мозг)
    return доклады


def _живая_задача(корень, название="проверить крышу",
                  шаги=("осмотреть", "доложить")):
    ст = {"version": 1, "tasks": [{
        "id": "t-test-001", "goal": название, "status": "in_work",
        "steps": [{"name": ш, "status": "current" if i == 0 else "pending",
                   "note": ""} for i, ш in enumerate(шаги)],
        "artifacts": [], "report": None, "pause_note": None,
        "created": "2026-12-24T12:00:00", "updated": "2026-12-24T12:00:00"}],
        "drafts": []}
    (корень / "tasks.json").write_text(json.dumps(ст, ensure_ascii=False),
                                       encoding="utf-8")


def test_просьба_становится_задачей(monkeypatch):
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        req = tasks.maybe_take_request("Сделай план недели и проверь его по дням")
        assert req is not None, "деловая просьба не принята"
        assert "задача" in req["prompt"], req["prompt"]
        з = tasks.state()["tasks"][0]
        assert len(з["steps"]) == 4, з
        assert all(s["status"] != "done" for s in з["steps"]), з
        # одна задача за раз: вторая просьба — словами
        assert tasks.maybe_take_request("Проверь датчики на крыше") is None
    finally:
        тмп.cleanup()


def test_вопрос_и_разговор_не_задача(monkeypatch):
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        assert tasks.maybe_take_request("Как дела, Марфа?") is None
        assert tasks.maybe_take_request("расскажи про северное сияние") is None
        assert tasks.maybe_take_request("сделай") is None          # короче 10 знаков
    finally:
        тмп.cleanup()


def test_шаг_без_мозга_честно_ждёт(monkeypatch):
    from core import tasks

    class _МолчаливыйМозг:
        def __init__(self, *a, **kw):
            pass

        def health(self):
            return False

    тмп, корень = _временный_дом()
    try:
        доклады = _изоляция(monkeypatch, корень, мозг=_МолчаливыйМозг)
        _живая_задача(корень)
        ответы = [tasks.step(datetime(2026, 12, 24, 12, m)) for m in range(3)]
        assert all("ждёт мозг" in о for о in ответы), ответы
        # третий тихий шаг — доклад Создателю (мост-рекордер)
        assert any("Мозг молчит" in д for д in доклады), доклады
        # задача не выдумана: шаги не закрыты
        з = tasks.state()["tasks"][0]
        assert all(s["status"] != "done" for s in з["steps"]), з
    finally:
        тмп.cleanup()


def test_шаг_с_мозгом_двигается_и_финиш_с_итогом(monkeypatch):
    from core import tasks

    class _ФейкМозг:
        def __init__(self, *a, **kw):
            pass

        def health(self):
            return True

        def chat(self, messages, gen_tokens=None, **kw):
            return ("Сделала: осмотрела план по дням. Всё сходится, "
                    "правки внесены в черновик.")

        def ask_json(self, prompt, **kw):
            return {"answer": "Сделала: осмотрела план по дням. Всё "
                              "сходится, правки внесены в черновик.",
                    "action": None}

    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень, мозг=_ФейкМозг)
        req = tasks.maybe_take_request("Сделай план недели и проверь его по дням")
        assert req is not None
        итоги = [tasks.step(datetime(2026, 12, 24, 12, m)) for m in range(4)]
        assert any("шаг" in о for о in итоги[:3]), итоги
        assert "выполнена" in итоги[-1], итоги
        з = tasks.state()["tasks"][0]
        assert з["status"] == "done", "задача не закрыта после всех шагов"
        assert з["artifacts"], "финиш без артефакта-отчёта (R11)"
    finally:
        тмп.cleanup()


def test_on_repeat_берёт_повтор_в_работу(monkeypatch):
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        ответ = tasks.on_repeat("Я навела порядок в чулане памяти")
        assert ответ and "разберу иначе" in ответ, ответ
        assert any(str(т.get("goal", "")).startswith("разобрать иначе:")
                   for т in tasks.state()["tasks"])
        # дедуп: та же тема второй раз — тихо
        assert tasks.on_repeat("Я навела порядок в чулане памяти") is None
    finally:
        тмп.cleanup()


def test_on_repeat_не_берёт_эхо_и_прогресс(monkeypatch):
    """Анти-эхо: прогресс/заглушка/мета-повтор задачей не становится —
    дом не разбирает собственное сообщение по кругу."""
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        for эхо in ("⟳ Задача «X»: шаг 1/2 — сделал",
                    "Кажется, я повторяюсь. Подняла это в задачу.",
                    "задача выполнена: итог",
                    "[ОТВЕТ-НА №129: Изучила себя, Илья...]"):
            assert tasks.on_repeat(эхо) is None, эхо
        assert tasks.state()["tasks"] == [], "эхо стало задачей"
    finally:
        тмп.cleanup()


def test_on_repeat_якорится_к_вопросу(monkeypatch):
    """Задача из повтора якорится к ВОПРОСУ Создателя, а не к ответу
    Марфы — продуктивный переразбор, не самообращение."""
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        ответ = tasks.on_repeat("повторяющийся ответ марфы",
                                вопрос="как починить уши?")
        assert ответ and "разберу иначе" in ответ
        цели = [str(т.get("goal", "")) for т in tasks.state()["tasks"]]
        assert any(c.startswith("ответить иначе: как починить уши")
                   for c in цели), цели
        assert not any("повторяющийся ответ марфы" in c for c in цели), \
            "якорь к себе, а не к вопросу"
    finally:
        тмп.cleanup()


def test_cancel_active_останавливает_работу(monkeypatch):
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        assert "нечего" in tasks.cancel_active()
        _живая_задача(корень, название="собрать отчёт",
                      шаги=("собрать", "доложить"))
        ответ = tasks.cancel_active("тест")
        assert "остановлена" in ответ, ответ
        assert tasks.активная() is None
    finally:
        тмп.cleanup()


# ---------------- самостройка круга 59 ----------------

def _врем_самостройка():
    тмп = tempfile.TemporaryDirectory(prefix="k59_sb_")
    корень = Path(тмп.name)
    (корень / "data").mkdir(exist_ok=True)
    (корень / "data" / "dialog").mkdir(exist_ok=True)
    (корень / "data" / "dialog" / "session_home.json").write_text(
        json.dumps({"session": "home", "turns": [
            {"role": "user", "text": "я Создатель", "ts": "24.12 12:00"}]},
            ensure_ascii=False), encoding="utf-8")
    (корень / "logs").mkdir(exist_ok=True)
    return тмп, корень


def test_can_work_стоп_и_тихий_час():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    try:
        данные = корень / "data"
        ok, почему = selfbuild.can_work(datetime(2026, 12, 24, 12, 0), данные)
        assert ok, почему
        selfbuild.set_stopped(True, data_dir=данные)
        ok, почему = selfbuild.can_work(datetime(2026, 12, 24, 12, 0), данные)
        assert not ok and "стоп" in почему, (ok, почему)
        selfbuild.set_stopped(False, data_dir=данные)
        ok, почему = selfbuild.can_work(datetime(2026, 12, 24, 2, 0), данные)
        assert not ok and "тихий час" in почему, (ok, почему)
    finally:
        тмп.cleanup()


def test_can_work_перерыв_между_делами():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    try:
        данные = корень / "data"
        selfbuild.register_work(datetime(2026, 12, 24, 12, 0), данные)
        ok, почему = selfbuild.can_work(datetime(2026, 12, 24, 12, 10), данные)
        assert not ok and "перерыв" in почему, (ok, почему)
        ok, почему = selfbuild.can_work(datetime(2026, 12, 24, 12, 31), данные)
        assert ok, почему
    finally:
        тмп.cleanup()


def test_tick_work_дело_уроки_очередь_досье():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    try:
        данные = корень / "data"
        логи = корень / "logs"
        (логи / "панель.log").write_text(
            "строка нормальная\nTraceback (most recent call last):\n"
            "  File \"x.py\", line 1, in <module>\nZeroDivisionError: деление на ноль\n",
            encoding="utf-8")
        заметка = selfbuild.tick_work(datetime(2026, 12, 24, 12, 0),
                                      data_dir=данные, logs_dir=логи)
        assert "логи-хвост" in заметка, заметка
        assert "находок 1" in заметка or "находок" in заметка, заметка
        журнал = (логи / "selfbuild.jsonl").read_text(encoding="utf-8")
        assert "работа" in журнал
        очередь = json.loads((данные / "selfbuild_queue.json").read_text(encoding="utf-8"))
        assert any("Traceback" in str(x.get("находка")) for x in очередь), очередь
        досье = list((данные / "selfbuild" / "proposals").glob("*.md"))
        assert досье, "Traceback не стал досье Создателю"
        сессия = (данные / "dialog" / "session_home.json").read_text(encoding="utf-8")
        assert "Самостройка" in сессия, сессия[-300:]
    finally:
        тмп.cleanup()


def test_tick_work_чисто_без_спама_уроков():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    try:
        данные = корень / "data"
        заметка = selfbuild.tick_work(datetime(2026, 12, 24, 12, 0),
                                      data_dir=данные, logs_dir=корень / "logs")
        assert "находок 0" in заметка, заметка
        уроки = (корень / "journal" / "lessons.json")
        assert not уроки.exists(), "чистый тик не должен писать уроков"
    finally:
        тмп.cleanup()


def test_audit_находит_больной_орган():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    дом = Path(sys.path[0] if sys.path[0] else ".")
    больной = дом / "core" / "zz_сломанный_k59_test.py"
    try:
        больной.write_text("def сломанный(:\n    pass\n", encoding="utf-8")
        данные = корень / "data"
        заметка = selfbuild.audit(datetime(2026, 12, 24, 9, 15),
                                  data_dir=данные, logs_dir=корень / "logs",
                                  батарея=False)
        assert "больных 1" in заметка, заметка
        очередь = json.loads((данные / "selfbuild_queue.json").read_text(encoding="utf-8"))
        assert any("орган болен" in str(x.get("находка")) for x in очередь), очередь
        досье = list((данные / "selfbuild" / "proposals").glob("*.md"))
        assert досье, "больной орган не стал досье"
        сессия = (данные / "dialog" / "session_home.json").read_text(encoding="utf-8")
        assert "Утренний аудит" in сессия, сессия[-400:]
    finally:
        if больной.exists():
            больной.unlink()
        тмп.cleanup()


# ---------------- стоп-слова и расписание ----------------

def test_стоп_слова_агента_мгновенны(monkeypatch):
    from core import agent, selfbuild
    тмп, корень = _временный_дом()
    try:
        _изоляция(monkeypatch, корень)
        # состояние самостройки и дневник — во временный дом, не в живой
        monkeypatch.setattr(selfbuild, "_state_path",
                            lambda data_dir=None: корень / "selfbuild_state.json")
        monkeypatch.setattr(selfbuild, "diary_line", lambda *a, **k: "")
        selfbuild.set_stopped(False)
        ответ = agent.Agent().handle("Стоп самостройка")
        assert ответ.source == "python", ответ.source
        assert "останов" in ответ.text.lower(), ответ.text
        ответ = agent.Agent().handle("Старт самостройка")
        assert "работает" in ответ.text.lower(), ответ.text
        ответ = agent.Agent().handle("Стоп задача")
        assert ("остановлена" in ответ.text.lower()
                or "нечего" in ответ.text.lower()), ответ.text
    finally:
        тмп.cleanup()


def test_расписание_носит_новые_работы():
    from core import schedule
    работы = {j["id"]: j for j in schedule.default_jobs()}
    for i in ("selfbuild-work", "tasks-step", "self-audit"):
        assert i in работы, "нет работы %s" % i
    заметка = работы["tasks-step"]["run"]()
    assert isinstance(заметка, str), заметка


def test_панель_поднимает_повтор_в_задачу():
    из = (Path(__file__).resolve().parent.parent / "web" / "app.py")
    текст = из.read_text(encoding="utf-8-sig", errors="replace")
    assert "КРУГ59" in текст, "мостик повтора не встал в панель"
    assert "on_repeat" in текст, "панель не поднимает повтор в задачу"
