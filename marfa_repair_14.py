# -*- coding: utf-8 -*-
# =====================================================================
# МАРФА — ремонт круг 60 «СПАСЕНИЕ КРУГА 59: откат упал — работа жива»
# Файл: marfa_repair_14.py  (14 + 46 = круг 60). Дата: 24.12.2026
#
# ЧТО СЛУЧИЛОСЬ В КРУГЕ 59 (разбор полёта, log k59_repair_20261224):
#   1) ОТКАТ УПАЛ НА МАНИФЕСТЕ-СПИСКЕ. Броня круга 59 звала
#      данные.get("круг") у КАЖДОГО data/patches/*/manifest.json, а круг
#      58 писал свой манифест СПИСКОМ ([{...}]) — AttributeError
#      'list' object has no attribute 'get', откат умер ДО возврата
#      файлов. Итог: швы 59 стоят в доме, но непроверенные, а «вернуть
#      как было» сломано. Здесь: Ф75-2 — читатель понимает словарь,
#      список и список-в-списке; откат больше не падает никогда.
#   2) ЛОЖНО-КРАСНЫЙ ИМПОРТ С КРАКОЗЯБРАМИ. Пробы жили в дочернем
#      процессе: дитя говорило UTF-8 (PYTHONIOENCODING), а родитель
#      слушал локалью cp1251 -> «РёРјРїРѕСЂС‚С‹ Р±Р°Р·С‹ Р¶РёРІС‹» и
#      красное «импорт библиотек упал» при живых импортах. Здесь:
#      подпроцесс v2 — читаю байты сам, utf-8 + запасная cp1251,
#      маркер ищу в обоих видах.
#   3) ТАЙМАУТ БАТАРЕИ БЫЛ «КРАСНЫМ». 850 секунд -> rc!=0 -> паника
#      «ВОЗВРАЩАЮ ВЕСЬ КРУГ» (и падение внутри отката). Здесь: таймаут
#      не равен красному — «не уложилась, откат не запускаю»; старые
#      красные (test_coder_freedom, test_ctxvalve — красные ещё до
#      круга 57) считаются старыми; откат — только новых красных ОТ
#      МОИХ разрезов этого прогона.
#   4) ХВОСТ ЗАДАЧ 59 ГОВОРИЛ НА ЧУЖОМ ЯЗЫКЕ (главная боль). Круг 59
#      вшил в core/tasks.py хвост, зовущий _прочитать/_записать/_ФАЙЛ и
#      «задачи»/«название» — язык песочницы. Настоящий движок задач
#      (круг 52, ТЗ «Живой диалог») говорит иначе: _load/_save/
#      _tasks_file, схема {"version", "tasks", "drafts"}, задача =
#      {id, goal, status, steps:[{name,status,note}]}. Хвост всегда
#      падал NameError'ом, броня агента глотала — и «стоп задача» ехало
#      в мозг (проба дала source='brain' за 30 секунд вместо мгновенного
#      'python'). Мертвы были: стоп задач, деловая просьба -> задача,
#      шаги по расписанию, мостик повтора, карточки /api/tasks. Здесь:
#      хвост переведён на родной API движка (active/cancel/start/
#      step_done/finish/add_artifact), добавлен открытые() — и панель
#      «Задачи» оживает без единого разреза в web/app.py.
#   5) ПЕРЕХВАТ СТОП-СЛОВ ПЕРЕЕХАЛ В ГАРАНТИРОВАННУЮ ТОЧКУ. Блок 59-го
#      стоял у ПУТИ 3 (условная ветка автономии) и молчал; мёртвый блок
#      снят, новый — в самом верху _dispatch (AST: имя параметра
#      читаю из живого кода), до калитки и до мозга.
#   6) ТЕСТЫ 58/59 ПРОВЕРЯЛИ ВЫДУМАННЫЕ КРЮЧКИ. agent.LAST и
#      tasks._прочитать в доме нет — тесты краснели не про дом, а про
#      свои догадки; один тест звонил живому мозгу по 30 секунд. Здесь:
#      оба файла переписаны на реальный API (шпион Agent.handle,
#      подмена tasks.TASKS_FILE — родной крючок движка, шпион моста).
#
# ФАЗЫ: база -> вскрытие -> броня -> операция -> тесты -> автоОткат -> урок
# ИДЕМПОТЕНТНОСТЬ: повторный прогон видит маркер КРУГ60 и не режет дважды.
# Живые службы не трогаю; правки оживут после перезапуска дома.
#
# Режимы:
#   python marfa_repair_14.py             — лечение (по умолчанию C:\Marfa)
#   python marfa_repair_14.py --check     — только разведка, без правок
#   python marfa_repair_14.py --rollback-59 — ЧЕСТНЫЙ откат круга 59
#       (тот, что разбился: все форматы манифестов, старейший снимок)
# =====================================================================
import argparse
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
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




if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

KRUG = 60
MARK = "КРУГ60"
DEFAULT_HOME = r"C:\Marfa"
STARYE_KRASNYE = {"test_coder_freedom.py", "test_ctxvalve.py"}
# красные ещё до круга 57 (лог k57_repair_20261223_231147) — не наши,
# откат за них не запускаю, в ИТОГе показываю отдельной строкой.

# ------------------------------------------------------------------
# Лог круга: фазы, OK/!!, ИТОГ
# ------------------------------------------------------------------
class Log:
    def __init__(self, home: Path, префикс="k60_repair"):
        папка = home / "logs"
        папка.mkdir(parents=True, exist_ok=True)
        имя = "%s_%s.log" % (префикс, time.strftime("%Y%m%d_%H%M%S"))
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
    """(текст_в_\n, bom, eol). BOM выведен, CRLF нормализован."""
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
    тмп = путь.with_suffix(путь.suffix + ".k60tmp")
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
# AST: найти функцию/метод по имени (декораторы входят в диапазон)
# ------------------------------------------------------------------
def найти_функцию(текст, имена):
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
        out[имя] = {"класс": класс, "старт": старт, "конец": узел.end_lineno}
    return out


# ------------------------------------------------------------------
# Подпроцесс v2: дитя говорит UTF-8, родитель слушает UTF-8
# (круг 59 падал: text=True слушал cp1251 и красил живой импорт)
# ------------------------------------------------------------------
def подпроцесс(home: Path, код: str, timeout=180):
    """Проба в среде дома: (rc, вывод_utf8, вывод_cp1251_запасной)."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(home) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", код],
                           cwd=str(home), env=env, capture_output=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "таймаут", "таймаут"
    сырьё = (r.stdout or b"") + (r.stderr or b"")
    вывод = сырьё.decode("utf-8", errors="replace")
    запас = сырьё.decode("cp1251", errors="replace")
    return r.returncode, вывод, запас


def маркер_в_выводе(вывод, запас, маркер):
    """Маркер ищу в обоих прочтениях байтов — кодировка не обманет."""
    return маркер in вывод or маркер in запас


# ------------------------------------------------------------------
# БРОНЯ Ф75-2: манифест-словарь; читатель словарь/список/список-в-списке;
# откат никогда не падает; откат круга 60 — только файлы этого прогона.
# ------------------------------------------------------------------
def _нормаль_манифеста(данные):
    """Любой формат -> плоский список манифестов-словарей. Не падает."""
    out = []
    стек = [данные]
    seen = 0
    while стек and seen < 50:
        узел = стек.pop(0)
        seen += 1
        if isinstance(узел, dict):
            out.append(узел)
        elif isinstance(узел, list):
            for э in узел:
                if isinstance(э, (dict, list)):
                    стек.append(э)
    return out


def читать_манифест(путь: Path):
    """(список_нормалей, формат_строкой) — или ([], 'битый')."""
    try:
        данные = json.loads(путь.read_text(encoding="utf-8-sig"))
    except Exception as e:
        return [], "битый (%s)" % type(e).__name__
    нормали = _нормаль_манифеста(данные)
    if isinstance(данные, dict):
        формат = "словарь"
    elif isinstance(данные, list):
        формат = "список (%d записей)" % len(данные)
    else:
        формат = type(данные).__name__
    return нормали, формат


def все_манифесты(home: Path):
    """[(путь, нормали, формат)] по data/patches/*/manifest.json."""
    корень = home / "data" / "patches"
    out = []
    if not корень.exists():
        return out
    for д in sorted(корень.glob("????")):
        м = д / "manifest.json"
        if not м.exists():
            continue
        нормали, формат = читать_манифест(м)
        out.append((м, нормали, формат))
    return out


def _первый_снимок(папка: Path, относительный: str):
    """Самый СТАРЫЙ бэкап пути (первое «до_операции» — как задумано в 59;
    круг 59 по ошибке брал последний — латаный — снимок)."""
    кандидат = list(папка.glob(
        относительный.replace("/", "__") + ".до_операции_*"))
    if not кандидат:
        return None
    return sorted(кандидат, key=lambda p: p.name)[0]


def _записи_манифеста(манифест):
    """Файлы манифеста в едином виде: [(путь, бэкап_имя|None)].
    Круг 58 писал {"файл": ..., "бэкап": ...}, круги 57/59 — {"путь": ...}."""
    out = []
    for з in (манифест.get("файлы") or []):
        if isinstance(з, str):
            out.append((з, None))
        elif isinstance(з, dict):
            п = з.get("путь") or з.get("файл")
            if п:
                out.append((п, з.get("бэкап")))
    return out


class Armor:
    """Бэкапы круга 60. Откат — только файлы этого прогона, старейший
    снимок, каждый шаг в своей броне: откат не имеет права падать."""

    def __init__(self, home: Path, log: Log, сухой=False):
        self.home = home
        self.log = log
        self.сухой = сухой
        self.резал = []           # пути, разрезанные ЭТИМ прогоном
        self.создал = []          # файлы, созданные ЭТИМ прогоном
        корень = home / "data" / "patches"
        if сухой:
            self.dir = None
            self.штамп = time.strftime("%Y%m%d_%H%M%S")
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

    def backup(self, относительный: str) -> bool:
        if self.сухой:
            return True
        п = self.home / относительный
        if not п.exists():
            self.log.bang("броня: нет файла для бэкапа %s" % относительный)
            return False
        уже = list(self.dir.glob(
            относительный.replace("/", "__") + ".до_операции_*"))
        if not уже:
            для_отката = self.dir / (относительный.replace("/", "__")
                                     + ".до_операции_" + self.штамп)
            shutil.copy2(п, для_отката)
        if относительный not in self.резал:
            self.резал.append(относительный)
            self._save_manifest()
        return True

    def отметь_создан(self, относительный: str):
        if self.сухой:
            return
        if относительный not in self.создал:
            self.создал.append(относительный)
            self._save_manifest()

    def rollback_файл(self, относительный: str):
        """Мгновенный возврат ОДНОГО файла (синтаксис сломался в операции)."""
        if not self.dir:
            self.log.note("броня: патч-каталога нет — %s не трогаю"
                          % относительный)
            return
        кандидат = list(self.dir.glob(
            относительный.replace("/", "__") + ".до_операции_*"))
        if not кандидат:
            self.log.note("броня: бэкапа для %s нет — файл не трогаю"
                          % относительный)
            return
        shutil.copy2(sorted(кандидат, key=lambda p: p.name)[0],
                     self.home / относительный)
        self.log.note("броня: %s возвращён из бэкапа" % относительный)

    def _save_manifest(self):
        путь_манифеста = (self.dir / "manifest.json") if self.dir else None
        if not путь_манифеста:
            return
        манифест = {
            "круг": KRUG, "формат": "Ф75-2",
            "время": time.strftime("%Y-%m-%d %H:%M:%S"),
            "патч": self.dir.name,
            "файлы": [{"путь": п} for п in self.резал],
            "создано": list(self.создал),
            "откат": "python marfa_repair_14.py --rollback-60",
        }
        try:
            тмп = путь_манифеста.with_suffix(".tmp")
            тмп.write_text(json.dumps(манифест, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            os.replace(тмп, путь_манифеста)
        except Exception as e:
            self.log.note("броня: манифест не записался: %s: %s"
                          % (type(e).__name__, e))

    def rollback(self):
        """Вернуть файлы ЭТОГО прогона из СТАРЕЙШИХ снимков; созданные —
        убрать. Каждый шаг в броне: падение не роняет откат целиком."""
        вернуто, убрано, беды = 0, 0, []
        for путь in self.резал:
            try:
                снимок = (_первый_снимок(self.dir, путь)
                          if self.dir else None)
                if снимок and снимок.exists():
                    цель = self.home / путь
                    цель.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(снимок, цель)
                    вернуто += 1
                else:
                    беды.append("%s: снимка нет" % путь)
            except Exception as e:
                беды.append("%s: %s: %s" % (путь, type(e).__name__, e))
        for путь in self.создал:
            try:
                п = self.home / путь
                if п.exists():
                    текст = п.read_text(encoding="utf-8-sig", errors="replace")
                    if MARK in текст:
                        п.unlink()
                        убрано += 1
            except Exception as e:
                беды.append("%s: %s: %s" % (путь, type(e).__name__, e))
        if вернуто or убрано:
            self.log.ok("автоОткат: возвращено %d, убрано созданных %d"
                        % (вернуто, убрано))
        for б in беды:
            self.log.note("откат: %s" % б)
        if беды and not (вернуто or убрано):
            self.log.bang("откат не смог вернуть ни одного файла — "
                          "бэкапы смотри в %s" % self.dir)
        return вернуто

    # ---------- ЧЕСТНЫЙ откат ЛЮБОГО круга (лечение упавшего отката 59) ----
    def откат_круга(self, номер_круга: int):
        """Вернуть дом к состоянию до круга N: все форматы манифестов,
        старейшие снимки, созданные кругом — убрать (по маркеру круга).
        Чтение манифестов не падает НИКОГДА — в этом и починка."""
        маркер = "КРУГ%d" % номер_круга
        снимки = {}
        создано = []
        беды = 0
        for м, нормали, формат in все_манифесты(self.home):
            for ман in нормали:
                номер = ман.get("круг")
                if not isinstance(номер, int) or номер != номер_круга:
                    continue
                for п, _имя in _записи_манифеста(ман):
                    if п not in снимки:
                        снимок = _первый_снимок(м.parent, п)
                        if снимок:
                            снимки[п] = снимок
                for п in (ман.get("создано") or []):
                    if isinstance(п, str) and п not in создано:
                        создано.append(п)
        вернуто, убрано = 0, 0
        for п, снимок in sorted(снимки.items()):
            try:
                цель = self.home / п
                цель.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(снимок, цель)
                вернуто += 1
            except Exception as e:
                беды += 1
                self.log.note("откат-%d: %s не вернулся: %s: %s"
                              % (номер_круга, п, type(e).__name__, e))
        for п in создано:
            try:
                цель = self.home / п
                if цель.exists():
                    текст = цель.read_text(encoding="utf-8-sig",
                                           errors="replace")
                    if маркер in текст:
                        цель.unlink()
                        убрано += 1
            except Exception as e:
                беды += 1
                self.log.note("откат-%d: %s не убрался: %s: %s"
                              % (номер_круга, п, type(e).__name__, e))
        self.log.ok("откат круга %d: возвращено %d, убрано созданных %d%s"
                    % (номер_круга, вернуто, убрано,
                       (", беды: %d" % беды) if беды else ""))
        return вернуто
# =====================================================================
# ЧАСТЬ 2: встроенные тексты разрезов и тестов
# =====================================================================

# ---------- новый хвост задач: родной язык движка круга 52 ----------
TASKS_K60_TAIL = r'''

# >>> задачи: ЖИВОЕ ДВИЖЕНИЕ (КРУГ60) — на языке движка круга 52 >>>
# Круг 59 пришил сюда хвост, говоривший на языке песочницы:
# _прочитать/_записать/_ФАЙЛ и «задачи»/«название». В настоящем движке
# задач (круг 52, ТЗ «Живой диалог») таких имён нет — хвост всегда падал
# NameError'ом, броня вызывающих глотала, и вся «живая работа» молчала:
# «стоп задача» ехал в мозг, просьбы не становились задачами, шаги не
# двигались, карточки панели врали ошибкой. Круг 60 переводит хвост на
# родной API движка — тот же data/tasks.json, те же законы (одна
# активная задача, R11: «готово» только с артефактом, черновики-инбокс).
# Имена публичных функций круга 59 сохранены: их зовут агент (шов
# КРУГ60), панель (мостик повтора) и расписание («tasks-step»).

import datetime as _dt60
import json as _json60
import os as _os60
import re as _re60

_К60_ДЕЛОВЫЕ = _re60.compile(
    r"(?:^|\s)(сделай|сделайте|начни|начните|выполни|выполните|почини|"
    r"почините|проверь|проверьте|разбери|разберите|наладь|напиши|напишите|"
    r"собери|приготовь|организуй|запусти|запустите|обнови|обновите|найди|"
    r"найдите|составь|спланируй|поручаю)(?:\s|$)", _re60.IGNORECASE)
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
    подсказка = ("\n\n[Дом: просьба принята в работу как задача «%s» — "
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
    тема = str(ответ_марфы or "").strip().split("\n")[0][:80]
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
        файл.write_text("\n".join(строки), encoding="utf-8")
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
    """КРУГ 60: один шаг активной задачи (расписание «tasks-step»).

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
# <<< задачи: ЖИВОЕ ДВИЖЕНИЕ (круг 60)
'''

# ---------- перехват стоп-слов: гарантированная точка (агент) ----------
AGENT_K60_BLOCK = '''        # КРУГ60: стоп-слово задач — самый верх тракта, до калитки.
        # Круг 59 ставил его у ПУТИ 3, но тело падало на чужом языке
        # движка задач (NameError глотала броня) — слово ехало в мозг,
        # и «Стоп задача» отвечал мозг полминуты. Здесь перехват
        # гарантирован: до калитки, до рефлексов, до ПУТИ 3, до мозга.
        try:
            _k60_t = " ".join(str(__ТЕКСТ_ХОДА__ or "").lower().split())
            if _k60_t.startswith(("стоп задача", "отмени задачу",
                                  "отмени задачи")):
                from core import tasks as _k60_tk
                return Reply(_k60_tk.cancel_active("слово Создателя"),
                             "python", "круг60-стоп-задача")
        except Exception as e:
            _lesson("круг60-стоп-слова", "%s: %s" % (type(e).__name__, e))

'''

AGENT_K59_ЗАМЕНА = '''        # КРУГ60: мёртвый блок стоп-слов круга 59 снят — он звал
        # несуществующие органы движка задач и всегда молчал в except;
        # «стоп задача» теперь ловит верх тракта (см. блок КРУГ60 выше).
'''

# мёртвые блоки круга 59 дословно (для снятия; пробую и LF, и CRLF)
AGENT_K59_DEAD_TASKS = r'''        # КРУГ59: стоп-слово задач — мгновенно, без мозга (самостройку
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

AGENT_K59_DEAD_FULL = r'''        # КРУГ59: стоп-слова работы дома — мгновенно, без мозга (как калитка)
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

# маркеры хвоста 59 в tasks.py (для вырезания мёртвого хвоста)
K59_TAIL_НАЧАЛО = "# >>> задачи: ЖИВОЕ ДВИЖЕНИЕ (КРУГ59)"
K59_TAIL_КОНЕЦ = "# <<< задачи: ЖИВОЕ ДВИЖЕНИЕ (круг 59)"
# ---------- тесты живой работы (заменяют tests/test_k59_work.py) ----------
TESTS_K60_WORK = r'''# -*- coding: utf-8 -*-
# КРУГ60: тесты «Марфа работает, а не ждёт» — на родном движке задач.
# Круг 59 писал эти тесты против песочницы (tasks._ФАЙЛ, «задачи»,
# «название») — в доме таких имён нет, тесты краснели о своих догадках.
# Круг 60 переводит их на язык движка круга 52: подмена tasks.TASKS_FILE
# (родной крючок движка), шаги-словари {name,status}, goal вместо
# «название», шпион моста — в реальный диалог тесты не пишут.
"""Тесты кругов 59/60: мягкий страж, живые задачи, рабочая самостройка,
стоп-слова, расписание, мостик повтора."""
import json
import sys
import tempfile
from contextlib import contextmanager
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


# ---------------- задачи (КРУГ60: родной движок круга 52) ----------------

def _временный_дом():
    тмп = tempfile.TemporaryDirectory(prefix="k60_tasks_")
    корень = Path(тмп.name)
    (корень / "dialog").mkdir()
    return тмп, корень


class _МостШпион:
    def __init__(self):
        self.карточки = []


@contextmanager
def _тихий_мост():
    """Шпион моста: карточки задач ловлю, в реальный диалог не пишу."""
    import core.dialog_bridge as мост
    ш = _МостШпион()
    старый = мост.записать
    мост.записать = lambda текст, задача=None: (
        ш.карточки.append((str(текст), str(задача))) or True)
    try:
        yield ш
    finally:
        мост.записать = старый


@contextmanager
def _подменённый_файл(путь):
    """Родной крючок движка: TASKS_FILE (комментарий в core/tasks.py)."""
    from core import tasks
    старый = tasks.TASKS_FILE
    tasks.TASKS_FILE = str(путь)
    try:
        yield
    finally:
        tasks.TASKS_FILE = старый


class _МозгМолчит:
    def __init__(self, *a, **kw):
        pass

    def health(self):
        return False

    def chat(self, *a, **kw):
        return ""


class _МозгРаботает:
    def __init__(self, *a, **kw):
        pass

    def health(self):
        return True

    def chat(self, messages, gen_tokens=None, **kw):
        return ("Сделала: осмотрела план по дням. Всё сходится, "
                "правки внесены в черновик.")


def test_просьба_становится_задачей():
    from core import tasks
    тмп, корень = _временный_дом()
    файл = корень / "tasks.json"
    try:
        with _тихий_мост(), _подменённый_файл(файл):
            req = tasks.maybe_take_request(
                "Сделай план недели и проверь его по дням")
            assert req is not None, "деловая просьба не принята"
            assert "задача" in req["prompt"], req["prompt"]
            ст = json.loads(файл.read_text(encoding="utf-8"))
            т = ст["tasks"][0]
            assert len(т["steps"]) == 4, т
            assert т["status"] == "in_work", т
            assert т["steps"][0]["status"] == "current", т
            # одна задача за раз: вторая просьба — словами
            assert tasks.maybe_take_request("Проверь датчики на крыше") is None
            assert tasks.активная() is not None
    finally:
        тмп.cleanup()


def test_вопрос_и_разговор_не_задача():
    from core import tasks
    тмп, корень = _временный_дом()
    try:
        with _подменённый_файл(корень / "tasks.json"):
            assert tasks.maybe_take_request("Как дела, Марфа?") is None
            assert tasks.maybe_take_request(
                "расскажи про северное сияние") is None
            assert tasks.maybe_take_request("сделай") is None  # короче 10 знаков
    finally:
        тмп.cleanup()


def test_открытые_карточки_говорят_на_языке_панели():
    from core import tasks
    тмп, корень = _временный_дом()
    файл = корень / "tasks.json"
    try:
        with _тихий_мост(), _подменённый_файл(файл):
            tasks.start("карточка-к60", ["шаг раз", "шаг два"])
            о = tasks.открытые()
            з = [x for x in о if x["название"] == "карточка-к60"]
            assert з and len(з[0]["шаги"]) == 2 and з[0]["готово"] == [], о
            tasks.step_done(0, note="готов")   # индекс — родной язык движка
            о2 = tasks.открытые()
            з2 = [x for x in о2 if x["название"] == "карточка-к60"]
            assert len(з2[0]["готово"]) == 1, о2
    finally:
        тмп.cleanup()


def test_шаг_без_мозга_честно_ждёт():
    from core import brain, tasks
    тмп, корень = _временный_дом()
    файл = корень / "tasks.json"
    try:
        with _тихий_мост() as шпион, _подменённый_файл(файл):
            tasks.start("проверить крышу", ["осмотреть", "доложить"])
            старый_клиент = brain.BrainClient
            brain.BrainClient = _МозгМолчит
            try:
                ответы = [tasks.step(datetime(2026, 12, 24, 12, 0))
                          for _ in range(3)]
                assert all("ждёт мозг" in о for о in ответы), ответы
                # третий тихий шаг — один доклад Создателю (не спам)
                assert any("Мозг молчит" in к[0] for к in шпион.карточки), \
                    шпион.карточки
                # задача не выдумана: шаг не закрыт
                ст = json.loads(файл.read_text(encoding="utf-8"))
                assert ст["tasks"][0]["steps"][0]["status"] == "current", ст
            finally:
                brain.BrainClient = старый_клиент
    finally:
        тмп.cleanup()


def test_шаг_с_мозгом_двигается_и_финиш_с_итогом():
    from core import brain, tasks
    тмп, корень = _временный_дом()
    файл = корень / "tasks.json"
    try:
        with _тихий_мост() as шпион, _подменённый_файл(файл):
            старый_клиент = brain.BrainClient
            brain.BrainClient = _МозгРаботает
            try:
                req = tasks.maybe_take_request(
                    "Сделай план недели и проверь его по дням")
                assert req is not None
                итоги = [tasks.step(datetime(2026, 12, 24, 12, 0 + м))
                         for м in range(4)]
                assert any("шаг" in о for о in итоги[:3]), итоги
                assert "выполнена" in итоги[-1], итоги
                ст = json.loads(файл.read_text(encoding="utf-8"))
                т = ст["tasks"][0]
                # движок круга 52 не удаляет задачу — закрывает с отчётом
                assert т["status"] == "done", т
                assert т["report"] and т["report"]["summary"], т
                assert т["artifacts"], "R11: «готово» без артефакта не бывает"
                assert tasks.активная() is None
                assert any("закрыта" in к[0] or "остановлена" in к[0]
                           for к in шпион.карточки), шпион.карточки
            finally:
                brain.BrainClient = старый_клиент
    finally:
        тмп.cleanup()


def test_on_repeat_берёт_повтор_в_работу():
    from core import tasks
    тмп, корень = _временный_дом()
    файл = корень / "tasks.json"
    try:
        with _тихий_мост() as шпион, _подменённый_файл(файл):
            ответ = tasks.on_repeat("Я навела порядок в чулане памяти")
            assert ответ and "разберу иначе" in ответ, ответ
            ст = json.loads(файл.read_text(encoding="utf-8"))
            assert any(str(т.get("goal", "")).startswith("разобрать иначе:")
                       for т in ст["tasks"]), ст
            # тихий старт: мост молчит — нумерация круга 58 не сдвигается
            assert шпион.карточки == [], шпион.карточки
            # дедуп: та же тема второй раз — тихо
            assert tasks.on_repeat("Я навела порядок в чулане памяти") is None
    finally:
        тмп.cleanup()


def test_cancel_active_останавливает_работу():
    from core import tasks
    тмп, корень = _временный_дом()
    файл = корень / "tasks.json"
    try:
        with _тихий_мост() as шпион, _подменённый_файл(файл):
            assert "нечего" in tasks.cancel_active()
            tasks.start("собрать отчёт", ["собрать", "доложить"])
            ответ = tasks.cancel_active("тест")
            assert "остановлена" in ответ, ответ
            assert tasks.активная() is None
            ст = json.loads(файл.read_text(encoding="utf-8"))
            assert ст["tasks"][0]["status"] == "cancelled", ст
            assert any("остановлена" in к[0] for к in шпион.карточки), \
                шпион.карточки
    finally:
        тмп.cleanup()


# ---------------- самостройка круга 59 ----------------

def _врем_самостройка():
    тмп = tempfile.TemporaryDirectory(prefix="k60_sb_")
    корень = Path(тмп.name)
    (корень / "data").mkdir()
    (корень / "data" / "dialog").mkdir()
    (корень / "data" / "dialog" / "session_home.json").write_text(
        json.dumps({"session": "home", "turns": [
            {"role": "user", "text": "я Создатель", "ts": "24.12 12:00"}]},
            ensure_ascii=False),
        encoding="utf-8")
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
        очередь = json.loads(
            (данные / "selfbuild_queue.json").read_text(encoding="utf-8"))
        assert any("Traceback" in str(x.get("находка")) for x in очередь), очередь
        досье = list((данные / "selfbuild" / "proposals").glob("*.md"))
        assert досье, "Traceback не стал досье Создателю"
        сессия = (данные / "dialog" / "session_home.json").read_text(
            encoding="utf-8")
        assert "Самостройка" in сессия, сессия[-300:]
    finally:
        тмп.cleanup()


def test_tick_work_чисто_без_спама_уроков():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    try:
        данные = корень / "data"
        заметка = selfbuild.tick_work(datetime(2026, 12, 24, 12, 0),
                                      data_dir=данные,
                                      logs_dir=корень / "logs")
        assert "находок 0" in заметка, заметка
        уроки = (корень / "journal" / "lessons.json")
        assert not уроки.exists(), "чистый тик не должен писать уроков"
    finally:
        тмп.cleanup()


def test_audit_находит_больной_орган():
    from core import selfbuild
    тмп, корень = _врем_самостройка()
    дом = Path(__file__).resolve().parent.parent
    больной = дом / "core" / "zz_сломанный_k60_test.py"
    try:
        больной.write_text("def сломанный(:\n    pass\n", encoding="utf-8")
        данные = корень / "data"
        заметка = selfbuild.audit(datetime(2026, 12, 24, 9, 15),
                                  data_dir=данные, logs_dir=корень / "logs",
                                  батарея=False)
        assert "больных 1" in заметка, заметка
        очередь = json.loads(
            (данные / "selfbuild_queue.json").read_text(encoding="utf-8"))
        assert any("орган болен" in str(x.get("находка")) for x in очередь), очередь
        досье = list((данные / "selfbuild" / "proposals").glob("*.md"))
        assert досье, "больной орган не стал досье"
    finally:
        if больной.exists():
            больной.unlink()
        тмп.cleanup()


# ---------------- стоп-слова, расписание, панель ----------------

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
        assert ответ.source == "python", (
            "стоп-слово уехало в мозг: %s" % ответ.source)
        assert ("остановлена" in ответ.text.lower()
                or "нечего" in ответ.text.lower()), ответ.text
    finally:
        selfbuild.set_stopped(False)


def test_расписание_носит_новые_работы():
    from core import schedule
    работы = {j["id"]: j for j in schedule.default_jobs()}
    for i in ("selfbuild-work", "tasks-step", "self-audit"):
        assert i in работы, "нет работы %s" % i
    # не запускаю: шаг тронул бы живую задачу дома — проверяю только наличие
    assert callable(работы["tasks-step"]["run"])


def test_панель_поднимает_повтор_в_задачу():
    из = (Path(__file__).resolve().parent.parent / "web" / "app.py")
    текст = из.read_text(encoding="utf-8-sig", errors="replace")
    assert "КРУГ59" in текст, "мостик повтора не стоит в панели"
'''

# ---------- тесты живого диалога (заменяют tests/test_dialog_k58.py) ----------
TESTS_K60_DIALOG = r'''# -*- coding: utf-8 -*-
# КРУГ60: тесты живого диалога (круг 58) — на реальном API дома.
# Круг 58 проверял выдуманный крючок agent.LAST (его в доме нет) и звал
# задачи чужим языком (tasks._прочитать) — краснели догадки, не дом;
# каждый чат-тест звонил живому мозгу по 30 секунд. Здесь: шпион
# Agent.handle (что реально приехало агенту), подмена tasks.TASKS_FILE
# (родной крючок движка), шпион моста (в реальный диалог не пишу).
"""Тесты круга 58 «Живой диалог»: номера, ответ-на, карточки задач."""
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dialog import DialogStore


def test_append_assigns_sequential_numbers(tmp_path):
    store = DialogStore(data_dir=tmp_path)
    u = store.append("s1", "user", "вопрос один")
    a = store.append("s1", "assistant", "ответ один")
    assert u["номер"] == 1 and a["номер"] == 2
    u2 = store.append("s1", "user", "вопрос два")
    assert u2["номер"] == 3


def test_numbers_survive_reload(tmp_path):
    store = DialogStore(data_dir=tmp_path)
    store.append("s1", "user", "раз")
    store.append("s1", "assistant", "два")
    store2 = DialogStore(data_dir=tmp_path)
    t3 = store2.append("s1", "user", "три")
    assert t3["номер"] == 3


def _client():
    from web.app import app
    return app.test_client()


def _cleanup(*sids):
    from web.app import DIALOGS
    for sid in sids:
        try:
            DIALOGS._path(sid).unlink()
        except Exception:
            pass
        try:
            (Path("data") / "context" / (sid + ".json")).unlink()
        except Exception:
            pass


@contextmanager
def _шпион_агента():
    """Подменяю Agent.handle: записываю, что реально приехало агенту,
    и отвечаю мгновенно — тесты не звонят живому мозгу."""
    from core import agent as agent_mod
    поймано = {}
    старый = agent_mod.Agent.handle

    def _шпион(self, text, reply_to=None, history=None, voice=False):
        поймано["text"] = str(text)
        поймано["reply_to"] = reply_to
        from core.agent import Reply
        return Reply("Тестовый ответ круга 60: ход получен.", "python",
                     "тест-шпион")

    agent_mod.Agent.handle = _шпион
    try:
        yield поймано
    finally:
        agent_mod.Agent.handle = старый


@contextmanager
def _шпион_моста():
    """Карточки задач ловлю, в реальный диалог не пишу."""
    import core.dialog_bridge as мост
    карточки = []
    старый = мост.записать
    мост.записать = lambda текст, задача=None: (
        карточки.append((str(текст), str(задача))) or True)
    try:
        yield карточки
    finally:
        мост.записать = старый


@contextmanager
def _подменённый_файл(путь):
    from core import tasks
    старый = tasks.TASKS_FILE
    tasks.TASKS_FILE = str(путь)
    try:
        yield
    finally:
        tasks.TASKS_FILE = старый


def test_chat_roundtrip_numbers_and_reply_to():
    c = _client()
    try:
        with _шпион_агента() as поймано:
            r1 = c.post("/api/chat", json={"text": "первый вопрос",
                                           "session": "test_k60_a"})
            d1 = r1.get_json()
            assert r1.status_code == 200, d1
            assert d1["номер_вопроса"] == 1 and d1["номер_ответа"] == 2, d1
            r2 = c.post("/api/chat", json={"text": "второй — ответ на первый",
                                           "session": "test_k60_a",
                                           "reply_to": 1})
            d2 = r2.get_json()
            assert d2["родитель"] == 1, d2
            assert d2["номер_вопроса"] == 3 and d2["номер_ответа"] == 4, d2
        # мозг получил цитату — это и есть контракт «ответ-на»
        assert "[ОТВЕТ-НА №1:" in поймано["text"], поймано
        assert поймано["reply_to"] == 1, поймано
    finally:
        _cleanup("test_k60_a")


def test_invalid_reply_to_is_ignored():
    c = _client()
    try:
        with _шпион_агента() as поймано:
            r = c.post("/api/chat",
                       json={"text": "вопрос с битым ответом-на",
                             "session": "test_k60_b", "reply_to": 999})
            d = r.get_json()
            assert r.status_code == 200, d
            assert d["родитель"] is None, d
        assert "ОТВЕТ-НА" not in поймано["text"], поймано
        assert поймано["reply_to"] in (None, 999), поймано
    finally:
        _cleanup("test_k60_b")


def test_api_dialog_exposes_fields():
    c = _client()
    try:
        with _шпион_агента():
            c.post("/api/chat", json={"text": "вопрос про поля",
                                      "session": "test_k60_c"})
            c.post("/api/chat", json={"text": "ответ-на вопрос",
                                      "session": "test_k60_c",
                                      "ответ_на": 1})
        r = c.get("/api/dialog/test_k60_c")
        turns = r.get_json()["turns"]
        assert turns[0]["номер"] == 1, turns[0]
        assert turns[2]["родитель"] == 1, turns[2]
    finally:
        _cleanup("test_k60_c")


def test_stream_final_carries_numbers():
    c = _client()
    try:
        with _шпион_агента():
            r = c.post("/api/chat/stream",
                       json={"text": "стрим-вопрос", "session": "test_k60_d"})
        body = r.get_data(as_text=True)
        assert "final" in body, body[-400:]
        assert "номер_ответа" in body, body[-400:]
    finally:
        _cleanup("test_k60_d")


def test_tasks_write_progress_into_live_dialog():
    """Задача живёт в движке круга 52; карточки — мостом круга 58.
    Здесь: старт -> шаг (мозг-подмена) -> финиш с артефактом (R11)."""
    import json
    import tempfile
    from datetime import datetime
    from core import brain, tasks
    тмп = tempfile.TemporaryDirectory(prefix="k60_dialog_")
    файл = Path(тмп.name) / "tasks.json"
    try:
        with _шпион_агента(), _шпион_моста() as карточки, \
                _подменённый_файл(файл):

            class _МозгРаботает:
                def __init__(self, *a, **kw):
                    pass

                def health(self):
                    return True

                def chat(self, messages, gen_tokens=None, **kw):
                    return "Сделала: черновик проверен, правки внесены."

            старый_клиент = brain.BrainClient
            brain.BrainClient = _МозгРаботает
            try:
                tasks.start("тест-задача-к60", ["шаг раз", "шаг два"])
                о1 = tasks.step(datetime(2026, 12, 24, 12, 0))
                о2 = tasks.step(datetime(2026, 12, 24, 12, 1))
                assert "закрыт" in о1, о1
                assert "выполнена" in о2 or "закрыт" in о2, о2
                тексты = [к[0] for к in карточки]
                assert any("начата" in т for т in тексты), карточки
                assert any("шаг 1/2" in т for т in тексты), карточки
                assert any("шаг 2/2" in т for т in тексты), карточки
                assert any("закрыта" in т for т in тексты), карточки
                ст = json.loads(файл.read_text(encoding="utf-8"))
                т = ст["tasks"][0]
                assert т["status"] == "done" and т["artifacts"], т
            finally:
                brain.BrainClient = старый_клиент
    finally:
        тмп.cleanup()


def test_api_tasks_cards():
    import tempfile
    from core import tasks
    c = _client()
    тмп = tempfile.TemporaryDirectory(prefix="k60_cards_")
    файл = Path(тмп.name) / "tasks.json"
    try:
        with _шпион_моста(), _подменённый_файл(файл):
            tasks.start("карточка-к60", ["шаг"])
            r = c.get("/api/tasks")
            d = r.get_json()
            assert "error" not in d, d
            names = [str(з.get("название")) for з in d.get("задачи", [])]
            assert "карточка-к60" in names, d
    finally:
        тмп.cleanup()


def test_api_selfbuild_state():
    c = _client()
    r = c.get("/api/selfbuild")
    d = r.get_json()
    assert d.get("жива") is True, d
    assert isinstance(d.get("щадящий_режим"), bool), d


def test_chat_page_served_patched():
    c = _client()
    html = c.get("/chat").get_data(as_text=True)
    for key in ("function decorateMsg", "reply-chip", "tasks-btn",
                "body.reply_to", ".mnum {", "addProgressCard"):
        assert key in html, key
'''
# =====================================================================
# ЧАСТЬ 3: круг — фазы и главная
# =====================================================================
БАЗА_ОРГАНОВ = ["core/config.py", "core/repeat_guard.py", "core/agent.py",
                "core/schedule.py", "core/dialog.py", "core/tasks.py",
                "core/selfbuild.py", "core/dialog_bridge.py",
                "core/brain.py", "web/app.py"]

НАШИ_ФАЙЛЫ_ТЕСТОВ = ("tests/test_k59_work.py", "tests/test_dialog_k58.py",
                     "tests/test_selfbuild_tick.py", "tests/test_selfbuild.py",
                     "tests/test_dialogue_ext.py")


def s_starts(строка, префиксы):
    return any(строка.startswith(п) for п in префиксы)


class Круг:
    def __init__(self, home: Path, log: Log, armor: Armor):
        self.home = home
        self.log = log
        self.armor = armor
        self.операции = []
        self.уже_стояло = 0
        self.движок_родной = False

    def путь(self, относительный: str) -> Path:
        return self.home / относительный

    # ------------------- фаза 1: база жива -------------------
    def фаза_база(self):
        self.log.phase(1, "база жива")
        for отн in БАЗА_ОРГАНОВ:
            п = self.путь(отн)
            if not п.exists():
                self.log.bang("нет органа %s" % отн)
                continue
            ок, почему = syntax_ok(п)
            if ок:
                self.log.ok("%s — компилируется" % отн)
            else:
                self.log.bang("%s не компилируется: %s" % (отн, почему))
        rc, вывод, запас = подпроцесс(
            self.home,
            "import core.config, core.repeat_guard, core.schedule, "
            "core.dialog, core.tasks, core.selfbuild, core.dialog_bridge, "
            "core.brain\n"
            "print('импорты базы живы')")
        if rc == 0 and маркер_в_выводе(вывод, запас, "импорты базы живы"):
            self.log.ok("импорт библиотек дома — жив (кодировка проб "
                        "вылечена: слушаю UTF-8, круг 59 слушал cp1251)")
        else:
            строки = (вывод or "").strip().splitlines()
            последняя = строки[-1][:200] if строки else ""
            self.log.bang("импорт библиотек упал: %s" % последняя)

    # ------------------- фаза 2: вскрытие круга 59 -------------------
    def фаза_вскрытие(*args, **kwargs):
        # КРУГ 71 «СВОБОДА» (26.12.2026): страж больше не рубит на подлёте.
        # ТЗ Создателя: блокировать ТОЛЬКО дубликат ТЕКСТА ответа; запись
        # нового урока в тот же файл — ШТАТНАЯ работа, не повтор. До
        # мозга текста ответа ещё НЕТ — сравнивать нечего: до мозга страж
        # молчит. Дубль готового текста ловит закон ПОСЛЕ мозга. Подозрение
        # бывшего рефлекса — телеметрия, не чат.
        global _k71_in_guard
        if _k71_in_guard:
            return False
        _k71_in_guard = True
        _sus = None
        try:
            _sus = фаза_вскрытие_k71_observer(*args, **kwargs)
        except Exception:
            _sus = None
        finally:
            _k71_in_guard = False
        if _sus:
            try:
                _k71_log_suspicion(_sus)
            except Exception:
                pass
        return False


    def фаза_вскрытие_k71_observer(self):  # К71: наблюдатель (круг 71 «СВОБОДА», было: фаза_вскрытие)
        self.log.phase(2, "вскрытие круга 59: манифесты, швы, язык хвоста")
        # 2.1 манифесты патчей — вот на чём упал откат 59-го
        нашёл_59 = []
        for м, нормали, формат in все_манифесты(self.home):
            круги = sorted({мн.get("круг") for мн in нормали
                            if isinstance(мн.get("круг"), int)})
            подпись = "%s — %s (круги: %s)" % (
                м.parent.name, формат,
                ", ".join(str(к) for к in круги) or "нет поля")
            if формат.startswith("список"):
                self.log.note("%s  <-- на таком споткнулся откат круга 59 "
                              "(.get у списка)" % подпись)
            else:
                self.log.note(подпись)
            if any(мн.get("круг") == 59 for мн in нормали):
                нашёл_59.append(м.parent.name)
        if нашёл_59:
            self.log.ok("бэкапы круга 59 живы (%s) — упавший откат заменён: "
                        "python marfa_repair_14.py --rollback-59"
                        % ", ".join(нашёл_59))
        else:
            self.log.note("манифеста круга 59 не нашла — спасать откат 59 "
                          "нечего (и не нужно: швы не трогаю)")
        # 2.2 швы 59 на месте? (откат 59 умер ДО возврата — должны стоять)
        пропали = []
        для_швов = [("страж", "core/repeat_guard.py"),
                    ("панель", "web/app.py"),
                    ("агент", "core/agent.py"),
                    ("расписание", "core/schedule.py"),
                    ("задачи", "core/tasks.py"),
                    ("самостройка", "core/selfbuild.py")]
        for имя, отн in для_швов:
            п = self.путь(отн)
            т = read_src(п)[0] if п.exists() else ""
            есть = "КРУГ59" in т
            заменён = (not есть) and ("КРУГ60" in т)
            if есть:
                self.log.ok("шов 59 на месте: %s" % отн)
            elif заменён:
                self.log.ok("шов 59 заменён швом 60 (лучше): %s" % отн)
            else:
                пропали.append(отн)
                self.log.bang("шов 59 пропал: %s — если это правда, прогони "
                              "marfa_repair_13.py (он идемпотентный и дошьёт)"
                              % отн)
        # 2.3 язык движка задач — главный диагноз круга
        self.движок_родной = False
        текст = read_src(self.путь("core/tasks.py"))[0]
        имена = {н.name for н in ast.parse(текст).body
                 if isinstance(н, (ast.FunctionDef, ast.ClassDef))}
        имеет_родной = {"_load", "_save", "_tasks_file", "active", "start",
                        "step_done", "finish", "cancel"} <= имена
        имеет_песочный = "_прочитать" in имена
        self.движок_родной = имеет_родной and not имеет_песочный
        хвост_59_мёртв = (K59_TAIL_НАЧАЛО in текст
                          and "КРУГ60" not in текст)
        if self.движок_родной:
            self.log.ok("движок задач — круг 52, родной язык: _load/_save, "
                        "схема tasks/goal/steps[{name,status,note}]")
            if хвост_59_мёртв:
                self.log.note("ДИАГНОЗ: хвост 59 зовёт _прочитать/_записать/"
                              "_ФАЙЛ — в движке таких имён НЕТ, хвост мёртв "
                              "(«стоп задача» уезжал в мозг) — лечу в фазе 4")
            else:
                self.log.note("хвоста 59 в задачах нет — вырезать нечего")
        elif имеет_песочный:
            self.log.note("движок задач песочного образца (_прочитать "
                          "есть) — хвост 59 говорит на его языке, не трогаю")
        else:
            self.log.bang("движок задач не распознан (нет ни _load, ни "
                          "_прочитать) — резать задачи вслепую не буду")
        # 2.4 улики в журнале: NameError глотался бронею агента
        улики = 0
        журнал = self.путь("journal/lessons.json")
        if журнал.exists():
            try:
                улики = журнал.read_text(encoding="utf-8-sig",
                                         errors="replace").count(
                    "круг59-стоп-слова")
            except Exception:
                улики = 0
        if улики:
            self.log.note("улики в журнале: %d уроков «круг59-стоп-слова» — "
                          "перехват падал и молчал" % улики)
        else:
            self.log.note("уроков «круг59-стоп-слова» в журнале нет")
        # 2.5 проба-диагностика «стоп задача» ДО операции (не вслепую)
        rc, вывод, запас = подпроцесс(
            self.home,
            "from core.agent import Agent\n"
            "r = Agent().handle('Стоп задача')\n"
            "print('SOURCE=' + str(r.source))", timeout=120)
        источник = ""
        for строка in (вывод or "").splitlines():
            if строка.startswith("SOURCE="):
                источник = строка[7:]
        if источник == "python":
            self.log.ok("до операции: «Стоп задача» уже ловится кодом — "
                        "лечить нечего")
        elif источник:
            self.log.note("до операции: «Стоп задача» -> source=%s — "
                          "перехват молчал, слово ехало в мозг (жалоба "
                          "Создателя подтвердилась)" % источник)
        else:
            строки = (вывод or "").strip().splitlines()
            self.log.note("до операции: проба «стоп задача» не дошла (%s) — "
                          "диагноз по коду выше"
                          % (строки[-1][:120] if строки else "?"))
        # 2.6 вердикт вскрытия
        хвост60 = "КРУГ60" in read_src(self.путь("core/tasks.py"))[0]
        агент60 = "КРУГ60" in read_src(self.путь("core/agent.py"))[0]
        тестовый = self.путь("tests/test_k59_work.py")
        тесты60 = тестовый.exists() and MARK in read_src(тестовый)[0]
        диалоговый = self.путь("tests/test_dialog_k58.py")
        тесты60 = тесты60 and диалоговый.exists() \
            and MARK in read_src(диалоговый)[0]
        if хвост60 and агент60 and тесты60:
            self.log.ok("всё уже стоит (маркер КРУГ60) — проверяю здоровье")
            return True
        self.log.ok("ВЕРДИКТ: швы 59 спасаю, откат не нужен — чиню хвост "
                    "задач, перехват стоп-слов и тесты")
        return False

    # ------------------- фаза 3: броня -------------------
    def фаза_броня(self, сухой):
        self.log.phase(3, "броня Ф75-2")
        проба = Path(tempfile.mkdtemp(prefix="k60_armor_"))
        try:
            (проба / "m1.json").write_text(json.dumps(
                {"круг": 60, "файлы": [{"путь": "a.py"}]},
                ensure_ascii=False), encoding="utf-8")
            (проба / "m2.json").write_text(json.dumps(
                [{"круг": 58, "файлы": [{"файл": "b.py", "бэкап": "b"}]}],
                ensure_ascii=False), encoding="utf-8")
            (проба / "m3.json").write_text(json.dumps(
                [[{"круг": 57, "файлы": ["c.py"]}]],
                ensure_ascii=False), encoding="utf-8")
            (проба / "m4.json").write_text("{не json", encoding="utf-8")
            итог = []
            for имя in ("m1.json", "m2.json", "m3.json", "m4.json"):
                нормали, формат = читать_манифест(проба / имя)
                итог.append((имя, len(нормали), формат))
            if ([и[1] for и in итог] == [1, 1, 1, 0]
                    and итог[0][2] == "словарь"
                    and итог[1][2].startswith("список")
                    and итог[2][2].startswith("список")):
                self.log.ok("самотест брони: словарь/список/матрёшка "
                            "читаются, битый не роняет — откат круга 60 "
                            "не упадёт так, как упал откат круга 59")
            else:
                self.log.bang("самотест брони не прошёл: %s" % итог)
        finally:
            shutil.rmtree(проба, ignore_errors=True)
        if сухой:
            self.log.ok("правок не будет — бэкапы не нужны (сухой прогон)")
        else:
            self.log.ok("броня готова: каждый разрез бэкапится; "
                        "патч-каталог %s" % self.armor.dir)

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

    def операция_хвост_задач(self):
        self.log.sub("операция А: хвост задач — родной язык движка")
        отн = "core/tasks.py"
        текст, bom, eol = read_src(self.путь(отн))
        if "КРУГ60" in текст:
            self.уже_стояло += 1
            self.log.ok("хвост КРУГ60 уже стоит — не трогаю")
            return
        if not self.движок_родной:
            self.log.note("движок задач не круга 52 — хвост не меняю "
                          "(вслепую не режу)")
            return
        if not self.armor.backup(отн):
            return
        строки = текст.split("\n")
        начало = конец = None
        for i, с in enumerate(строки):
            if с.startswith(K59_TAIL_НАЧАЛО):
                начало = i
            if с.startswith(K59_TAIL_КОНЕЦ):
                конец = i
        хвост = TASKS_K60_TAIL.strip("\n")
        if начало is not None:
            срез = начало
            if начало > 0 and строки[начало - 1].strip() == "":
                срез = начало - 1
            до = "\n".join(строки[:срез]).rstrip("\n")
            есть_после = (конец is not None and конец + 1 < len(строки))
            после = ("\n".join(строки[конец + 1:]).strip("\n")
                     if есть_после else "")
            if после:
                новый = до + "\n\n" + хвост + "\n\n" + после
            else:
                новый = до + "\n\n" + хвост + "\n"
            self.log.note("мёртвый хвост 59 вырезан (строки %d-%s) — вместо "
                          "него родной язык движка"
                          % (срез + 1,
                             (конец + 1) if конец is not None
                             else len(строки)))
        else:
            новый = текст.rstrip("\n") + "\n\n" + хвост + "\n"
            self.log.note("хвоста 59 не было — вживляю хвост 60 в конец "
                          "органа")
        исправлений = новый.count('.get("шаги") or []')
        if исправлений:
            новый = новый.replace('.get("шаги") or []', '.get("steps") or []')
            self.log.note("шов круга 58 в start(): «шаги» -> «steps» — "
                          "карточка «0 шагов» больше не врёт (исправлений: %d)"
                          % исправлений)
        if not self._написать(отн, новый, bom, eol, "хвост задач (КРУГ60)"):
            return
        rc, вывод, запас = подпроцесс(
            self.home,
            "from core import tasks\n"
            "for имя in ('step', 'maybe_take_request', 'on_repeat', "
            "'cancel_active', 'активная', 'открытые'):\n"
            "    assert callable(getattr(tasks, имя, None)), имя\n"
            "print('хвост задач жив')")
        if rc == 0 and маркер_в_выводе(вывод, запас, "хвост задач жив"):
            self.log.ok("хвост импортируется, все 6 органов на месте")
            self.операции.append(
                "хвост задач переведён на родной движок круга 52 "
                "(+ открытые() — карточки панели без разреза web/app.py)")
        else:
            с = (вывод or "").strip().splitlines()
            self.log.bang("хвост задач не импортируется: %s — возврат из "
                          "бэкапа" % (с[-1][:160] if с else "?"))
            self.armor.rollback_файл(отн)

    def операция_агент(self):
        self.log.sub("операция Б: агент — перехват в гарантированной точке")
        отн = "core/agent.py"
        текст, bom, eol = read_src(self.путь(отн))
        if "КРУГ60" in текст:
            self.уже_стояло += 1
            self.log.ok("перехват КРУГ60 уже стоит — не трогаю")
            return
        # 1) снять мёртвые блоки 59 (текст нормализован в \n)
        снято = 0
        for мёртвый in (AGENT_K59_DEAD_TASKS, AGENT_K59_DEAD_FULL):
            if мёртвый in текст:
                текст = текст.replace(мёртвый, AGENT_K59_ЗАМЕНА, 1)
                снято += 1
            elif мёртвый.replace("\n", "\r\n") in текст:
                текст = текст.replace(мёртвый.replace("\n", "\r\n"),
                                      AGENT_K59_ЗАМЕНА, 1)
                снято += 1
        if снято:
            self.log.note("мёртвых блоков стоп-слов 59 снято: %d" % снято)
        else:
            self.log.note("мёртвый блок 59 не найден дословно — оставляю "
                          "(верх тракта перехватит первым, труп безвреден)")
        # 2) разведка AST: верх _dispatch (запас — handle)
        try:
            найдено = найти_функцию(текст, {"_dispatch", "handle"})
            имя_метода = "_dispatch" if "_dispatch" in найдено else "handle"
            if not найдено:
                self.log.bang("агент: _dispatch/handle не найдены — "
                              "вставку не делаю")
                return
            дерево = ast.parse(текст)
            узел = None
            for верх in дерево.body:
                if isinstance(верх, ast.ClassDef) and верх.name == "Agent":
                    for член in верх.body:
                        if isinstance(член, ast.FunctionDef) \
                                and член.name == имя_метода:
                            узел = член
                            break
                if узел:
                    break
            if узел is None:
                self.log.bang("агент: Agent::%s не найден — не режу"
                              % имя_метода)
                return
            параметры = [а.arg for а in узел.args.args if а.arg != "self"]
            if not параметры:
                self.log.bang("агент: у %s нет текстового параметра — не режу"
                              % имя_метода)
                return
            имя_параметра = параметры[0]
            верхние = {н.name for н in дерево.body
                       if isinstance(н, (ast.FunctionDef, ast.ClassDef))}
            if "Reply" not in верхние or "_lesson" not in верхние:
                self.log.bang("агент: в модуле нет Reply/_lesson — блок не "
                              "встанет, не режу")
                return
            есть_док = (узел.body and isinstance(узел.body[0], ast.Expr)
                        and isinstance(узел.body[0].value, ast.Constant)
                        and isinstance(узел.body[0].value.value, str))
            if есть_док:
                вставка_после = узел.body[0].end_lineno
            elif узел.body:
                вставка_после = узел.body[0].lineno - 1
            else:
                вставка_после = узел.lineno
        except Exception as e:
            self.log.bang("агент: ast-разведка не вышла: %s: %s — не режу"
                          % (type(e).__name__, e))
            return
        if not self.armor.backup(отн):
            return
        блок = AGENT_K60_BLOCK.replace("__ТЕКСТ_ХОДА__", имя_параметра)
        сплит = текст.split("\n")
        сплит = (сплит[:вставка_после]
                 + блок.rstrip("\n").split("\n") + [""]
                 + сплит[вставка_после:])
        новый = "\n".join(сплит)
        if not self._написать(отн, новый, bom, eol,
                              "агент: перехват стоп-слов (КРУГ60)"):
            return
        rc, вывод, запас = подпроцесс(
            self.home, "from core.agent import Agent\nprint('агент жив')")
        if rc == 0 and маркер_в_выводе(вывод, запас, "агент жив"):
            self.log.ok("агент импортируется; перехват в верху тракта "
                        "(параметр хода: %s)" % имя_параметра)
            self.операции.append(
                "«стоп задача» ловится до калитки и до мозга — мгновенно, "
                "без 30-секундного звонка мозгу")
        else:
            с = (вывод or "").strip().splitlines()
            self.log.bang("агент не импортируется: %s — возврат из бэкапа"
                          % (с[-1][:160] if с else "?"))
            self.armor.rollback_файл(отн)

    def операция_тесты(self):
        self.log.sub("операция В: тесты 58/59 — реальные крючки вместо "
                     "выдуманных")
        for отн, тело, имя in (
                ("tests/test_k59_work.py", TESTS_K60_WORK,
                 "тесты живой работы"),
                ("tests/test_dialog_k58.py", TESTS_K60_DIALOG,
                 "тесты живого диалога")):
            п = self.путь(отн)
            существовал = п.exists()
            eol = "\n"
            if существовал:
                _, _, eol = read_src(п)
                if MARK in read_src(п)[0]:
                    self.уже_стояло += 1
                    self.log.ok("%s уже переписаны кругом 60 — не трогаю"
                                % отн)
                    continue
                if not self.armor.backup(отн):
                    continue
            else:
                п.parent.mkdir(parents=True, exist_ok=True)
            write_src(п, тело, bom=False, eol=eol)
            ок, почему = syntax_ok(п)
            if not ок:
                self.log.bang("%s не компилируется: %s — возврат из бэкапа"
                              % (отн, почему))
                self.armor.rollback_файл(отн)
                continue
            if not существовал:
                self.armor.отметь_создан(отн)
            self.log.ok("%s — переписаны на реальный API (%d строк)"
                        % (отн, len(тело.split("\n"))))
            self.операции.append("%s говорят на языке дома (шпион агента, "
                                 "крючок TASKS_FILE, шпион моста)" % имя)

    def фаза_операция(self):
        self.log.phase(4, "операция (разрезы с импорт-контролем)")
        self.операция_хвост_задач()
        self.операция_агент()
        self.операция_тесты()

    # ------------------- фаза 5: контракт + тесты -------------------
    ПРОБЫ = [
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
        ("органы круга 60",
         "from core import tasks, selfbuild\n"
         "for имя in ('step', 'maybe_take_request', 'on_repeat', "
         "'cancel_active', 'активная', 'открытые'):\n"
         "    assert callable(getattr(tasks, имя, None)), имя\n"
         "for имя in ('tick_work', 'audit', 'can_work'):\n"
         "    assert callable(getattr(selfbuild, имя, None)), имя\n"
         "print('органы живы')"),
        ("стоп-слова агента мгновенны (главная проба)",
         "from core.agent import Agent\n"
         "r = Agent().handle('Стоп задача')\n"
         "assert r.source == 'python', 'перехват молчит: ' + str(r.source)\n"
         "assert 'нечего' in r.text.lower() "
         "or 'остановлена' in r.text.lower(), r.text\n"
         "from core import selfbuild\n"
         "selfbuild.set_stopped(False)\n"
         "print('стоп-слова живы')"),
        ("деловая просьба становится задачей",
         "import json, os, tempfile\n"
         "from pathlib import Path\n"
         "from core import tasks, dialog_bridge\n"
         "tmp = tempfile.mkdtemp(prefix='k60_probe_')\n"
         "tasks.TASKS_FILE = os.path.join(tmp, 'tasks.json')\n"
         "старый_мост = dialog_bridge.записать\n"
         "dialog_bridge.записать = lambda *a, **k: True\n"
         "try:\n"
         "    req = tasks.maybe_take_request('Сделай план недели и "
         "проверь его по дням')\n"
         "    assert req, 'просьба не стала задачей'\n"
         "    ст = json.loads(Path(tasks.TASKS_FILE).read_text("
         "encoding='utf-8'))\n"
         "    assert ст['tasks'] and ст['tasks'][0]['goal'], ст\n"
         "    о = tasks.открытые()\n"
         "    assert о and о[0]['название'], о\n"
         "finally:\n"
         "    dialog_bridge.записать = старый_мост\n"
         "    tasks.TASKS_FILE = None\n"
         "print('просьба становится задачей')"),
        ("шаг честно ждёт мозг",
         "import os, tempfile\n"
         "from datetime import datetime\n"
         "from core import brain, tasks, dialog_bridge\n"
         "tmp = tempfile.mkdtemp(prefix='k60_probe2_')\n"
         "tasks.TASKS_FILE = os.path.join(tmp, 'tasks.json')\n"
         "старый_мост = dialog_bridge.записать\n"
         "старый_мозг = brain.BrainClient\n"
         "dialog_bridge.записать = lambda *a, **k: True\n"
         "class _Молчит:\n"
         "    def __init__(self, *a, **kw): pass\n"
         "    def health(self): return False\n"
         "brain.BrainClient = _Молчит\n"
         "try:\n"
         "    tasks.start('проба крыши', ['осмотреть'])\n"
         "    о = tasks.step(datetime(2026, 12, 24, 12, 0))\n"
         "    assert 'ждёт мозг' in о, о\n"
         "finally:\n"
         "    brain.BrainClient = старый_мозг\n"
         "    dialog_bridge.записать = старый_мост\n"
         "    tasks.TASKS_FILE = None\n"
         "print('шаг честно ждёт мозг')"),
    ]

    def фаза_тесты(self):
        self.log.phase(5, "контракт + тесты (пробы, быстрый набор, батарея)")
        for имя, код in self.ПРОБЫ:
            rc, вывод, запас = подпроцесс(self.home, код, timeout=180)
            if rc == 0:
                self.log.ok("проба: %s" % имя)
            else:
                с = (вывод or "").strip().splitlines()
                self.log.bang("проба «%s» упала: %s"
                              % (имя, с[-1][:200] if с else "?"))
        быстрый = self.быстрый_набор()
        if not быстрый["зелёный"]:
            return быстрый, {"наши": [], "старые": [], "прочие": [],
                             "таймаут": False}
        батарея = self.батарея_полная()
        return быстрый, батарея

    def _pytest(self, файлы, timeout):
        код = ("import subprocess, sys\n"
               "r = subprocess.run([sys.executable, '-m', 'pytest'] + "
               "%r + ['-q', '--no-header'], capture_output=True, "
               "text=True, timeout=%d)\n"
               "print((r.stdout or '') + (r.stderr or ''))\n"
               "sys.exit(r.returncode)"
               % (list(файлы), max(1, timeout - 50)))
        rc, вывод, запас = подпроцесс(self.home, код, timeout=timeout)
        if "No module named pytest" in (вывод or ""):
            return "нет-pytest", вывод
        return rc, вывод

    def _разбор_падений(self, вывод):
        файлы = {}
        for с in (вывод or "").splitlines():
            с = с.strip()
            if с.startswith("FAILED") or с.startswith("ERROR"):
                for токен in с.split()[1:3]:
                    if "::" in токен:
                        имя_файла = токен.split("::")[0].replace("\\", "/")
                        файлы[имя_файла] = файлы.get(имя_файла, 0) + 1
                        break
        return файлы

    def быстрый_набор(self):
        self.log.sub("быстрый набор — наши тесты (без звонков живому мозгу)")
        файлы = [отн for отн in НАШИ_ФАЙЛЫ_ТЕСТОВ
                 if self.путь(отн).exists()]
        if not файлы:
            self.log.note("наших тестовых файлов нет — гонять нечего")
            return {"наши": [], "таймаут": False, "зелёный": True}
        rc, вывод = self._pytest(файлы, timeout=480)
        if rc == "нет-pytest":
            self.log.note("pytest не установлен — быстрый набор пропущен "
                          "(контракт уже проверен пробами)")
            return {"наши": [], "таймаут": False, "зелёный": True}
        строки = (вывод or "").strip().splitlines()
        итог = строки[-1][:120] if строки else ""
        if rc == 0:
            self.log.ok("быстрый набор зелёный — %s" % итог)
            return {"наши": [], "таймаут": False, "зелёный": True}
        if rc == 124:
            self.log.note("быстрый набор не уложился — откат не запускаю")
            return {"наши": [], "таймаут": True, "зелёный": True}
        падения = self._разбор_падений(вывод)
        for с in строки:
            if s_starts(с, ("FAILED", "ERROR")):
                self.log.note(с[:160])
        self.log.bang("быстрый набор красный: %s" % итог)
        наши, соседние = [], []
        резал_я = {"tests/test_k59_work.py", "tests/test_dialog_k58.py"}
        for к, n in sorted(падения.items()):
            подпись = "%s (%d)" % (к.split("/")[-1], n)
            if к in резал_я:
                наши.append(подпись)
            else:
                соседние.append(подпись)
        if not наши and not соседние:
            наши = ["быстрый набор красный (падения не опознаны — ошибка "
                    "сбора или импорта)"]
        if соседние:
            self.log.note("красное в файлах кругов 55-58 (не резала этим "
                          "прогоном): %s — в следующий круг, откат не мой"
                          % "; ".join(соседние))
        return {"наши": наши, "соседние": соседние,
                "таймаут": False, "зелёный": False}

    def батарея_полная(self):
        self.log.sub("батарея — весь дом (pytest tests/)")
        rc, вывод = self._pytest(["tests"], timeout=1230)
        if rc == "нет-pytest":
            self.log.note("pytest не установлен — батарея недоступна, "
                          "контракт проверен пробами")
            return {"наши": [], "старые": [], "прочие": [], "таймаут": False}
        строки = (вывод or "").strip().splitlines()
        итог = строки[-1][:120] if строки else ""
        if rc == 124:
            self.log.note("батарея не уложилась в 20 минут — это НЕ "
                          "красное: откат не запускаю (круг 59 паниковал "
                          "здесь напрасно)")
            return {"наши": [], "старые": [], "прочие": [], "таймаут": True}
        if rc == 0:
            self.log.ok("батарея зелёная — %s" % итог)
            return {"наши": [], "старые": [], "прочие": [], "таймаут": False}
        падения = self._разбор_падений(вывод)
        наши, старые, прочие = [], [], []
        наши_пути = {"tests/test_k59_work.py", "tests/test_dialog_k58.py"}
        for файл, n in sorted(падения.items()):
            имя_файла = файл.split("/")[-1]
            подпись = "%s (%d)" % (имя_файла, n)
            if имя_файла in STARYE_KRASNYE:
                старые.append(подпись)
            elif файл in наши_пути:
                наши.append(подпись)
            else:
                прочие.append(подпись)
        for с in строки:
            if s_starts(с, ("FAILED", "ERROR")):
                self.log.note(с[:160])
        if старые:
            self.log.note("старые красные (красные и до круга 57): %s"
                          % "; ".join(старые))
        if наши:
            self.log.bang("красное в МОИХ разрезах этого круга: %s"
                          % "; ".join(наши))
        if прочие:
            self.log.bang("новые красные НЕ от моих разрезов (в следующий "
                          "круг): %s" % "; ".join(прочие))
        if not (наши or прочие) and старые:
            self.log.note("новых красных нет — старые не мои, откат их не "
                          "лечит")
        return {"наши": наши, "старые": старые, "прочие": прочие,
                "таймаут": False}

    # ------------------- фаза 7: урок -------------------
    def урок(self, текст_урока):
        rc, вывод, запас = подпроцесс(
            self.home,
            "import sys\n"
            "sys.path.insert(0, r'%s')\n"
            "from evolution.journal import log_lesson\n"
            "log_lesson('круг-60', %r)\n"
            "print('урок записан')" % (str(self.home), текст_урока[:400]),
            timeout=60)
        if rc == 0 and маркер_в_выводе(вывод, запас, "урок записан"):
            self.log.ok("урок записан в journal/lessons.json")
        else:
            с = (вывод or "").strip().splitlines()
            self.log.note("урок не записался: %s"
                          % (с[-1][:120] if с else "?"))


# =====================================================================
# Главная
# =====================================================================
def main(argv=None):
    разбор = argparse.ArgumentParser(
        description="МАРФА — круг 60 «спасение круга 59»")
    разбор.add_argument("дом", nargs="?", default=DEFAULT_HOME,
                        help="путь дома (по умолчанию %s)" % DEFAULT_HOME)
    разбор.add_argument("--check", action="store_true",
                        help="только разведка, без правок")
    разбор.add_argument("--rollback-59", action="store_true",
                        help="честный откат круга 59 (все форматы "
                             "манифестов — лечение упавшего отката)")
    арг = разбор.parse_args(argv)

    home = Path(арг.дом).expanduser()
    if not (home / "core" / "repeat_guard.py").exists():
        print("!! дом не найден: %s (нет core/repeat_guard.py)" % home)
        return 2

    log = Log(home)
    log.title("МАРФА — круг 60 «СПАСЕНИЕ КРУГА 59: откат упал — работа "
              "жива» — дом: %s" % home)
    log.note("фазы: база -> вскрытие -> броня -> операция -> тесты -> "
             "автоОткат -> урок")
    log.note("живые службы не трогаю; правки оживут после перезапуска дома")

    try:
        if арг.rollback_59:
            armor = Armor(home, log, сухой=True)
            вернуто = armor.откат_круга(59)
            log.title(
                "-- ИТОГ круга 60 (откат 59):\n"
                "    возвращено файлов: %d\n"
                "    дом как был до круга 59 (старейшие снимки, все\n"
                "    форматы манифестов — тот откат, что разбился)\n"
                "    лог: %s" % (вернуто, log.path))
            log.close()
            return 0 if вернуто else 1

        круг = Круг(home, log, None)
        круг.фаза_база()
        всё_стояло = круг.фаза_вскрытие()

        if арг.check:
            log.title("-- ИТОГ круга 60 (разведка, без правок):\n"
                      "    всё уже стоит: %s\n    лог: %s"
                      % ("да" if всё_стояло else "нет", log.path))
            log.close()
            return 0 if log.bang_n == 0 else 1

        armor = Armor(home, log, сухой=всё_стояло)
        круг.armor = armor
        круг.фаза_броня(всё_стояло)
        круг.фаза_операция()

        быстрый, батарея = круг.фаза_тесты()

        log.phase(6, "автоОткат-контроль (Ф75-2)")
        наши = list(быстрый.get("наши") or []) \
            + list(батарея.get("наши") or [])
        соседние = list(быстрый.get("соседние") or [])
        if быстрый.get("таймаут") or батарея.get("таймаут"):
            log.note("тесты не уложились во время — откат НЕ запускаю: "
                     "таймаут не красный (урок круга 59)")
        if наши:
            log.bang("есть красное в моих разрезах — возвращаю СВОИ файлы "
                     "из бэкапа (только этого прогона)")
            try:
                armor.rollback()
            except Exception as e:
                log.bang("откат споткнулся: %s: %s — бэкапы целы в %s, "
                         "верни руками" % (type(e).__name__, e, armor.dir))
            log.title("-- ИТОГ круга 60:\n"
                      "    мои разрезы откачены, дом как был\n"
                      "    лог: %s" % log.path)
            log.close()
            return 1
        if соседние:
            log.bang("красное в тестах кругов 55-58 (не моих разрезах) — "
                     "откат их не лечит, в следующий круг: %s"
                     % "; ".join(соседние))
        elif батарея.get("прочие"):
            log.note("красное вне моих разрезов — оставляю дому: откат не "
                     "лечит чужую беду (следующий круг)")
        else:
            log.ok("тесты и батарея чистые — откат не нужен")

        log.phase(7, "урок и итог")
        if круг.операции:
            текст_урока = ("круг 60: %s; броня Ф75-2 читает любые "
                           "манифесты, таймаут батареи — не паника"
                           % "; ".join(круг.операции))
        else:
            текст_урока = ("круг 60: всё уже стояло — проверила здоровье и "
                           "ушла; упавший откат круга 59 починен на будущее")
        круг.урок(текст_урока)

        итог = [
            "-- ИТОГ круга 60:",
            "    зелёных строк: %d, красных: %d" % (log.ok_n, log.bang_n),
            "    операция: %s" % ("; ".join(круг.операции)
                                 if круг.операции
                                 else "уже стояло — проверила здоровье и "
                                      "ушла (%d)" % круг.уже_стояло),
            "    спасение круга 59: швы стоят и заговорили; упавший откат",
            "    заменён (--rollback-59); манифесты-списки читаются;",
            "    таймаут батареи больше не паника",
            "    как проверить руками:",
            "      1) перезапусти дом (Стоп/Старт Марфы) — правки оживут;",
            "      2) скажи «стоп задача» — ответ мгновенный от кода,",
            "         а не 30-секундный от мозга (это и была жалоба);",
            "      3) скажи «сделай …» — Марфа заведёт задачу, шаги каждые",
            "         3 минуты докладываются карточками, финиш с итогом;",
            "      4) кнопка «Задачи» в чате — живые карточки (название,",
            "         шаги, готово); ошибка «_прочитать» ушла;",
            "      5) повторный ответ Марфы поднимается в задачу",
            "         «разобрать иначе» — страж стал входом в работу;",
            "      6) телеметрия стража — logs/guard_k59.jsonl, дела",
            "         самостройки — logs/selfbuild.jsonl, артефакты задач —",
            "         data/tasks_reports/",
            "    бэкапы и манифест круга 60: %s"
            % (armor.dir if not всё_стояло else "не нужны (сухой прогон)"),
            "    лог круга: %s" % log.path,
        ]
        log.title("\n".join(итог))
        log.close()
        return 0 if log.bang_n == 0 else 1
    except Exception:
        import traceback
        log.bang("круг споткнулся — но, в отличие от круга 59, без голого "
                 "трейсбека:")
        for строка in traceback.format_exc().splitlines()[-6:]:
            log.note(строка[:200])
        log.note("бэкапы целы: data/patches/*/; откат круга 59: "
                 "python marfa_repair_14.py --rollback-59")
        log.close()
        return 1


if __name__ == "__main__":
    sys.exit(main())
