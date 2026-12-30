# -*- coding: utf-8 -*-
"""МАРФА — движок самостройки (ТЗ «САМОСТРОЙКА МАРФЫ», круг 55).

Право инициативы — по правилам ТЗ:
  зоны (зелёная/жёлтая/красная), мягкое вето, лимиты (1 самостройка
  за 2 часа, не больше 3 в день), тихий час 01:30-07:00, стоп-слово,
  лог — истина (logs/selfbuild.jsonl), отчёт — артефакт (data/reports/),
  урок обязателен (journal/lessons.json), карта слабых мест
  (data/weak_spots.json), дневник (data/diary/).

Сам движок живёт в зелёной зоне: только новые файлы, data/, journal/,
logs/. Живые модули дома не трогает. Контур цикла (наблюдение ->
гипотеза -> план -> песочница -> тест -> внедрение -> урок -> отчёт)
приедит сверху, кругом 56, и будет опираться на эти функции и на
core/tasks.py (цели, шаги, артефакты — уже умеет).

Константы здесь, а не в core/config.py: config.py — красная зона
по самому ТЗ; перенос — только после резолюции Создателя.
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent

# ---- зоны доступа (ТЗ, п.3.2) ----
GREEN_ZONE = ("data", "journal", "core/customtools", "scripts")
YELLOW_ZONE = ("core", "web", "sensors", "evolution")
RED_FILES = ("safety/guard.py", "core/creator_gate.py", "core/identity.py",
             "core/config.py", "core/repeat_guard.py")
RED_DIRS = ("safety",)
INSTALL_MARKS = ("install", "setup", "установ")

# ---- лимиты (ТЗ, п.3.3) ----
COOLDOWN_HOURS = 2
MAX_PER_DAY = 3
QUIET_FROM_MIN = 1 * 60 + 30      # 01:30
QUIET_TO_MIN = 7 * 60             # 07:00


# ---- пути ----
def _data(data_dir=None):
    return Path(data_dir) if data_dir else HOME / "data"


def _logs(logs_dir=None):
    return Path(logs_dir) if logs_dir else HOME / "logs"


def _journal(data_dir=None):
    base = _data(data_dir)
    return base.parent / "journal" / "lessons.json"


# ---- зоны ----
def _rel(path):
    s = str(path).replace("\\", "/")
    home = str(HOME).replace("\\", "/")
    ls, lh = s.lower(), (home + "/").lower()
    if ls.startswith(lh):
        s = s[len(home) + 1:]
    return s.strip("/").lower()


def zone_of(path):
    """Зона файла: зелёная/жёлтая/красная. Сомнение — красная (ТЗ, п.3.2)."""
    rel = _rel(path)
    if not rel:
        return "красная"
    for red in RED_FILES:
        if rel == red:
            return "красная"
    head = rel.split("/", 1)[0]
    if head in RED_DIRS:
        return "красная"
    if head == "scripts" and any(m in rel for m in INSTALL_MARKS):
        return "красная"
    for g in GREEN_ZONE:
        if rel == g or rel.startswith(g + "/"):
            return "зелёная"
    for y in YELLOW_ZONE:
        if rel == y or rel.startswith(y + "/"):
            return "жёлтая"
    return "красная"


def veto(path):
    """Мягкое вето: (спросить_Создателя, причина). ТЗ, п.3.4."""
    z = zone_of(path)
    if z == "красная":
        return True, "красная зона: " + _rel(path) + " — только с резолюцией Создателя"
    return False, ""


# ---- тихий час ----
def quiet_now(now=None):
    now = now or datetime.now()
    t = now.hour * 60 + now.minute
    return QUIET_FROM_MIN <= t < QUIET_TO_MIN


# ---- состояние и лимиты ----
def _state_path(data_dir=None):
    return _data(data_dir) / "selfbuild_state.json"


def load_state(data_dir=None):
    p = _state_path(data_dir)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def save_state(state, data_dir=None):
    p = _state_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def can_start(now=None, critical=False, data_dir=None):
    """(можно, причина_отказа). ТЗ, п.3.3: стоп-слово, тихий час, лимиты."""
    now = now or datetime.now()
    st = load_state(data_dir)
    if st.get("стоп"):
        return False, "стоп-слово: самостройка выключена («старт самостройка» — включить)"
    if quiet_now(now) and not critical:
        return False, "тихий час (01:30-07:00): только критичное"
    day = now.strftime("%Y-%m-%d")
    today = st.get("сегодня") or {}
    if today.get("дата") == day and (today.get("запуски") or 0) >= MAX_PER_DAY:
        return False, "лимит: уже " + str(MAX_PER_DAY) + " самостройки сегодня"
    last = st.get("последний_старт")
    if last:
        try:
            last_dt = datetime.strptime(last, "%Y-%m-%d %H:%M:%S")
            gone = (now - last_dt).total_seconds() / 3600.0
            if gone < COOLDOWN_HOURS:
                return False, ("перерыв: прошло " + ("%.1f" % gone) + " ч из "
                               + str(COOLDOWN_HOURS) + " с прошлой самостройки")
        except ValueError:
            pass
    return True, ""


def register_start(goal, now=None, data_dir=None):
    now = now or datetime.now()
    st = load_state(data_dir)
    day = now.strftime("%Y-%m-%d")
    today = st.get("сегодня") or {}
    if today.get("дата") != day:
        today = {"дата": day, "запуски": 0}
    today["запуски"] = (today.get("запуски") or 0) + 1
    st["сегодня"] = today
    st["последний_старт"] = now.strftime("%Y-%m-%d %H:%M:%S")
    st["цель"] = goal
    save_state(st, data_dir)
    return st


# ---- стоп-слово (ТЗ, п.3.3 и фишка 4) ----
def _norm_words(text):
    return " ".join(str(text).lower().split())


def is_stop_command(text):
    return "стоп самостройк" in _norm_words(text)


def is_start_command(text):
    return "старт самостройк" in _norm_words(text)


def set_stopped(on, data_dir=None):
    st = load_state(data_dir)
    st["стоп"] = bool(on)
    st["стоп_время"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_state(st, data_dir)


# ---- лог — истина (ТЗ, п.6) ----
import threading as _threading
_log_lock = _threading.Lock()

def log_event(event, goal="", detail="", result="", logs_dir=None):
    p = _logs(logs_dir) / "selfbuild.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "событие": event, "цель": goal, "деталь": detail, "результат": result}
    with _log_lock:
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


# ---- отчёт — артефакт (ТЗ, п.3.5, AC5) ----
def write_report(found, done, worked, lesson_text, artifacts, goal, data_dir=None):
    d = _data(data_dir) / "reports"
    d.mkdir(parents=True, exist_ok=True)
    name = "selfbuild_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
    rep = {
        "цель": goal,
        "что_нашла": found,
        "что_сделала": done,
        "что_сработало": worked,
        "урок": lesson_text,
        "артефакты": list(artifacts or []),
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    (d / name).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return name


# ---- урок — обязателен (AC4), в формате существующего журнала ----
LESSON_KIND_KEYS = ("kind", "вид", "тип")
LESSON_TEXT_KEYS = ("text", "текст", "урок", "lesson")
LESSON_TIME_KEYS = ("ts", "time", "время", "дата", "date", "when")


def write_lesson(kind, text, data_dir=None):
    p = _journal(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = None
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            data = None
    entry = {"kind": kind, "text": text,
             "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    if isinstance(data, list) and data and isinstance(data[-1], dict):
        sample = data[-1]
        shaped = {}
        for k in sample:
            lk = k.lower()
            if lk in LESSON_KIND_KEYS:
                shaped[k] = kind
            elif lk in LESSON_TEXT_KEYS:
                shaped[k] = text
            elif lk in LESSON_TIME_KEYS:
                shaped[k] = entry["ts"]
        if shaped:
            entry = shaped
    if isinstance(data, list):
        data.append(entry)
    elif isinstance(data, dict):
        placed = False
        for v in data.values():
            if isinstance(v, list):
                v.append(entry)
                placed = True
                break
        if not placed:
            data.setdefault("lessons", []).append(entry)
    else:
        data = [entry]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return entry


# ---- карта слабых мест (ТЗ, фишка 2) ----
def _weak_path(data_dir=None):
    return _data(data_dir) / "weak_spots.json"


def add_weak_spot(title, why, priority=2, data_dir=None):
    p = _weak_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    items = []
    if p.exists():
        try:
            items = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            items = []
    if not isinstance(items, list):
        items = []
    spot = {"id": (max((s.get("id", 0) for s in items), default=0) + 1),
            "слабое_место": title, "причина": why,
            "приоритет": int(priority), "статус": "открыто",
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    items.append(spot)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return spot["id"]


def open_weak_spots(data_dir=None):
    p = _weak_path(data_dir)
    if not p.exists():
        return []
    try:
        items = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    return [s for s in items if isinstance(s, dict) and s.get("статус") == "открыто"]


def claim_top_weak_spot(data_dir=None):
    """Самый приоритетный открытый недуг — его берёт следующий цикл."""
    spots = open_weak_spots(data_dir)
    if not spots:
        return None
    spots.sort(key=lambda s: (-int(s.get("приоритет", 0)), int(s.get("id", 0))))
    return spots[0]


def close_weak_spot(spot_id, status="починено", data_dir=None):
    p = _weak_path(data_dir)
    if not p.exists():
        return False
    try:
        items = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return False
    for s in items:
        if isinstance(s, dict) and s.get("id") == spot_id:
            s["статус"] = status
            s["закрыто"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, p)
            return True
    return False


# ---- дневник самостройки (ТЗ, фишка 1) ----
def diary_line(text, day=None, data_dir=None):
    day = day or datetime.now()
    d = _data(data_dir) / "diary"
    d.mkdir(parents=True, exist_ok=True)
    p = d / (day.strftime("%Y-%m-%d") + ".md")
    with open(p, "a", encoding="utf-8") as f:
        f.write("- " + day.strftime("%H:%M") + " — " + text + "\n")
    return p.name


# ---- цикл: вход и выход (контур приедит в круге 56) ----
def begin_cycle(goal, target_path, now=None, data_dir=None, logs_dir=None,
                critical=False):
    """Вход в самостройку: лимиты, вето, регистрация, лог."""
    ok, why = can_start(now, critical, data_dir)
    if not ok:
        log_event("отказ", goal=goal, detail=why, logs_dir=logs_dir)
        return False, why
    ask, reason = veto(target_path)
    if ask:
        log_event("вето", goal=goal, detail=reason, logs_dir=logs_dir)
        return False, "Шаг опасен (" + reason + "). Продолжить?"
    register_start(goal, now, data_dir)
    log_event("начало", goal=goal, detail=str(target_path), logs_dir=logs_dir)
    return True, "можно"


def finish_cycle(goal, found, done, worked, lesson, artifacts=None,
                 data_dir=None, logs_dir=None):
    """Выход: отчёт-артефакт, урок, дневник, лог. Возвращает имя отчёта."""
    rep = write_report(found, done, worked, lesson, artifacts, goal, data_dir)
    write_lesson("самостройка", lesson, data_dir)
    diary_line(goal + " — " + worked, data_dir=data_dir)
    log_event("отчёт", goal=goal, detail=rep, result="готово", logs_dir=logs_dir)
    return rep


# >>> самостройка: контур цикла (круг 57)


def observe_house(data_dir=None):
    """Наблюдение: короткая сводка здоровья дома. Только чтение."""
    found = []
    try:
        found.append("core/: " + str(len(list((HOME / "core").glob("*.py")))) + " py")
    except Exception:
        pass
    try:
        found.append("tests/: " + str(len(list((HOME / "tests").glob("test_*.py")))) + " тестов")
    except Exception:
        pass
    try:
        h = HOME / "data" / "history.json"
        if h.exists():
            found.append("history.json: " + str(h.stat().st_size) + " байт")
    except Exception:
        pass
    found.append("открытых недугов: " + str(len(open_weak_spots(data_dir))))
    return found


def tick(data_dir=None, logs_dir=None, now=None):
    """Один цикл самостройки (вживлён кругом 57). Возвращает (статус, текст).

    Щадящий режим (по умолчанию): наблюдаю, пишу отчёт/урок/дневник,
    дом не правлю — внедрение ждёт слова Создателя (флаг
    «щадящий_режим»: false в data/selfbuild_state.json). Отказы
    (перерыв, тихий час) возвращаю тихо: тик дома зовёт часто,
    лог не спамлю.
    """
    now = now or datetime.now()
    ok, why = can_start(now, data_dir=data_dir)
    if not ok:
        return "отказ", why
    spot = claim_top_weak_spot(data_dir)
    if spot:
        goal = ("недуг №" + str(spot.get("id", "?")) + ": "
                + str(spot.get("слабое_место", "")))
    else:
        goal = "щадящее наблюдение дома"
    ok2, why2 = begin_cycle(goal, "data/weak_spots.json", now=now,
                            data_dir=data_dir, logs_dir=logs_dir)
    if not ok2:
        return "отказ", why2
    found = observe_house(data_dir)
    st = load_state(data_dir)
    gentle = st.get("щадящий_режим", True)
    if gentle:
        done = ["внедрение отложено: щадящий режим — жду слова Создателя"]
        worked = "наблюдение без вмешательства"
    else:
        # КРУГ59: рабочий режим — настоящее дело, не заглушка. Лимиты
        # рабочего контура (10/день, 30 мин) соблюдает can_work.
        okw, whyw = can_work(now, data_dir)
        if not okw:
            done = ["рабочее дело отложено: " + whyw]
            worked = "наблюдение, правка ждёт лимитов"
        else:
            итог = _автоправка_дело(now, data_dir, logs_dir)
            register_work(now, data_dir)
            done = ["автоправка: " + итог]
            worked = "рабочий контур круга 59"
    lesson = "самостройка: " + goal + " — " + worked
    if spot:
        lesson += "; недуг остаётся открытым до настоящего внедрения"
    rep = finish_cycle(goal, found, done, worked, lesson,
                       artifacts=[], data_dir=data_dir, logs_dir=logs_dir)
    return "цикл", rep
# <<< самостройка: контур цикла (круг 57)


# >>> самостройка: РАБОЧИЙ КОНТУР (КРУГ59) — «работает над собой всерьёз» >>>
# Создатель (круг 59): «чтоб Марфа не бездельничала, а начинала работать
# над собой, при чём очень серьёзно». Щадящее наблюдение (tick, круг 57)
# остаётся, но рядом встаёт рабочая рука: каждый рабочий тик дом делает
# ОДНО настоящее дело над собой — читает хвосты логов, компилирует
# органы, меряет стража и диалог, пишет уроки, готовит досье-предложения
# Создателю. Свой код дом НЕ правит (закон ТЗ самостройки): серьёзная
# находка — досье в data/selfbuild/proposals/, решение за Создателем.
# Лимиты круга 59: перерыв 30 минут между делами, до 10 дел в день,
# тихий час 01:30-07:00 и стоп-слово — как в ТЗ; ночью дом спит
# (проверяет расписание, не самостройка: её работы дневные).

WORK_COOLDOWN_MIN = 30
WORK_MAX_PER_DAY = 10
REPORT_EVERY_MIN = 60

_АСПЕКТЫ = ("логи-хвост", "органы-компиляция", "страж-телеметрия",
            "диалог-здоровье", "данные-рост")

_ПЛОХИЕ_МАРКЕРЫ = ("Traceback (most recent call last)", "ERROR", "СБОЙ")


def can_work(now=None, data_dir=None):
    """(можно, причина) для рабочего дела: стоп-слово, тихий час,
    дневной лимит, перерыв между делами."""
    now = now or datetime.now()
    st = load_state(data_dir)
    if st.get("стоп"):
        return False, "стоп-слово: рабочая самостройка выключена"
    if quiet_now(now):
        return False, "тихий час (01:30-07:00)"
    день = now.strftime("%Y-%m-%d")
    сегодня = st.get("работа_сегодня") or {}
    if сегодня.get("дата") == день and (сегодня.get("дела") or 0) >= WORK_MAX_PER_DAY:
        return False, "лимит: уже %d рабочих дел сегодня" % WORK_MAX_PER_DAY
    последний = st.get("последняя_работа")
    if последний:
        try:
            прошлый = datetime.strptime(последний, "%Y-%m-%d %H:%M:%S")
            минут = (now - прошлый).total_seconds() / 60.0
            if минут < WORK_COOLDOWN_MIN:
                return False, ("перерыв между делами: %.0f мин из %d"
                               % (минут, WORK_COOLDOWN_MIN))
        except ValueError:
            pass
    return True, ""


def register_work(now=None, data_dir=None):
    now = now or datetime.now()
    st = load_state(data_dir)
    день = now.strftime("%Y-%m-%d")
    сегодня = st.get("работа_сегодня") or {}
    if сегодня.get("дата") != день:
        сегодня = {"дата": день, "дела": 0}
    сегодня["дела"] = (сегодня.get("дела") or 0) + 1
    st["работа_сегодня"] = сегодня
    st["последняя_работа"] = now.strftime("%Y-%m-%d %H:%M:%S")
    save_state(st, data_dir)
    return st


def _сказать_создателю(text, data_dir=None, now=None):
    """Доклад самостройки в самый живой диалог; не чаще раза в час."""
    now = now or datetime.now()
    st = load_state(data_dir)
    последний = st.get("последний_доклад")
    if последний:
        try:
            прошлый = datetime.strptime(последний, "%Y-%m-%d %H:%M:%S")
            if (now - прошлый).total_seconds() < REPORT_EVERY_MIN * 60:
                return False
        except ValueError:
            pass
    try:
        from core.dialog import DialogStore
        папка = _data(data_dir) / "dialog"
        store = DialogStore(data_dir=папка)
        best, best_mt = None, -1.0
        for p in store.dir.glob("session_*.json"):
            mt = p.stat().st_mtime
            if mt > best_mt:
                best, best_mt = p.stem[len("session_"):], mt
        if not best:
            return False
        store.append(best, "assistant", str(text)[:800], {"src": "самостройка"})
        st["последний_доклад"] = now.strftime("%Y-%m-%d %H:%M:%S")
        save_state(st, data_dir)
        return True
    except Exception:
        return False


def _scan_logs_tail(logs_dir=None, файлов=5):
    """Беды в хвостах свежих логов: Traceback/ERROR/СБОЙ. Журналы кругов
    ремонта (kNN_repair_*.log) не читаю — там «!!» по регламенту."""
    находки = []
    try:
        папка = _logs(logs_dir)
        кандидаты = [p for p in sorted(папка.glob("*.log"),
                                       key=lambda x: x.stat().st_mtime,
                                       reverse=True)
                     if "_repair_" not in p.name][:файлов]
        for п in кандидаты:
            try:
                строки = п.read_text(encoding="utf-8",
                                     errors="replace").splitlines()[-120:]
            except OSError:
                continue
            for с in строки:
                с = с.strip()
                if any(м in с for м in _ПЛОХИЕ_МАРКЕРЫ) and 0 < len(с) < 300:
                    находки.append("%s: %s" % (п.name, с[:200]))
            if len(находки) >= 8:
                break
    except Exception:
        pass
    return находки[:8]


def _scan_organs(data_dir=None, за_дело=20):
    """Компиляция органов: за_дело файлов core/*.py по кругу (офсет в
    состоянии). Мёртвый орган — находка и досье Создателю."""
    находки = []
    try:
        файлы = sorted((HOME / "core").glob("*.py"))
        st = load_state(data_dir)
        офсет = int(st.get("компиляция_офсет") or 0) % max(1, len(файлы))
        пачка = файлы[офсет:офсет + за_дело]
        st["компиляция_офсет"] = офсет + len(пачка)
        save_state(st, data_dir)
        import ast as _ast
        for п in пачка:
            try:
                _ast.parse(п.read_bytes())
            except SyntaxError as e:
                находки.append("орган болен: core/%s — %s" % (п.name, str(e)[:160]))
            except OSError:
                pass
    except Exception:
        pass
    return находки


def _scan_guard(logs_dir=None, now=None):
    """Телеметрия стража (logs/guard_k59.jsonl): сколько повторов поймал."""
    now = now or datetime.now()
    находки = []
    try:
        п = _logs(logs_dir) / "guard_k59.jsonl"
        if not п.exists():
            return находки
        день = now.strftime("%Y-%m-%d")
        счёт = 0
        for line in п.read_text(encoding="utf-8",
                                errors="replace").splitlines()[-400:]:
            if день in line[:40] and line.startswith("{"):
                счёт += 1
        if счёт:
            находки.append("страж поймал повторов сегодня: %d" % счёт)
            if счёт > 20:
                находки.append("страж перегружен: %d срабатываний за день — "
                               "проверить, не душит ли разговор" % счёт)
    except Exception:
        pass
    return находки


def _scan_dialog(data_dir=None):
    """Здоровье живого диалога: доля отговорок про повтор в свежей сессии."""
    находки = []
    try:
        папка = _data(data_dir) / "dialog"
        файлы = sorted(папка.glob("session_*.json"),
                       key=lambda x: x.stat().st_mtime, reverse=True)
        if not файлы:
            return находки
        данные = json.loads(файлы[0].read_text(encoding="utf-8",
                                               errors="replace"))
        ходы = [t for t in (данные.get("turns") or [])
                if isinstance(t, dict) and t.get("role") == "assistant"][-20:]
        if len(ходы) >= 5:
            плохих = 0
            for t in ходы:
                текст = str(t.get("text", ""))[:60]
                if "Спрашивай иначе" in текст or "повторя" in текст.lower():
                    плохих += 1
            if плохих >= 3:
                находки.append("в свежем диалоге %d/%d ответов — отговорки "
                               "про повтор: разговор задыхается" % (плохих, len(ходы)))
    except Exception:
        pass
    return находки


def _scan_growth(data_dir=None):
    """Рост данных: толстые файлы в data/ (информация, не приговор)."""
    находки = []
    try:
        корень = _data(data_dir)
        for п in корень.rglob("*"):
            if п.is_file():
                размер = п.stat().st_size
                if размер > 10 * 1024 * 1024:
                    находки.append("толстый файл: %s (%.1f МБ)"
                                   % (п.relative_to(корень), размер / 1048576.0))
            if len(находки) >= 5:
                break
    except Exception:
        pass
    return находки


def _queue_file(data_dir=None):
    return _data(data_dir) / "selfbuild_queue.json"


def _queue_add(finding, data_dir=None):
    """Находка — в очередь дел самостройки (data/selfbuild_queue.json),
    с дедупом: одна беда — один пункт."""
    try:
        п = _queue_file(data_dir)
        items = []
        if п.exists():
            try:
                items = json.loads(п.read_text(encoding="utf-8-sig"))
            except Exception:
                items = []
        if not isinstance(items, list):
            items = []
        for x in items:
            if isinstance(x, dict) and x.get("находка") == str(finding)[:300]:
                return None
        номер = max((x.get("id", 0) for x in items if isinstance(x, dict)),
                    default=0) + 1
        item = {"id": номер,
                "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "находка": str(finding)[:300], "статус": "открыто"}
        items.append(item)
        п.parent.mkdir(parents=True, exist_ok=True)
        tmp = п.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(tmp, п)
        return номер
    except Exception:
        return None


def _propose(title, body, data_dir=None):
    """Серьёзная находка — досье-предложение Создателю. Код не правлю:
    решение и внедрение — за Создателем (закон ТЗ самостройки)."""
    try:
        папка = _data(data_dir) / "selfbuild" / "proposals"
        папка.mkdir(parents=True, exist_ok=True)
        номера = []
        for п in папка.glob("*.md"):
            try:
                номера.append(int(п.name.split("_")[0]))
            except ValueError:
                pass
        n = (max(номера) if номера else 0) + 1
        slug = "".join(c if c.isalnum() else "-" for c in str(title).lower())[:40]
        п = папка / ("%03d_%s.md" % (n, slug.strip("-") or "дело"))
        п.write_text(
            "# Предложение самостройки №%d\n\n%s\n\n---\n"
            "Сгенерировано домом (круг 59). Внедрение — только с резолюцией "
            "Создателя: свой код дом не правит (закон ТЗ самостройки).\n"
            % (n, body), encoding="utf-8")
        return п.name
    except Exception:
        return None


def _досье_на_беду(находка):
    return ("## Что нашла\n\n%s\n\n## План лечения\n\n"
            "1. Прочитать хвост ошибки целиком.\n"
            "2. Воспроизвести беду в песочнице (data/patches/).\n"
            "3. Приготовить патч с бронёй Ф75 и прогнать батарею.\n\n"
            "## Зона риска\n\nЖёлтая (core/) — правка только с резолюцией "
            "Создателя.\n" % находка)


def _автоправка_дело(now=None, data_dir=None, logs_dir=None):
    """КРУГ59: одно настоящее дело автоправки — очередь/недуги -> ремонт.

    Броню Ф75 несёт сам конвейер repair: бэкап, py_compile,
    старт-проверка, тесты, автоОткат при красном. Красная зона — вето;
    без резолюции самовнедрения — честный журнал «ждёт Создателя».
    Находка «создай модуль <путь>: <ТЗ>» рождает модуль (create_module),
    прочая с явным .py-файлом — правка (make_patch -> self_apply).
    Возвращает итог строкой для отчёта/дневника.
    """
    now = now or datetime.now()
    import re as _re
    from core import repair as _repair
    дело = claim_top_weak_spot(data_dir)
    из_недугов = дело is not None
    if дело is None:
        дело = _claim_top_queue(data_dir)
    if дело is None:
        log_event("самоправка", detail="очередь дел пуста",
                  result="дел нет", logs_dir=logs_dir)
        return "очередь дел пуста"
    находка = str(дело.get("находка") or дело.get("слабое_место") or "")
    if из_недугов and дело.get("причина"):
        находка += ": " + str(дело["причина"])
    создание = _re.match(r"\s*создай модуль\s+(\S+\.py)\s*:\s*(.+)",
                         находка, _re.IGNORECASE | _re.DOTALL)
    if создание is not None:
        цель = создание.group(1).replace("\\", "/")
        тз = создание.group(2).strip()
    else:
        цель = находка.split(":")[0].strip().replace("\\", "/")
        тз = находка
    ask, reason = veto(цель)
    if ask:
        log_event("самоправка", goal=цель, detail=reason,
                  result="вето", logs_dir=logs_dir)
        return "вето: " + reason
    if not цель.endswith(".py") or "/" not in цель:
        log_event("самоправка",
                  detail="нет явного файла: " + находка[:120],
                  result="пропуск", logs_dir=logs_dir)
        return "нет явного файла: " + находка[:120]
    if _repair.self_write_resolution() is None:
        log_event("самоправка", goal=цель,
                  detail="нет резолюции самовнедрения",
                  result="ждёт Создателя", logs_dir=logs_dir)
        return "ждёт Создателя (нет резолюции самовнедрения)"
    if создание is not None:
        _rep = _repair.create_module(цель, тз)
    else:
        _rep = _repair.make_patch(цель, тз)
    _число = ""
    _i = _rep.find("патч №")
    if _i >= 0:
        for _ch in _rep[_i + 6:]:
            if _ch.isdigit():
                _число += _ch
            elif _число:
                break
    if not _число:
        log_event("самоправка", goal=цель,
                  detail="патч не вышел: " + _rep[:200],
                  result="брак", logs_dir=logs_dir)
        return "патч не вышел: " + _rep[:160]
    _итог = _repair.self_apply(int(_число))
    _успех = "ВНЕДРЁН" in _итог
    log_event("самоправка", goal=цель, detail=_rep[:200],
              result=_итог[:200], logs_dir=logs_dir)
    diary_line(("автоправка: " + цель + " — сделано") if _успех
               else ("автоправка не взлетела: " + цель + " — " + _rep[:100]),
               now, data_dir)
    if _успех:
        if из_недугов:
            close_weak_spot(дело.get("id"), "починено", data_dir=data_dir)
        else:
            _close_queue_item(data_dir, находка)
    return _итог[:200]


def _аспект_дело(аспект, data_dir=None, logs_dir=None, now=None):
    if аспект == "логи-хвост":
        return _scan_logs_tail(logs_dir)
    if аспект == "органы-компиляция":
        return _scan_organs(data_dir)
    if аспект == "страж-телеметрия":
        return _scan_guard(logs_dir, now)
    if аспект == "диалог-здоровье":
        return _scan_dialog(data_dir)
    if аспект == "данные-рост":
        return _scan_growth(data_dir)
    return []


def tick_work(now=None, data_dir=None, logs_dir=None):
    """КРУГ 59: одно настоящее рабочее дело дома над собой.

    Расписание Ф75 зовёт каждые 15 минут (job «selfbuild-work»); лимиты
    — can_work. Находки -> уроки (до трёх за дело), очередь дел
    (data/selfbuild_queue.json), Traceback/мёртвый орган -> досье
    Создателю, живой доклад в диалог (раз в час). Бед не нашла —
    честная тихая телеметрия, без спама уроками.
    """
    now = now or datetime.now()
    ok, why = can_work(now, data_dir)
    if not ok:
        return "тихо: " + why
    st = load_state(data_dir)
    i = int(st.get("аспект_офсет") or 0) % len(_АСПЕКТЫ)
    аспект = _АСПЕКТЫ[i]
    st["аспект_офсет"] = i + 1
    save_state(st, data_dir)
    находки = _аспект_дело(аспект, data_dir, logs_dir, now)
    уроков = 0
    for н in находки[:5]:
        _queue_add(н, data_dir)
        if "Traceback" in н or "орган болен" in н:
            _propose(н.split(":")[0][:60], _досье_на_беду(н), data_dir)
    if находки:
        for н in находки[:3]:
            write_lesson("самостройка-работа", аспект + ": " + str(н)[:200],
                         data_dir)
            уроков += 1
        log_event("работа", goal=аспект,
                  detail="; ".join(str(x) for x in находки)[:300],
                  result="уроков: %d" % уроков, logs_dir=logs_dir)
        _сказать_создателю(
            "Самостройка (%s): %s. Уроки записала, дело взяла в работу."
            % (аспект, "; ".join(str(x) for x in находки)[:220]),
            data_dir, now)
    else:
        log_event("работа", goal=аспект, detail="бед не нашла",
                  result="чисто", logs_dir=logs_dir)
    # КРУГ 59/продолжение: автоправка — одно настоящее дело за тик
    # (общий контур _автоправка_дело: очередь/недуги -> ремонт с бронёй
    # Ф75 — бэкап, проверка, автоОткат живут в самом конвейере repair).
    if st.get("автоправка"):
        _автоправка_дело(now, data_dir, logs_dir)
    register_work(now, data_dir)
    return "%s: находок %d, уроков %d" % (аспект, len(находки), уроков)


def audit(now=None, data_dir=None, logs_dir=None, батарея=True):
    """КРУГ 59: утренний аудит дома — все органы, все логи, батарея.

    Ежедневно в 09:15 (job «self-audit»). Дом честно рассказывает
    Создателю, в каком состоянии находится, серьёзное кладёт в досье.
    Стоп-слово честно останавливает и аудит; тихий час для 09:15 не
    случается, но проверка остаётся (закон есть закон). батарея=False —
    прогон тестов пропустить (так зовут из тестов, чтобы не плодить
    вложенные прогоны).
    """
    now = now or datetime.now()
    st = load_state(data_dir)
    if st.get("стоп"):
        return "тихо: стоп-слово"
    if quiet_now(now):
        return "тихо: тихий час"
    находки = []
    органов = 0
    больных = 0
    try:
        import ast as _ast
        for папка in ("core", "web", "sensors", "evolution"):
            корень = HOME / папка
            if not корень.exists():
                continue
            for п in sorted(корень.glob("*.py")):
                органов += 1
                try:
                    _ast.parse(п.read_bytes())
                except SyntaxError as e:
                    больных += 1
                    находки.append("орган болен: %s/%s — %s"
                                   % (папка, п.name, str(e)[:140]))
                except OSError:
                    pass
    except Exception:
        pass
    логов = 0
    try:
        for п in sorted((HOME / "logs").glob("*.log"),
                        key=lambda x: x.stat().st_mtime, reverse=True)[:15]:
            if "_repair_" in п.name:
                continue
            логов += 1
            try:
                for с in п.read_text(encoding="utf-8",
                                     errors="replace").splitlines()[-60:]:
                    с = с.strip()
                    if any(м in с for м in _ПЛОХИЕ_МАРКЕРЫ) and 0 < len(с) < 300:
                        находки.append("%s: %s" % (п.name, с[:200]))
            except OSError:
                pass
            if len(находки) >= 25:
                break
    except Exception:
        pass
    батарея_строка = "батарея: pytest не найден — прогон пропущен"
    if батарея:
        try:
            import subprocess as _sp
            import sys as _sys
            r = _sp.run([_sys.executable, "-m", "pytest", "tests", "-q",
                         "--no-header"],
                        cwd=str(HOME), capture_output=True, text=True, timeout=600)
            if "No module named pytest" in (r.stderr or ""):
                батарея_строка = "батарея: pytest не установлен — прогон пропущен"
            else:
                строки = (r.stdout or "").strip().splitlines()
                итог = строки[-1] if строки else ""
                if "failed" in итог and any(c.isdigit() for c in итог.split("failed")[0][-6:]):
                    батарея_строка = "батарея: красная (%s)" % итог[:90]
                    находки.append("батарея дома красная: %s" % итог[:160])
                elif "no tests ran" in итог:
                    батарея_строка = "батарея: тестов не нашла (%s)" % итог[:90]
                else:
                    батарея_строка = "батарея: зелёная (%s)" % итог[:90]
        except Exception as e:
            батарея_строка = "батарея: не смогла прогнать (%s)" % str(e)[:80]
    находки.extend(_scan_guard(logs_dir, now))
    уроков = 0
    for н in находки[:6]:
        _queue_add(н, data_dir)
        write_lesson("самостройка-аудит", str(н)[:200], data_dir)
        уроков += 1
        if "орган болен" in н or "Traceback" in н:
            _propose(str(н).split(":")[0][:60], _досье_на_беду(н), data_dir)
    доклад = ("Утренний аудит дома: органов проверила %d (больных %d), логов "
              "прочитала %d, %s. Находок %d, уроков записала %d; серьёзное — "
              "в досье data/selfbuild/proposals/."
              % (органов, больных, логов, батарея_строка, len(находки), уроков))
    write_report(находки[:20], ["аудит прошёл"], "дом осмотрен и честно доложил",
                 доклад[:300], [], "утренний аудит дома (круг 59)",
                 data_dir=data_dir)
    log_event("аудит", goal="утренний аудит дома", detail=доклад[:300],
              result="находок: %d" % len(находки), logs_dir=logs_dir)
    _сказать_создателю(доклад, data_dir, now)
    return "аудит: органов %d, больных %d, находок %d" % (
        органов, больных, len(находки))
# <<< самостройка: РАБОЧИЙ КОНТУР (круг 59)


def set_mode(автоправка=True):
    """Круг 63/65: переключить режим самостройки (автоправка vs щадящий)."""
    try:
        st = load_state()
    except Exception:
        st = {}
    auto = bool(автоправка)
    st["автоправка"] = auto
    st["щадящий_режим"] = not auto
    try:
        save_state(st)
    except Exception:
        pass
    return auto



def _claim_top_queue(data_dir=None):
    'КРУГ 59: первое открытое дело очереди с явным .py-файлом.'
    try:
        записи = json.loads(_queue_file(data_dir).read_text(
            encoding="utf-8-sig"))
    except Exception:
        return None
    for з in записи:
        if з.get("статус") != "открыто":
            continue
        цель = str(з.get("находка", "")).split(":")[0].strip()
        if цель.endswith(".py") and ("/" in цель or chr(92) in цель):
            return з
    return None


def _close_queue_item(data_dir=None, находка=""):
    'КРУГ 59: закрыть запись очереди по тексту находки (после успеха).'
    п = _queue_file(data_dir)
    try:
        записи = json.loads(п.read_text(encoding="utf-8-sig"))
    except Exception:
        return
    изменилось = False
    for з in записи:
        if (з.get("статус") == "открыто"
                and str(з.get("находка", "")).strip() == str(находка).strip()):
            з["статус"] = "сделано"
            изменилось = True
            break
    if изменилось:
        п.write_text(json.dumps(записи, ensure_ascii=False, indent=1),
                     encoding="utf-8")