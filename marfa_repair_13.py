# -*- coding: utf-8 -*-
r"""
МАРФА — ремонт круг 59 «МАРФА РАБОТАЕТ, А НЕ ЖДЁТ» (24.12.2026,
marfa_repair_13.py; номер круга = номер скрипта + 46)

Жалоба Создателя перед кругом: «нам нужно чтоб Марфа не бездельничала,
а начинала работать над собой, при чём очень серьёзно; она вся в багах;
ей нужно ослабить стража; и чтоб она умела решать проблемы, а не уходила
в одно сообщение и ждала чего-то».

Три операции одним кругом:

  ОПЕРАЦИЯ А «СТРАЖ ОСЛАБЛЕН ДО КОНЦА» — core/repeat_guard.py
    Родной страж (жаккард 0.7 против последних 5 СВОИХ ответов) глушит
    мозг грубой фразой «Я уже это говорила. Спрашивай иначе», а фраза
    отказа сама ложится в историю и отравляет окно. Лечение круга 57
    закрепляю и дожимаю (обёртка в конце файла, родные тела целы):
    короткие ответы не судятся; фразы стража не судят и не судятся;
    после отказа — воздух; порог 0.85 по строке целиком; отказы живые,
    вращаются; каждое решение — в телеметрию logs/guard_k59.jsonl.
    Панель (web/app.py, разрез в _complete_turn) при повторе не
    отмахивается, а ПОДНИМАЕТ повтор в задачу («разобрать иначе») —
    страж стал входом в работу, а не глухой стеной.

  ОПЕРАЦИЯ Б «САМОСТРОЙКА РАБОТАЕТ ВСЕРЬЁЗ» — core/selfbuild.py
    Щадящее наблюдение (круг 57) остаётся, но рядом встаёт РАБОЧИЙ
    контур: каждый рабочий тик (расписание, каждые 15 минут) дом
    делает одно настоящее дело над собой — хвосты логов на Traceback,
    компиляция органов по кругу, телеметрия стража, здоровье диалога,
    рост данных. Находки -> уроки (журнал эволюционера), очередь дел
    data/selfbuild_queue.json, Traceback/мёртвый орган -> досье-предложение
    Создателю (data/selfbuild/proposals/NNN_*.md: что нашла, план
    лечения, зона риска). Своё код дом НЕ правит (закон ТЗ самостройки).
    Утренний аудит (09:15): ВСЕ органы, ВСЕ логи, батарея pytest,
    большой честный доклад в живой диалог. Лимиты: перерыв 30 минут,
    до 10 дел в день, тихий час 01:30-07:00, стоп-слово.

  ОПЕРАЦИЯ В «ЗАДАЧИ ДВИГАЮТСЯ САМИ» — core/tasks.py + расписание
    Деловая просьба Создателя («сделай», «проверь», «разбери»...)
    становится задачей со шагами (мозг отвечает по сути, дом работает).
    Расписание (job «tasks-step», каждые 3 минуты) двигает активную
    задачу по ОДНОМУ шагу: шаг делает мозг (короткий рабочий промпт),
    заметка ложится в задачу, прогресс — в живой диалог, финиш — с
    итогом. Одна активная задача за раз; лимит 40 шагов в день; ночью
    дом спит; «Стоп задача» — мгновенная отмена. Мозг молчит — задача
    честно ждёт (без выдумок), один доклад Создателю за три тихих шага.

Броня Ф75: бэкапы оперируемых файлов в data/patches/<NNNN>/ (номер —
следующий свободный), синтаксис-контроль после каждого разреза (сломался
— мгновенный возврат из бэкапа), новые тесты tests/test_k59_work.py +
батарея всего дома; батарея красная -> автоОткат ВСЕГО круга. Повторный
прогон безвреден: каждый разрез закрыт маркером «КРУГ59». BOM и концы
строк сохраняю. Живые службы не трогаю — правки оживут после
следующего перезапуска дома (Стоп/Старт Марфы).

Якоря беру ast-разведкой на месте (карта настоящего дома, коммит
3d3179c, сверена: repeat_guard.py — 39 строк, web/app.py _complete_turn
306-315, agent.py ПУТЬ 3 строка 3905 и progress.stage 3995,
schedule.py default_jobs 56-161). Если Создатель уже прогнал круги
57/58 — встраиваюсь РЯДОМ, не ломая их (обёртка 57 спит поверх моей,
стоп-слова 57 остаются, задачи/мост 58 едут как есть).

Запуск:
    python marfa_repair_13.py               (дом C:\Marfa)
    python marfa_repair_13.py D:\TestDom    (репетиция на копии)
    python marfa_repair_13.py --check       (только разведка, без правок)
    python marfa_repair_13.py --rollback    (вернуть всё из бэкапа круга)

Фазы (регламент круга):
    1. база жива          — импорт библиотек дома, целы ли органы
    2. предоперационная   — якоря ast, отпечатки; всё зелёное -> РАЗРЕШЕНА
    3. броня              — бэкапы + манифест data/patches/<NNNN>/
    4. операция           — шесть разрезов, каждый с синтаксис-контролем
    5. контракт + тесты   — разрезы на местах, новые тесты, батарея дома
    6. автоОткат (Ф75)    — батарея красная -> возврат всего круга
    7. урок + ИТОГ        — урок в журнал эволюционера, протокол в лог

Лог: logs/k59_repair_<дата_время>.log; rc=0 зелёный, rc=1 красный.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path


_k71_in_guard = False


def _k71_log_suspicion(_verdict):
    """К71 «СВОБОДА»: телеметрия стража — что он ХОТЕЛ бы зарубить.
    Улики Создателю, не отказ Марфе: до мозга блокировать нельзя
    (текста ответа ещё нет), дубль готового текста ловит закон
    после мозга. Ротация: последние 200 подозрений.
    """
    import json as _json, os as _os, time as _time
    _p = _os.path.join(r"C:\\Marfa", "data", "repeat_guard_stats.json")
    _e = []
    try:
        with open(_p, "r", encoding="utf-8") as _f:
            _d = _json.load(_f)
        if isinstance(_d, list):
            _e = _d
    except Exception:
        _e = []
    _e.append({"ts": _time.strftime("%Y-%m-%d %H:%M:%S"),
               "krug": "71-SVOBODA",
               "would_block": True,
               "verdict": str(_verdict)[:400]})
    _e = _e[-200:]
    _t = _p + ".tmp"
    try:
        with open(_t, "w", encoding="utf-8") as _f:
            _json.dump(_e, _f, ensure_ascii=False, indent=1)
        _os.replace(_t, _p)
    except Exception:
        pass




KRUG = 59
MARK = "КРУГ59"
DEFAULT_HOME = r"C:\Marfa"


# ------------------------------------------------------------------
# Лог круга: фазы, OK/!!, ИТОГ
# ------------------------------------------------------------------
class Log:
    def __init__(self, home: Path):
        папка = home / "logs"
        папка.mkdir(parents=True, exist_ok=True)
        имя = "k59_repair_%s.log" % time.strftime("%Y%m%d_%H%M%S")
        self.path = папка / имя
        self._f = open(self.path, "a", encoding="utf-8")
        self.ok_n = 0
        self.bang_n = 0

    def _stamp(self, строка):
        self._f.write(строка + "\n")
        self._f.flush()

    def title(self, строка):
        print("\n" + строка)
        self._stamp("\n" + строка)

    def phase(self, номер, имя):
        строка = "-- фаза %d: %s" % (номер, имя)
        print("\n" + строка)
        self._stamp("\n" + строка)

    def sub(self, имя):
        строка = "-- " + имя
        print(строка)
        self._stamp(строка)

    def ok(self, строка):
        self.ok_n += 1
        строка = "OK  " + строка
        print(строка)
        self._stamp(строка)

    def bang(self, строка):
        self.bang_n += 1
        строка = "!!  " + строка
        print(строка)
        self._stamp(строка)

    def note(self, строка):
        print("    " + строка)
        self._stamp("    " + строка)

    def close(self):
        self._f.close()


# ------------------------------------------------------------------
# Файлы: BOM и концы строк сохраняем, запись атомарная
# ------------------------------------------------------------------
def read_src(путь: Path):
    """(текст_в_\n, bom, eol, кодировка). BOM выведен, CRLF нормализован."""
    raw = путь.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    if bom:
        raw = raw[3:]
    текст = None
    for enc in ("utf-8", "cp1251"):
        try:
            текст = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if текст is None:
        текст = raw.decode("utf-8", errors="replace")
    eol = "\r\n" if "\r\n" in текст else "\n"
    return текст.replace("\r\n", "\n"), bom, eol


def write_src(путь: Path, текст, bom=False, eol="\n"):
    if eol == "\r\n":
        текст = текст.replace("\n", "\r\n")
    raw = текст.encode("utf-8")
    if bom:
        raw = b"\xef\xbb\xbf" + raw
    тмп = путь.with_suffix(путь.suffix + ".k59tmp")
    тмп.write_bytes(raw)
    os.replace(тмп, путь)


def syntax_ok(путь: Path):
    try:
        ast.parse(путь.read_bytes())
        return True, ""
    except SyntaxError as e:
        return False, "%s: %s (строка %s)" % (type(e).__name__, e.msg, e.lineno)


def sha256(путь: Path):
    return hashlib.sha256(путь.read_bytes()).hexdigest()[:16]


# ------------------------------------------------------------------
# Броня Ф75: бэкапы, манифест, откат
# ------------------------------------------------------------------
class Armor:
    def __init__(self, home: Path, log: Log, сухой=False):
        """сухой=True — правок не будет (всё уже стоит): новый патч-каталог
        не создаём, бэкапы не пишем; откат продолжает жить в старом.
        """
        self.home = home
        self.log = log
        self.сухой = сухой
        корень = home / "data" / "patches"
        if сухой:
            старейший = None
            if корень.exists():
                for м in корень.glob("*/manifest.json"):
                    try:
                        данные = json.loads(м.read_text(encoding="utf-8-sig"))
                    except Exception:
                        continue
                    if данные.get("круг") == KRUG and "файлы" in данные \
                            and данные["файлы"]:
                        if старейший is None or м.parent.name < старейший.parent.name:
                            старейший = м
            self.dir = старейший.parent if старейший else None
            self.штамп = time.strftime("%Y%m%d_%H%M%S")
            self.manifest = {"круг": KRUG, "сухой": True,
                             "файлы": [], "создано": []}
            self.путь_манифеста = None
            return
        корень.mkdir(parents=True, exist_ok=True)
        номер = 1
        for п in sorted(корень.glob("????")):
            try:
                номер = max(номер, int(п.name) + 1)
            except ValueError:
                continue
        self.dir = корень / ("%04d" % номер)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.штамп = time.strftime("%Y%m%d_%H%M%S")
        self.manifest = {"круг": KRUG, "время": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "патч": self.dir.name, "файлы": [], "создано": [],
                         "откат": "python marfa_repair_13.py --rollback"}
        self.путь_манифеста = self.dir / "manifest.json"

    def backup(self, относительный: str) -> bool:
        """Бэкап одного файла до первого изменения; сухой прогон — тихо да."""
        if self.сухой:
            return True
        п = self.home / относительный
        if not п.exists():
            self.log.bang("броня: нет файла для бэкапа %s" % относительный)
            return False
        запись = {"путь": относительный, "sha256_было": sha256(п)}
        уже = any(x["путь"] == относительный for x in self.manifest["файлы"])
        if not уже:
            для_отката = self.dir / (относительный.replace("/", "__")
                                     + ".до_операции_" + self.штамп)
            shutil.copy2(п, для_отката)
            self.manifest["файлы"].append(запись)
            self._save_manifest()
        return True

    def отметь_создан(self, относительный: str):
        if self.сухой:
            return
        if относительный not in self.manifest["создано"]:
            self.manifest["создано"].append(относительный)
            self._save_manifest()

    def rollback_файл(self, относительный: str):
        """Мгновенный возврат ОДНОГО файла (синтаксис сломался в операции)."""
        кандидат = list(self.dir.glob(
            относительный.replace("/", "__") + ".до_операции_*"))
        if not кандидат:
            self.log.note("броня: бэкапа для %s нет — файл не трогаю"
                          % относительный)
            return
        shutil.copy2(отсортируй_последний(кандидат),
                     self.home / относительный)
        self.log.note("броня: %s возвращён из бэкапа" % относительный)

    def _save_manifest(self):
        тмп = self.путь_манифеста.with_suffix(".tmp")
        тмп.write_text(json.dumps(self.manifest, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(тмп, self.путь_манифеста)

    def rollback(self):
        """Вернуть всё из бэкапов круга 59: по каждому файлу — САМОЕ СТАРОЕ
        касание круга (первый «до_операции»); созданные кругом — убрать.

        Смотрю ВСЕ патч-каталоги круга 59: повторные прогоны бэкапили уже
        латаные файлы — откату нужен именно первый снимок."""
        корень = self.home / "data" / "patches"
        снимки = {}
        создано = []
        if корень.exists():
            for д in sorted(корень.glob("????")):
                м = д / "manifest.json"
                if not м.exists():
                    continue
                try:
                    данные = json.loads(м.read_text(encoding="utf-8-sig"))
                except Exception:
                    continue
                if данные.get("круг") != KRUG:
                    continue
                for запись in (данные.get("файлы") or []):
                    путь = запись.get("путь")
                    if путь and путь not in снимки:
                        кандидат = list(д.glob(
                            путь.replace("/", "__") + ".до_операции_*"))
                        if кандидат:
                            снимки[путь] = отсортируй_последний(кандидат)
                for путь in (данные.get("создано") or []):
                    if путь not in создано:
                        создано.append(путь)
        вернуто, убрано = 0, 0
        for путь, снимок in снимки.items():
            цель = self.home / путь
            цель.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(снимок, цель)
            вернуто += 1
        for путь in создано:
            п = self.home / путь
            try:
                if п.exists():
                    текст = п.read_text(encoding="utf-8-sig", errors="replace")
                    if MARK in текст:
                        п.unlink()
                        убрано += 1
            except OSError:
                pass
        self.log.ok("автоОткат: возвращено файлов %d, убрано созданных %d"
                    % (вернуто, убрано))
        return вернуто


def отсортируй_последний(список):
    return sorted(список, key=lambda p: p.name)[-1]


# ------------------------------------------------------------------
# Разведка: якоря ast, карта целей
# ------------------------------------------------------------------
def найти_функцию(текст, имена):
    """Найти функцию/метод по имени: (имя_класса|None, старт, конец,
    отступ). Декораторы входят в диапазон."""
    дерево = ast.parse(текст)
    найдено = {}
    for верх in дерево.body:
        if isinstance(верх, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and верх.name in имена:
            найдено[верх.name] = (None, верх)
        elif isinstance(верх, ast.ClassDef):
            for член in верх.body:
                if isinstance(член, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and член.name in имена:
                    найдено[член.name] = (верх.name, член)
    out = {}
    for имя, (класс, узел) in найдено.items():
        старт = узел.lineno
        if узел.decorator_list:
            старт = min(старт, min(d.lineno for d in узел.decorator_list))
        отступ = len(строки_файла(текст)[узел.lineno - 1]) \
            - len(строки_файла(текст)[узел.lineno - 1].lstrip())
        out[имя] = {"класс": класс, "старт": старт, "конец": узел.end_lineno,
                    "отступ": отступ}
    return out


_КЭШ_СТРОК = {}


def строки_файла(текст):
    if id(текст) not in _КЭШ_СТРОК:
        _КЭШ_СТРОК[id(текст)] = текст.split("\n")
    return _КЭШ_СТРОК[id(текст)]


def есть_маркер(текст, маркер=MARK):
    return маркер in текст
# ===== ЧАСТЬ 2: встроенные тексты органов и разрезов =====

SELFBUILD_BASE = r'''# -*- coding: utf-8 -*-
"""Самостройка Марфы — орган саморемонта (круг 55, ТЗ «Самостройка Марфы»).

Дом сам чинит свой дом: зоны (зелёная/жёлтая/красная), лимиты
(перерыв 2 ч, не больше 3 в день), тихий час (01:30-07:00),
стоп-слово Создателя («Стоп самостройка»), песочница патчей,
отчёты, уроки и дневник. Сомнение — красная зона: безопасность
прежде ремонта.

Репетиция круга 57: тела 44-366 восстановлены дословно из карты
круга 56 (logs/k56_repair_20261223_001548.log); шапка до строки 43
реконструирована по константам той же карты.
"""
import json
import os
from datetime import datetime
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent

# ТЗ, п.3.2 — зоны: куда самостройке можно без спроса
GREEN_ZONE = ('data', 'journal', 'core/customtools', 'scripts')
YELLOW_ZONE = ('core', 'web', 'sensors', 'evolution')
RED_FILES = ('safety/guard.py', 'core/creator_gate.py', 'core/identity.py',
             'core/config.py', 'core/repeat_guard.py')
RED_DIRS = ('safety',)
INSTALL_MARKS = ('install', 'setup', 'установ')

# ТЗ, п.3.3 — лимиты и тихий час
COOLDOWN_HOURS = 2
MAX_PER_DAY = 3
QUIET_FROM_MIN = 90    # 01:30
QUIET_TO_MIN = 420     # 07:00

# урок-адаптер: ключи сорта/текста/времени в чужом журнале
LESSON_KIND_KEYS = ('kind', 'вид', 'тип')
LESSON_TEXT_KEYS = ('text', 'текст', 'урок', 'lesson')
LESSON_TIME_KEYS = ('ts', 'time', 'время', 'дата', 'date', 'when')


def _data(data_dir=None):
    return Path(data_dir) if data_dir else HOME / "data"


def _logs(logs_dir=None):
    return Path(logs_dir) if logs_dir else HOME / "logs"


def _journal(data_dir=None):
    base = _data(data_dir)
    return base.parent / "journal" / "lessons.json"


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


def quiet_now(now=None):
    now = now or datetime.now()
    t = now.hour * 60 + now.minute
    return QUIET_FROM_MIN <= t < QUIET_TO_MIN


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


def log_event(event, goal="", detail="", result="", logs_dir=None):
    p = _logs(logs_dir) / "selfbuild.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "событие": event, "цель": goal, "деталь": detail, "результат": result}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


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
        # КРУГ 57 (карта круга 56): в живом журнале списков много — «rules»
        # стоит раньше «lessons», и урок уезжал в правила дома. Сначала
        # ищу ключ «lessons», потом любой список (закон круга 55 для
        # чужих журналов без «lessons»).
        target = None
        for k, v in data.items():
            if isinstance(v, list) and str(k).strip().lower() == "lessons":
                target = v
                break
        if target is None:
            for v in data.values():
                if isinstance(v, list):
                    target = v
                    break
        if target is not None:
            target.append(entry)
            placed = True
        if not placed:
            data.setdefault("lessons", []).append(entry)
    else:
        data = [entry]
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return entry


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


def diary_line(text, day=None, data_dir=None):
    day = day or datetime.now()
    d = _data(data_dir) / "diary"
    d.mkdir(parents=True, exist_ok=True)
    p = d / (day.strftime("%Y-%m-%d") + ".md")
    with open(p, "a", encoding="utf-8") as f:
        f.write("- " + day.strftime("%H:%M") + " — " + text + "\n")
    return p.name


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
        done = ["полный контур (песочница + броня) приедет следующим кругом"]
        worked = "переход в рабочий режим"
    lesson = "самостройка: " + goal + " — " + worked
    if spot:
        lesson += "; недуг остаётся открытым до настоящего внедрения"
    rep = finish_cycle(goal, found, done, worked, lesson,
                       artifacts=[], data_dir=data_dir, logs_dir=logs_dir)
    return "цикл", rep
# <<< самостройка: контур цикла (круг 57)
'''

SELFBUILD_K59 = r'''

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
'''

TASKS_BASE = r'''# -*- coding: utf-8 -*-
"""Задачи дома: старт, шаги, финиш."""
import json
from pathlib import Path

_ФАЙЛ = Path(__file__).resolve().parent.parent / "data" / "tasks.json"


def _прочитать():
    try:
        данные = json.loads(_ФАЙЛ.read_text(encoding="utf-8-sig"))
    except Exception:
        данные = {"задачи": []}
    if not isinstance(данные, dict):
        данные = {"задачи": []}
    данные.setdefault("задачи", [])
    return данные


def _записать(данные):
    _ФАЙЛ.write_text(json.dumps(данные, ensure_ascii=False, indent=1), encoding="utf-8")


def start(название, шаги=None):
    """Новая задача: имя и список шагов."""
    данные = _прочитать()
    задача = {"название": str(название), "шаги": list(шаги or []), "готово": []}
    данные["задачи"].append(задача)
    _записать(данные)
    # КРУГ 58 (ТЗ «Живой диалог»): ход задачи — в живой диалог (мост)
    try:
        from core import dialog_bridge as _k58_db
        _k58_db.записать("задача «%s» начата (%d шагов)" % (
            str(название), len(задача.get("шаги") or [])),
            задача=str(название))
    except Exception:
        pass
    return задача


def step_done(название, шаг):
    """Отметить шаг выполненным."""
    данные = _прочитать()
    for задача in данные["задачи"]:
        if задача["название"] == название and шаг in задача["шаги"]:
            if шаг not in задача["готово"]:
                задача["готово"].append(шаг)
            _записать(данные)
            # КРУГ 58 (ТЗ «Живой диалог»): шаг задачи — в живой диалог (мост)
            try:
                from core import dialog_bridge as _k58_db
                _k58_db.записать("задача «%s»: шаг «%s» готов" % (
                    str(название), str(шаг)), задача=str(название))
            except Exception:
                pass
            return True
    return False


def finish(название, итог=""):
    """Закрыть задачу, вернуть карточку."""
    данные = _прочитать()
    for i, задача in enumerate(данные["задачи"]):
        if задача["название"] == название:
            карточка = данные["задачи"].pop(i)
            карточка["итог"] = итог
            _записать(данные)
            # КРУГ 58 (ТЗ «Живой диалог»): карточка закрытой задачи — в живой диалог
            try:
                from core import dialog_bridge as _k58_db
                _k58_db.записать("задача «%s» закрыта%s" % (
                    str(название), (": " + str(итог)) if итог else ""),
                    задача=str(название))
            except Exception:
                pass
            return карточка
    return None
'''

TASKS_K59 = r'''

# >>> задачи: ЖИВОЕ ДВИЖЕНИЕ (КРУГ59) — «решает, а не ждёт» >>>
# Жалоба Создателя: Марфа отвечает одним сообщением и ждёт чего-то.
# Теперь деловая просьба Создателя становится задачей со шагами, и
# расписание Ф75 (job «tasks-step», каждые 3 минуты) двигает её по
# одному шагу: шаг делает мозг, заметка ложится в задачу, прогресс —
# в живой диалог, финиш — с итогом. Одна активная задача за раз;
# лимит шагов в день; ночью дом спит — задачи ждут утра (как вопросы
# и полка). Мозг молчит — задача честно ждёт его, без выдумок.

import datetime as _dt
import json as _json
import os as _os
import re as _re

_ДЕЛОВЫЕ = _re.compile(
    r"(?:^|\s)(сделай|сделайте|начни|начните|выполни|выполните|почини|"
    r"почините|проверь|проверьте|разбери|разберите|наладь|напиши|напишите|"
    r"собери|приготовь|организуй|запусти|запустите|обнови|обновите|найди|"
    r"найдите|составь|спланируй|поручаю)(?:\s|$)", _re.IGNORECASE)
_ШАГИ_ПО_УМОЛЧАНИЮ = ("понять суть и собрать факты",
                      "найти решение и подготовить варианты",
                      "проверить решение и наметить результат",
                      "сформулировать итог для Создателя")
_МАКС_ШАГОВ_В_ДЕНЬ = 40
_ПОПЫТКИ_МОЗГА = 3


def _контроль_путь():
    return _ФАЙЛ.parent / "tasks_k59_state.json"


def _контроль():
    try:
        данные = _json.loads(_контроль_путь().read_text(encoding="utf-8-sig"))
    except Exception:
        данные = {}
    return данные if isinstance(данные, dict) else {}


def _контроль_записать(данные):
    try:
        п = _контроль_путь()
        п.parent.mkdir(parents=True, exist_ok=True)
        тмп = п.with_suffix(".tmp")
        тмп.write_text(_json.dumps(данные, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        _os.replace(тмп, п)
    except Exception:
        pass


def _сказать(текст, задача=None):
    """Доклад задач в самый живой диалог; сессий нет — тихо мимо."""
    try:
        from core.dialog import DialogStore
        папка = _ФАЙЛ.parent / "dialog"
        магазин = DialogStore(data_dir=папка)
        лучший, время = None, -1.0
        for п in магазин.dir.glob("session_*.json"):
            т = п.stat().st_mtime
            if т > время:
                лучший, время = п.stem[len("session_"):], т
        if not лучший:
            return False
        мета = {"src": "задачи"}
        if задача:
            мета["задача"] = str(задача)[:32]
        магазин.append(лучший, "assistant", str(текст)[:800], мета)
        return True
    except Exception:
        return False


def _мост_жив():
    """Мост круга 58 (dialog_bridge) уже докладывает шаги — не дублирую."""
    try:
        import core.dialog_bridge as м
        return callable(getattr(м, "записать", None))
    except Exception:
        return False


def активная():
    """Активная задача: шаги есть, не все готовы, не отменена."""
    for з in _прочитать()["задачи"]:
        if not isinstance(з, dict) or з.get("статус") == "отменена":
            continue
        шаги = з.get("шаги") or []
        готово = з.get("готово") or []
        if шаги and any(ш not in готово for ш in шаги):
            return з
    return None


def _шаг_индекс(з):
    """(номер первого неготового шага, всего шагов), 1-based."""
    шаги = з.get("шаги") or []
    готово = з.get("готово") or []
    for i, ш in enumerate(шаги, 1):
        if ш not in готово:
            return i, len(шаги)
    return len(шаги), len(шаги)


def _заметить(название, шаг, заметка):
    данные = _прочитать()
    for з in данные["задачи"]:
        if з.get("название") == название:
            з.setdefault("заметки", {})[str(шаг)] = str(заметка)[:600]
            _записать(данные)
            return True
    return False


def _итог_задачи(з):
    """Первая фраза последней заметки — честный итог работы."""
    заметки = з.get("заметки") or {}
    последний = ""
    for ш in (з.get("шаги") or []):
        if ш in заметки:
            последний = заметки[ш]
    фраза = ""
    for ч in последний.replace("!", ".").split("."):
        ч = ч.strip()
        if ч:
            фраза = ч
            break
    return (фраза[:200] or "шаги закрыты, итог в заметках задачи")


def _тихий_старт(название, шаги):
    """Завести задачу БЕЗ прогресс-записи в диалог.

    Для страж-мостика (on_repeat): его вызывает панель СЕРЕДИ хода,
    до записи user/assistant-ходов — мост круга 58 не должен писать
    прогресс в сессию в этот момент (сдвинет сквозную нумерацию
    круга 58). Ответ Марфы сам сообщает о задаче — прогресс-ход
    здесь лишний; шаги задачи доложатся своим чередом.
    """
    данные = _прочитать()
    задача = {"название": str(название), "шаги": list(шаги or []),
              "готово": []}
    данные["задачи"].append(задача)
    _записать(данные)
    return задача


def maybe_take_request(текст):
    """Деловая просьба Создателя -> задача со шагами; нет — None.

    Одна активная задача за раз: пока дом работает над просьбой, новые
    просьбы мозг обсуждает словами — очередь за спиной у Создателя не
    плодим. Вопросы (со «?») задачей не становятся: вопрос — это разговор.
    """
    т = str(текст or "").strip()
    if len(т) < 10 or т.endswith("?") or not _ДЕЛОВЫЕ.search(т):
        return None
    if активная() is not None:
        return None
    название = т[:120]
    з = start(название, list(_ШАГИ_ПО_УМОЛЧАНИЮ))
    подсказка = (
        "\n\n[Дом: просьба принята в работу как задача «%s» — подтверди "
        "одним предложением и отвечай по сути; работаю по шагам и докладываю "
        "о каждом.]" % название[:60])
    return {"prompt": т + подсказка, "название": название, "задача": з}


def on_repeat(ответ_марфы):
    """Страж поймал повтор её ответа — не отмахнуться, а взять в работу.

    Возвращает живую формулировку для Создателя (задача заведена) или
    None (уже работаю над чем-то / тема уже в очереди — страж ответит
    своей формулировкой).
    """
    if активная() is not None:
        return None
    тема = str(ответ_марфы or "").strip().split("\n")[0][:80]
    if not тема:
        return None
    название = "разобрать иначе: " + тема
    for з in _прочитать()["задачи"]:
        if з.get("название") == название and з.get("статус") != "отменена":
            return None
    _тихий_старт(название, ["разобрать вопрос заново и найти новый угол",
                            "сформулировать Создателю другой, более полезный ответ"])
    return ("Кажется, я повторяюсь. Подняла это в задачу — разберу иначе и "
            "вернусь с новым разбором, а не той же фразой.")


def cancel_active(причина=""):
    """Стоп-слово Создателя: активная задача закрывается с докладом."""
    з = активная()
    if з is None:
        return "Активной задачи нет — останавливать нечего."
    данные = _прочитать()
    for з2 in данные["задачи"]:
        if з2.get("название") == з.get("название"):
            з2["статус"] = "отменена"
            з2["итог"] = ("отменена Создателем"
                          + (": " + str(причина) if причина else ""))
            _записать(данные)
            break
    _сказать("Задача «%s» остановлена по слову Создателя."
             % str(з.get("название", ""))[:60],
             задача=з.get("название"))
    return ("Задача «%s» остановлена. Скажи новую просьбу — начну заново."
            % str(з.get("название", ""))[:60])


def step(now=None):
    """КРУГ 59: один шаг активной задачи (расписание, каждые 3 минуты).

    Мозг жив — шаг делает он: короткий рабочий промпт, заметка в
    задачу, прогресс в живой диалог. Мозг молчит — задача честно ждёт:
    после трёх тихих шагов подряд один доклад Создателю (без спама).
    Финиш — итог из заметок, задача закрыта, доклад в диалог.
    """
    now = now or _dt.datetime.now()
    try:
        from core import sleep as _сон
        if _сон.is_asleep():
            return "дом спит — задачи подождут утра"
    except Exception:
        pass
    конт = _контроль()
    день = now.strftime("%Y-%m-%d")
    if конт.get("день") != день:
        конт = {"день": день, "шагов": 0, "тихих": 0}
    if (конт.get("шагов") or 0) >= _МАКС_ШАГОВ_В_ДЕНЬ:
        return "лимит шагов на день — завтра продолжу"
    з = активная()
    if з is None:
        return "нет активной задачи"
    i, всего = _шаг_индекс(з)
    шаг = (з.get("шаги") or [])[i - 1]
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
                          % (str(з.get("название", ""))[:80], i, всего, шаг))}],
            gen_tokens=200)).strip()[:600]
        конт["тихих"] = 0
    except Exception as причина:
        конт["тихих"] = (конт.get("тихих") or 0) + 1
        if конт["тихих"] >= _ПОПЫТКИ_МОЗГА:
            _сказать("Мозг молчит — задача «%s» ждёт его, чтобы двинуться "
                     "дальше." % str(з.get("название", ""))[:60],
                     задача=з.get("название"))
            конт["тихих"] = 0
        _контроль_записать(конт)
        return "шаг ждёт мозг: %s" % причина
    step_done(з.get("название"), шаг)
    _заметить(з.get("название"), шаг, заметка)
    конт["шагов"] = (конт.get("шагов") or 0) + 1
    _контроль_записать(конт)
    данные = _прочитать()
    з3 = None
    for зз in данные["задачи"]:
        if зз.get("название") == з.get("название"):
            з3 = зз
            break
    if з3 is not None:
        шаги = з3.get("шаги") or []
        готово = з3.get("готово") or []
        if шаги and all(ш in готово for ш in шаги):
            итог = _итог_задачи(з3)
            finish(з.get("название"), итог=итог)
            if not _мост_жив():
                _сказать("Задача «%s» выполнена. Итог: %s"
                         % (str(з.get("название", ""))[:60], итог),
                         задача=з.get("название"))
            return "задача выполнена: %s" % итог
    if not _мост_жив():
        фраза = ""
        for ч in заметка.replace("!", ".").split("."):
            ч = ч.strip()
            if ч:
                фраза = ч
                break
        _сказать("Задача «%s»: шаг %d/%d — %s"
                 % (str(з.get("название", ""))[:60], i, всего,
                    (фраза[:160] or "сделан")),
                 задача=з.get("название"))
    return "шаг %d/%d закрыт" % (i, всего)
# <<< задачи: ЖИВОЕ ДВИЖЕНИЕ (круг 59)
'''

GUARD_TAIL = r'''

# ===================== КРУГ59: МЯГКИЙ СТРАЖ (последняя цена) =====================
# Жалоба Создателя (круг 59): страж повторов глушит дом — «Я уже это
# говорила. Спрашивай иначе» почти на каждый ход, за 0 секунд, мозг не
# успевает сказать ни слова. Лечение круга 57 закреплено и дожато:
#   1) короткие ответы (до 3 слов) не судятся — служебные «Поняла» и
#      «Слышу» имеют право повторяться;
#   2) фразы стража — не история: не судят и не судятся, окно не травится;
#   3) после отказа — воздух: второй отказ подряд невозможен, повтор
#      доезжает до Создателя живым ответом;
#   4) близость — по строке целиком, порог 0.85 (родной 0.7 ловил
#      соседние мысли);
#   5) отказ — не грубость: живые формулировки, вращаются; дом
#      предлагает работу, а не отмахивается (панель круга 59 поднимет
#      повтор в задачу — «решает, а не ждёт»).
# Родные тела выше не тронуты. Импорт наверху web/app.py («from
# core.repeat_guard import check_repeat, repeat_reply») поднимет именно
# мягкий суд: оба имени переопределены в конце модуля.

_K59_СЧЁТ = {"n": 0}

_K59_ОТКАЗЫ = (
    "Кажется, я начинаю повторяться. Прости — разложу мысль иначе и продолжу по существу.",
    "Тот же ответ просится наружу второй раз. Останавливаюсь и подхожу к теме с другой стороны.",
    "Слышу, что кружу. Могу ответить короче, рассказать подробнее или начать делать — скажи, что нужнее.",
    "Похоже, это я уже говорила. Давай я разверну мысль дальше или возьмусь за дело по-настоящему.",
)


def _к59_норм(текст):
    """Норма строки: нижний регистр, без пунктуации, без двойных пробелов."""
    import string as _s
    т = str(текст or "").lower()
    т = т.translate(str.maketrans("", "", _s.punctuation))
    return " ".join(т.split())


def _к59_это_отказ(текст):
    н = _к59_норм(текст)
    if н == _к59_норм("Я уже это говорила. Спрашивай иначе."):
        return True
    for ф in _K59_ОТКАЗЫ:
        if н == _к59_норм(ф):
            return True
    return False


def _к59_короткий(текст):
    return len(str(текст or "").split()) <= 3


def _к59_жаккард(а, б):
    са, сб = set(а.split()), set(б.split())
    общий = са | сб
    if not общий:
        return 0.0
    return len(са & сб) / len(общий)


def _к59_журнал(level, ratio, текст):
    """Решение стража — в телеметрию: самостройка круга 59 читает её."""
    try:
        import datetime as _dt
        import json as _json
        from pathlib import Path as _P
        п = _P(__file__).resolve().parent.parent / "logs" / "guard_k59.jsonl"
        п.parent.mkdir(parents=True, exist_ok=True)
        рец = {"ts": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "level": level, "ratio": round(float(ratio), 3),
               "текст": str(текст or "")[:80]}
        with п.open("a", encoding="utf-8") as ф:
            ф.write(_json.dumps(рец, ensure_ascii=False) + "\n")
        if п.stat().st_size > 200000:
            строки = п.read_text(encoding="utf-8",
                                 errors="replace").splitlines()[-100:]
            п.write_text("\n".join(строки) + "\n", encoding="utf-8")
    except Exception:
        pass


def _к59_суд(session, new_text, history):
    """Мягкий суд стража. Контракт родной, дословно:
    {"is_repeat", "ratio", "level", "similar_to"}."""
    нет = {"is_repeat": False, "ratio": 0.0, "level": None, "similar_to": None}
    if not new_text or not history:
        return нет
    if _к59_короткий(new_text) or _к59_это_отказ(new_text):
        return нет
    if _к59_это_отказ(history[-1]):
        return нет          # воздух после отказа: стена хуже повтора
    чистая = []
    for h in history:
        if not isinstance(h, str) or _к59_это_отказ(h) or _к59_короткий(h):
            continue
        чистая.append(_к59_норм(h))
    н = _к59_норм(new_text)
    for h in чистая:
        if н == h:
            _к59_журнал("exact", 1.0, new_text)
            return {"is_repeat": True, "ratio": 1.0, "level": "exact",
                    "similar_to": h}
    for h in чистая:
        р = _к59_жаккард(н, h)
        if р >= 0.85:
            _к59_журнал("semantic", р, new_text)
            return {"is_repeat": True, "ratio": round(р, 3),
                    "level": "semantic", "similar_to": h}
    return нет


def _к59_живой_отказ():
    _K59_СЧЁТ["n"] += 1
    return _K59_ОТКАЗЫ[_K59_СЧЁТ["n"] % len(_K59_ОТКАЗЫ)]


# последняя цена имён: импорт в web/app.py поднимет мягкий суд и живой отказ
check_repeat = _к59_суд
repeat_reply = _к59_живой_отказ
'''

SCHED_DEFS = r'''    # КРУГ59: самостройка и задачи работают в ритме дома (Ф75) — лениво
    def _k59_selfbuild_work():
        from core import selfbuild
        return selfbuild.tick_work()

    def _k59_tasks_step():
        from core import tasks
        return tasks.step()

    def _k59_self_audit(now=None):
        from core import selfbuild
        return selfbuild.audit(now)

    return [
'''
SCHED_JOBS = r'''        job("selfbuild-work", "interval", every=900,
            what="самостройка: рабочее дело дома над собой (круг 59)",
            run=_k59_selfbuild_work),
        job("tasks-step", "interval", every=180,
            what="задачи: один шаг активной задачи (круг 59)",
            run=_k59_tasks_step),
        job("self-audit", "daily", at="09:15",
            what="утренний аудит: органы, логи, батарея (круг 59)",
            run=_k59_self_audit),
'''
AGENT_STOP_FULL = r'''        # КРУГ59: стоп-слова работы дома — мгновенно, без мозга (как калитка)
        try:
            from core import selfbuild as _k59_sb
            from core import tasks as _k59_tk
            _k59_t = " ".join(str(user_text or "").lower().split())
            if _k59_t.startswith(("стоп самостройка", "останови самостройку")):
                _k59_sb.set_stopped(True)
                return Reply("Самостройка остановлена. Рабочие дела дома "
                             "встали — возобновить: «старт самостройка».",
                             "python", "круг59-стоп")
            if _k59_t.startswith(("старт самостройка", "продолжай самостройку",
                                  "продолжи самостройку")):
                _k59_sb.set_stopped(False)
                return Reply("Самостройка работает: дом снова делает рабочие "
                             "дела над собой — доклады будут здесь, в чате.",
                             "python", "круг59-старт")
            if _k59_t.startswith(("стоп задача", "отмени задачу",
                                  "отмени задачи")):
                return Reply(_k59_tk.cancel_active("слово Создателя"),
                             "python", "круг59-стоп-задача")
        except Exception as e:
            _lesson("круг59-стоп-слова", "%s: %s" % (type(e).__name__, e))

'''
AGENT_STOP_TASKS_ONLY = r'''        # КРУГ59: стоп-слово задач — мгновенно, без мозга (самостройку
        # обслуживает блок круга 57 выше — не дублирую)
        try:
            from core import tasks as _k59_tk
            _k59_t = " ".join(str(user_text or "").lower().split())
            if _k59_t.startswith(("стоп задача", "отмени задачу",
                                  "отмени задачи")):
                return Reply(_k59_tk.cancel_active("слово Создателя"),
                             "python", "круг59-стоп-задача")
        except Exception as e:
            _lesson("круг59-стоп-слова", "%s: %s" % (type(e).__name__, e))

'''
AGENT_INTENT = r'''        # КРУГ59: деловая просьба Создателя -> задача; дом работает, а не ждёт
        try:
            from core import tasks as _k59_tasks
            _k59_req = _k59_tasks.maybe_take_request(user_text)
            if _k59_req:
                user_text = _k59_req["prompt"]
        except Exception as e:
            _lesson("круг59-задача-не-встала", "%s: %s" % (type(e).__name__, e))

'''
WEB_OLD = r'''    if repeat_check["is_repeat"]:
        reply.text = repeat_reply()
        reply.source = "repeat_guard"
'''
WEB_NEW = r'''    if repeat_check["is_repeat"]:
        # КРУГ59: повтор — не отмахнуться, а взять в работу (органы живы?)
        _k59_new = None
        try:
            from core import tasks as _k59_tasks
            _k59_new = _k59_tasks.on_repeat(reply.text)
        except Exception:
            _k59_new = None
        reply.text = _k59_new or repeat_reply()
        reply.source = "repeat_guard"
'''
TESTS_K59 = r'''# -*- coding: utf-8 -*-
# КРУГ59: тесты круга «Марфа работает, а не ждёт» (маркер для откката)
"""Тесты круга 59 «Марфа работает, а не ждёт»: мягкий страж, живые
задачи, рабочая самостройка, стоп-слова, расписание.

Без внешних фикстур: временные дома через tempfile и явное now=...
(как тесты кругов 57/58). Тестовая задача живёт во временном файле —
подменяю tasks._ФАЙЛ, контроль и диалог едут рядом автоматически.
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
    (корень / "dialog").mkdir()
    (корень / "dialog" / "session_home.json").write_text(
        json.dumps({"session": "home",
                    "turns": [{"role": "user", "text": "я Создатель",
                               "ts": "24.12 12:00"}]}, ensure_ascii=False),
        encoding="utf-8")
    return тмп, корень


def test_просьба_становится_задачей():
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        задачи_файл = корень / "tasks.json"
        старый = tasks._ФАЙЛ
        tasks._ФАЙЛ = задачи_файл
        req = tasks.maybe_take_request("Сделай план недели и проверь его по дням")
        assert req is not None, "деловая просьба не принята"
        assert "задача" in req["prompt"], req["prompt"]
        данные = json.loads(задачи_файл.read_text(encoding="utf-8"))
        з = данные["задачи"][0]
        assert len(з["шаги"]) == 4, з
        assert з["готово"] == []
        # одна задача за раз: вторая просьба — словами
        assert tasks.maybe_take_request("Проверь датчики на крыше") is None
    finally:
        tasks._ФАЙЛ = старый
        тмп.cleanup()


def test_вопрос_и_разговор_не_задача():
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        tasks._ФАЙЛ = корень / "tasks.json"
        assert tasks.maybe_take_request("Как дела, Марфа?") is None
        assert tasks.maybe_take_request("расскажи про северное сияние") is None
        assert tasks.maybe_take_request("сделай") is None          # короче 10 знаков
    finally:
        тмп.cleanup()


def test_шаг_без_мозга_честно_ждёт():
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        задачи_файл = корень / "tasks.json"
        старый = tasks._ФАЙЛ
        tasks._ФАЙЛ = задачи_файл
        задачи_файл.write_text(json.dumps(
            {"задачи": [{"название": "проверить крышу",
                         "шаги": ["осмотреть", "доложить"], "готово": []}]},
            ensure_ascii=False), encoding="utf-8")
        ответы = [tasks.step(datetime(2026, 12, 24, 12, 0)) for _ in range(3)]
        assert all("ждёт мозг" in о for о in ответы), ответы
        # третий тихий шаг — доклад Создателю в живой диалог
        сессия = (корень / "dialog" / "session_home.json").read_text(encoding="utf-8")
        assert "Мозг молчит" in сессия, сессия[-300:]
        # задача не выдумана: шаги не закрыты
        данные = json.loads(задачи_файл.read_text(encoding="utf-8"))
        assert данные["задачи"][0]["готово"] == []
    finally:
        tasks._ФАЙЛ = старый
        тмп.cleanup()


def test_шаг_с_мозгом_двигается_и_финиш_с_итогом():
    from core import brain, tasks
    тмп, корень = _временный_дом()
    try:
        задачи_файл = корень / "tasks.json"
        старый = tasks._ФАЙЛ
        tasks._ФАЙЛ = задачи_файл

        class _ФейкМозг:
            def __init__(self, *a, **kw):
                pass

            def health(self):
                return True

            def chat(self, messages, gen_tokens=None, **kw):
                return ("Сделала: осмотрела план по дням. Всё сходится, "
                        "правки внесены в черновик.")

        старый_клиент = brain.BrainClient
        brain.BrainClient = _ФейкМозг
        req = tasks.maybe_take_request("Сделай план недели и проверь его по дням")
        assert req is not None
        итоги = [tasks.step(datetime(2026, 12, 24, 12, 0 + m)) for m in range(4)]
        assert any("шаг" in о for о in итоги[:3]), итоги
        assert "выполнена" in итоги[-1], итоги
        данные = json.loads(задачи_файл.read_text(encoding="utf-8"))
        assert данные["задачи"] == [], "задача не закрыта после всех шагов"
        if not tasks._мост_жив():
            сессия = (корень / "dialog" / "session_home.json").read_text(encoding="utf-8")
            assert "выполнена" in сессия, сессия[-400:]
    finally:
        brain.BrainClient = старый_клиент
        tasks._ФАЙЛ = старый
        тмп.cleanup()


def test_on_repeat_берёт_повтор_в_работу():
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        задачи_файл = корень / "tasks.json"
        старый = tasks._ФАЙЛ
        tasks._ФАЙЛ = задачи_файл
        ответ = tasks.on_repeat("Я навела порядок в чулане памяти")
        assert ответ and "разберу иначе" in ответ, ответ
        данные = json.loads(задачи_файл.read_text(encoding="utf-8"))
        assert any("разобрать иначе" in з["название"] for з in данные["задачи"])
        # дедуп: та же тема второй раз — тихо
        assert tasks.on_repeat("Я навела порядок в чулане памяти") is None
    finally:
        tasks._ФАЙЛ = старый
        тмп.cleanup()


def test_cancel_active_останавливает_работу():
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        задачи_файл = корень / "tasks.json"
        старый = tasks._ФАЙЛ
        tasks._ФАЙЛ = задачи_файл
        assert "нечего" in tasks.cancel_active()
        задачи_файл.write_text(json.dumps(
            {"задачи": [{"название": "собрать отчёт",
                         "шаги": ["собрать", "доложить"], "готово": []}]},
            ensure_ascii=False), encoding="utf-8")
        ответ = tasks.cancel_active("тест")
        assert "остановлена" in ответ, ответ
        assert tasks.активная() is None
    finally:
        tasks._ФАЙЛ = старый
        тмп.cleanup()


# ---------------- самостройка круга 59 ----------------

def _врем_самостройка():
    тмп = tempfile.TemporaryDirectory(prefix="k59_sb_")
    корень = Path(тмп.name)
    (корень / "data").mkdir()
    (корень / "data" / "dialog").mkdir()
    (корень / "data" / "dialog" / "session_home.json").write_text(
        json.dumps({"session": "home", "turns": [
            {"role": "user", "text": "я Создатель", "ts": "24.12 12:00"}]},
            ensure_ascii=False), encoding="utf-8")
    (корень / "logs").mkdir()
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

def test_стоп_слова_агента_мгновенны():
    from core import agent, selfbuild
    selfbuild.set_stopped(False)
    try:
        ответ = agent.Agent().handle("Стоп самостройка")
        assert ответ.source == "python", ответ.source
        assert "останов" in ответ.text.lower(), ответ.text
        ответ = agent.Agent().handle("Старт самостройка")
        assert "работает" in ответ.text.lower(), ответ.text
        ответ = agent.Agent().handle("Стоп задача")
        assert ("остановлена" in ответ.text.lower()
                or "нечего" in ответ.text.lower()), ответ.text
    finally:
        selfbuild.set_stopped(False)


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
'''
# ===== ЧАСТЬ 3: операции, контракт, батарея, автоОткат, ИТОГ =====

ЯКОРЬ_ПУТЬ3 = "        # ПУТЬ 3 «АРХИТЕКТУРНАЯ АВТОНОМИЯ» (ТЗ Создателя 14.12, Этап 4):"
ЯКОРЬ_МОЗГ = ("        progress.stage(\"собираю контекст: доктрина, воспоминания, "
              "состояние дома…\")")
ЯКОРЬ_РАСПИСКЕ = "    return [\n        job(\"plan\""
ЯКОРЬ_ХВОСТ_РАСПИСКИ = "            what=\"сжатие памяти (№7)\", run=_compress),\n    ]"


def подпроцесс(home: Path, код: str, timeout=120):
    """Проба в среде дома: (rc, stdout+stderr)."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(home) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run([sys.executable, "-c", код], cwd=str(home),
                           env=env, capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, ((r.stdout or "") + (r.stderr or ""))
    except subprocess.TimeoutExpired:
        return 124, "таймаут"


def есть_патч_круга(home: Path) -> bool:
    """Есть ли вообще патч-каталог круга 59 с манифестом."""
    корень = home / "data" / "patches"
    if not корень.exists():
        return False
    for м in корень.glob("*/manifest.json"):
        try:
            данные = json.loads(м.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if данные.get("круг") == KRUG:
            return True
    return False


class Круг:
    def __init__(self, home: Path, log: Log, armor: Armor):
        self.home = home
        self.log = log
        self.armor = armor
        self.уже_стояло = 0
        self.операции = []

    def путь(self, относительный: str) -> Path:
        return self.home / относительный

    # ------------------- фаза 1: база жива -------------------
    def фаза_база(self):
        self.log.phase(1, "база жива")
        база = ["core/config.py", "core/repeat_guard.py", "core/agent.py",
                "core/schedule.py", "core/dialog.py", "core/autonomy.py",
                "web/app.py", "evolution/journal.py", "core/brain.py"]
        for отн in база:
            п = self.путь(отн)
            if not п.exists():
                self.log.bang("нет органа %s" % отн)
                continue
            ок, почему = syntax_ok(п)
            if ок:
                self.log.ok("%s — компилируется" % отн)
            else:
                self.log.bang("%s не компилируется: %s" % (отн, почему))
        rc, вывод = подпроцесс(
            self.home,
            "import core.config, core.repeat_guard, core.schedule, "
            "core.autonomy, core.dialog, core.brain\n"
            "print('импорты базы живы')")
        if rc == 0 and "живы" in вывод:
            self.log.ok("импорт библиотек дома — жив")
        else:
            self.log.bang("импорт библиотек упал: %s" % вывод.strip()[:200])

    # ------------------- фаза 2: предоперационная -------------------
    def фаза_предоп(self):
        self.log.phase(2, "предоперационная: якоря и отпечатки")
        карта = {}
        # страж
        текст, bom, eol = read_src(self.путь("core/repeat_guard.py"))
        карта["страж"] = {"есть_59": есть_маркер(текст),
                          "bom": bom, "eol": eol}
        функции = найти_функцию(текст, {"check_repeat", "repeat_reply"})
        if "check_repeat" in функции:
            self.log.ok("страж: check_repeat на строке %d" %
                        функции["check_repeat"]["старт"])
        else:
            self.log.bang("страж: check_repeat не найден")
        self.log.ok("страж: родная фраза «Спрашивай иначе» на месте — "
                    "будет усыплена мягким судом")
        # панель
        текст, bom, eol = read_src(self.путь("web/app.py"))
        n = текст.count(WEB_OLD)
        карта["панель"] = {"есть_59": есть_маркер(текст), "якорь": n,
                           "bom": bom, "eol": eol}
        if карта["панель"]["есть_59"] or n == 1:
            self.log.ok("панель: блок повтора найден (%d вхождений якоря)" % n)
        else:
            self.log.bang("панель: якорь блока повтора не найден "
                          "(вхождений %d) — мостик не встал бы" % n)
        # агент
        текст, bom, eol = read_src(self.путь("core/agent.py"))
        карта["агент"] = {
            "есть_59": есть_маркер(текст),
            "круг57_стоп": "стоп самостройк" in текст.lower(),
            "якорь_путь3": текст.count(ЯКОРЬ_ПУТЬ3),
            "якорь_мозг": текст.count(ЯКОРЬ_МОЗГ),
            "bom": bom, "eol": eol}
        if карта["агент"]["якорь_путь3"] == 1 and карта["агент"]["якорь_мозг"] == 1:
            self.log.ok("агент: оба якоря на месте (ПУТЬ 3, сборка контекста)")
        else:
            self.log.bang("агент: якоря сместились (ПУТЬ 3: %d, мозг: %d) — "
                          "вставки не встанут"
                          % (карта["агент"]["якорь_путь3"],
                             карта["агент"]["якорь_мозг"]))
        if карта["агент"]["круг57_стоп"]:
            self.log.ok("агент: стоп-слова самостройки круга 57 уже стоят — "
                        "добавлю только стоп задач")
        # расписание
        текст, bom, eol = read_src(self.путь("core/schedule.py"))
        карта["расписание"] = {
            "есть_59": "selfbuild-work" in текст,
            "якорь_возврат": текст.count(ЯКОРЬ_РАСПИСКЕ),
            "якорь_хвост": текст.count(ЯКОРЬ_ХВОСТ_РАСПИСКИ),
            "bom": bom, "eol": eol}
        if карта["расписание"]["якорь_возврат"] == 1 \
                and карта["расписание"]["якорь_хвост"] == 1:
            self.log.ok("расписание: якоря default_jobs на месте")
        else:
            self.log.note("расписание: дословные якоря сместились "
                          "(возврат %d, хвост %d) — встану через ast"
                          % (карта["расписание"]["якорь_возврат"],
                             карта["расписание"]["якорь_хвост"]))
        # задачи и самостройка
        for имя, отн in (("задачи", "core/tasks.py"),
                         ("самостройка", "core/selfbuild.py")):
            п = self.путь(отн)
            if п.exists():
                текст, bom, eol = read_src(п)
                карта[имя] = {"есть": True, "есть_59": есть_маркер(текст),
                              "bom": bom, "eol": eol}
                self.log.ok("%s: орган стоит (%s)" % (
                    имя, "круг 59 уже встроен" if карта[имя]["есть_59"]
                    else "дополню контуром круга 59"))
            else:
                карта[имя] = {"есть": False, "есть_59": False}
                self.log.ok("%s: органа нет — создам целиком (база + круг 59)"
                            % имя)
        self.карта = карта
        готово_всё = (карта["страж"]["есть_59"] and карта["панель"]["есть_59"]
                      and карта["агент"]["есть_59"]
                      and карта["расписание"]["есть_59"]
                      and карта["задачи"]["есть_59"]
                      and карта["самостройка"]["есть_59"])
        if готово_всё:
            self.log.ok("всё уже стоит — проверяю здоровье и ухожу")
        else:
            self.log.ok("ОПЕРАЦИЯ РАЗРЕШЕНА")
        return готово_всё

    # ------------------- фаза 4: операция -------------------
    def _написать(self, отн, текст, bom, eol, что):
        п = self.путь(отн)
        write_src(п, текст, bom, eol)
        ок, почему = syntax_ok(п)
        if not ок:
            self.log.bang("%s: синтаксис сломался: %s — возврат из бэкапа"
                          % (что, почему))
            self.armor.rollback_файл(отн)
            return False
        self.log.ok("%s — разрез зашили, синтаксис цел" % что)
        return True

    def операция_самостройка(self):
        self.log.sub("операция Б: самостройка работает всерьёз")
        отн = "core/selfbuild.py"
        п = self.путь(отн)
        if not п.exists():
            текст = SELFBUILD_BASE.rstrip("\n") + "\n" + SELFBUILD_K59
            write_src(п, текст, bom=False, eol="\n")
            ок, почему = syntax_ok(п)
            if ок:
                self.armor.отметь_создан(отн)
                self.операции.append("самостройка создана (база круга 55/57 + "
                                     "рабочий контур круга 59)")
                self.log.ok("core/selfbuild.py создан: зоны, лимиты, тихий "
                            "час, стоп-слово, рабочий тик и аудит")
            else:
                п.unlink(missing_ok=True)
                self.log.bang("новая самостройка не скомпилировалась: %s"
                              % почему)
            return
        текст, bom, eol = read_src(п)
        if есть_маркер(текст):
            self.уже_стояло += 1
            self.log.ok("рабочий контур уже стоит — не трогаю")
            return
        if not self.armor.backup(отн):
            return
        текст = текст.rstrip("\n") + "\n" + SELFBUILD_K59
        if self._написать(отн, текст, bom, eol, "самостройка + рабочий контур"):
            self.операции.append("в самостройку встроен рабочий контур "
                                 "(тик-дело + утренний аудит)")

    def операция_задачи(self):
        self.log.sub("операция В-1: задачи со шагами")
        отн = "core/tasks.py"
        п = self.путь(отн)
        if not п.exists():
            текст = TASKS_BASE.rstrip("\n") + "\n" + TASKS_K59
            write_src(п, текст, bom=False, eol="\n")
            ок, почему = syntax_ok(п)
            if ок:
                self.armor.отметь_создан(отн)
                self.операции.append("орган задач создан (база круга 55/58 + "
                                     "живое движение круга 59)")
                self.log.ok("core/tasks.py создан: старт/шаги/финиш + живое "
                            "движение по расписанию")
            else:
                п.unlink(missing_ok=True)
                self.log.bang("новый орган задач не скомпилировался: %s"
                              % почему)
            return
        текст, bom, eol = read_src(п)
        if есть_маркер(текст):
            self.уже_стояло += 1
            self.log.ok("живое движение задач уже стоит — не трогаю")
            return
        if not self.armor.backup(отн):
            return
        текст = текст.rstrip("\n") + "\n" + TASKS_K59
        if self._написать(отн, текст, bom, eol, "задачи + живое движение"):
            self.операции.append("в задачи встроено живое движение "
                                 "(шаг мозгом, доклады, стоп-слово)")

    def операция_расписание(self):
        self.log.sub("операция В-2: работы в ритме дома (Ф75)")
        отн = "core/schedule.py"
        текст, bom, eol = read_src(self.путь(отн))
        if "selfbuild-work" in текст:
            self.уже_стояло += 1
            self.log.ok("работы круга 59 уже в расписании — не трогаю")
            return
        if not self.armor.backup(отн):
            return
        if текст.count(ЯКОРЬ_РАСПИСКЕ) == 1 and текст.count(ЯКОРЬ_ХВОСТ_РАСПИСКИ) == 1:
            вставка_возврат = SCHED_DEFS + "        job(\"plan\""
            текст = текст.replace(ЯКОРЬ_РАСПИСКЕ, вставка_возврат, 1)
            хвост = ("            what=\"сжатие памяти (№7)\", run=_compress),\n"
                     + SCHED_JOBS + "    ]")
            текст = текст.replace(ЯКОРЬ_ХВОСТ_РАСПИСКИ, хвост, 1)
            путь_аст = False
        else:
            ок = self._расписание_через_ast(текст)
            if not ок:
                self.log.bang("расписание: не нашла куда поставить работы — "
                              "покажи мне core/schedule.py::default_jobs")
                return
            текст, bom, eol = read_src(self.путь(отн))
            путь_аст = True
        if self._написать(отн, текст, bom, eol, "расписание + 3 работы"):
            self.операции.append("в расписание Ф75 встали: самостройка "
                                 "(15 мин), шаг задач (3 мин), аудит (09:15)"
                                 + (" [ast-путь]" if путь_аст else ""))

    def _расписание_через_ast(self, текст):
        """Запасной путь: найти default_jobs через ast и вшить работы
        перед return и перед закрывающей скобкой списка."""
        try:
            строки = текст.split("\n")
            дерево = ast.parse(текст)
            фн = next(н for н in дерево.body
                      if isinstance(н, ast.FunctionDef) and н.name == "default_jobs")
            возврат = next(н for н in ast.walk(фн)
                           if isinstance(н, ast.Return)
                           and isinstance(н.value, ast.List))
            строка_возврата = возврат.lineno            # 1-based
            конец_списка = возврат.value.end_lineno    # строка «]»
            # 1) работы — перед закрывающей скобкой списка (отступ 8)
            джобы = [с for с in SCHED_JOBS.split("\n") if с.strip()]
            строки.insert(конец_списка - 1, "\n".join(джобы))
            # 2) определения — перед return (отступ 4), БЕЗ строки
            #    «return [» — она уже стоит на своём месте
            дефы = [с for с in SCHED_DEFS.split("\n")
                    if с.strip() and с.strip() != "return ["]
            строки.insert(строка_возврата - 1, "\n".join(дефы) + "\n")
            текст2 = "\n".join(строки)
            ast.parse(текст2)
            write_src(self.путь("core/schedule.py"), текст2,
                      bom=(b"\xef\xbb\xbf"
                           in (self.путь("core/schedule.py")).read_bytes()[:3]),
                      eol=("\r\n" if "\r\n" in текст else "\n"))
            return True
        except Exception as e:
            self.log.note("ast-путь расписания не вышел: %s: %s"
                          % (type(e).__name__, e))
            return False

    def операция_страж(*args, **kwargs):
        # КРУГ 71 «СВОБОДА» (26.12.2026): страж больше не рубит на подлёте.
        # ТЗ Создателя: блокировать ТОЛЬКО дубликат ТЕКСТА ответа; запись
        # нового урока в тот же файл — ШТАТНАЯ работа, не повтор. До
        # мозга текста ответа ещё НЕТ — сравнивать нечего: до мозга страж
        # молчит. Дубль готового текста ловит закон ПОСЛЕ мозга. Подозрение
        # бывшего рефлекса — телеметрия, не чат.
        global _k71_in_guard
        if _k71_in_guard:
            return None
        _k71_in_guard = True
        _sus = None
        try:
            _sus = операция_страж_k71_observer(*args, **kwargs)
        except Exception:
            _sus = None
        finally:
            _k71_in_guard = False
        if _sus:
            try:
                _k71_log_suspicion(_sus)
            except Exception:
                pass
        return None


    def операция_страж_k71_observer(self):  # К71: наблюдатель (круг 71 «СВОБОДА», было: операция_страж)
        self.log.sub("операция А-1: страж ослаблен до конца")
        отн = "core/repeat_guard.py"
        текст, bom, eol = read_src(self.путь(отн))
        if есть_маркер(текст):
            self.уже_стояло += 1
            self.log.ok("мягкий страж круга 59 уже стоит — не трогаю")
            return
        if "КРУГ 57" in текст or "круг 57" in текст:
            self.log.note("обёртка круга 57 найдена — мягкий суд круга 59 "
                          "встанет поверх, 57-я спокойно спит")
        if not self.armor.backup(отн):
            return
        текст = текст.rstrip("\n") + "\n" + GUARD_TAIL
        if self._написать(отн, текст, bom, eol, "страж: мягкий суд"):
            self.операции.append("страж ослаблен: короткие не судятся, "
                                 "отказы не история, воздух после отказа, "
                                 "порог 0.85, живые формулировки, телеметрия")

    def операция_панель(self):
        self.log.sub("операция А-2: панель — повтор в работу, а не отмашка")
        отн = "web/app.py"
        текст, bom, eol = read_src(self.путь(отн))
        if есть_маркер(текст):
            self.уже_стояло += 1
            self.log.ok("мостик повтора уже стоит — не трогаю")
            return
        if текст.count(WEB_OLD) != 1:
            self.log.bang("панель: якорь блока повтора не уникален — "
                          "мостик не встал (страж лечится в модуле)")
            return
        if not self.armor.backup(отн):
            return
        текст = текст.replace(WEB_OLD, WEB_NEW, 1)
        if self._написать(отн, текст, bom, eol, "панель: мостик повтора"):
            self.операции.append("панель при повторе поднимает тему в задачу "
                                 "«разобрать иначе» — страж стал входом "
                                 "в работу")

    def операция_агент(self):
        self.log.sub("операция В-3: стоп-слова и деловая просьба в агенте")
        отн = "core/agent.py"
        текст, bom, eol = read_src(self.путь(отн))
        if есть_маркер(текст):
            self.уже_стояло += 1
            self.log.ok("вставки круга 59 в агенте уже стоят — не трогаю")
            return
        if текст.count(ЯКОРЬ_ПУТЬ3) != 1 or текст.count(ЯКОРЬ_МОЗГ) != 1:
            self.log.bang("агент: якоря сместились — вставки не встали "
                          "(стоп-слова обслуживает калитка, задачи — панель)")
            return
        if not self.armor.backup(отн):
            return
        стоп = (AGENT_STOP_TASKS_ONLY if self.карта["агент"]["круг57_стоп"]
                else AGENT_STOP_FULL)
        текст = текст.replace(ЯКОРЬ_ПУТЬ3, стоп + ЯКОРЬ_ПУТЬ3, 1)
        текст = текст.replace(ЯКОРЬ_МОЗГ, AGENT_INTENT + ЯКОРЬ_МОЗГ, 1)
        if self._написать(отн, текст, bom, eol, "агент: стоп-слова + задача"):
            self.операции.append("агент: стоп-слова работы мгновенны; "
                                 "деловая просьба становится задачей — "
                                 "«работает, а не ждёт»")

    # ------------------- фаза 5: контракт + тесты -------------------
    def фаза_контракт(self):
        self.log.phase(5, "контракт + тесты")
        # разрезы на местах — поведенческие пробы в среде дома
        пробы = [
            ("страж мягкий (короткий не судится)",
             "from core.repeat_guard import check_repeat, repeat_reply\n"
             "v = check_repeat('s', 'Поняла.', ['Поняла.'])\n"
             "assert v['is_repeat'] is False, v\n"
             "ф = {repeat_reply() for _ in range(4)}\n"
             "assert len(ф) >= 3, ф\n"
             "assert all('Спрашивай иначе' not in x for x in ф), ф\n"
             "print('страж мягок')"),
            ("работы в расписании",
             "from core.schedule import default_jobs\n"
             "ids = {j['id'] for j in default_jobs()}\n"
             "assert {'selfbuild-work', 'tasks-step', 'self-audit'} <= ids, ids\n"
             "print('работы на месте')"),
            ("органы круга 59",
             "from core import tasks, selfbuild\n"
             "for имя in ('step', 'maybe_take_request', 'on_repeat', "
             "'cancel_active'):\n"
             "    assert callable(getattr(tasks, имя, None)), имя\n"
             "for имя in ('tick_work', 'audit', 'can_work'):\n"
             "    assert callable(getattr(selfbuild, имя, None)), имя\n"
             "print('органы живы')"),
            ("стоп-слова агента",
             "import sys\n"
             "from core.agent import Agent\n"
             "r = Agent().handle('Стоп задача')\n"
             "assert r.source == 'python', r.source\n"
             "from core import selfbuild\n"
             "selfbuild.set_stopped(False)\n"
             "print('стоп-слова живы')"),
        ]
        for имя, код in пробы:
            rc, вывод = подпроцесс(self.home, код, timeout=180)
            if rc == 0:
                self.log.ok("проба: %s" % имя)
            else:
                self.log.bang("проба «%s» упала: %s" % (имя, вывод.strip()[:200]))
        # новые тесты
        т = self.путь("tests/test_k59_work.py")
        if not т.exists():
            (self.home / "tests").mkdir(parents=True, exist_ok=True)
            write_src(т, TESTS_K59, bom=False, eol="\n")
            self.armor.отметь_создан("tests/test_k59_work.py")
            self.log.ok("tests/test_k59_work.py — записан (%d строк)"
                        % len(TESTS_K59.split("\n")))
        else:
            self.log.ok("tests/test_k59_work.py уже стоит — не трогаю")
        return self.батарея()

    def батарея(self):
        self.log.sub("батарея — весь дом (pytest tests/)")
        rc, вывод = подпроцесс(
            self.home,
            "import subprocess, sys\n"
            "r = subprocess.run([sys.executable, '-m', 'pytest', 'tests', "
            "'-q', '--no-header'], capture_output=True, text=True, "
            "timeout=850)\n"
            "print((r.stdout or '') + (r.stderr or ''))\n"
            "sys.exit(r.returncode)", timeout=900)
        строки = вывод.strip().splitlines()
        итог = строки[-1] if строки else ""
        if "No module named pytest" in вывод:
            self.log.note("pytest не установлен — гоняю тесты круга 59 "
                          "встроенным раннером")
            return self.батарея_без_pytest()
        if rc == 0:
            self.log.ok("батарея — %s" % итог[:90])
            return True
        self.log.bang("батарея красная: %s" % итог[:200])
        for с in строки:
            if с.startswith("FAILED"):
                self.log.note(с[:160])
        return False

    def батарея_без_pytest(self):
        код = ("import importlib.util, sys\n"
               "spec = importlib.util.spec_from_file_location("
               "'t', r'%s')\n"
               "m = importlib.util.module_from_spec(spec)\n"
               "spec.loader.exec_module(m)\n"
               "ok = bad = 0\n"
               "for имя in sorted(dir(m)):\n"
               "    if имя.startswith('test_'):\n"
               "        try:\n"
               "            getattr(m, имя)()\n"
               "            ok += 1\n"
               "        except Exception as e:\n"
               "            bad += 1\n"
               "            print('FAIL', имя, repr(e)[:160])\n"
               "print('прошло %d, упало %d' % (ok, bad))\n"
               "sys.exit(1 if bad else 0)"
               % (self.home / "tests" / "test_k59_work.py"))
        rc, вывод = подпроцесс(self.home, код, timeout=300)
        итог = вывод.strip().splitlines()
        последняя = итог[-1] if итог else ""
        if rc == 0:
            self.log.ok("тесты круга 59 — %s" % последняя[:80])
            return True
        self.log.bang("тесты круга 59 красные: %s" % последняя[:200])
        for с in итог:
            if с.startswith("FAIL"):
                self.log.note(с[:160])
        return False

    # ------------------- фаза 7: урок + ИТОГ -------------------
    def урок(self, текст_урока):
        код = ("import sys\n"
               "sys.path.insert(0, r'%s')\n"
               "from evolution.journal import log_lesson\n"
               "log_lesson('круг-59', %r)\n"
               "print('урок записан')" % (self.home, текст_урока[:400]))
        rc, вывод = подпроцесс(self.home, код, timeout=60)
        if rc == 0:
            self.log.ok("урок записан в журнал эволюционера")
        else:
            self.log.note("урок не записался: %s" % вывод.strip()[:120])


def найти_патч_отката(home: Path):
    """Есть ли патч круга 59 (откат сканирует все каталоги сам)."""
    return есть_патч_круга(home)


def main(argv=None):
    разбор = argparse.ArgumentParser(
        description="МАРФА — круг 59 «работает, а не ждёт»")
    разбор.add_argument("дом", nargs="?", default=DEFAULT_HOME,
                        help="путь дома (по умолчанию %s)" % DEFAULT_HOME)
    разбор.add_argument("--check", action="store_true",
                        help="только разведка, без правок")
    разбор.add_argument("--rollback", action="store_true",
                        help="вернуть дом из бэкапа круга 59")
    арг = разбор.parse_args(argv)

    home = Path(арг.дом).expanduser()
    if not (home / "core" / "repeat_guard.py").exists():
        print("!! дом не найден: %s (нет core/repeat_guard.py)" % home)
        return 2
    log = Log(home)
    log.title("МАРФА — круг 59 «РАБОТАЕТ, А НЕ ЖДЁТ» — дом: %s" % home)

    if арг.rollback:
        if not есть_патч_круга(home):
            log.bang("патч круга 59 не найден — откатывать нечего")
            log.close()
            return 1
        фейк = Armor.__new__(Armor)
        фейк.home, фейк.log = home, log
        Armor.rollback(фейк)
        log.title("-- ИТОГ круга 59 (откат):\n    дом возвращён к жизни "
                  "до круга 59 (первое касание — самое старое)")
        log.close()
        return 0

    круг = Круг.__new__(Круг)
    круг.home, круг.log = home, log
    круг.фаза_база()
    всё_стояло = круг.фаза_предоп()

    if арг.check:
        log.title("-- ИТОГ круга 59 (разведка, без правок):\n"
                  "    всё уже стоит: %s\n    лог: %s"
                  % ("да" if всё_стояло else "нет", log.path))
        log.close()
        return 0

    armor = Armor(home, log, сухой=всё_стояло)
    круг.armor = armor
    круг.уже_стояло = 0
    круг.операции = []

    log.phase(3, "броня")
    if armor.сухой:
        log.ok("правок не будет — бэкапы не нужны; откат живёт в %s"
               % (armor.dir or "старом патче круга (не нашёл каталог)"))
    else:
        log.ok("броня готова: каждый разрез бэкапится перед швом; "
               "патч-каталог %s" % armor.dir)

    log.phase(4, "операция")
    круг.операция_самостройка()
    круг.операция_задачи()
    круг.операция_расписание()
    круг.операция_страж()
    круг.операция_панель()
    круг.операция_агент()

    log.phase(5, "контракт + тесты")
    батарея_зелёная = круг.фаза_контракт()

    log.phase(6, "автоОткат-контроль (Ф75)")
    if батарея_зелёная:
        log.ok("батарея зелёная — откат не нужен")
    elif armor.сухой:
        log.bang("батарея красная, но правок в этом прогоне не было — "
                 "откат не лечит чужую беду; разберись с логом батареи")
        log.title("-- ИТОГ круга 59:\n    прогон сухой (всё уже стояло), "
                  "батарея красная — ищи беду вне круга 59\n    лог: %s"
                  % log.path)
        log.close()
        return 1
    else:
        log.bang("батарея красная — ВОЗВРАЩАЮ ВЕСЬ КРУГ из бэкапа")
        armor.rollback()
        log.title("-- ИТОГ круга 59:\n    круг откачен целиком (Ф75); "
                  "дом как был\n    лог: %s" % log.path)
        log.close()
        return 1

    log.phase(7, "урок и итог")
    if круг.операции:
        текст_урока = ("круг 59: %s; страж повторов больше не душит дом — "
                       "он вход в работу, а не стена" % "; ".join(круг.операции))
    else:
        текст_урока = "круг 59: всё уже стояло — проверила здоровье и ушла"
    круг.урок(текст_урока)

    итог = [
        "-- ИТОГ круга 59:",
        "    зелёных строк: %d, красных: %d" % (log.ok_n, log.bang_n),
        "    операция: %s" % ("; ".join(круг.операции) if круг.операции
                             else "уже стояло — проверила здоровье и ушла "
                                  "(разрезов не было: %d)" % круг.уже_стояло),
        "    как проверить руками:",
        "      1) перезапусти дом (Стоп/Старт Марфы) — правки оживут;",
        "      2) скажи одно и то же дважды — второй ответ должен жить,",
        "         а не «Спрашивай иначе»; грубой фразы больше нет;",
        "      3) скажи «сделай ...» — Марфа ответит по сути И заведёт задачу:",
        "         каждые 3 минуты шаг, доклады ⟳ в чате, финиш с итогом;",
        "      4) «стоп задача» — мгновенная отмена; «стоп самостройка» —",
        "         выключит рабочие дела, «старт самостройка» — вернёт;",
        "      5) в 09:15 — утренний аудит с докладом; телеметрия стража —",
        "         logs/guard_k59.jsonl, дела самостройки — logs/selfbuild.jsonl,",
        "         досье Создателю — data/selfbuild/proposals/.",
        "    бэкапы и манифест: %s" % (armor.dir or "не нужны (сухой прогон)"),
        "    откат одной командой: python marfa_repair_13.py --rollback",
        "    лог круга: %s" % log.path,
    ]
    log.title("\n".join(итог))
    log.close()
    return 0 if log.bang_n == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
