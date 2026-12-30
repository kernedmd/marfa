# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 65 «ОЖИВЛЕНИЕ» (24.12.2026)
Файл: marfa_repair_19.py  (19 + 46 = круг 65)

ЖАЛОБА СОЗДАТЕЛЯ (круг 64 -> 65): «Сейчас круг 64, кнопка не работает»;
панель «Задачи дома» всё ещё показывает
«AttributeError: module 'core.tasks' has no attribute '_прочитать'»;
режим — «щадящий (наблюдает, не правит)»; последний цикл — круг 59;
«дом ничего не строит прямо сейчас».

ДИАГНОЗ ПО СЛЕДАМ КОДА (не догадка — чтение органов):

  1) СТРАНИЦА ЖИВЁТ НА ДИСКЕ, API — В ПАМЯТИ. Маршрут /chat читает
     chat.html с диска при каждом заходе (круг 58) — потому Создатель
     ВИДИТ кнопки кругов 62-63. Но маршруты API работают из ПАМЯТИ
     процесса, поднятого ещё до круга 59: POST /api/selfbuild/stop,
     /start, /mode там не существуют -> кнопка стучится в 404 —
     «не работает». Ошибка «_прочитать» рождается той же памятью:
     старая api_tasks зовёт имя, которого в живом движке никогда
     не было (хвост круга 59: _прочитать ЗВАЛИ — шесть раз в движке
     и один в панели — но ни разу не определяли).

  2) РЕЖИМ И ЦИКЛ — СЛЕДЫ ТОГО ЖЕ ЗОМБИ: старый процесс не знает про
     «автоправка» (круг 63) — показывает «щадящий»; циклы самостройки
     в нём мертвы с круга 59 — свежих отчётов нет, дом «ничего не
     строит». Лекарства кругов 62-64 лежат на диске мёртвым грузом:
     закон v1.12 — без перезапуска правки не оживают. Круги 62-64
     честно просили «Стоп_Марфа -> Старт_Марфа» — дом так и не был
     поднят заново.

ЧТО ДЕЛАЕТ КРУГ 65 (противоядие + перезапуск своими руками):

  1) ПРОТИВОЯДИЕ (core/tasks.py): мёртвым именам хвоста 59 —
     _прочитать, _записать, _ФАЙЛ — даётся живое тело-переводчик:
     родной движок (state/tasks/goal) -> язык круга 59
     («задачи»/«название»/«шаги»/«готово»). Теперь AttributeError
     невозможен ни в одном органе, любом круга. Старому движку без
     «открытые()» круг добавляет и её — родную, из круга 60.
  2) ПАНЕЛЬ ЗАДАЧ (web/app.py): api_tasks заменяется ЦЕЛИКОМ на
     версию круга 62/65 — карточки из «открытые()», фолбэк на
     state(), ни одной сырой ошибки наружу; мёртвая ветка вынута
     из панели навсегда (якорь круга 62 цел).
  3) КНОПКИ (web/app.py): /api/selfbuild/stop, /start, /mode —
     каждый дописывается, если его нет (та же дверь, что слова
     круга 57: set_stopped/set_mode + честный ответ).
     api_selfbuild заменяется на версию с автоправкой, правками
     за день и временем стопа.
  4) СТРАНИЦА (chat.html): если кнопок в странице нет (старая
     панель) — в конец дописывается живой блок <style>+<script>:
     sbPower/sbMode/showSelfbuild/showTasks; поздние определения
     побеждают, а страница читается с диска — кнопки оживают
     СРАЗУ, даже до перезапуска.
  5) РЕЖИМ: data/selfbuild_state.json -> «автоправка»: true —
     резолюция Создателя круга 63 уже прозвучала; выключить —
     кнопкой «Щадящий режим» в панели.
  6) ПЕРЕЗАПУСК — СЕРДЦЕ КРУГА: убиваю ТОЛЬКО зомби-процессы —
     панель (по порту из core.config) и стремление (по командной
     строке «core.drive --service»: в нём живут циклы самостройки
     круга 63). Мозг, глаза, уши, мост НЕ ТРОГАЮ — их код круги
     62-65 не правили. Убитых поднимаю их же командами из
     start_marfa.json, каждый в своей консоли; жду здоровья и
     проверяю панель по HTTP — не «проверь позже», а живой
     вердикт. Создатель волен запретить: --не-перезапускать.
  7) ЯКОРЬ: tests/test_alive_k65.py — противоядие, панель, кнопки,
     режим, честные парсеры перезапуска.
  8) МУЗЕЙ Ф75-2: бэкапы «до_операции» + manifest круга 65.

Запуск:   C:\\Marfa> python marfa_repair_19.py
Откат:    C:\\Marfa> python marfa_repair_19.py --rollback-65
После:    ничего руками — круг сам поднимает дом заново и докладывает.
"""

import ast
import json
import subprocess
import sys
import time
import urllib.request as _к65_урл
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

DOM = Path(__file__).resolve().parent
PY = sys.executable
LOGS = DOM / "logs"
KRUG = 65
MARK = "КРУГ65"
LOG = LOGS / ("k65_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")

GREEN = []
RED = []


def log(строка):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as ф:
            ф.write(строка + "\n")
    except Exception:
        pass
    try:
        print(строка)
    except Exception:
        pass


def ok(строка):
    GREEN.append(строка)
    log("OK  " + строка)


def bad(строка):
    RED.append(строка)
    log("!!  " + строка)


def tail(текст, строк=3):
    линии = [л for л in str(текст or "").splitlines() if л.strip()]
    return " | ".join(линии[-строк:])[:400]


def run(команда, timeout=300):
    """Живой запуск в корне дома; возврат (код, выхлоп)."""
    import os
    окружение = dict(os.environ)
    окружение.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        r = subprocess.run(команда, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=str(DOM), env=окружение)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 1, str(e)


def _домашний_python():
    """Питон дома: сперва venv (в нём живёт панель), потом системный."""
    в = DOM / "venv" / "Scripts" / "python.exe"
    if в.exists():
        return str(в)
    return PY


# ---------------------------------------------------------------------------
# ШВЫ КРУГА: живой код, который вживляется в дом
# ---------------------------------------------------------------------------

# Фаза 1: ПРОТИВОЯДИЕ — в хвост core/tasks.py (мёртвые имена оживают)
ПРОТИВОЯДИЕ = '''
# >>> КРУГ65: ПРОТИВОЯДИЕ «ОЖИВЛЕНИЕ» — мёртвым именам хвоста 59 даю тело >>>
# Хвост круга 59 звал _прочитать()/_записать()/_ФАЙЛ — имена в живом
# движке никогда не определялись: AttributeError ронял панель задач
# при каждом заходе (жалоба Создателя круга 64-65). Круг 65 даёт им
# живое тело-переводчик: родной движок (state/tasks/goal) -> язык
# круга 59 («задачи»/«название»/«шаги»/«готово»). Любой орган любого
# круга, позвав эти имена, теперь получает честные данные.
from pathlib import Path as _К65_Путь

_К65_ЖИВЫЕ = ("new", "in_work", "waiting_input", "paused")


def _к65_карточки(ст):
    """Родной движок -> карточки на языке круга 59."""
    карточки = []
    for т in ((ст or {}).get("tasks") or []):
        if not isinstance(т, dict):
            continue
        шаги = [str(s.get("name") or "") for s in (т.get("steps") or [])
                if isinstance(s, dict)]
        готово = [str(s.get("name") or "") for s in (т.get("steps") or [])
                  if isinstance(s, dict) and s.get("status") == "done"]
        карточки.append({"название": str(т.get("goal") or т.get("id") or "?"),
                         "шаги": шаги, "готово": готово,
                         "статус": str(т.get("status") or "")})
    return карточки


def _прочитать():
    """КРУГ65: живое тело для имени хвоста круга 59.

    Возвращает словарь РОДНОГО движка (tasks) плюс ключ «задачи» —
    карточки на языке круга 59. Старые панели и хвосты больше не
    падают AttributeError — имя ожило."""
    ст = state() or {}
    out = dict(ст)
    out.setdefault("tasks", ст.get("tasks") or [])
    out["задачи"] = _к65_карточки(ст)
    return out


def _записать(данные):
    """КРУГ65: парное имя записи хвоста 59 — пишу через родную дверь.

    Чужой словарь без ключа «tasks» не пишу — честный отказ (память
    дома свята: чего не понял, тем не рулю)."""
    _живая_запись = globals().get("_save")
    if callable(_живая_запись) and isinstance(данные, dict) \\
            and isinstance(данные.get("tasks"), list):
        return _живая_запись(данные)
    return False


if "_ФАЙЛ" not in globals():
    try:
        _ФАЙЛ = _tasks_file()
    except Exception:
        _ФАЙЛ = _К65_Путь("data") / "tasks.json"


if "открытые" not in globals():
    def открытые():
        """КРУГ65: открытые задачи — карточками панели (круг 60/65).

        Говорит на словаре панели: название/шаги/готово — читает их
        из родного движка (goal + steps[{name,status,note}])."""
        out = []
        try:
            ст = state()
        except Exception:
            return out
        for т in ((ст or {}).get("tasks") or []):
            if not isinstance(т, dict) or \\
                    str(т.get("status") or "") not in _К65_ЖИВЫЕ:
                continue
            шаги = [str(s.get("name") or "") for s in (т.get("steps") or [])
                    if isinstance(s, dict)]
            готово = [str(s.get("name") or "") for s in (т.get("steps") or [])
                      if isinstance(s, dict) and s.get("status") == "done"]
            out.append({"название": str(т.get("goal") or т.get("id") or "?"),
                        "шаги": шаги, "готово": готово})
        return out
# <<< КРУГ65: ПРОТИВОЯДИЕ «ОЖИВЛЕНИЕ» <<<
'''

# Фаза 2б: РОДНЫЕ ОРГАНЫ КРУГА 60 — дословный хвост здорового движка
# (k63): возвращается поверх отравленного хвоста 59, говорившего на
# языке песочницы. Поздние определения побеждают — органы снова родные.
ОРГАНЫ_КРУГА60 = '''
import datetime as _dt60
import json as _json60
import os as _os60
import re as _re60

_К60_ДЕЛОВЫЕ = _re60.compile(
    r"(?:^|\\s)(сделай|сделайте|начни|начните|выполни|выполните|почини|"
    r"почините|проверь|проверьте|разбери|разберите|наладь|напиши|напишите|"
    r"собери|приготовь|организуй|запусти|запустите|обнови|обновите|найди|"
    r"найдите|составь|спланируй|поручаю)(?:\\s|$)", _re60.IGNORECASE)
_К60_ШАГИ = ("понять суть и собрать факты",
             "найти решение и подготовить варианты",
             "проверить решение и наметить результат",
             "сформулировать итог для Создателя")
_К60_МАКС_ШАГОВ = 40
_К60_ПОПЫТКИ = 3


def _к60_контроль_путь():
    """Счётчик шагов за день — рядом с задачами, в разрешённой зоне."""
    return _tasks_file().parent / "tasks_k60_state.json"


def _к60_контроль():
    try:
        данные = _json60.loads(_к60_контроль_путь().read_text(
            encoding="utf-8-sig"))
    except Exception:
        данные = {}
    return данные if isinstance(данные, dict) else {}


def _к60_контроль_записать(данные):
    try:
        п = _к60_контроль_путь()
        п.parent.mkdir(parents=True, exist_ok=True)
        тмп = п.with_suffix(".tmp")
        тмп.write_text(_json60.dumps(данные, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        _os60.replace(тмп, п)
    except Exception:
        pass


def _к60_прогресс(текст, задача=None):
    """Доклад задачи — живой ⟳-карточкой через мост круга 58.
    Сбой моста не рвёт работу: задача важнее отчёта о ней."""
    try:
        from core import dialog_bridge as _к60_мост
        return bool(_к60_мост.записать(текст, задача=задача))
    except Exception:
        return False


def _мост_жив():
    """Мост круга 58 жив? (имя круга 59 — тесты зовут)"""
    try:
        import core.dialog_bridge as м
        return callable(getattr(м, "записать", None))
    except Exception:
        return False


def _к60_тихий_мост():
    """Заглушить мост на один ход (тихий старт) — вернуть функцию отката.
    Панель зовёт on_repeat СЕРЕДИ хода: карточка «задача начата» не
    должна писать прогресс до ходов user/assistant — сквозная нумерация
    круга 58 не должна сдвигаться."""
    try:
        import core.dialog_bridge as _к60_мост
        старый = _к60_мост.записать
        _к60_мост.записать = lambda *a, **kw: True

        def _вернуть():
            try:
                _к60_мост.записать = старый
            except Exception:
                pass
        return _вернуть
    except Exception:
        return lambda: None


def активная():
    """Активная задача — родным движком (копия словаря или None).
    Имя оставлено кругом 59: его зовут агент, панель и тесты."""
    return active()


def открытые():
    """Открытые задачи — карточками панели (кнопка «Задачи», круг 58).
    Говорит на словаре панели: название/шаги/готово — но читает их
    из родного движка (goal + steps[{name,status,note}])."""
    out = []
    try:
        ст = state()
    except Exception:
        return out
    for т in (ст.get("tasks") or []):
        if т.get("status") not in ACTIVE:
            continue
        шаги = [str(s.get("name") or "") for s in (т.get("steps") or [])]
        готово = [str(s.get("name") or "") for s in (т.get("steps") or [])
                  if s.get("status") == "done"]
        out.append({"название": str(т.get("goal") or т.get("id") or "?"),
                    "шаги": шаги, "готово": готово})
    return out


def maybe_take_request(текст):
    """Деловая просьба Создателя -> задача со шагами; нет — None.

    Одна активная задача за раз: пока дом работает над просьбой, новые
    просьбы мозг обсуждает словами. Вопросы (со «?») задачей не
    становятся: вопрос — это разговор. Стартует родным start() — движок
    сам хранит одну активную и пишет файл сразу (обрыв не теряет).
    """
    т = str(текст or "").strip()
    if len(т) < 10 or т.endswith("?") or not _К60_ДЕЛОВЫЕ.search(т):
        return None
    if активная() is not None:
        return None
    цель = т[:120]
    рез = start(цель, list(_К60_ШАГИ), parent_msg=т)
    if not (рез or {}).get("ok"):
        return None
    подсказка = ("\\n\\n[Дом: просьба принята в работу как задача «%s» — "
                 "подтверди одним предложением и отвечай по сути; работаю "
                 "по шагам и докладываю о каждом.]"
                 % цель[:60])
    return {"prompt": т + подсказка, "название": цель, "задача": рез}


def on_repeat(ответ_марфы):
    """Страж поймал повтор её ответа — не отмахнуться, а взять в работу.

    Возвращает живую формулировку для Создателя (задача заведена) или
    None (уже работаю над чем-то / тема уже разбиралась — тогда страж
    ответит своей формулировкой). Старт тихий: мост молчит этим ходом.
    """
    if активная() is not None:
        return None
    тема = str(ответ_марфы or "").strip().split("\\n")[0][:80]
    if not тема:
        return None
    цель = "разобрать иначе: " + тема
    try:
        for т in state().get("tasks") or []:
            if т.get("goal") == цель and т.get("status") != "cancelled":
                return None
    except Exception:
        pass
    вернуть_мост = _к60_тихий_мост()
    try:
        рез = start(цель, ["разобрать вопрос заново и найти новый угол",
                           "сформулировать Создателю другой, более полезный "
                           "ответ"])
    finally:
        вернуть_мост()
    if not (рез or {}).get("ok"):
        return None
    return ("Кажется, я повторяюсь. Подняла это в задачу — разберу иначе "
            "и вернусь с новым разбором, а не той же фразой.")


def cancel_active(причина=""):
    """Стоп-слово Создателя: активная задача закрывается с докладом.
    Родной cancel() пишет честный отчёт в задачу (движок круга 52)."""
    т = активная()
    if т is None:
        return "Активной задачи нет — останавливать нечего."
    рез = cancel(str(причина or "слово Создателя"), task_id=т.get("id"))
    if not (рез or {}).get("ok"):
        return ("Задачу остановить не вышло: %s"
                % ((рез or {}).get("reason") or "непонятный отказ движка"))
    цель = str(т.get("goal") or "")[:60]
    _к60_прогресс("Задача «%s» остановлена по слову Создателя." % цель,
                  задача=цель)
    return ("Задача «%s» остановлена. Скажи новую просьбу — начну заново."
            % цель)


def _к60_текущий_шаг(т):
    """(индекс текущего шага 0-based, имя) или (None, None)."""
    for i, s in enumerate(т.get("steps") or []):
        if s.get("status") in ("current", "failed"):
            return i, str(s.get("name") or "")
    return None, None


def _к60_итог_из_шагов(т):
    """Первая фраза первой непустой заметки — честный итог работы."""
    for s in (т.get("steps") or []):
        з = str(s.get("note") or "").strip()
        if not з:
            continue
        for ч in з.replace("!", ".").split("."):
            ч = ч.strip()
            if ч:
                return ч[:200]
    return "шаги закрыты, итог в заметках задачи"


def _к60_финиш(т):
    """Честный финиш: артефакт-отчёт на диск (R11), потом finish().
    Мост круга 58 внутри finish сам доложит «закрыта» — не дублирую."""
    цель = str(т.get("goal") or т.get("id") or "")[:80]
    итог = _к60_итог_из_шагов(т)
    try:
        папка = _tasks_file().parent / "tasks_reports"
        папка.mkdir(parents=True, exist_ok=True)
        файл = папка / ("%s.md" % (т.get("id") or "задача"))
        строки = ["# Задача: %s" % цель, ""]
        for н, s in enumerate(т.get("steps") or [], 1):
            строки.append("%d. %s — %s" % (н, s.get("name"), s.get("status")))
            if s.get("note"):
                строки.append("   заметка: %s" % str(s["note"])[:300])
        строки += ["", "Итог: %s" % итог]
        файл.write_text("\\n".join(строки), encoding="utf-8")
        add_artifact(str(файл), task_id=т.get("id"))
    except Exception:
        pass    # артефакт не вышел — finish честно скажет «провал» (R11)
    рез = finish(итог, status="done", task_id=т.get("id"))
    т2 = (рез or {}).get("task") or {}
    if (рез or {}).get("ok") and т2.get("status") == "done":
        return "задача выполнена: %s" % итог
    return ("задача закрыта провалом (R11 — «готово» без артефакта не "
            "бывает): %s" % итог)


def step(now=None):
    """КРУГ 60/65: один шаг активной задачи (расписание «tasks-step»).

    Мозг жив — шаг делает он: короткий рабочий промпт, заметка в
    задачу (note шага), прогресс — живой ⟳-карточкой (у родного
    step_done моста нет — круг 58 не дошил, докладываю сам). Мозг
    молчит — задача честно ждёт: после трёх тихих шагов подряд один
    доклад Создателю (без спама). Финиш — артефакт-отчёт + итог.
    """
    now = now or _dt60.datetime.now()
    try:
        from core import sleep as _к60_сон
        if _к60_сон.is_asleep(now):
            return "дом спит — задачи подождут утра"
    except Exception:
        pass
    конт = _к60_контроль()
    день = now.strftime("%Y-%m-%d")
    if конт.get("день") != день:
        конт = {"день": день, "шагов": 0, "тихих": 0}
    if (конт.get("шагов") or 0) >= _К60_МАКС_ШАГОВ:
        return "лимит шагов на день — завтра продолжу"
    т = активная()
    if т is None:
        return "нет активной задачи"
    цель = str(т.get("goal") or т.get("id") or "")[:80]
    i, имя_шага = _к60_текущий_шаг(т)
    всего = len(т.get("steps") or [])
    if i is None:
        return _к60_финиш(т)      # шагов не осталось — время отчёта
    заметка = ""
    try:
        from core.brain import BrainClient
        клиент = BrainClient()
        if not клиент.health():
            raise RuntimeError("мозг молчит")
        заметка = str(клиент.chat(
            [{"role": "system",
              "content": "Ты — Марфа, домашний организм. Рабочий ход: "
                         "делай шаг задачи коротко и по делу."},
             {"role": "user",
              "content": ("Ты работаешь над задачей «%s» (шаг %d из %d). "
                          "Шаг: «%s». Сделай этот шаг и ответь двумя-тремя "
                          "предложениями: что конкретно сделала и что из "
                          "этого вышло. Без вступлений."
                          % (цель, i + 1, всего, имя_шага))}],
            gen_tokens=200)).strip()[:600]
        конт["тихих"] = 0
    except Exception as причина:
        конт["тихих"] = (конт.get("тихих") or 0) + 1
        if конт["тихих"] >= _К60_ПОПЫТКИ:
            _к60_прогресс("Мозг молчит — задача «%s» ждёт его, чтобы "
                          "двинуться дальше." % цель, задача=цель)
            конт["тихих"] = 0
        _к60_контроль_записать(конт)
        return "шаг ждёт мозг: %s" % причина
    рез = step_done(i, note=заметка[:200], task_id=т.get("id"))
    if not (рез or {}).get("ok"):
        _к60_контроль_записать(конт)
        return "шаг не закрылся: %s" % ((рез or {}).get("reason") or "?")
    конт["шагов"] = (конт.get("шагов") or 0) + 1
    _к60_контроль_записать(конт)
    фраза = ""
    for ч in заметка.replace("!", ".").split("."):
        ч = ч.strip()
        if ч:
            фраза = ч
            break
    _к60_прогресс("Задача «%s»: шаг %d/%d — %s"
                  % (цель, i + 1, всего, (фраза[:160] or "сделан")),
                  задача=цель)
    т2 = (рез.get("task") or {})
    шаги2 = т2.get("steps") or []
    if шаги2 and all(s.get("status") == "done" for s in шаги2):
        return _к60_финиш(т2)
    return "шаг %d/%d закрыт" % (i + 1, всего)
# <<< КРУГ65: РОДНЫЕ ОРГАНЫ КРУГА 60 (восстановлены кругом 65) <<<
'''

# Фаза 3: api_tasks — ЦЕЛИКОМ вместо старой (какой бы она ни была)
API_TASKS_НОВЫЙ = '''@app.get("/api/tasks")
def api_tasks():
    """Открытые задачи дома (орган круга 55) — карточки для чата.

    КРУГ62/КРУГ65: карточки собираются из родного движка — сперва
    «открытые()» (круг 60; круг 65 добавляет её старым движкам), на
    старом движке — из state() тем же словарём панели:
    название/шаги/готово. Ветку хвоста 59 вынула из панели ещё
    круг 62; круг 65 дал самому имени живое тело в движке."""
    try:
        from core import tasks as _tasks
        if hasattr(_tasks, "открытые"):
            данные = _tasks.открытые()
        else:
            данные = []
            живые = getattr(_tasks, "ACTIVE",
                            ("new", "in_work", "waiting_input", "paused"))
            for т in ((_tasks.state() or {}).get("tasks") or []):
                if т.get("status") not in живые:
                    continue
                шаги = [str(s.get("name") or "")
                        for s in (т.get("steps") or [])]
                готово = [str(s.get("name") or "")
                          for s in (т.get("steps") or [])
                          if s.get("status") == "done"]
                данные.append({"название": str(т.get("goal")
                                               or т.get("id") or "?"),
                               "шаги": шаги, "готово": готово})
        return jsonify({"задачи": данные})
    except Exception as e:
        return jsonify({"задачи": [],
                        "error": "орган задач молчит (%s: %s)"
                                 % (type(e).__name__, e)})
'''

# Фаза 3: api_selfbuild — ЦЕЛИКОМ (поля автоправки круга 63)
API_SELFBUILD_НОВЫЙ = '''@app.get("/api/selfbuild")
def api_selfbuild():
    """Состояние самостройки: жива ли, режим, стоп-слово, последний цикл.

    КРУГ65: поля автоправки (круг 63) и времени стопа (круг 62) стоят
    здесь целиком — каким бы ни было состояние файла до круга."""
    out = {"жива": False}
    try:
        from core import selfbuild as _sb
        out["жива"] = True
        try:
            st = _sb.load_state()
            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
            out["автоправка"] = bool(st.get("автоправка", False))  # КРУГ63
            out["правок_сегодня"] = int((st.get("фикс_сегодня") or {}).get("правки") or 0)  # КРУГ63
            out["последняя_правка"] = str(st.get("последняя_правка") or "")[:200]  # КРУГ63
            out["стоп_время"] = str(st.get("стоп_время") or "")[:19]  # КРУГ62
        except Exception:
            out["стоп"] = False
            out["щадящий_режим"] = True
            out["автоправка"] = False  # КРУГ63
            out["правок_сегодня"] = 0  # КРУГ63
            out["последняя_правка"] = ""  # КРУГ63
            out["стоп_время"] = ""                                    # КРУГ62
        try:
            import glob as _glob
            reps = sorted(_glob.glob(str(Path("data") / "reports" / "selfbuild_*.json")),
                          key=os.path.getmtime)
            if reps:
                with open(reps[-1], "r", encoding="utf-8-sig") as _f:
                    rep = json.load(_f)
                out["отчёт"] = str(rep.get("цель", ""))[:160]
                out["отчёт_время"] = str(rep.get("время", ""))[:19]
        except Exception:
            pass
    except Exception as e:
        out["error"] = "%s: %s" % (type(e).__name__, e)
    return jsonify(out)
'''

# Фаза 4: маршруты кнопок — каждый дописывается только если его нет
МАРШРУТ_СТОП = '''# ---------- КРУГ62/КРУГ65: стоп самостройки — кнопкой, не словом ----------

@app.post("/api/selfbuild/stop")
def api_selfbuild_stop():
    """Кнопка «Стоп самостройки» — та же дверь, что слово круга 57:
    set_stopped(True); ответ — те же честные слова, что у слова."""
    try:
        from core import selfbuild as _sb
        _sb.set_stopped(True)
        try:
            _sb.log_event("стоп-кнопка",
                          detail="кнопка панели (круг 62/65), не слово",
                          result="самостройка стоит")
        except Exception:
            pass
        return jsonify({"ok": True, "стоп": True,
                        "ответ": "Самостройка остановлена. Рабочие дела "
                                 "дома встали — включить: кнопка «Старт "
                                 "самостройки» в панели или слова «старт "
                                 "самостройка»."})
    except Exception as e:
        return jsonify({"ok": False, "стоп": True,
                        "error": "%s: %s" % (type(e).__name__, e)}), 500
'''

МАРШРУТ_СТАРТ = '''# ---------- КРУГ62/КРУГ65: старт самостройки — кнопкой, не словом ----------

@app.post("/api/selfbuild/start")
def api_selfbuild_start():
    """Кнопка «Старт самостройки» — та же дверь, что слово круга 57:
    set_stopped(False); ответ — те же честные слова, что у слова."""
    try:
        from core import selfbuild as _sb
        _sb.set_stopped(False)
        try:
            _sb.log_event("старт-кнопка",
                          detail="кнопка панели (круг 62/65), не слово",
                          result="самостройка работает")
        except Exception:
            pass
        return jsonify({"ok": True, "стоп": False,
                        "ответ": "Самостройка работает: дом снова делает "
                                 "рабочие дела над собой — доклады будут "
                                 "здесь, в чате."})
    except Exception as e:
        return jsonify({"ok": False, "стоп": False,
                        "error": "%s: %s" % (type(e).__name__, e)}), 500
'''

МАРШРУТ_РЕЖИМ = '''# ---------- КРУГ63/КРУГ65: режим автоправки — кнопкой, не словом ----------

@app.post("/api/selfbuild/mode")
def api_selfbuild_mode():
    """Кнопка «Включить автоправку / Щадящий режим» круга 63:
    наблюдение переросло в правки — или вернулось в наблюдение.
    Тело: {"автоправка": true|false}; без тела — честный отказ."""
    try:
        from flask import request as _к65_request
        тело = _к65_request.get_json(silent=True) or {}
        if "автоправка" not in тело:
            return jsonify({"ok": False,
                            "error": "нужно тело: {\\"автоправка\\": true|false}"}), 400
        from core import selfbuild as _sb
        if not hasattr(_sb, "set_mode"):
            return jsonify({"ok": False,
                            "error": "орган режима круга 63 не вживлён — "
                                     "сначала прогони marfa_repair_17.py"}), 500
        авто = _sb.set_mode(bool(тело.get("автоправка")))
        try:
            _sb.log_event("режим-кнопка",
                          goal="автоправка" if авто else "щадящий",
                          detail="кнопка панели (круг 63/65)",
                          result=("наблюдение переросло в правки" if авто
                                  else "правки остановлены — наблюдаю"))
        except Exception:
            pass
        if авто:
            ответ = ("Режим сменён: наблюдение переросло в правки. Дом сам "
                     "лечит больные органы лучшей версией из музея патчей и "
                     "подрезает толстые логи: каждая правка — с музейной "
                     "полкой, проверкой и докладом здесь. Красная зона и "
                     "память дома — по-прежнему только Создателю.")
        else:
            ответ = ("Режим сменён: щадящий — наблюдаю, не правлю. Найденное "
                     "кладу в очередь и досье; правки остановлены.")
        return jsonify({"ok": True, "автоправка": авто, "ответ": ответ})
    except Exception as e:
        return jsonify({"ok": False,
                        "error": "%s: %s" % (type(e).__name__, e)}), 500
'''

# Фаза 5: живой блок страницы — в конец chat.html, если кнопок нет
ЧАТ_БЛОК = '''<!-- КРУГ65: живая панель самостройки и задач. Страница читается с диска
     при каждом заходе — блок оживёт сразу; поздние определения побеждают
     старые showSelfbuild/showTasks, если они были. -->
<style>
/* КРУГ62/КРУГ65: кнопки стоп/старт и режима в боковой панели */
.sp-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; align-items: center; }
.sp-btn { padding: 6px 12px; font-size: 13px; border: 1px solid #30363d; border-radius: 6px; cursor: pointer; background: var(--card, #161b22); color: var(--text, #e6edf3); }
.sp-btn.stop { background: #5a1d1d; border-color: #f85149; color: #ffffff; }
.sp-btn.go { background: #1d3a5a; border-color: #58a6ff; color: #ffffff; }
.sp-btn.mode { background: #2d2a10; border-color: #d29922; color: #ffffff; }
.sp-btn:hover { opacity: .85; }
.sp-note { font-size: 12px; color: #6e7681; }
.sp-err { color: #f85149; font-size: 13px; }
.tcard { border: 1px solid #30363d; border-radius: 8px; padding: 8px 10px; margin: 6px 0; }
.tstat { float: right; font-size: 12px; color: #6e7681; }
</style>
<script>
// КРУГ65: панель «Задачи» и «Самостройка» — живые определения круга 65
if (typeof showToast !== 'function') {
  window.showToast = function(текст, плохо) {
    try { console.log((плохо ? '⚠ ' : '') + текст); } catch (e) {}
  };
}
async function showTasks() {
try {
const d = await fetch('/api/tasks').then(r => r.json());
const list = d['задачи'] || [];
let html = '';
if (d.error) html += '<p class="sp-err">' + esc(d.error) + '</p>';
if (!list.length) html += '<p>Открытых задач нет — дом ничего не строит прямо сейчас.</p>';
list.forEach(z => {
const done = (z['готово'] || []).length, total = (z['шаги'] || []).length;
html += '<div class="tcard"><b>' + esc(z['название'] || '?') + '</b>' +
'<span class="tstat">' + done + ' из ' + total + ' шагов готово</span></div>';
});
openSide('Задачи дома', html);
} catch (e) {
openSide('Задачи дома', '<p class="sp-err">не получилось: ' + esc(e) + '</p>');
}
}
async function showSelfbuild() {
try {
const d = await fetch('/api/selfbuild').then(r => r.json());
let html = '';
if (d.error) html += '<p class="sp-err">' + esc(d.error) + '</p>';
if (!d.жива) html += '<p>Орган самостройки не отвечает (ставили круги 55/57?).</p>';
html += '<p>стоп-слово: <b>' + (d.стоп ? 'включено — стоит' : 'выключено — работает') + '</b>'
+ (d.стоп && d.стоп_время ? ' <span class="sp-note">с ' + esc(String(d.стоп_время).slice(0, 16)) + '</span>' : '') + '</p>';
const k63режим = d.автоправка ? 'автоправка (наблюдает и правит себя сама)'
: (d.щадящий_режим ? 'щадящий (наблюдает, не правит)' : 'полной силы');
html += '<p>режим: <b>' + k63режим + '</b></p>';
if (d.автоправка) html += '<p class="sp-note">правок сегодня: ' + (d.правок_сегодня || 0)
+ (d.последняя_правка ? '<br>последняя правка: ' + esc(d.последняя_правка) : '') + '</p>';
if (d.отчёт) html += '<p class="sp-note">последний цикл: ' + esc(d.отчёт) + '</p>';
html += '<div class="sp-actions"><button class="sp-btn ' + (d.стоп ? 'go' : 'stop')
+ '" onclick="sbPower(' + (d.стоп ? 'false' : 'true') + ')">'
+ (d.стоп ? '▶ Старт самостройки' : '⏹ Стоп самостройки') + '</button>'
+ '<button class="sp-btn mode" onclick="sbMode(' + (d.автоправка ? 'false' : 'true') + ')">'
+ (d.автоправка ? '👁 Щадящий режим (без правок)' : '🔧 Включить автоправку') + '</button>'
+ '<p class="sp-note">кнопки = слова «стоп/старт самостройка» (круг 57); режим — круг 63</p></div>';
openSide('Самостройка', html);
} catch (e) {
openSide('Самостройка', '<p class="sp-err">не получилось: ' + esc(e) + '</p>');
}
}
async function sbPower(stop) {
try {
const r = await fetch(stop ? '/api/selfbuild/stop' : '/api/selfbuild/start', {method: 'POST'});
if (r.status === 404) {
showToast('Кнопка приехала, панель ещё старая: перезапусти дом — круг 65 умеет сам: python marfa_repair_19.py', true);
return;
}
const d = await r.json();
if (d.ответ) showToast(d.ответ);
else if (d.error) showToast(d.error, true);
showSelfbuild();
} catch (e) {
showToast('не получилось: ' + e, true);
}
}
async function sbMode(авто) {
try {
const r = await fetch('/api/selfbuild/mode', {method: 'POST',
headers: {'Content-Type': 'application/json'},
body: JSON.stringify({'автоправка': авто})});
if (r.status === 404) {
showToast('Кнопка режима приехала, панель ещё старая: перезапусти дом — круг 65 умеет сам: python marfa_repair_19.py', true);
return;
}
const d = await r.json();
if (d.ответ) showToast(d.ответ);
else if (d.error) showToast(d.error, true);
showSelfbuild();
} catch (e) {
showToast('не получилось: ' + e, true);
}
}
</script>
<!-- КРУГ65: конец живой панели -->
'''

# Фаза 7: ЗОЛОТОЙ ЯКОРЬ — tests/test_alive_k65.py
ТЕСТ_КРУГА = '''# -*- coding: utf-8 -*-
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
    assert callable(getattr(tasks, "_прочитать", None)), \\
        "имя хвоста 59 всё ещё мёртво — противоядие круга 65 не стоит"
    данные = tasks._прочитать()
    assert isinstance(данные, dict) and isinstance(данные.get("задачи"), list), \\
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
    assert callable(getattr(tasks, "открытые", None)), \\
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
    for ключ in ("function sbPower", "onclick=\\"sbPower(",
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
    фейк = ("\\r\\n  TCP    127.0.0.1:5001    0.0.0.0:0    LISTENING    4712\\r\\n"
            "  TCP    127.0.0.1:5001    127.0.0.1:51111  ESTABLISHED  4712\\r\\n"
            "  TCP    127.0.0.1:8082    0.0.0.0:0    LISTENING    9001\\r\\n")
    пиды = м._пиды_из_netstat(фейк, 5001)
    assert пиды == [4712], пиды


def test_парсер_цифр_служб():
    м = _ремонт()
    if м is None:
        return
    фейк = ("ProcessId\\r\\n"
            "4712\\r\\n"
            "5100\\r\\n")
    пиды = м._пиды_из_цифр(фейк)
    assert пиды == [4712, 5100], пиды
    assert м._пиды_из_цифр("") == []


def test_парсер_wmic_полного():
    м = _ремонт()
    if м is None:
        return
    фейк = ("CommandLine"
            "                                              ProcessId\\r\\n"
            "venv\\\\Scripts\\\\python.exe -m core.drive --service     4712\\r\\n"
            "venv\\\\Scripts\\\\python.exe -m flask --app web.app      5100\\r\\n"
            "\\r\\n")
    пиды = м._пиды_из_wmic_полного(фейк, "core.drive")
    assert пиды == [4712], пиды
    assert м._пиды_из_wmic_полного(фейк, "web.app") == [5100], пиды
'''

# Фаза 6: ПРОВЕРКА ПАНЕЛИ тест-клиентом (в питоне дома, не в памяти ремонта)
ПРОВЕРКА_ПАНЕЛИ = '''
import json, sys
sys.path.insert(0, ".")
from web.app import app
c = app.test_client()
r = c.get("/api/tasks")
assert r.status_code == 200, r.status_code
d = r.get_json()
assert "error" not in d, d
s = c.get("/api/selfbuild").get_json()
assert s.get("жива") is True, s
assert s.get("автоправка") is True, s
правила = str(app.url_map)
for правило in ("/api/selfbuild/stop", "/api/selfbuild/start",
                "/api/selfbuild/mode"):
    assert правило in правила, "нет маршрута: " + правило
d2 = c.post("/api/selfbuild/stop").get_json()
assert d2.get("ok") is True and d2.get("стоп") is True, d2
d3 = c.post("/api/selfbuild/start").get_json()
assert d3.get("ok") is True and d3.get("стоп") is False, d3
d4 = c.post("/api/selfbuild/mode",
            data=json.dumps({"автоправка": True}),
            content_type="application/json").get_json()
assert d4.get("ok") is True and d4.get("автоправка") is True, d4
from core import tasks
assert callable(getattr(tasks, "_прочитать", None))
assert isinstance(tasks._прочитать().get("задачи"), list)
html = c.get("/chat").get_data(as_text=True)
for ключ in ("function sbPower", "Стоп самостройки",
             "Включить автоправку", "sbMode"):
    assert ключ in html, "страница без: " + ключ
print("ПАНЕЛЬ ЖИВАЯ: задачи чистые, автоправка включена, кнопки на месте")
'''

# ---------------------------------------------------------------------------
# ХИРУРГИЯ: границы функций по ast, замена целиком, честные вставки
# ---------------------------------------------------------------------------

def _границы_функции(путь, имя):
    """(первая строка с декоратором, последняя строка) — 1-based;
    (None, None) — функции нет. Читаю ast, не строки: границу знает
    сам Python, вслепую не режу."""
    try:
        дерево = ast.parse(путь.read_bytes())
    except SyntaxError:
        return None, None
    for узел in дерево.body:
        if isinstance(узел, ast.FunctionDef) and узел.name == имя:
            начало = узел.lineno
            if узел.decorator_list:
                начало = min(д.lineno for д in узел.decorator_list)
            конец = getattr(узел, "end_lineno", узел.lineno)
            return начало, конец
    return None, None


def _заменить_функцию(отн, имя, новый_код, метка):
    """Функция меняется ЦЕЛИКОМ — какой бы ни была её тело до круга:
    якоря прошлых швов могли не совпасть с живым файлом, круг 65
    больше не зависит от чужих строк. Идемпотентно: метка уже в
    теле функции — не трогаю."""
    путь = DOM / отн
    текст = путь.read_text(encoding="utf-8-sig")
    начало, конец = _границы_функции(путь, имя)
    if начало is None:
        новый_текст = _вставить_перед_главным(текст, новый_код)
        путь.write_text(новый_текст, encoding="utf-8")
        return "дописана (в живом файле её не было)"
    кусок = "\n".join(текст.splitlines()[начало - 1:конец])
    if метка in кусок:
        return None
    строки = текст.splitlines()
    новый_текст = ("\n".join(строки[:начало - 1]) + "\n"
                   + новый_код.rstrip("\n") + "\n\n"
                   + "\n".join(строки[конец:]))
    путь.write_text(новый_текст, encoding="utf-8")
    return "заменена целиком"


def _вставить_перед_главным(текст, вставка):
    """Маршруты — до пуска app.run, не после него."""
    линии = текст.splitlines()
    for i, л in enumerate(линии):
        if л.startswith("if __name__"):
            return ("\n".join(линии[:i]).rstrip("\n") + "\n\n\n"
                    + вставка.rstrip("\n") + "\n\n\n"
                    + "\n".join(линии[i:]))
    return текст.rstrip("\n") + "\n\n\n" + вставка.rstrip("\n") + "\n"


def _музей_имя(отн):
    """core/tasks.py -> core__tasks.py (закон имён Ф75-2)."""
    return отн.replace("/", "__").replace("\\", "__")


# ---------------------------------------------------------------------------
# ФАЗЫ КРУГА
# ---------------------------------------------------------------------------

def фаза_база():
    log("-- Фаза 0: база жива")
    было = len(RED)
    for отн in ("core/tasks.py", "web/app.py", "web/templates/chat.html"):
        if not (DOM / отн).exists():
            bad("нет файла: " + отн + " — круг работает в живом доме, "
                "запусти из его корня (C:\\Marfa)")
            return False
    for отн in ("core/tasks.py", "web/app.py"):
        try:
            ast.parse((DOM / отн).read_bytes())
            ok("синтаксис жив: " + отн)
        except SyntaxError as e:
            bad("синтаксис болен: %s — %s" % (отн, e))
    return len(RED) == было


def фаза_музей():
    log("-- Фаза 1: музей Ф75-2 — бэкап «до_операции» каждого файла")
    было = len(RED)
    корень = DOM / "data" / "patches"
    номера = []
    if корень.exists():
        for п in корень.iterdir():
            if п.is_dir() and п.name.isdigit():
                номера.append(int(п.name))
    полка = корень / ("%04d" % ((max(номера) + 1) if номера else 1))
    полка.mkdir(parents=True, exist_ok=True)
    отметка = datetime.now().strftime("%Y%m%d_%H%M%S")
    файлы = ["core/tasks.py", "web/app.py",
             "web/templates/chat.html", "data/selfbuild_state.json"]
    for отн in файлы:
        источник = DOM / отн
        if not источник.exists():
            continue
        цель = полка / (_музей_имя(отн) + ".до_операции_" + отметка)
        цель.write_bytes(источник.read_bytes())
        ok("бэкап: " + отн)
    манифест = {"круг": 65,
                "кто": "marfa_repair_19 (круг 65 «ОЖИВЛЕНИЕ»)",
                "время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "файлы": [{"путь": отн} for отн in файлы]}
    (полка / "manifest.json").write_text(
        json.dumps(манифест, ensure_ascii=False, indent=1),
        encoding="utf-8")
    ok("манифест брони: " + str(полка.relative_to(DOM)))
    return len(RED) == было


def фаза_противоядие():
    log("-- Фаза 2: ПРОТИВОЯДИЕ + РОДНЫЕ ОРГАНЫ — движок задач оживает целиком")
    было = len(RED)
    путь = DOM / "core" / "tasks.py"
    текст = путь.read_text(encoding="utf-8-sig")
    # отравленность: мёртвое имя ЗОВУТ, но не определяют (хвост круга 59)
    отравлен = ("_прочитать(" in текст) and ("def _прочитать" not in текст)
    if "КРУГ65: ПРОТИВОЯДИЕ" in текст:
        ok("противоядие уже стоит — не трогаю")
    else:
        путь.write_text(текст.rstrip("\n") + "\n\n\n"
                        + ПРОТИВОЯДИЕ.strip("\n") + "\n",
                        encoding="utf-8")
        ok("вживлено: _прочитать/_записать/_ФАЙЛ ожили в движке задач")
        текст = путь.read_text(encoding="utf-8-sig")
    if "КРУГ65: РОДНЫЕ ОРГАНЫ" in текст:
        ok("родные органы круга 60 уже стоят — не трогаю")
    elif отравлен:
        путь.write_text(
            текст.rstrip("\n") + "\n\n"
            + "# >>> КРУГ65: РОДНЫЕ ОРГАНЫ КРУГА 60 — поверх "
              "отравленного хвоста 59 >>>\n"
              "# Хвост круга 59 говорил на языке песочницы и падал на "
              "мёртвом имени; круг 65 возвращает\n"
              "# органы круга 60 дословно из здорового движка "
              "(поздние определения побеждают).\n"
            + ОРГАНЫ_КРУГА60.strip("\n") + "\n",
            encoding="utf-8")
        ok("родные органы круга 60 восстановлены: шаг/повтор/отмена/"
           "просьбы снова говорят с родным движком")
    else:
        ok("движок здоров — органы круга 60 не трогаю")
    return len(RED) == было


def фаза_панель_задач():
    log("-- Фаза 3: панель задач — api_tasks целиком, без мёртвой ветки")
    было = len(RED)
    итог = _заменить_функцию("web/app.py", "api_tasks",
                             API_TASKS_НОВЫЙ, "КРУГ65")
    if итог is None:
        ok("api_tasks круга 65 уже стоит — не трогаю")
    else:
        ok("api_tasks " + итог)
    return len(RED) == было


def фаза_панель_самостройки():
    log("-- Фаза 4: панель самостройки — автоправка/правки/время стопа")
    было = len(RED)
    итог = _заменить_функцию("web/app.py", "api_selfbuild",
                             API_SELFBUILD_НОВЫЙ, "КРУГ65")
    if итог is None:
        ok("api_selfbuild круга 65 уже стоит — не трогаю")
    else:
        ok("api_selfbuild " + итог)
    return len(RED) == было


def фаза_маршруты():
    log("-- Фаза 5: кнопки — маршруты стоп/старт/режим, если их нет")
    было = len(RED)
    путь = DOM / "web" / "app.py"
    текст = путь.read_text(encoding="utf-8-sig")
    for правило, код, имя in (
            ('"/api/selfbuild/stop"', МАРШРУТ_СТОП, "стоп"),
            ('"/api/selfbuild/start"', МАРШРУТ_СТАРТ, "старт"),
            ('"/api/selfbuild/mode"', МАРШРУТ_РЕЖИМ, "режим")):
        if правило in текст:
            ok("маршрут %s уже стоит — не трогаю" % имя)
            continue
        текст = _вставить_перед_главным(текст, код)
        путь.write_text(текст, encoding="utf-8")
        ok("дописан маршрут кнопки: %s" % имя)
        # перечитываю: следующие маршруты ищу в обновлённом тексте
        текст = путь.read_text(encoding="utf-8-sig")
    return len(RED) == было


def фаза_страница():
    log("-- Фаза 6: страница чата — кнопки оживают сразу (диск, не память)")
    было = len(RED)
    путь = DOM / "web" / "templates" / "chat.html"
    текст = путь.read_text(encoding="utf-8-sig")
    if "function sbPower" in текст:
        ok("кнопки уже в странице — не трогаю")
        return len(RED) == было
    вставка = ЧАТ_БЛОК.strip("\n")
    если_тела = "</body>"
    если_тела_есть = если_тела in текст
    if если_тела_есть:
        текст = текст.replace(если_тела, вставка + "\n" + если_тела, 1)
    else:
        текст = текст.rstrip("\n") + "\n\n" + вставка + "\n"
    путь.write_text(текст, encoding="utf-8")
    ok("живой блок панели вживлён (%s)" %
       ("перед </body>" if если_тела_есть else "в конец страницы"))
    return len(RED) == было


def фаза_режим():
    log("-- Фаза 7: режим — резолюция Создателя: автоправка")
    было = len(RED)
    п = DOM / "data" / "selfbuild_state.json"
    st = {}
    try:
        st = json.loads(п.read_text(encoding="utf-8-sig"))
    except Exception:
        st = {}
    if not isinstance(st, dict):
        st = {}
    if st.get("автоправка") is True:
        ok("автоправка уже включена — резолюция Создателя стоит")
        return len(RED) == было
    st["автоправка"] = True
    st["режим_время"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    п.write_text(json.dumps(st, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    ok("автоправка включена: наблюдение переросло в правки "
       "(выключить — кнопка «Щадящий режим» в панели)")
    return len(RED) == было


def фаза_круг64():
    log("-- Фаза 8: лекарства круга 64 («Доделай ответ») — на диске?")
    было = len(RED)
    б = DOM / "core" / "brain.py"
    if б.exists() and "КРУГ64" in б.read_text(encoding="utf-8-sig"):
        ok("лекарства круга 64 на диске — оживут с этим же перезапуском "
           "(спасатель обрыва, документ целиком, честная история)")
    else:
        log("    .. круг 64 в core/brain.py не нашёлся: если «пишет минуту "
            "и прекращает» вернётся — прогони marfa_repair_18.py")
    return len(RED) == было


def фаза_синтаксис():
    log("-- Фаза 9: синтаксис и органы после операции")
    было = len(RED)
    for отн in ("core/tasks.py", "web/app.py"):
        try:
            ast.parse((DOM / отн).read_bytes())
            ok("синтаксис жив: " + отн)
        except SyntaxError as e:
            bad("синтаксис болен: %s — %s" % (отн, e))
    код, вых = run([PY, "-c",
                    "import sys; sys.path.insert(0, '.'); "
                    "from core import tasks; "
                    "assert callable(getattr(tasks, '_прочитать', None)); "
                    "assert callable(getattr(tasks, 'открытые', None)); "
                    "assert callable(getattr(tasks, '_записать', None)); "
                    "print('противоядие живо')"])
    if код == 0 and "живо" in вых:
        ok("импорт контура: противоядие живо (имена хвоста 59 отвечают)")
    else:
        bad("импорт противоядия упал: " + tail(вых))
    страница = (DOM / "web" / "templates" / "chat.html") \
        .read_text(encoding="utf-8-sig")
    if "function sbPower" in страница:
        ok("страница: кнопки на месте")
    else:
        bad("страница без кнопок — блок круга 65 не вживился")
    return len(RED) == было


def фаза_проверка():
    log("-- Фаза 10: панель по-настоящему — тест-клиентом в питоне дома")
    было = len(RED)
    код, вых = run([_домашний_python(), "-c", ПРОВЕРКА_ПАНЕЛИ], timeout=180)
    if код == 0 and "ПАНЕЛЬ ЖИВАЯ" in вых:
        ok("ПАНЕЛЬ ЖИВАЯ: задачи чистые, автоправка включена, "
           "кнопки отвечают (стоп -> старт -> режим — на живом тесте)")
    else:
        bad("проверка панели упала: " + tail(вых, 6))
    return len(RED) == было


def фаза_якорь():
    log("-- Фаза 11: золотой якорь круга — tests/test_alive_k65.py")
    было = len(RED)
    якорь = DOM / "tests" / "test_alive_k65.py"
    якорь.parent.mkdir(parents=True, exist_ok=True)
    якорь.write_text(ТЕСТ_КРУГА.strip("\n") + "\n", encoding="utf-8")
    ok("якорь записан: tests/test_alive_k65.py")
    return len(RED) == было


def фаза_батарея():
    log("-- Фаза 12: батарея якорей кругов 62-65")
    было = len(RED)
    тесты = ["tests/test_alive_k65.py",
             "tests/test_sb_button_k62.py",
             "tests/test_auto_fix_k63.py",
             "tests/test_selfbuild.py",
             "tests/test_selfbuild_tick.py",
             "tests/test_k59_work.py",
             "tests/test_dodelai_otvet_k64.py",
             "tests/test_dialogue_ext.py"]
    существ = [т for т in тесты if (DOM / т).exists()]
    if not существ:
        bad("тесты круга не найдены")
        return False
    код, вых = run([_домашний_python(), "-m", "pytest"] + существ
                   + ["-q", "--no-header"], timeout=900)
    if "No module named pytest" in вых and _домашний_python() != PY:
        log("    pytest нет в venv дома — пробую системным питоном")
        код, вых = run([PY, "-m", "pytest"] + существ
                       + ["-q", "--no-header"], timeout=900)
    if "No module named pytest" in вых:
        log("    pytest не установлен — прогон пропущен "
            "(якоря проверены тест-клиентом круга)")
        return True
    последняя = tail(вых, 2)
    if код == 0:
        ok("батарея зелёная: " + последняя)
        return True
    bad("батарея красная: " + последняя)
    return False


# ---------------------------------------------------------------------------
# ПЕРЕЗАПУСК — сердце круга 65 (закон v1.12 исполняется руками круга)
# ---------------------------------------------------------------------------

def _пиды_из_netstat(текст, порт):
    """Пиды СЛУШАТЕЛЕЙ порта — разбор выхлопа netstat -ano.
    Чистая функция: тесты круга кормят её фейками."""
    пиды = []
    ищу = ":%d" % порт
    for линия in str(текст or "").splitlines():
        ч = линия.split()
        if len(ч) >= 5 and ч[3].upper() == "LISTENING" \
                and ч[1].endswith(ищу):
            try:
                пид = int(ч[4])
            except ValueError:
                continue
            if пид > 0 and пид not in пиды:
                пиды.append(пид)
    return пиды


def _пиды_из_цифр(текст):
    """Пиды из выхлопа PowerShell (цифра в строке)."""
    пиды = []
    for линия in str(текст or "").splitlines():
        ч = линия.strip()
        if ч.isdigit() and int(ч) > 0 and int(ч) not in пиды:
            пиды.append(int(ч))
    return пиды


def _пиды_из_wmic_полного(текст, маркер):
    """Пиды из полного выхлопа wmic (commandline,processid): строка с
    маркером -> последний столбик-цифра."""
    пиды = []
    for линия in str(текст or "").splitlines():
        if маркер not in линия:
            continue
        части = линия.split()
        if not части:
            continue
        последний = части[-1]
        if последний.isdigit():
            п = int(последний)
            if п > 0 and п not in пиды:
                пиды.append(п)
    return пиды


def _панель_пиды(порт):
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=30)
        return _пиды_из_netstat((r.stdout or "") + (r.stderr or ""), порт)
    except Exception:
        return []


def _слуги_пиды(маркер):
    """Пиды процессов по маркеру командной строки. Сперва PowerShell,
    потом wmic; оба молчат — пусто: вслепую не убиваю."""
    пс = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%%'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "Select-Object -ExpandProperty ProcessId" % маркер)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", пс],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=45)
        пиды = _пиды_из_цифр((r.stdout or "") + (r.stderr or ""))
        if пиды:
            return пиды
    except Exception:
        pass
    try:
        r = subprocess.run(
            ["wmic", "process", "where", "name like 'python%%'",
             "get", "commandline,processid"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=45)
        return _пиды_из_wmic_полного((r.stdout or "") + (r.stderr or ""),
                                     маркер)
    except Exception:
        return []


def _поднять(команда):
    """Слуга — в своей консоли: дом живёт своей жизнью (закон старта)."""
    try:
        subprocess.Popen(команда, shell=True, cwd=str(DOM),
                         creationflags=getattr(
                             subprocess, "CREATE_NEW_CONSOLE", 0))
        return True
    except Exception as e:
        bad("не смог поднять (%s): %s" % (команда, e))
        return False


def _ждать_http(урл, секунд=90.0, poll=3.0):
    край = time.time() + секунд
    while time.time() < край:
        try:
            with _к65_урл.urlopen(урл, timeout=3) as о:
                if о.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(poll)
    return False


def _гет_json(урл):
    try:
        with _к65_урл.urlopen(урл, timeout=5) as о:
            return json.loads(о.read().decode("utf-8")), None
    except Exception as e:
        return None, str(e)


def _drive_сердце_живое():
    """Сердце стремления: data/drive_status.json свежее 180 с."""
    try:
        rec = json.loads((DOM / "data" / "drive_status.json")
                         .read_text(encoding="utf-8-sig"))
        тс = datetime.fromisoformat(rec["ts"])
        return (datetime.now() - тс).total_seconds() <= 180
    except Exception:
        return False


def фаза_перезапуск(без_перезапуска=False):
    log("-- Фаза 13: ПЕРЕЗАПУСК — сердце круга 65 (закон v1.12)")
    было = len(RED)
    if без_перезапуска:
        log("    Создатель запретил (--не-перезапускать) — obey; правки "
            "на диске оживут при ближайшем старте дома "
            "(Стоп_Марфа -> Старт_Марфа)")
        return True
    if not sys.platform.startswith("win"):
        log("    перезапуск — право Windows-дома; здесь (репетиция на "
            "Linux) панель уже проверена тест-клиентом — честный пропуск")
        return True

    # команды слуг — из конфига старта: какими дом и живёт
    cfg = {}
    try:
        cfg = json.loads((DOM / "start_marfa.json")
                         .read_text(encoding="utf-8-sig"))
    except Exception:
        cfg = {}
    панель_команда = str(cfg.get("panel_cmd") or "").strip() or (
        "venv\\Scripts\\python.exe -m flask --app web.app run "
        "--host 127.0.0.1 --port 5001")
    drive_команда = str(cfg.get("drive_cmd") or "").strip() or (
        "venv\\Scripts\\python.exe -m core.drive --service")

    # порт панели — из органа конфига, не из моей памяти
    порт = 5001
    код, вых = run([PY, "-c",
                    "import sys; sys.path.insert(0, '.'); "
                    "from core import config; "
                    "print(getattr(config, 'PORT_WEB', 5001))"])
    if код == 0 and вых.strip().splitlines()[-1].isdigit():
        порт = int(вых.strip().splitlines()[-1])

    панель_пиды = _панель_пиды(порт)
    drive_пиды = _слуги_пиды("core.drive")
    log("    зомби-панель на порту %d: %s"
        % (порт, (панель_пиды or "не жива")))
    log("    зомби-стремление (core.drive --service): %s"
        % (drive_пиды or "не найдено"))

    убил_панель = False
    for пид in панель_пиды:
        log("    останавливаю панель: PID %d — процесс старше лекарств "
            "кругов 62-65, в его памяти живёт ошибка хвоста 59" % пид)
        к, в = run(["taskkill", "/F", "/T", "/PID", str(пид)], timeout=60)
        if к == 0:
            убил_панель = True
            ok("панель остановлена: PID %d" % пид)
        else:
            bad("не смог остановить PID %d: %s" % (пид, tail(в)))
    убил_drive = False
    for пид in drive_пиды:
        log("    останавливаю стремление: PID %d — в нём жили циклы "
            "самостройки, мёртвые с круга 59" % пид)
        к, в = run(["taskkill", "/F", "/T", "/PID", str(пид)], timeout=60)
        if к == 0:
            убил_drive = True
            ok("стремление остановлено: PID %d" % пид)
        else:
            bad("не смог остановить PID %d: %s" % (пид, tail(в)))
    if not drive_пиды and _drive_сердце_живое():
        log("    стремление не нашлось по командной строке, но сердце "
            "свежее — не трогаю (вслепую не убиваю)")

    if убил_панель or not панель_пиды:
        log("    поднимаю панель заново (своя консоль): " + панель_команда)
        _поднять(панель_команда)
    if убил_drive or (not drive_пиды and not _drive_сердце_живое()):
        log("    поднимаю стремление заново (своя консоль): "
            + drive_команда)
        _поднять(drive_команда)

    log("    жду панель на порту %d (до 90 с)..." % порт)
    панель_жива = _ждать_http("http://127.0.0.1:%d/api/status" % порт)
    if панель_жива:
        ok("панель ожила: /api/status отвечает 200")
    else:
        bad("панель не ожила за 90 с — посмотри её консоль; правки на "
            "диске и оживут при ручном старте (Старт_Марфа)")

    # мозг — не трогаю, но честно докладываю
    мозг_урл = "http://127.0.0.1:8082/health"
    код2, вых2 = run([PY, "-c",
                      "import sys; sys.path.insert(0, '.'); "
                      "from core import config; "
                      "print(getattr(config, 'BRAIN_URL', "
                      "'http://127.0.0.1:8082'))"])
    if код2 == 0 and вых2.strip().splitlines()[-1].startswith("http"):
        мозг_урл = вых2.strip().splitlines()[-1].rstrip("/") + "/health"
    try:
        with _к65_урл.urlopen(мозг_урл, timeout=3) as о:
            жив_мозг = (о.status == 200)
    except Exception:
        жив_мозг = False
    if жив_мозг:
        log("    мозг: жив — не трогаю (круги 62-65 его не правили)")
    else:
        log("    .. мозг не отвечает (%s): панель поднимется, но для "
            "ответов Марфы запусти дом целиком (Старт_Марфа)" % мозг_урл)

    if панель_жива:
        данные, ошибка = _гет_json(
            "http://127.0.0.1:%d/api/tasks" % порт)
        if ошибка is None and "error" not in (данные or {}):
            ok("HTTP-вердикт: «Задачи дома» без ошибки — ошибка хвоста "
               "59 умерла вместе с зомби-процессом")
        else:
            bad("HTTP-вердикт: задачи всё ещё с ошибкой: %s"
                % ((данные or {}).get("error") or ошибка))
        состояние, ошибка2 = _гет_json(
            "http://127.0.0.1:%d/api/selfbuild" % порт)
        if ошибка2 is None and (состояние or {}).get("автоправка") is True:
            ok("HTTP-вердикт: режим — автоправка (наблюдает и правит "
               "себя сама)")
        else:
            bad("HTTP-вердикт: автоправка не видна: %s"
                % (str((состояние or {}).get("автоправка")) or ошибка2))
    return len(RED) == было


def фаза_урок():
    log("-- Фаза 14: урок круга")
    было = len(RED)
    п = DOM / "journal" / "lessons.json"
    записи = []
    try:
        записи = json.loads(п.read_text(encoding="utf-8-sig"))
    except Exception:
        записи = []
    if not isinstance(записи, list):
        записи = []
    записи.append({
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "круг": "круг-65",
        "урок": "круг65-оживление: правки не оживают, пока процесс стар "
                "(закон v1.12) — круг 65 сам останавливает и поднимает "
                "панель и стремление; мёртвым именам хвоста 59 дан "
                "живой тело-переводчик; панель говорит только с родным "
                "движком"})
    try:
        п.parent.mkdir(parents=True, exist_ok=True)
        п.write_text(json.dumps(записи, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        ok("урок записан в journal/lessons.json")
    except Exception as e:
        bad("урок не записался: %s" % e)
    return len(RED) == было


def фаза_откат():
    log("-- Откат круга 65 (музей Ф75-2)")
    корень = DOM / "data" / "patches"
    мои = []
    if корень.exists():
        for п in sorted(корень.iterdir()):
            м = п / "manifest.json"
            if not м.exists():
                continue
            try:
                данные = json.loads(м.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            if not isinstance(данные, dict):
                continue
            if данные.get("круг") == 65 \
                    and "marfa_repair_19" in str(данные.get("кто", "")):
                мои.append((п, данные))
    if not мои:
        bad("полка круга 65 в музее не найдена — откатывать нечем")
        return
    полка, манифест = мои[-1]
    for файл in манифест.get("файлы", []):
        отн = файл.get("путь")
        if not отн:
            continue
        копии = sorted(полка.glob(_музей_имя(отн) + ".до_операции_*"))
        if not копии:
            bad("музейная копия не найдена: " + отн)
            continue
        цель = DOM / отн
        цель.parent.mkdir(parents=True, exist_ok=True)
        цель.write_bytes(копии[-1].read_bytes())
        ok("вернул: " + отн)
    тест = DOM / "tests" / "test_alive_k65.py"
    if тест.exists():
        тест.unlink()
        ok("снял якорь: tests/test_alive_k65.py")
    ok("круг 65 откачен (полка %s). Автоправку не выключаю — воля "
       "Создателя (кнопка «Щадящий режим» в панели); перезапуск: "
       "Стоп_Марфа -> Старт_Марфа" % полка.name)
    ещё = [п for п, _ in мои[:-1]]
    if ещё:
        ok("круг 65 прогонялся %d раз: полный возврат к кругу 64 — ещё "
           "раз --rollback-65 (осталась полка %s)"
           % (len(мои), ещё[-1][0].name))


# ---------------------------------------------------------------------------
# ГЛАВНЫЙ ХОД
# ---------------------------------------------------------------------------

def main():
    аргументы = sys.argv[1:]
    откат = "--rollback-65" in аргументы
    без_перезапуска = ("--не-перезапускать" in аргументы
                       or "--без-перезапуска" in аргументы)
    log("МАРФА — ремонт круг 65 «ОЖИВЛЕНИЕ» (24.12.2026)")
    log("дом: " + str(DOM))
    log("python: " + PY)
    log("лог: " + str(LOG.relative_to(DOM)))
    log("фазы: база -> музей -> противоядие -> панель -> кнопки -> "
        "страница -> режим -> проверка -> батарея -> ПЕРЕЗАПУСК -> урок")
    log("")
    if откат:
        фаза_откат()
        return
    итоги = []
    итоги.append(("база", фаза_база()))
    if not итоги[-1][1]:
        log("")
        log("-- ИТОГ круга 65: база больна — операция не разрешена, "
            "вслепую не режу")
        return
    итоги.append(("музей", фаза_музей()))
    итоги.append(("противоядие", фаза_противоядие()))
    итоги.append(("панель задач", фаза_панель_задач()))
    итоги.append(("панель самостройки", фаза_панель_самостройки()))
    итоги.append(("маршруты кнопок", фаза_маршруты()))
    итоги.append(("страница", фаза_страница()))
    итоги.append(("режим", фаза_режим()))
    итоги.append(("круг 64", фаза_круг64()))
    итоги.append(("синтаксис", фаза_синтаксис()))
    итоги.append(("проверка панели", фаза_проверка()))
    итоги.append(("якорь", фаза_якорь()))
    итоги.append(("батарея", фаза_батарея()))
    итоги.append(("перезапуск", фаза_перезапуск(без_перезапуска)))
    итоги.append(("урок", фаза_урок()))
    log("")
    log("-- ИТОГ круга 65:")
    log("    зелёных строк: %d, красных: %d" % (len(GREEN), len(RED)))
    for имя, ок_ли in итоги:
        log("    %-22s %s" % (имя, "зелёная" if ок_ли else "КРАСНАЯ"))
    log("    панель должна показать:")
    log("      стоп-слово: выключено — работает")
    log("      режим: автоправка (наблюдает и правит себя сама)")
    log("      кнопки «⏹ Стоп самостройки» и «🔧 Включить автоправку» —")
    log("      живые (та же дверь, что слова круга 57)")
    log("      «Задачи дома» — без ошибки хвоста 59; открытых задач может")
    log("      не быть — это честно: задачи рождаются в диалоге")
    log("      «последний цикл» оживёт с первым новым циклом самостройки")
    if RED:
        log("    красное — не молчу: пришли logs/k65_repair_*.log")


if __name__ == "__main__":
    main()
