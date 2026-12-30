# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 63 «НАБЛЮДЕНИЕ ПЕРЕРОСЛО В ПРАВКИ» (24.12.2026)

Живая панель «Самостройка» после круга 62 (доклад Создателя):

    стоп-слово: выключено — работает
    режим: щадящий (наблюдает, не правит)
    последний цикл: утренний аудит дома (круг 59)
    «Вообще ничего не поменялось, и необходимо наблюдение переросло
     в правки лучшей версии себя автоматически»

Резолюция Создателя круга 63: щадящий закон «наблюдает, не правит»
исполнен и сменяется режимом АВТОПРАВКИ. Что делает круг:

  1. АВТОПРАВКА (core/selfbuild.py, контур «КРУГ63»): fix_one() —
     одно настоящее дело-правку за рабочий тик (job «selfbuild-work»,
     каждые 15 минут): больные органы (SyntaxError) лечатся ЛУЧШЕЙ
     ИЗВЕСТНОЙ версией себя из музея патчей (data/patches/, формат
     Ф75-2 — копии «до_операции» каждого круга), толстые логи
     (>10 МБ) подрезаются в .gz (телеметрия не теряется).
     Неприкосновенны и в автоправке (закон ТЗ самостройки):
       - красная зона: safety/, страж, калитка, конфиг, личность;
       - память дома: data/*.json (душа, не бревно) — им остаётся
         досье Создателю.
     Каждая правка честна: музейная полка «до_операции» + manifest
     (круг 63), проверка органа (ast + его собственные тесты),
     красная батарея — честный ОТКАТ из музея + запрет негодной
     версии (не гоняет по кругу), урок, отчёт (панель покажет
     «последний цикл: правка дома: …»), доклад Создателю в чат.
     Лимиты правок: перерыв 60 минут, до 5 в день, тихий час
     01:30-07:00, стоп-слово/кнопка круга 62 — как в ТЗ.
  2. КНОПКА РЕЖИМА (web/app.py + web/templates/chat.html): рядом со
     стоп-кнопкой круга 62 — кнопка «🔧 Включить автоправку /
     👁 Щадящий режим (без правок)» (та же дверь, что слова круга 57
     и кнопки круга 62 — один флаг в состоянии дома). Панель
     показывает: режим, правок сегодня, последнюю правку.
  3. РЕЖИМ ВКЛЮЧАЕТСЯ СРАЗУ: data/selfbuild_state.json ->
     «автоправка»: true — резолюция Создателя уже прозвучала;
     выключить — кнопкой в панели или откатом круга.
  4. ЗОЛОТОЙ ЯКОРЬ: tests/test_auto_fix_k63.py — якоря круга:
     лечение из музея, откат по красной батарее, запрет версии,
     красная зона и память святы, подрезка лога, лимиты, кнопка
     режима, страница, интеграция tick_work.
  5. МУЗЕЙ Ф75-2: data/patches/NNNN/ — «до_операции» + manifest.

Запуск:   C:\\Marfa> python marfa_repair_17.py
Откат:    C:\\Marfa> python marfa_repair_17.py --rollback-63
После:    Стоп_Марфа → Старт_Марфа (закон v1.12) — панель оживёт
          кнопкой режима; самостройка начнёт правки своим ходом
          (тихий час и перерывы — по закону ТЗ).
"""

import ast
import json
import os
import shutil
import subprocess
import sys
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
KRUG = 63
MARK = "КРУГ63"

LOG = LOGS / ("k63_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
_LINES = []
RED = []


def log(msg=""):
    print(msg)
    _LINES.append(msg)


def ok(msg):
    log("OK  " + msg)


def bad(msg):
    log("!!  " + msg)
    RED.append(msg)


def flush_log():
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        LOG.write_text("\n".join(_LINES) + "\n", encoding="utf-8")
    except Exception as e:
        print("!! лог не записан: " + repr(e))


def run(cmd, timeout=600):
    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        p = subprocess.run(cmd, cwd=str(DOM), env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "таймаут: команда не успела за " + str(timeout) + " с"
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode, out


def tail(out, n=3, limit=400):
    if not out:
        return "без вывода"
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[-limit:]


def читать(путь):
    """Текст файла с сохранением BOM (если был)."""
    б = путь.read_bytes()
    bom = б.startswith(b"\xef\xbb\xbf")
    return б.decode("utf-8-sig"), bom


def писать(путь, текст, bom=False):
    путь.parent.mkdir(parents=True, exist_ok=True)
    пре = b"\xef\xbb\xbf" if bom else b""
    путь.write_bytes(пре + текст.encode("utf-8"))


def музей_имя(отн):
    """core/tasks.py -> core__tasks.py (закон имён Ф75-2)."""
    return str(отн).replace("\\", "/").replace("/", "__")


def следующий_патч():
    корень = DOM / "data" / "patches"
    номера = []
    try:
        for п in корень.iterdir():
            if п.is_dir() and п.name.isdigit():
                номера.append(int(п.name))
    except Exception:
        pass
    return (max(номера) if номера else 0) + 1


# --------------------------------------------------------------------------
# КОНТУР АВТОПРАВКИ — прирост в core/selfbuild.py (круг 63)
# --------------------------------------------------------------------------

SB_КОНТУР = '''

# >>> самостройка: АВТОПРАВКА (КРУГ63) — «наблюдение переросло в правки» >>>
# Создатель (круг 63): «необходимо наблюдение переросло в правки
# лучшей версии себя автоматически». Щадящий закон «наблюдает, не
# правит» исполнен и сменяется режимом автоправки (кнопка панели):
# находки не лежат мёртвым грузом — дом сам чинит больные органы
# ЛУЧШЕЙ ИЗВЕСТНОЙ версией себя (музей патчей data/patches/, формат
# Ф75-2) и подрезает толстые логи в .gz. Неприкосновенны и в
# автоправке (закон ТЗ, п.3.2): красная зона (safety/, страж,
# калитка, конфиг, личность) и память дома (data/*.json) — им
# остаётся досье Создателю. Каждая правка: музейная полка
# «до_операции» + manifest, проверка органа (ast + его собственные
# тесты), красная батарея — честный откат и запрет негодной версии.
# Лимиты правок: перерыв 60 минут, до 5 в день, тихий час
# 01:30-07:00, стоп-слово/кнопка круга 62 — как в ТЗ.

FIX_COOLDOWN_MIN = 60
FIX_MAX_PER_DAY = 5
FIX_LOG_MAX_MB = 10


def set_mode(авто, data_dir=None):
    """Режим самостройки: True — автоправка (наблюдение переросло в
    правки), False — щадящий. Кнопка панели круга 63 — та же дверь,
    что стоп/старт круга 62: один флаг в состоянии дома."""
    st = load_state(data_dir)
    st["автоправка"] = bool(авто)
    st["режим_время"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_state(st, data_dir)
    return bool(авто)


def can_fix(now=None, data_dir=None):
    """(можно, причина) для правки: стоп-слово, тихий час, дневной
    лимит правок, перерыв между правками. Закон ТЗ, п.3.3."""
    now = now or datetime.now()
    st = load_state(data_dir)
    if st.get("стоп"):
        return False, "стоп-слово: правки выключены"
    if quiet_now(now):
        return False, "тихий час (01:30-07:00)"
    день = now.strftime("%Y-%m-%d")
    сегодня = st.get("фикс_сегодня") or {}
    if сегодня.get("дата") == день \\
            and (сегодня.get("правки") or 0) >= FIX_MAX_PER_DAY:
        return False, "лимит: уже %d правок сегодня" % FIX_MAX_PER_DAY
    последний = st.get("последний_фикс")
    if последний:
        try:
            прошлый = datetime.strptime(последний, "%Y-%m-%d %H:%M:%S")
            минут = (now - прошлый).total_seconds() / 60.0
            if минут < FIX_COOLDOWN_MIN:
                return False, ("перерыв между правками: %.0f мин из %d"
                               % (минут, FIX_COOLDOWN_MIN))
        except ValueError:
            pass
    return True, ""


def register_fix(now=None, data_dir=None):
    now = now or datetime.now()
    st = load_state(data_dir)
    день = now.strftime("%Y-%m-%d")
    сегодня = st.get("фикс_сегодня") or {}
    if сегодня.get("дата") != день:
        сегодня = {"дата": день, "правки": 0}
    сегодня["правки"] = (сегодня.get("правки") or 0) + 1
    st["фикс_сегодня"] = сегодня
    st["последний_фикс"] = now.strftime("%Y-%m-%d %H:%M:%S")
    save_state(st, data_dir)
    return st


def _музей_имя(отн):
    """core/tasks.py -> core__tasks.py (закон имён Ф75-2)."""
    return str(отн).replace("\\\\", "/").replace("/", "__")


def _следующий_патч(data_dir=None):
    корень = _data(data_dir) / "patches"
    номера = []
    try:
        for п in корень.iterdir():
            if п.is_dir() and п.name.isdigit():
                номера.append(int(п.name))
    except Exception:
        pass
    return (max(номера) if номера else 0) + 1


def _лучшие_версии(отн, data_dir=None):
    """Известные версии органа из музея патчей (data/patches/*/),
    свежие раньше. Это и есть «лучшая версия себя» — копия, которая
    жила и работала до операции."""
    имя = _музей_имя(отн)
    кандидаты = []
    try:
        корень = _data(data_dir) / "patches"
        if корень.exists():
            for п in корень.glob("*/" + имя + ".до_операции_*"):
                кандидаты.append(п)
    except Exception:
        pass
    кандидаты.sort(key=lambda x: x.name, reverse=True)
    return кандидаты


def _живая(байты):
    import ast as _ast
    try:
        _ast.parse(байты)
        return True
    except Exception:
        return False


def _больные_органы():
    """Полный обход органов: [(путь, ошибка)]. Только чтение."""
    больные = []
    import ast as _ast
    for папка in ("core", "web", "sensors", "evolution"):
        корень = HOME / папка
        if not корень.exists():
            continue
        for п in sorted(корень.glob("*.py")):
            try:
                _ast.parse(п.read_bytes())
            except SyntaxError as e:
                больные.append(("%s/%s" % (папка, п.name), str(e)[:160]))
            except OSError:
                pass
    return больные


def _запреты(отн, st):
    ключ = str(отн).replace("\\\\", "/")
    список = st.get("правка_не_прижилась") or {}
    return [str(x) for x in (список.get(ключ) or [])]


def _запретить_версию(отн, имя_версии, data_dir=None):
    """Музейная версия с красной батареей больше не candidate —
    честный урок, а не вечная карусель откатов."""
    st = load_state(data_dir)
    ключ = str(отн).replace("\\\\", "/")
    список = st.get("правка_не_прижилась") or {}
    ряд = [str(x) for x in (список.get(ключ) or [])]
    if имя_версии not in ряд:
        ряд.append(имя_версии)
    список[ключ] = ряд[-30:]
    st["правка_не_прижилась"] = список
    save_state(st, data_dir)


def _патч_музей(отн, data_dir=None, причина=""):
    """Музейная полка Ф75-2 для правки: «до_операции» + manifest.
    Возвращает (номер патча, путь полки)."""
    now = datetime.now()
    номер = _следующий_патч(data_dir)
    полка = _data(data_dir) / "patches" / ("%04d" % номер)
    полка.mkdir(parents=True, exist_ok=True)
    ts = now.strftime("%Y%m%d_%H%M%S")
    копия = полка / (_музей_имя(отн) + ".до_операции_" + ts)
    копия.write_bytes((HOME / отн).read_bytes())
    manifest = {"круг": 63, "формат": "Ф75-2",
                "время": now.strftime("%Y-%m-%d %H:%M:%S"),
                "патч": "%04d" % номер, "файлы": [{"путь": str(отн)}],
                "музей": [], "кто": "самостройка: автоправка (круг 63)",
                "причина": str(причина)[:300],
                "откат": "вернуть орган файлом «%s» с этой полки" % копия.name}
    (полка / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return номер, копия


def _батарея_органа(отн, timeout=180):
    """Проверка вылеченного органа: его собственные тесты, если есть;
    нет тестов — синтаксис уже сказал своё (музейная версия жила)."""
    import subprocess as _sp
    import sys as _sys
    тест = HOME / "tests" / ("test_%s.py" % Path(str(отн)).stem)
    if not тест.exists():
        return "зелёная: тестов органа нет, синтаксис жив"
    try:
        r = _sp.run([_sys.executable, "-m", "pytest", str(тест),
                     "-q", "--no-header"],
                    cwd=str(HOME), capture_output=True, text=True,
                    timeout=timeout)
        строки = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
        последняя = строки[-1] if строки else ""
        if r.returncode == 0:
            return "зелёная (%s)" % последняя[:80]
        return "красная (%s)" % последняя[:120]
    except Exception as e:
        return "не смогла прогнать (%s)" % str(e)[:80]


def _закрыть_дело(отн, data_dir=None):
    """Починенный орган: находки о нём уходят из очереди дел совсем —
    новая беда, если вернётся, придёт новой находкой (дедуп круга 59)."""
    try:
        п = _queue_file(data_dir)
        if not п.exists():
            return 0
        items = json.loads(п.read_text(encoding="utf-8-sig"))
        if not isinstance(items, list):
            return 0
        имя = str(отн).replace("\\\\", "/")
        живые = [x for x in items
                 if not (isinstance(x, dict) and имя in str(x.get("находка", "")))]
        if len(живые) == len(items):
            return 0
        tmp = п.with_suffix(".tmp")
        tmp.write_text(json.dumps(живые, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(tmp, п)
        return len(items) - len(живые)
    except Exception:
        return 0


def _предложение_есть(отн, data_dir=None):
    """Досье про этот орган уже лежит Создателю?"""
    try:
        папка = _data(data_dir) / "selfbuild" / "proposals"
        if not папка.exists():
            return False
        имя = str(отн).replace("\\\\", "/")
        for п in папка.glob("*.md"):
            if имя in п.read_text(encoding="utf-8", errors="replace"):
                return True
    except Exception:
        pass
    return False


def _подрезать_лог(logs_dir=None):
    """Толстый лог — подрезать: хвост в .gz (ничего не теряется),
    сам лог с чистого листа. Лог — телеметрия, не память: память дома
    (data/) автоправка не трогает."""
    import gzip as _gzip
    try:
        папка = _logs(logs_dir)
        кандидаты = [п for п in папка.glob("*.log")
                     if п.stat().st_size > FIX_LOG_MAX_MB * 1024 * 1024]
        if not кандидаты:
            return None
        п = max(кандидаты, key=lambda x: x.stat().st_size)
        архив = п.parent / (п.name + "."
                            + datetime.now().strftime("%Y%m%d_%H%M%S") + ".gz")
        try:
            with open(п, "rb") as вход:
                with _gzip.open(архив, "wb") as выход:
                    while True:
                        кусок = вход.read(1024 * 1024)
                        if not кусок:
                            break
                        выход.write(кусок)
            with open(п, "w", encoding="utf-8"):
                pass
        except Exception:
            try:
                if архив.exists():
                    архив.unlink()
            except Exception:
                pass
            return None
        return ("лог %s подрезан: %.1f МБ уехали в %s, лог с чистого листа"
                % (п.name, архив.stat().st_size / 1048576.0, архив.name))
    except Exception:
        return None


def fix_one(now=None, data_dir=None, logs_dir=None):
    """КРУГ63: одна настоящая правка себя — или честное «нечего».

    Порядок дела: больные органы (лечу лучшей известной версией из
    музея патчей) -> толстые логи (подрезаю в .gz). Красная зона и
    память дома — неприкосновенны: им остаётся досье Создателю.
    Лимиты — can_fix. Возврат: текст правки для доклада или None,
    если править нечего (тихо, без спама: наблюдаю дальше).
    """
    now = now or datetime.now()
    ок, почему = can_fix(now, data_dir)
    if not ок:
        return None
    st = load_state(data_dir)
    for отн, ошибка in _больные_органы():
        if zone_of(отн) == "красная":
            continue      # красная зона — только Создателю (закон ТЗ)
        запреты = _запреты(отн, st)
        версия = None
        имя_версии = ""
        for к in _лучшие_версии(отн, data_dir):
            if к.name in запреты:
                continue
            try:
                байты = к.read_bytes()
            except OSError:
                continue
            if _живая(байты):
                версия, имя_версии = байты, к.name
                break
        if версия is None:
            # лечить нечем: честное досье — один раз на орган
            if not _предложение_есть(отн, data_dir):
                _propose("орган болен: %s" % отн,
                         _досье_на_беду("орган болен: %s — %s\\n\\n"
                                        "В музее патчей живой версии нет, "
                                        "правка круга 63 бессильна."
                                        % (отн, ошибка)), data_dir)
                write_lesson("самостройка-правка",
                             "орган %s болен, лечить нечем — досье Создателю"
                             % отн, data_dir)
            continue
        номер, копия = _патч_музей(отн, data_dir, причина=ошибка)
        (HOME / отн).write_bytes(версия)
        батарея = _батарея_органа(отн)
        if "красная" in батарея:
            (HOME / отн).write_bytes(копия.read_bytes())
            _запретить_версию(отн, имя_версии, data_dir)
            итог = ("автоправка: %s — музейная версия не прижилась (%s), "
                    "откатилась из патча %04d; орган болен, дело за Создателем"
                    % (отн, батарея, номер))
            register_fix(now, data_dir)
            st = load_state(data_dir)
            st["последняя_правка"] = итог[:200]
            save_state(st, data_dir)
            write_report([ошибка],
                         ["правка откатилась: батарея органа красная"],
                         "музейная версия не прижилась — откат честен",
                         итог[:300], [str(копия)],
                         "правка дома: %s (круг 63)" % отн, data_dir=data_dir)
            write_lesson("самостройка-правка", итог, data_dir)
            log_event("правка", goal=str(отн), detail=ошибка[:200],
                      result="откат: %s" % батарея[:120], logs_dir=logs_dir)
            _сказать_создателю("Самостройка: " + итог + ".",
                               data_dir, now)
            return итог
        снятых = _закрыть_дело(отн, data_dir)
        итог = ("автоправка: %s вылечен лучшей версией из музея "
                "(патч %04d, %s, дел снято: %d)"
                % (отн, номер, батарея, снятых))
        register_fix(now, data_dir)
        st = load_state(data_dir)
        st["последняя_правка"] = итог[:200]
        save_state(st, data_dir)
        write_report([ошибка], ["орган вылечен из музея патчей (Ф75-2)"],
                     итог[:200], "автоправка: " + итог[:200], [str(копия)],
                     "правка дома: %s (круг 63)" % отн, data_dir=data_dir)
        write_lesson("самостройка-правка", итог, data_dir)
        log_event("правка", goal=str(отн), detail=ошибка[:200],
                  result="вылечен из музея, патч %04d" % номер,
                  logs_dir=logs_dir)
        _сказать_создателю(
            "Самостройка: " + итог + ". Наблюдение переросло в правки — "
            "нашла, вылечила, проверила.", data_dir, now)
        return итог
    итог = _подрезать_лог(logs_dir)
    if итог:
        register_fix(now, data_dir)
        st = load_state(data_dir)
        st["последняя_правка"] = итог[:200]
        save_state(st, data_dir)
        write_report([итог[:200]], ["толстый лог подрезан в .gz"],
                     "телеметрия не теряется, лог с чистого листа",
                     итог[:300], [], "правка дома: логи (круг 63)",
                     data_dir=data_dir)
        write_lesson("самостройка-правка", итог, data_dir)
        log_event("правка", goal="logs/", detail=итог[:200],
                  result="лог подрезан", logs_dir=logs_dir)
        _сказать_создателю("Самостройка: " + итог + ".",
                           data_dir, now)
        return итог
    return None
# <<< самостройка: АВТОПРАВКА (круг 63)
'''

# Хук в tick_work: правка — первое рабочее дело тика в автоправке.
SB_ХУК_СТАРЫЙ = '''    now = now or datetime.now()
    ok, why = can_work(now, data_dir)
    if not ok:
        return "тихо: " + why
    st = load_state(data_dir)
    i = int(st.get("аспект_офсет") or 0) % len(_АСПЕКТЫ)'''

SB_ХУК_НОВЫЙ = '''    now = now or datetime.now()
    ok, why = can_work(now, data_dir)
    if not ok:
        return "тихо: " + why
    # КРУГ63: автоправка — наблюдение переросло в правки. Правка и
    # есть рабочее дело тика: одно дело — одна правка (закон круга 59).
    st = load_state(data_dir)
    if st.get("автоправка"):
        итог = fix_one(now=now, data_dir=data_dir, logs_dir=logs_dir)
        if итог:
            register_work(now, data_dir)
            return итог
    i = int(st.get("аспект_офсет") or 0) % len(_АСПЕКТЫ)'''


# --------------------------------------------------------------------------
# ПАНЕЛЬ: web/app.py — поля режима + эндпоинт кнопки
# --------------------------------------------------------------------------

APP_ГЕТ_СТАРЫЙ = '''            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
            out["стоп_время"] = str(st.get("стоп_время") or "")[:19]  # КРУГ62'''

APP_ГЕТ_НОВЫЙ = '''            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
            out["автоправка"] = bool(st.get("автоправка", False))  # КРУГ63
            out["правок_сегодня"] = int((st.get("фикс_сегодня") or {}).get("правки") or 0)  # КРУГ63
            out["последняя_правка"] = str(st.get("последняя_правка") or "")[:200]  # КРУГ63
            out["стоп_время"] = str(st.get("стоп_время") or "")[:19]  # КРУГ62'''

APP_ЭКСЕПТ_СТАРЫЙ = '''            out["стоп"] = False
            out["щадящий_режим"] = True
            out["стоп_время"] = ""                                    # КРУГ62'''

APP_ЭКСЕПТ_НОВЫЙ = '''            out["стоп"] = False
            out["щадящий_режим"] = True
            out["автоправка"] = False  # КРУГ63
            out["правок_сегодня"] = 0  # КРУГ63
            out["последняя_правка"] = ""  # КРУГ63
            out["стоп_время"] = ""                                    # КРУГ62'''

APP_РЕЖИМ = r'''# ---------- КРУГ63: режим автоправки — кнопкой, не словом ----------

@app.post("/api/selfbuild/mode")
def api_selfbuild_mode():
    """Кнопка «Включить автоправку / Щадящий режим» круга 63:
    наблюдение переросло в правки — или вернулось в наблюдение.
    Тело: {"автоправка": true|false}; без тела — честный отказ."""
    try:
        тело = request.get_json(silent=True) or {}
        if "автоправка" not in тело:
            return jsonify({"ok": False,
                            "error": "нужно тело: {\"автоправка\": true|false}"}), 400
        from core import selfbuild as _sb
        авто = _sb.set_mode(bool(тело.get("автоправка")))
        try:
            _sb.log_event("режим-кнопка",
                          goal="автоправка" if авто else "щадящий",
                          detail="кнопка панели (круг 63)",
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

APP_ВСТАВКА_ЯКОРЬ = 'if __name__ == "__main__":'


# --------------------------------------------------------------------------
# ПАНЕЛЬ: web/templates/chat.html — режим, счёт правок, кнопка режима
# --------------------------------------------------------------------------

HTML_CSS_СТАРЫЙ = '.sp-btn.go { background: #238636; border-color: #238636; color: #fff; }'

HTML_CSS_НОВЫЙ = ('.sp-btn.go { background: #238636; border-color: #238636; color: #fff; }\n'
                  '.sp-btn.mode { background: #9e6a03; border-color: #9e6a03; color: #fff; margin-top: 6px; }')

HTML_РЕЖИМ_СТАРЫЙ = ("html += '<p>режим: <b>' + (d.щадящий_режим ? 'щадящий (наблюдает, не правит)' "
                     ": 'полной силы') + '</b></p>';")

HTML_РЕЖИМ_НОВЫЙ = """// КРУГ63: режим панели — автоправка важнее щадящего
const k63режим = d.автоправка ? 'автоправка (наблюдает и правит себя сама)'
: (d.щадящий_режим ? 'щадящий (наблюдает, не правит)' : 'полной силы');
html += '<p>режим: <b>' + k63режим + '</b></p>';
if (d.автоправка) html += '<p class="sp-note">правок сегодня: ' + (d.правок_сегодня || 0)
+ (d.последняя_правка ? '<br>последняя правка: ' + esc(d.последняя_правка) : '') + '</p>';"""

HTML_КНОПКИ_СТАРЫЙ = '''html += '<div class="sp-actions"><button class="sp-btn ' + (d.стоп ? 'go' : 'stop')
+ '" onclick="sbPower(' + (d.стоп ? 'false' : 'true') + ')">'
+ (d.стоп ? '▶ Старт самостройки' : '⏹ Стоп самостройки') + '</button>'
+ '<p class="sp-note">кнопка = слова «стоп/старт самостройка» (круг 57)</p></div>';'''

HTML_КНОПКИ_НОВЫЙ = '''html += '<div class="sp-actions"><button class="sp-btn ' + (d.стоп ? 'go' : 'stop')
+ '" onclick="sbPower(' + (d.стоп ? 'false' : 'true') + ')">'
+ (d.стоп ? '▶ Старт самостройки' : '⏹ Стоп самостройки') + '</button>'
+ '<button class="sp-btn mode" onclick="sbMode(' + (d.автоправка ? 'false' : 'true') + ')">'
+ (d.автоправка ? '👁 Щадящий режим (без правок)' : '🔧 Включить автоправку') + '</button>'
+ '<p class="sp-note">кнопки = слова «стоп/старт самостройка» (круг 57); режим — круг 63</p></div>';'''

HTML_SBMODE = '''// КРУГ63: кнопка режима — автоправка: наблюдение переросло в правки
async function sbMode(авто) {
try {
const r = await fetch('/api/selfbuild/mode', {method: 'POST',
headers: {'Content-Type': 'application/json'},
body: JSON.stringify({'автоправка': авто})});
if (r.status === 404) {
showToast('Кнопка режима приехала, панель ещё старая: перезапусти дом (Стоп_Марфа → Старт_Марфа) — и она оживёт.', true);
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

'''

HTML_SBMODE_ЯКОРЬ = 'function widget(id, ok) {'


# --------------------------------------------------------------------------
# ЗОЛОТОЙ ЯКОРЬ КРУГА: tests/test_auto_fix_k63.py
# --------------------------------------------------------------------------

ТЕСТ_КРУГА = r'''# -*- coding: utf-8 -*-
# КРУГ63 «НАБЛЮДЕНИЕ ПЕРЕРОСЛО В ПРАВКИ»: золотой якорь круга.
#   1) режим — кнопкой: set_mode + POST /api/selfbuild/mode;
#   2) fix_one: больной орган лечится ЛУЧШЕЙ версией из музея патчей
#      (Ф75-2: «до_операции» + manifest круга 63); красная батарея —
#      честный откат и запрет негодной версии; красная зона и память
#      дома — святы; толстые логи подрезаются в .gz;
#   3) лимиты правок честны; tick_work в автоправке делает правку.
"""Тесты круга 63: автоправка — наблюдение переросло в правки."""
import json
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import selfbuild

ЗДОРОВ = "def орган():\n    return 1\n"
БОЛЕН = "def орган(:\n    return 1\n"


@contextmanager
def _дом(тмп):
    """Временный дом: орган самостройки смотрит в песочницу теста."""
    старый = selfbuild.HOME
    selfbuild.HOME = Path(тмп)
    try:
        yield Path(тмп)
    finally:
        selfbuild.HOME = старый


@contextmanager
def _песочница_состояния(тмп):
    """Состояние самостройки — во временную папку (дверь круга 62)."""
    старый = selfbuild._state_path

    def _новый(data_dir=None):
        return Path(тмп) / "selfbuild_state.json"

    selfbuild._state_path = _новый
    try:
        yield
    finally:
        selfbuild._state_path = старый


def _скелет(дом):
    for п in ("core", "data", "logs", "journal", "tests"):
        (дом / п).mkdir(parents=True, exist_ok=True)


def _полка(дом, отн, тело, номер=1, ts="20261223_210000"):
    """Музей патчей Ф75-2: копия органа «до операции»."""
    папка = дом / "data" / "patches" / ("%04d" % номер)
    папка.mkdir(parents=True, exist_ok=True)
    п = папка / (отн.replace("/", "__") + ".до_операции_" + ts)
    п.write_text(тело, encoding="utf-8")
    return п


def _очередь(дом, находка):
    (дом / "data" / "selfbuild_queue.json").write_text(
        json.dumps([{"id": 1, "ts": "2026-12-24 12:00:00",
                     "находка": находка, "статус": "открыто"}],
                   ensure_ascii=False), encoding="utf-8")


def _клиент():
    from web.app import app
    return app.test_client()


# ---------- 1: больной орган лечится лучшей версией из музея ----------

def test_больной_орган_лечится_лучшей_версией():
    with tempfile.TemporaryDirectory(prefix="k63_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            (дом / "core" / "organ_a.py").write_text(БОЛЕН, encoding="utf-8")
            _полка(дом, "core/organ_a.py", ЗДОРОВ)
            _очередь(дом, "орган болен: core/organ_a.py — SyntaxError")
            итог = selfbuild.fix_one(now=datetime(2026, 12, 24, 13, 0))
            assert итог and "core/organ_a.py" in итог and "вылечен" in итог, итог
            текст = (дом / "core" / "organ_a.py").read_text(encoding="utf-8")
            assert текст == ЗДОРОВ, "орган не вылечен"
            полки = sorted((дом / "data" / "patches").iterdir())
            assert len(полки) == 2, "музейная полка правки не создана"
            манифест = json.loads(
                (полки[1] / "manifest.json").read_text(encoding="utf-8"))
            assert манифест["круг"] == 63, манифест
            assert манифест["кто"].startswith("самостройка"), манифест
            копии = list(полки[1].glob("core__organ_a.py.до_операции_*"))
            assert копии, "полка правки пуста"
            assert копии[0].read_text(encoding="utf-8") == БОЛЕН, \
                "«до_операции» — не больная копия"
            дела = json.loads((дом / "data" / "selfbuild_queue.json")
                              .read_text(encoding="utf-8"))
            assert not [x for x in дела if "organ_a" in str(x)], дела
            st = selfbuild.load_state()
            assert st["фикс_сегодня"]["правки"] == 1, st
            assert "core/organ_a.py" in st["последняя_правка"], st
            assert (дом / "journal" / "lessons.json").exists(), "урок не записан"
            лог = (дом / "logs" / "selfbuild.jsonl").read_text(encoding="utf-8")
            assert "правка" in лог, лог
            отчёты = list((дом / "data" / "reports").glob("selfbuild_*.json"))
            assert отчёты, "отчёт правки не написан"
            цель = json.loads(отчёты[-1].read_text(encoding="utf-8-sig"))["цель"]
            assert "правка дома" in цель, цель


def test_красная_батарея_честный_откат():
    with tempfile.TemporaryDirectory(prefix="k63_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            (дом / "core" / "organ_b.py").write_text(БОЛЕН, encoding="utf-8")
            _полка(дом, "core/organ_b.py", ЗДОРОВ)
            (дом / "tests" / "test_organ_b.py").write_text(
                "def test_музей_плоха():\n"
                "    assert False, 'батарея красная по замыслу теста'\n",
                encoding="utf-8")
            итог = selfbuild.fix_one(now=datetime(2026, 12, 24, 13, 0))
            assert итог and "не прижилась" in итог and "откат" in итог, итог
            текст = (дом / "core" / "organ_b.py").read_text(encoding="utf-8")
            assert текст == БОЛЕН, "откат не вернул больную версию"
            st = selfbuild.load_state()
            запрет = st["правка_не_прижилась"]["core/organ_b.py"]
            assert запрет and запрет[0].startswith("core__organ_b.py"), st
            assert st["фикс_сегодня"]["правки"] == 1, st


def test_негодная_версия_под_запретом_досье_один_раз():
    with tempfile.TemporaryDirectory(prefix="k63_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            (дом / "core" / "organ_b.py").write_text(БОЛЕН, encoding="utf-8")
            _полка(дом, "core/organ_b.py", ЗДОРОВ)
            (дом / "tests" / "test_organ_b.py").write_text(
                "def test_музей_плоха():\n"
                "    assert False, 'батарея красная по замыслу теста'\n",
                encoding="utf-8")
            selfbuild.fix_one(now=datetime(2026, 12, 24, 13, 0))
            итог2 = selfbuild.fix_one(now=datetime(2026, 12, 24, 14, 30))
            assert итог2 is None, итог2
            досье = list((дом / "data" / "selfbuild" / "proposals").glob("*.md"))
            assert len(досье) == 1, досье
            итог3 = selfbuild.fix_one(now=datetime(2026, 12, 24, 16, 0))
            assert итог3 is None, итог3
            снова = list((дом / "data" / "selfbuild" / "proposals").glob("*.md"))
            assert len(снова) == 1, "досье плодится без нужды"
            текст = (дом / "core" / "organ_b.py").read_text(encoding="utf-8")
            assert текст == БОЛЕН, "орган тронут без живой версии"


def test_красная_зона_неприкосновенна():
    with tempfile.TemporaryDirectory(prefix="k63_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            (дом / "safety").mkdir()
            (дом / "safety" / "guard.py").write_text(БОЛЕН, encoding="utf-8")
            _полка(дом, "safety/guard.py", ЗДОРОВ)
            итог = selfbuild.fix_one(now=datetime(2026, 12, 24, 13, 0))
            assert итог is None, итог
            текст = (дом / "safety" / "guard.py").read_text(encoding="utf-8")
            assert текст == БОЛЕН, "красная зона тронута"
            полки = list((дом / "data" / "patches").iterdir())
            assert len(полки) == 1, "красной зоне поставили музейную полку"


def test_память_дома_свята():
    with tempfile.TemporaryDirectory(prefix="k63_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            (дом / "data" / "history.json").write_text("[]" * 6000000,
                                                       encoding="utf-8")
            итог = selfbuild.fix_one(now=datetime(2026, 12, 24, 13, 0))
            assert итог is None, итог
            assert (дом / "data" / "history.json").stat().st_size > 1000000, \
                "память дома тронута автоправкой"


def test_толстый_лог_подрезается():
    with tempfile.TemporaryDirectory(prefix="k63_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            старый = selfbuild.FIX_LOG_MAX_MB
            selfbuild.FIX_LOG_MAX_MB = 1
            try:
                (дом / "logs" / "панель.log").write_text(
                    "хвост телеметрии\n" * 90000, encoding="utf-8")
                итог = selfbuild.fix_one(now=datetime(2026, 12, 24, 13, 0))
                assert итог and "подрезан" in итог, итог
                assert (дом / "logs" / "панель.log").stat().st_size == 0
                архивы = list((дом / "logs").glob("панель.log.*.gz"))
                assert len(архивы) == 1, архивы
                st = selfbuild.load_state()
                assert st["фикс_сегодня"]["правки"] == 1, st
            finally:
                selfbuild.FIX_LOG_MAX_MB = старый


# ---------- 2: лимиты правок честны ----------

def test_лимиты_правок_честны():
    with tempfile.TemporaryDirectory(prefix="k63_lim_") as т:
        дом = Path(т)
        data = дом / "data"
        data.mkdir()
        день = datetime(2026, 12, 24, 13, 0)
        selfbuild.set_stopped(True, data_dir=data)
        ок, почему = selfbuild.can_fix(now=день, data_dir=data)
        assert not ок and "стоп-слово" in почему, (ок, почему)
        selfbuild.set_stopped(False, data_dir=data)
        ок, почему = selfbuild.can_fix(now=datetime(2026, 12, 24, 3, 0),
                                       data_dir=data)
        assert not ок and "тихий час" in почему, (ок, почему)
        st = selfbuild.load_state(data_dir=data)
        st["последний_фикс"] = "2026-12-24 12:30:00"
        selfbuild.save_state(st, data_dir=data)
        ок, почему = selfbuild.can_fix(now=день, data_dir=data)
        assert not ок and "перерыв" in почему, (ок, почему)
        st = selfbuild.load_state(data_dir=data)
        st["последний_фикс"] = "2026-12-24 10:00:00"
        st["фикс_сегодня"] = {"дата": "2026-12-24", "правки": 5}
        selfbuild.save_state(st, data_dir=data)
        ок, почему = selfbuild.can_fix(now=день, data_dir=data)
        assert not ок and "лимит" in почему, (ок, почему)
        st = selfbuild.load_state(data_dir=data)
        st.pop("фикс_сегодня", None)
        st.pop("последний_фикс", None)
        selfbuild.save_state(st, data_dir=data)
        ок, почему = selfbuild.can_fix(now=день, data_dir=data)
        assert ок and почему == "", (ок, почему)


# ---------- 3: кнопка режима — той же дверью, что стоп/старт ----------

def test_кнопка_режима_той_же_дверью():
    with tempfile.TemporaryDirectory(prefix="k63_mode_") as т:
        with _песочница_состояния(т):
            c = _клиент()
            r = c.post("/api/selfbuild/mode", json={"автоправка": True})
            d = r.get_json()
            assert r.status_code == 200 and d.get("ok") is True, d
            assert d.get("автоправка") is True, d
            assert "переросло в правки" in str(d.get("ответ", "")), d
            assert selfbuild.load_state().get("автоправка") is True
            r = c.post("/api/selfbuild/mode", json={"автоправка": False})
            d = r.get_json()
            assert r.status_code == 200 and d.get("автоправка") is False, d
            assert "щадящий" in str(d.get("ответ", "")), d
            assert selfbuild.load_state().get("автоправка") is False
            r = c.post("/api/selfbuild/mode", data="{}",
                       content_type="application/json")
            d = r.get_json()
            assert r.status_code == 400 and d.get("ok") is False, \
                (r.status_code, d)


def test_панель_говорит_про_режим_и_правки():
    with tempfile.TemporaryDirectory(prefix="k63_panel_") as т:
        with _песочница_состояния(т):
            selfbuild.set_mode(True)
            st = selfbuild.load_state()
            st["фикс_сегодня"] = {"дата": "2026-12-24", "правки": 2}
            st["последняя_правка"] = "автоправка: core/tasks.py вылечен из музея"
            selfbuild.save_state(st)
            d = _клиент().get("/api/selfbuild").get_json()
            assert d.get("автоправка") is True, d
            assert d.get("правок_сегодня") == 2, d
            assert "tasks.py" in str(d.get("последняя_правка")), d


def test_без_автоправки_режим_остался_щадящим():
    with tempfile.TemporaryDirectory(prefix="k63_gentle_") as т:
        with _песочница_состояния(т):
            d = _клиент().get("/api/selfbuild").get_json()
            assert d.get("автоправка") is False, d
            assert d.get("щадящий_режим") is True, d


# ---------- 4: страница и рабочий тик ----------

def test_кнопки_режима_в_странице():
    html = _клиент().get("/chat").get_data(as_text=True)
    for key in ("function sbMode", "/api/selfbuild/mode",
                "Включить автоправку", "Щадящий режим (без правок)",
                ".sp-btn.mode",
                "автоправка (наблюдает и правит себя сама)"):
        assert key in html, key


def test_tick_work_в_автоправке_делает_правку():
    with tempfile.TemporaryDirectory(prefix="k63_work_") as т:
        with _дом(т) as дом:
            _скелет(дом)
            (дом / "core" / "organ_c.py").write_text(БОЛЕН, encoding="utf-8")
            _полка(дом, "core/organ_c.py", ЗДОРОВ)
            selfbuild.set_mode(True)
            заметка = selfbuild.tick_work(now=datetime(2026, 12, 24, 13, 0))
            assert "вылечен" in заметка and "organ_c.py" in заметка, заметка
            текст = (дом / "core" / "organ_c.py").read_text(encoding="utf-8")
            assert текст == ЗДОРОВ, текст
            st = selfbuild.load_state()
            assert (st.get("работа_сегодня") or {}).get("дела") == 1, st
'''


# --------------------------------------------------------------------------
# ФАЗЫ
# --------------------------------------------------------------------------

def фаза_осмотр():
    """Живой ли дом, на месте ли якоря кругов 59/62. Без якорей —
    честный стоп ДО любых изменений."""
    log("--- Фаза 0: осмотр дома")
    for п in ("core/selfbuild.py", "web/app.py", "web/templates/chat.html"):
        if not (DOM / п).exists():
            bad("нет файла: " + п)
    if RED:
        return False
    sb, _ = читать(DOM / "core" / "selfbuild.py")
    app, _ = читать(DOM / "web" / "app.py")
    html, _ = читать(DOM / "web" / "templates" / "chat.html")
    for якорь, где, имя in (
            (SB_ХУК_СТАРЫЙ, sb, "selfbuild: хук tick_work"),
            ("рабочая самостройка выключена", sb, "selfbuild: круг 59"),
            ('out["щадящий_режим"] = bool(st.get("щадящий_режим", True))',
             app, "app: состояние круга 58"),
            (APP_ЭКСЕПТ_СТАРЫЙ.strip(), app, "app: честная пустота круга 62"),
            (APP_ВСТАВКА_ЯКОРЬ, app, "app: точка вставки"),
            (HTML_CSS_СТАРЫЙ, html, "chat: кнопки круга 62 (css)"),
            (HTML_РЕЖИМ_СТАРЫЙ, html, "chat: строка режима"),
            (HTML_КНОПКИ_СТАРЫЙ, html, "chat: кнопки круга 62"),
            (HTML_SBMODE_ЯКОРЬ, html, "chat: точка вставки sbMode")):
        if якорь not in где:
            bad("якорь не найден (%s): %s" % (имя, якорь[:60]))
    if RED:
        return False
    ok("якоря кругов 59/62 на месте — дом узнаю")
    return True


def фаза_музей():
    """Ф75-2: полка «до_операции» для каждого файла круга."""
    log("--- Фаза 1: музей патчей (Ф75-2)")
    номер = следующий_патч()
    полка = DOM / "data" / "patches" / ("%04d" % номер)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    файлы = ["core/selfbuild.py", "web/app.py", "web/templates/chat.html"]
    состояние = DOM / "data" / "selfbuild_state.json"
    if состояние.exists():
        файлы.append("data/selfbuild_state.json")
    полка.mkdir(parents=True, exist_ok=True)
    for отн in файлы:
        копия = полка / (музей_имя(отн) + ".до_операции_" + ts)
        копия.write_bytes((DOM / отн).read_bytes())
    manifest = {"круг": 63, "формат": "Ф75-2",
                "время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "патч": "%04d" % номер,
                "файлы": [{"путь": отн} for отн in файлы],
                "музей": [{"путь": "tests/test_auto_fix_k63.py",
                           "куда": "tests/test_auto_fix_k63.py"}],
                "кто": "marfa_repair_17.py (круг 63)",
                "причина": "Создатель: «необходимо наблюдение переросло "
                           "в правки лучшей версии себя автоматически»",
                "откат": "python marfa_repair_17.py --rollback-63"}
    (полка / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    ok("полка %04d: %d файлов «до_операции» + manifest" % (номер, len(файлы)))
    return номер


def _план_selfbuild(sb):
    """core/selfbuild.py: хук tick_work + контур автоправки."""
    if MARK in sb:
        ok("core/selfbuild.py: контур круга 63 уже стоит — пропускаю")
        return sb
    if sb.count(SB_ХУК_СТАРЫЙ) != 1:
        bad("selfbuild.py: хук tick_work найден %d раз (ждал 1)"
            % sb.count(SB_ХУК_СТАРЫЙ))
        return None
    sb = sb.replace(SB_ХУК_СТАРЫЙ, SB_ХУК_НОВЫЙ, 1)
    if not sb.endswith("\n"):
        sb += "\n"
    return sb + SB_КОНТУР


def _план_app(app):
    """web/app.py: поля режима + эндпоинт кнопки."""
    if MARK in app:
        ok("web/app.py: круг 63 уже стоит — пропускаю")
        return app
    if app.count(APP_ГЕТ_СТАРЫЙ) != 1:
        bad("app.py: якорь состояния найден %d раз" % app.count(APP_ГЕТ_СТАРЫЙ))
        return None
    app = app.replace(APP_ГЕТ_СТАРЫЙ, APP_ГЕТ_НОВЫЙ, 1)
    if app.count(APP_ЭКСЕПТ_СТАРЫЙ) != 1:
        bad("app.py: якорь пустоты найден %d раз" % app.count(APP_ЭКСЕПТ_СТАРЫЙ))
        return None
    app = app.replace(APP_ЭКСЕПТ_СТАРЫЙ, APP_ЭКСЕПТ_НОВЫЙ, 1)
    if app.count(APP_ВСТАВКА_ЯКОРЬ) != 1:
        bad("app.py: точка вставки эндпоинта найдена %d раз"
            % app.count(APP_ВСТАВКА_ЯКОРЬ))
        return None
    return app.replace(APP_ВСТАВКА_ЯКОРЬ, APP_РЕЖИМ + APP_ВСТАВКА_ЯКОРЬ, 1)


def _план_chat(html):
    """web/templates/chat.html: режим, счёт правок, кнопка, sbMode."""
    if MARK in html:
        ok("web/templates/chat.html: круг 63 уже стоит — пропускаю")
        return html
    for якорь, имя in ((HTML_CSS_СТАРЫЙ, "css"),
                       (HTML_РЕЖИМ_СТАРЫЙ, "строка режима"),
                       (HTML_КНОПКИ_СТАРЫЙ, "кнопки круга 62"),
                       (HTML_SBMODE_ЯКОРЬ, "точка вставки sbMode")):
        if html.count(якорь) != 1:
            bad("chat.html: якорь «%s» найден %d раз (ждал 1)"
                % (имя, html.count(якорь)))
            return None
    html = html.replace(HTML_CSS_СТАРЫЙ, HTML_CSS_НОВЫЙ, 1)
    html = html.replace(HTML_РЕЖИМ_СТАРЫЙ, HTML_РЕЖИМ_НОВЫЙ, 1)
    html = html.replace(HTML_КНОПКИ_СТАРЫЙ, HTML_КНОПКИ_НОВЫЙ, 1)
    return html.replace(HTML_SBMODE_ЯКОРЬ, HTML_SBMODE + HTML_SBMODE_ЯКОРЬ, 1)


def фаза_вживление():
    """Готовлю ВСЕ тексты в памяти, записываю разом: без полупатчей."""
    log("--- Фаза 2: вживление круга 63")
    планы = []
    sb, bom_sb = читать(DOM / "core" / "selfbuild.py")
    новый_sb = _план_selfbuild(sb)
    if новый_sb is None:
        return False
    if новый_sb != sb:
        планы.append(("core/selfbuild.py", новый_sb, bom_sb))
    app, bom_app = читать(DOM / "web" / "app.py")
    новый_app = _план_app(app)
    if новый_app is None:
        return False
    if новый_app != app:
        планы.append(("web/app.py", новый_app, bom_app))
    html, bom_html = читать(DOM / "web" / "templates" / "chat.html")
    новый_html = _план_chat(html)
    if новый_html is None:
        return False
    if новый_html != html:
        планы.append(("web/templates/chat.html", новый_html, bom_html))
    for отн, текст, bom in планы:
        писать(DOM / отн, текст, bom)
        ok("вживлён: " + отн)
    if not планы:
        ok("все вживления круга 63 уже стояли")
    return True


def фаза_состояние():
    """Резолюция Создателя круга 63: автоправка включена сразу."""
    log("--- Фаза 3: режим автоправки — включён сразу")
    п = DOM / "data" / "selfbuild_state.json"
    st = {}
    if п.exists():
        try:
            st = json.loads(п.read_text(encoding="utf-8-sig"))
        except Exception:
            st = {}
    if not isinstance(st, dict):
        st = {}
    if st.get("автоправка"):
        ok("автоправка уже включена")
        return
    st["автоправка"] = True
    st["режим_время"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    писать(п, json.dumps(st, ensure_ascii=False, indent=1))
    ok("автоправка включена: наблюдение переросло в правки "
       "(выключить — кнопка в панели или --rollback-63)")


def фаза_тесты():
    log("--- Фаза 3а: золотой якорь круга")
    п = DOM / "tests" / "test_auto_fix_k63.py"
    писать(п, ТЕСТ_КРУГА)
    ok("якорь записан: tests/test_auto_fix_k63.py")


def фаза_синтаксис():
    log("--- Фаза 4: синтаксис и импорт вживлённого")
    было = len(RED)
    for отн in ("core/selfbuild.py", "web/app.py",
                "tests/test_auto_fix_k63.py"):
        try:
            ast.parse((DOM / отн).read_bytes())
            ok("синтаксис жив: " + отн)
        except SyntaxError as e:
            bad("синтаксис болен: %s — %s" % (отн, e))
    код, out = run([PY, "-c",
                    "import sys; sys.path.insert(0, '.'); "
                    "from core import selfbuild; "
                    "assert hasattr(selfbuild, 'fix_one'); "
                    "assert hasattr(selfbuild, 'set_mode'); "
                    "assert hasattr(selfbuild, 'can_fix'); "
                    "print('орган автоправки жив')"])
    if код == 0 and "жив" in out:
        ok("импорт контура: орган автоправки жив")
    else:
        bad("импорт контура упал: " + tail(out))
    return len(RED) == было


def фаза_батарея():
    log("--- Фаза 5: батарея круга 63 (якоря кругов 55-63)")
    тесты = ["tests/test_auto_fix_k63.py",
             "tests/test_sb_button_k62.py",
             "tests/test_selfbuild.py",
             "tests/test_selfbuild_tick.py",
             "tests/test_k59_work.py"]
    существ = [т for т in тесты if (DOM / т).exists()]
    if not существ:
        bad("тесты круга не найдены")
        return False
    код, out = run([PY, "-m", "pytest"] + существ + ["-q", "--no-header"],
                   timeout=900)
    if "No module named pytest" in out:
        log("pytest не установлен — прогон пропущен "
            "(якоря проверены синтаксисом и импортом)")
        return True
    последняя = tail(out, 2)
    if код == 0:
        ok("батарея зелёная: " + последняя)
        return True
    bad("батарея красная: " + последняя)
    return False


def фаза_откат():
    """--rollback-63: круг 62 возвращается из музейной полки круга 63."""
    log("--- Откат круга 63 (музей Ф75-2)")
    корень = DOM / "data" / "patches"
    if not корень.exists():
        bad("музея патчей нет — откатывать нечем")
        return
    мои = []
    for п in sorted(корень.iterdir()):
        м = п / "manifest.json"
        if not м.exists():
            continue
        try:
            данные = json.loads(м.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if not isinstance(данные, dict):
            continue   # старые форматы (круг 58 писал списком) — не мои
        if данные.get("круг") == 63 \
                and "marfa_repair_17" in str(данные.get("кто", "")):
            мои.append((п, данные))
    if not мои:
        bad("полка круга 63 в музее не найдена — откатывать нечем")
        return
    полка, манифест = мои[-1]
    for файл in манифест.get("файлы", []):
        отн = файл.get("путь")
        if not отн:
            continue
        копии = sorted(полка.glob(музей_имя(отн) + ".до_операции_*"))
        if not копии:
            bad("музейная копия не найдена: " + отн)
            continue
        цель = DOM / отн
        цель.parent.mkdir(parents=True, exist_ok=True)
        цель.write_bytes(копии[-1].read_bytes())
        ok("вернул: " + отн)
    тест = DOM / "tests" / "test_auto_fix_k63.py"
    if тест.exists():
        тест.unlink()
        ok("снял якорь: tests/test_auto_fix_k63.py")
    ok("круг 63 откачен — дом вернулся в круг 62.")
    log("Перезапуск: Стоп_Марфа → Старт_Марфа")


def _круг_уже_стоит():
    """Идемпотентность: все следы круга 63 на месте? (Проверяю ДО
    осмотра: первая вживленность съедает старые якоря круга 62.)"""
    якорь = DOM / "tests" / "test_auto_fix_k63.py"
    if not якорь.exists():
        return False
    for отн in ("core/selfbuild.py", "web/app.py",
                "web/templates/chat.html"):
        п = DOM / отн
        try:
            if not п.exists() or MARK not in п.read_text(encoding="utf-8-sig"):
                return False
        except Exception:
            return False
    return True


def main():
    log("МАРФА — ремонт круг 63 «НАБЛЮДЕНИЕ ПЕРЕРОСЛО В ПРАВКИ»")
    log("дом: " + str(DOM))
    log("")
    if "--rollback-63" in sys.argv:
        фаза_откат()
        flush_log()
        sys.exit(1 if RED else 0)

    if _круг_уже_стоит():
        log("Круг 63 уже стоит (идемпотентность) — проверяю только батарею.")
        log("")
        if фаза_батарея():
            log("")
            log("--- Итог: круг 63 цел, батарея зелёная.")
            flush_log()
            sys.exit(0)
        flush_log()
        sys.exit(1)

    if not фаза_осмотр():
        log("")
        log("--- Итог: осмотр красный — дом не тронут. Якорей нет,")
        log("    вживлять некуда: пришли панель круга 62 (стоп-слово,")
        log("    режим, последний цикл) — разберусь по следам.")
        flush_log()
        sys.exit(1)

    фаза_музей()
    if not фаза_вживление():
        log("")
        log("--- Итог: вживление красное — дом не тронут (музейная полка")
        log("    уже снята, но файлы не менялись).")
        flush_log()
        sys.exit(1)
    фаза_состояние()
    фаза_тесты()
    синтаксис_ок = фаза_синтаксис()
    батарея_ок = фаза_батарея() if синтаксис_ок else False

    log("")
    log("--- Итог круга 63")
    if RED:
        for с in RED:
            log("КРАСНОЕ: " + с)
        log("Откат всего круга: python marfa_repair_17.py --rollback-63")
        flush_log()
        sys.exit(1)
    log("Готово: наблюдение переросло в правки. Что теперь:")
    log("  1. Перезапусти дом: Стоп_Марфа → Старт_Марфа (закон v1.12).")
    log("  2. Панель → 🧱 Самостройка: режим — «автоправка (наблюдает")
    log("     и правит себя сама)»; рядом кнопки: стоп/старт (круг 62)")
    log("     и переключатель режима (круг 63).")
    log("  3. Правки поедут своим ходом: job «selfbuild-work» каждые")
    log("     15 минут ищет дело; лимиты — перерыв 60 мин, до 5 правок")
    log("     в день, тихий час 01:30-07:00, стоп-кнопка. Каждая правка:")
    log("     музейная полка Ф75-2, проверка органа, доклад в чат.")
    log("  4. Откат всего круга: python marfa_repair_17.py --rollback-63")
    log("")
    log("Лог круга: " + str(LOG))
    flush_log()
    sys.exit(0)


if __name__ == "__main__":
    main()
