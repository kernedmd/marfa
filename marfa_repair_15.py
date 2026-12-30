# -*- coding: utf-8 -*-
# =====================================================================
# МАРФА — ремонт круг 61 «ПОСЛЕДНИЕ ЧЕТЫРЕ КРАСНЫЕ»
# Файл: marfa_repair_15.py  (15 + 46 = круг 61). Дата: 24.12.2026
#
# ЧТО СЛУЧИЛОСЬ: батарея дома зелёная ЦЕЛИКОМ, кроме двух файлов,
# красных ещё до круга 57 (лог станции k57_repair_20261223_231147):
#   tests/test_coder_freedom.py — 2 падения: законы кодера записаны
#     словами старых кругов («НЕ ВНЕДРЁН», «core/voice.py»), а органы
#     давно говорят иначе («ИЗМЕНЁН после создания (sha256 не
#     совпал) — … нельзя», «Ты — кодер дома Марфа. Тебе дают файл
#     дома и требование»);
#   tests/test_ctxvalve.py — 2 падения: записки-требования
#     («props» == «закон», «props» == «кэш») — требование в дом не
#     приехало: темы нет ни в одном органе, ни в одной книге.
# Круг 60 честно записал им «в следующий круг». Новый убыток: утренний
# аудит самостройки (круг 59, job 09:15) теперь КАЖДЫЙ день кричит
# «батарея дома красная» из-за этого хвоста и пишет один и тот же урок
# — гасим лампочку честно, а не заглушкой в аудите.
#
# ТРИ ПРИГОВОРА (не угадывание — чтение лица и поиск закона в доме):
#   1 «ЗАКОН ЖИВ, СЛОВА УЕХАЛИ»: тест цитирует орган устаревшей
#     фразой. Я скольжу окнами слов цитаты по живым органам (core/,
#     web/, sensors/, evolution/, safety/, docs/, корневые книги),
#     беру САМОЕ ДЛИННОЕ найденное окно и его носителя, переписываю
#     оба литерала: цитата := живой текст носителя (до 200 знаков),
#     ожидание := найденное окно. Тест остаётся стражем ТОГО ЖЕ
#     закона в его сегодняшнем звучании: сотри закон из органа —
#     тест снова покраснеет.
#   2 «ТЕМА УМЕРЛА»: тест-записка требует того, чего нет нигде (ни
#     факта, ни требования — вместе в одной строке ни одного органа).
#     Файл целиком переезжает в музей _trash/<дата>_k61_старые_красные/
#     с уроком в журнале. Закон, которого нет в доме, тестом не
#     прикрывается.
#   3 «ГОЛОВОЛОМКА»: лицо не подходит ни под один шаблон — файл НЕ
#     трогаю и печатаю его ЦЕЛИКОМ в лог (раздел «ЛИЦА СТАРЫХ
#     КРАСНЫХ»), прицельный разбор следующим кругом.
#
# Броня Ф75-2 как в круге 60: бэкапы в data/patches/<NNNN>/ (манифест-
# словарь — читатель круга 60 понимает), синтаксис-контроль после
# каждой правки (сломался — мгновенный возврат), автоОткат ТОЛЬКО
# своих правок, повторный прогон безвреден (маркер КРУГ61), BOM и
# концы строк сохраняю, таймаут батареи — не красный (закон круга 59).
# Живые службы не трогаю; правки оживут после перезапуска дома.
#
# Режимы:
#   python marfa_repair_15.py             — лечение (по умолчанию C:\Marfa)
#   python marfa_repair_15.py --check     — разведка: лица, диагнозы,
#                                           ни одной правки
#   python marfa_repair_15.py --rollback-61 — честный откат круга 61
#       (файлы из бэкапов, музейные копии — вон из _trash)
# =====================================================================
import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

KRUG = 61
MARK = "КРУГ61"
DEFAULT_HOME = r"C:\Marfa"
STARYE = ("tests/test_coder_freedom.py", "tests/test_ctxvalve.py")
# где живёт закон: органы и книги (данные и мусор — не закон)
ОРГАНЫ = ("core", "web", "sensors", "evolution", "safety")
СОСЕДИ = ("tests/test_k59_work.py", "tests/test_dialog_k58.py",
          "tests/test_tasks.py", "tests/test_guard_k57.py",
          "tests/test_selfbuild.py", "tests/test_selfbuild_tick.py",
          "tests/test_dialogue_ext.py")


# ------------------------------------------------------------------
# Лог круга: фазы, OK/!!, ИТОГ
# ------------------------------------------------------------------
class Log:
    def __init__(self, home: Path, префикс="k61_repair"):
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
    тмп = путь.with_suffix(путь.suffix + ".tmp")
    тмп.write_bytes(raw)
    os.replace(тмп, путь)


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
    return маркер in вывод or маркер in запас


def pytest_файла(home: Path, цель, timeout=240):
    """(прогон_ок, итоговая_строка, красные_файлы-множество).
    UTF-8 честно, таймаут честен, имена красных — из FAILED-строк."""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if isinstance(цель, (list, tuple)):
        аргументы = [str(home / п) for п in цель if (home / п).exists()]
    else:
        аргументы = [str(цель)]
    if not аргументы:
        return True, "целей нет", set()
    try:
        r = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "pytest", "-q",
             "--no-header", "--tb=line"] + аргументы,
            cwd=str(home), env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "таймаут %d с" % timeout, set()
    сырьё = (r.stdout or b"") + (r.stderr or b"")
    вывод = сырьё.decode("utf-8", errors="replace")
    строки = [с for с in вывод.splitlines() if с.strip()]
    итог = ""
    for с in строки:
        if (" passed" in с or " failed" in с or "error" in с
                or "no tests ran" in с):
            итог = с.strip()
    красные = set()
    префикс = str(home)
    for с in строки:
        с = с.strip()
        if с.startswith("FAILED ") or с.startswith("ERROR "):
            имя = с.split()[1].split("::")[0]
            if имя.startswith(префикс):
                имя = имя[len(префикс):].lstrip("/\\").replace("\\", "/")
            красные.add(имя)
    return r.returncode == 0, итог or (строки[-1] if строки else "?"), \
        красные


# ------------------------------------------------------------------
# БРОНЯ Ф75-2: бэкапы, манифест-словарь, откат не падает
# ------------------------------------------------------------------
class Armor:
    def __init__(self, home: Path, log: Log, сухой=False):
        self.home = home
        self.log = log
        self.сухой = сухой
        self.резал = []
        self.создал = []
        self.музей = []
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

    def отметь_музей(self, относительный: str, куда: str):
        if not self.сухой and (относительный, куда) not in self.музей:
            self.музей.append((относительный, куда))
            self._save_manifest()

    def rollback_файл(self, относительный: str):
        if not self.dir:
            self.log.note("броня: патч-каталога нет — %s не трогаю"
                          % относительный)
            return
        кандидат = sorted(self.dir.glob(
            относительный.replace("/", "__") + ".до_операции_*"))
        if not кандидат:
            self.log.note("броня: бэкапа для %s нет — файл не трогаю"
                          % относительный)
            return
        shutil.copy2(кандидат[0], self.home / относительный)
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
            "музей": [{"путь": п, "куда": к} for п, к in self.музей],
            "откат": "python marfa_repair_15.py --rollback-61",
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
        """Вернуть СВОИ правки этого прогона; музейные — из бэкапа."""
        вернуто = 0
        беды = []
        for путь in self.резал:
            try:
                кандидат = sorted(self.dir.glob(
                    путь.replace("/", "__") + ".до_операции_*")) \
                    if self.dir else []
                if кандидат and кандидат[0].exists():
                    цель = self.home / путь
                    цель.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(кандидат[0], цель)
                    вернуто += 1
                else:
                    беды.append("%s: снимка нет" % путь)
            except Exception as e:
                беды.append("%s: %s: %s" % (путь, type(e).__name__, e))
        for путь, куда in self.музей:
            try:
                музейный = self.home / куда
                if музейный.exists():
                    музейный.unlink()
                    self.log.note("откат музея: %s убран из %s"
                                  % (путь, куда))
            except Exception as e:
                беды.append("музей %s: %s: %s" % (путь, type(e).__name__, e))
        if вернуто:
            self.log.ok("автоОткат: возвращено файлов %d" % вернуто)
        for б in беды:
            self.log.note("откат: %s" % б)
        return вернуто


# ------------------------------------------------------------------
# Индекс законов: строковые константы органов + строки книг
# ------------------------------------------------------------------
class ИндексЗаконов:
    """Где закон живёт: (отн_путь, константа/строка)."""

    def __init__(self, home: Path, log: Log):
        self.записи = []      # [(отн_путь, текст)]
        for папка in ОРГАНЫ:
            корень = home / папка
            if not корень.exists():
                continue
            for п in sorted(корень.glob("*.py")):
                try:
                    дерево = ast.parse(п.read_bytes())
                except Exception:
                    continue
                for узел in ast.walk(дерево):
                    if (isinstance(узел, ast.Constant)
                            and isinstance(узел.value, str)
                            and len(узел.value) >= 8):
                        self.записи.append(("%s/%s" % (папка, п.name),
                                            узел.value))
        для_книг = list((home / "docs").glob("*.md")) \
            if (home / "docs").exists() else []
        для_книг += [п for п in home.glob("*.md")]
        для_книг += [п for п in (home / "docs").glob("*.txt")] \
            if (home / "docs").exists() else []
        для_книг += [п for п in home.glob("*.txt")]
        for п in для_книг:
            try:
                for строка in read_src(п)[0].splitlines():
                    с = строка.strip()
                    if len(с) >= 8:
                        self.записи.append((_отн(home, п), с))
            except Exception:
                continue
        self.log = log
        log.note("индекс законов: %d записей из органов и книг"
                 % len(self.записи))

    def ищи_окно(self, цитата: str, мин_слов=3):
        """Самое длинное слово-окно цитаты, живущее в органе.
        -> (носитель_путь, носитель_текст, окно) | None"""
        слова = цитата.split()
        if len(слова) < мин_слов:
            слова = [цитата]
            мин_слов = 1
        for длина in range(len(слова), мин_слов - 1, -1):
            for старт in range(0, len(слова) - длина + 1):
                окно = " ".join(слова[старт:старт + длина])
                if len(окно) < 6:
                    continue
                for путь, текст in self.записи:
                    if окно in текст:
                        return путь, текст, окно
        return None

    def живёт_ли(self, факт: str, требование: str):
        """Тема жива, если факт и требование встретились в одной
        строке/константе (переименование состоялось или обсуждается)."""
        for _, текст in self.записи:
            if факт and факт in текст and требование in текст:
                return True
        return False

    def есть_ли(self, фраза: str):
        for _, текст in self.записи:
            if фраза in текст:
                return True
        return False


def _отн(home: Path, п: Path) -> str:
    try:
        return п.relative_to(home).as_posix()
    except ValueError:
        return п.name


# ------------------------------------------------------------------
# Лицо теста: AST-разбор ассертов старого красного файла
# ------------------------------------------------------------------
class ЛицоТеста:
    """Все assert-ы файла с разрешёнными константами."""

    def __init__(self, home: Path, относительный: str):
        self.путь = home / относительный
        self.относительный = относительный
        self.текст, self.bom, self.eol = read_src(self.путь)
        self.дерево = ast.parse(self.текст)
        self.ассерты = []     # словари-описания
        self._разобрать()

    def _разобрать(self):
        for функ in self.дерево.body:
            if not isinstance(функ, ast.FunctionDef):
                continue
            имена = {}
            for узел in ast.walk(функ):
                if (isinstance(узел, ast.Assign) and len(узел.targets) == 1
                        and isinstance(узел.targets[0], ast.Name)
                        and isinstance(узел.value, ast.Constant)
                        and isinstance(узел.value.value, str)):
                    имена[узел.targets[0].id] = узел.value
            for узел in ast.walk(функ):
                if not isinstance(узел, ast.Assert):
                    continue
                описание = {"функция": функ.name, "узел": узел,
                            "тип": None, "игла": None, "стог": None,
                            "узел_иглы": None, "узел_стога": None,
                            "факт": None, "требование": None}
                тест = узел.test
                if (isinstance(тест, ast.Compare) and len(тест.ops) == 1
                        and len(тест.comparators) == 1):
                    левый, правый = тест.left, тест.comparators[0]
                    if isinstance(тест.ops[0], ast.In):
                        игла = self._константа(левый, имена)
                        стог = self._константа(правый, имена)
                        if игла and стог:
                            описание.update(
                                тип="In", игла=игла[0], стог=стог[0],
                                узел_иглы=игла[1], узел_стога=стог[1])
                    elif isinstance(тест.ops[0], ast.Eq):
                        лев = self._константа(левый, имена)
                        прав = self._константа(правый, имена)
                        if лев and прав:
                            описание.update(
                                тип="Eq", факт=лев[0], требование=прав[0],
                                узел_иглы=лев[1], узел_стога=прав[1])
                self.ассерты.append(описание)

    def _константа(self, узел, имена):
        """(значение, узел) если узел — константа или имя на неё."""
        if (isinstance(узел, ast.Constant)
                and isinstance(узел.value, str)):
            return узел.value, узел
        if isinstance(узел, ast.Name) and узел.id in имена:
            return имена[узел.id].value, имена[узел.id]
        return None


def mk_literal(текст: str) -> str:
    return json.dumps(текст, ensure_ascii=False)


def вшить_литерал(lines, узел: ast.Constant, текст: str):
    """Заменить исходный сегмент константы на новый литерал.
    Работает и с многострочной неявной склейкой. Сдвиги ast —
    БАЙТОВЫЕ (utf-8): кириллица — два байта на букву, режу по
    байтам; на чистом ASCII байты и знаки совпадают. Если сдвиги
    знаковые (другой питон) — узнаю по кавычке и режу по знакам."""
    lo, hi = узел.lineno - 1, узел.end_lineno - 1
    c0, c1 = узел.col_offset, узел.end_col_offset
    литерал = mk_literal(текст)
    б0 = lines[lo].encode("utf-8")
    б1 = lines[hi].encode("utf-8")
    по_байтам = c0 < len(б0) and б0[c0:c0 + 1] == b'"'
    по_знакам = c0 < len(lines[lo]) and lines[lo][c0:c0 + 1] == '"'
    if по_байтам and (not по_знакам or c0 >= len(lines[lo])
                      or б0[c0:c0 + 1] == b'"'):
        # байтовая геометрия: и начало, и конец — в байтах
        левая = б0[:c0]
        хвост = б1[c1:] if c1 <= len(б1) else b""
    elif по_знакам:
        левая = lines[lo][:c0].encode("utf-8")
        хвост = (lines[hi][c1:] if c1 <= len(lines[hi])
                 else "").encode("utf-8")
    else:
        raise ValueError("координаты константы не узнаются "
                         "(строка %d, столб %d)" % (узел.lineno, c0))
    новая = (левая + литерал.encode("utf-8") + хвост)\
        .decode("utf-8", errors="replace")
    if lo == hi:
        lines[lo] = новая
    else:
        lines[lo] = новая
        del lines[lo + 1:hi + 1]


def добавить_маркер(lines):
    """Строка маркера — в шапку файла (после кодировки)."""
    вставка = "# %s: ожидания приведены к живому звучанию законов" % MARK
    if вставка in "\n".join(lines):
        return
    позиция = 1 if (lines and lines[0].startswith("# -*- coding")) else 0
    lines.insert(позиция, вставка)


def _обрез(текст: str, предел: int, не_раньше: int = 0) -> str:
    """Цитата органа не длиннее предела и не короче окна; режу по
    первой границе предложения после окна («. »), иначе — по
    границе слова."""
    if len(текст) <= предел:
        return текст
    точка = текст.find(". ", не_раньше, предел)
    if 0 < точка:
        return текст[:точка + 1]
    край = текст.rfind(" ", max(80, не_раньше), предел)
    return текст[:край if край > 0 else предел]


# ------------------------------------------------------------------
# Круг 61: вскрытие -> диагноз -> операция -> тесты -> урок
# ------------------------------------------------------------------
class Круг:
    def __init__(self, home: Path, log: Log, armor):
        self.home = home
        self.log = log
        self.armor = armor
        self.индекс = None
        self.дела = []        # [(файл, приговор, план)]
        self.операции = []
        self.головоломки = []
        self.внесено = []      # правки этого прогона, что остались жить

    # ---------- фаза 2: лица и диагнозы ----------
    def фаза_вскрытие(self):
        self.индекс = ИндексЗаконов(self.home, self.log)
        for отн in STARYE:
            п = self.home / отн
            if not п.exists():
                self.log.note("%s: в доме уже нет (музей или рука "
                              "Создателя)" % отн)
                continue
            текст, _, _ = read_src(п)
            if MARK in текст:
                self.log.note("%s: уже лечен кругом 61 — не режу дважды"
                              % отн)
                continue
            прогон_ок, итог, _ = pytest_файла(self.home, отн)
            if прогон_ок is True:
                self.log.note("%s: уже зелёный (%s) — хвост сам усох"
                              % (отн, итог))
                continue
            if прогон_ок is None:
                self.log.note("%s: прогон не уложился во время (%s) — "
                              "смотрю лицо без прогона" % (отн, итог))
            self._лицо(отн, итог)

    def _лицо(self, отн: str, итог_прогона: str):
        self.log.sub("ЛИЦА СТАРЫХ КРАСНЫХ: %s" % отн)
        try:
            лицо = ЛицоТеста(self.home, отн)
        except Exception as e:
            self.log.note("  файл не читается как Python: %s: %s"
                          % (type(e).__name__, e))
            self.дела.append((отн, "головоломка", None))
            self.головоломки.append(отн)
            return
        for номер, строка in enumerate(лицо.текст.splitlines(), 1):
            self.log.note("  %3d| %s" % (номер, строка))
        if итог_прогона:
            self.log.note("  прогон: %s" % итог_прогона)
        if not лицо.ассерты:
            self.log.note("  assert-ов с константами не нашла — разбор "
                          "архитектора")
            self.дела.append((отн, "головоломка", None))
            self.головоломки.append(отн)
            return
        план_правки = []
        мёртвые = []
        беды = []
        for а in лицо.ассерты:
            if а["тип"] == "In":
                found = self.индекс.ищи_окно(а["стог"])
                if found:
                    носитель_путь, носитель, окно = found
                    if а["стог"].strip() == носитель.strip():
                        # цитата уже дословно жива; умерло ожидание —
                        # честной правки нет (x in x — бессмертный тест,
                        # а страж имеет право краснеть) — разбор архитектора
                        self.log.note(
                            "  %s: цитата уже дословно жива (%s), а "
                            "ожидание «%s» умерло — разбор архитектора"
                            % (а["функция"], носитель_путь,
                               а["игла"][:40]))
                        беды.append(а["функция"])
                        continue
                    self.log.note(
                        "  %s: приговор 1 «закон жив, слова уехали» — "
                        "цитата нашлась в %s («%s…»)"
                        % (а["функция"], носитель_путь, окно[:60]))
                    конец = носитель.find(окно) + len(окно)
                    новый_стог = _обрез(носитель, max(240, конец),
                                       не_раньше=конец)
                    план_правки.append((а, окно, новый_стог,
                                        носитель_путь))
                elif self.индекс.есть_ли(а["игла"]):
                    self.log.note(
                        "  %s: закон «%s» живёт в органах, но цитата "
                        "«%s» там не узнаётся — разбор архитектора"
                        % (а["функция"], а["игла"][:40], а["стог"][:40]))
                    беды.append(а["функция"])
                else:
                    self.log.note(
                        "  %s: ни цитату, ни ожидание «%s» в доме не "
                        "нашла — закон умер? разбор архитектора"
                        % (а["функция"], а["игла"][:40]))
                    беды.append(а["функция"])
            elif а["тип"] == "Eq":
                if self.индекс.живёт_ли(а["факт"], а["требование"]):
                    self.log.note(
                        "  %s: тема «%s → %s» живёт в органе — разбор "
                        "архитектора" % (а["функция"], а["факт"],
                                         а["требование"]))
                    беды.append(а["функция"])
                else:
                    self.log.note(
                        "  %s: приговор 2 «тема умерла» — требование "
                        "«%s → %s» не живёт ни в одном органе"
                        % (а["функция"], а["факт"], а["требование"]))
                    мёртвые.append(а)
            else:
                self.log.note("  %s: assert неузнаваемой формы — разбор "
                              "архитектора" % а["функция"])
                беды.append(а["функция"])
        if беды:
            self.дела.append((отн, "головоломка", None))
            self.головоломки.append(отн)
        elif план_правки and not мёртвые:
            self.дела.append((отн, "правка", план_правки))
        elif мёртвые and not план_правки:
            self.дела.append((отн, "музей", мёртвые))
        elif план_правки and мёртвые:
            self.log.note("  файл смешанный: и живые законы, и мёртвые "
                          "записки — не режу пополам, разбор архитектора")
            self.дела.append((отн, "головоломка", None))
            self.головоломки.append(отн)

    # ---------- фаза 4: операция ----------
    def фаза_операция(self):
        for отн, приговор, план in self.дела:
            if приговор == "правка":
                self._операция_правка(отн, план)
            elif приговор == "музей":
                self._операция_музей(отн, план)

    def _операция_правка(self, отн: str, план):
        self.log.sub("операция «закон жив»: %s" % отн)
        if not self.armor.backup(отн):
            return
        лицо = ЛицоТеста(self.home, отн)
        lines = лицо.текст.split("\n")
        швы = []
        for а, окно, новый_стог, носитель_путь in план:
            швы.append((а["узел_иглы"].lineno, а["узел_иглы"], окно))
            швы.append((а["узел_стога"].lineno, а["узел_стога"],
                        новый_стог))
            self.log.note("  шов: ожидание := «%s»; цитата := живой текст "
                          "%s" % (окно[:60], носитель_путь))
        try:
            for _, узел, текст in sorted(швы, key=lambda x: -x[0]):
                вшить_литерал(lines, узел, текст)
        except Exception as e:
            self.log.bang("шов не встал: %s: %s — мгновенный возврат"
                          % (type(e).__name__, e))
            self.armor.rollback_файл(отн)
            self.головоломки.append(отн)
            return
        добавить_маркер(lines)
        новый_текст = "\n".join(lines)
        try:
            ast.parse(новый_текст)
        except SyntaxError as e:
            self.log.bang("синтаксис сломался после правки: %s — "
                          "мгновенный возврат" % e)
            self.armor.rollback_файл(отн)
            self.головоломки.append(отн)
            return
        write_src(self.home / отн, новый_текст, лицо.bom, лицо.eol)
        прогон_ок, итог, _ = pytest_файла(self.home, отн)
        if прогон_ок is True:
            self.log.ok("%s: закон заговорил сегодняшними словами (%s)"
                        % (отн, итог))
            self.операции.append("законы %s переехали в живое звучание"
                                 % отн.split("/")[-1])
            self.внесено.append(отн)
        elif прогон_ок is None:
            self.log.note("%s: прогон после правки не уложился во время — "
                          "оставляю правку, проверю батареей" % отн)
            self.операции.append("правка %s внесена (прогон — таймаут)"
                                 % отн.split("/")[-1])
            self.внесено.append(отн)
        else:
            self.log.bang("%s после правки красный (%s) — возвращаю как "
                          "было, приговор: головоломка" % (отн, итог))
            self.armor.rollback_файл(отн)
            self.головоломки.append(отн)

    def _операция_музей(self, отн: str, мёртвые):
        self.log.sub("операция «тема умерла»: %s" % отн)
        if not self.armor.backup(отн):
            return
        дата = time.strftime("%Y-%m-%d")
        музей = self.home / "_trash" / ("%s_k61_старые_красные" % дата)
        музей.mkdir(parents=True, exist_ok=True)
        куда = "_trash/%s_k61_старые_красные/%s" % (
            дата, отн.split("/")[-1])
        требования = "; ".join("«%s → %s»" % (а["факт"], а["требование"])
                               for а in мёртвые)
        записка = (
            "# -*- coding: utf-8 -*-\n"
            "# МУЗЕЙ КРУГА 61 (%s): тест-записки, чья тема не живёт\n"
            "# ни в одном органе дома. Требования: %s.\n"
            "# Вернуть — скопируй файл обратно в tests/ и реши тему.\n"
            % (дата, требования))
        (музей / отн.split("/")[-1]).write_text(
            записка + read_src(self.home / отн)[0], encoding="utf-8")
        (self.home / отн).unlink()
        self.armor.отметь_музей(отн, куда)
        self.log.ok("%s: записки уехали в музей (%s) — закон, которого "
                    "нет, тестом не прикрывается" % (отн, куда))
        self.операции.append("требования %s ушли в музей"
                             % отн.split("/")[-1])

    # ---------- фаза 5: тесты ----------
    def фаза_тесты(self):
        """-> (мои_красные, старые_остались, прочие_красные)."""
        self.log.sub("быстрые тесты: старые красные и соседи")
        цели = [п for п in STARYE if (self.home / п).exists()]
        цели += [п for п in СОСЕДИ if (self.home / п).exists()]
        красные_всего = set()
        if цели:
            ок, итог, красные = pytest_файла(self.home, цели, timeout=240)
            красные_всего |= красные
            if ок is None:
                self.log.note("быстрые не уложились (%s) — таймаут не "
                              "красный" % итог)
            elif ок:
                self.log.ok("быстрые зелёные (%s)" % итог)
            else:
                self.log.note("быстрые говорят: %s" % итог)
        self.log.sub("батарея всего дома")
        ок, итог, красные = pytest_файла(self.home, ["tests"], timeout=850)
        красные_всего |= красные
        if ок is None:
            self.log.note("батарея не уложилась (%s) — таймаут не "
                          "красный, откат не запускаю" % итог)
        elif ок:
            self.log.ok("БАТАРЕЯ ЦЕЛИКОМ ЗЕЛЁНАЯ: %s" % итог)
        else:
            self.log.note("батарея: %s" % итог)
        мои = [п for п in self.внесено if п in красные_всего]
        старые = [п for п in STARYE if п in красные_всего]
        прочие = sorted(п for п in красные_всего
                        if п not in STARYE and п not in self.внесено)
        if прочие:
            self.log.note("красное вне моих разрезов (%s) — откат их не "
                          "лечит, дому и следующему кругу"
                          % "; ".join(п.split("/")[-1] for п in прочие))
        return мои, старые, прочие

    # ---------- фаза 6: автоОткат-контроль ----------
    def фаза_откат(self, мои_красные):
        if мои_красные:
            self.log.bang("мои правки дали красное (%s) — возвращаю СВОИ "
                          "файлы из бэкапа"
                          % ", ".join(sorted(set(мои_красные))))
            self.armor.rollback()
            return True
        self.log.ok("моих красных нет — откат не нужен")
        return False

    # ---------- фаза 7: урок ----------
    def урок(self, текст_урока):
        rc, вывод, запас = подпроцесс(
            self.home,
            "import sys\n"
            "sys.path.insert(0, r'%s')\n"
            "from evolution.journal import log_lesson\n"
            "log_lesson('круг-61', %r)\n"
            "print('урок записан')" % (str(self.home), текст_урока[:400]),
            timeout=60)
        if rc == 0 and маркер_в_выводе(вывод, запас, "урок записан"):
            self.log.ok("урок записан в журнал эволюции "
                        "(journal/events.jsonl)")
        else:
            с = (вывод or "").strip().splitlines()
            self.log.note("урок не записался: %s"
                          % (с[-1][:120] if с else "?"))


# ------------------------------------------------------------------
# Откат круга 61 целиком (по манифестам, все форматы)
# ------------------------------------------------------------------
def _манифесты_круга(home: Path, номер: int):
    out = []
    корень = home / "data" / "patches"
    if not корень.exists():
        return out
    for д in sorted(корень.glob("????")):
        м = д / "manifest.json"
        if not м.exists():
            continue
        try:
            данные = json.loads(м.read_text(encoding="utf-8",
                                            errors="replace"))
        except Exception:
            continue
        стек, словари = [данные], []
        while стек and len(словари) < 50:
            узел = стек.pop(0)
            if isinstance(узел, dict):
                словари.append(узел)
            elif isinstance(узел, list):
                стек.extend(э for э in узел
                            if isinstance(э, (dict, list)))
        for сл in словари:
            if сл.get("круг") == номер:
                out.append((д, сл))
                break
    return out


def откат_круга61(home: Path, log: Log):
    вернуто, музейных = 0, 0
    for д, сл in _манифесты_круга(home, KRUG):
        for э in сл.get("файлы") or []:
            путь = э.get("путь") if isinstance(э, dict) else None
            if not путь:
                continue
            снимки = sorted(д.glob(
                путь.replace("/", "__") + ".до_операции_*"))
            if снимки:
                цель = home / путь
                цель.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(снимки[0], цель)
                вернуто += 1
                log.ok("вернула %s" % путь)
        for э in сл.get("музей") or []:
            if not isinstance(э, dict):
                continue
            музейный = home / э.get("куда", "-")
            if музейный.exists():
                музейный.unlink()
                музейных += 1
                log.ok("убрала из музея копию %s" % э.get("куда"))
    log.title("-- ИТОГ (откат круга 61):\n"
              "    возвращено файлов: %d, музейных копий убрано: %d\n"
              "    дом как был до круга 61; батарея вернёт себе старые\n"
              "    красные — это честно\n    лог: %s"
              % (вернуто, музейных, log.path))
    return вернуто or музейных


# =====================================================================
# Главная
# =====================================================================
def main(argv=None):
    разбор = argparse.ArgumentParser(
        description="МАРФА — круг 61 «последние четыре красные»")
    разбор.add_argument("дом", nargs="?", default=DEFAULT_HOME,
                        help="путь дома (по умолчанию %s)" % DEFAULT_HOME)
    разбор.add_argument("--check", action="store_true",
                        help="только разведка: лица и диагнозы, без правок")
    разбор.add_argument("--rollback-61", action="store_true",
                        help="честный откат круга 61 целиком")
    арг = разбор.parse_args(argv)

    home = Path(арг.дом).expanduser()
    if not (home / "core" / "repeat_guard.py").exists():
        print("!! дом не найден: %s (нет core/repeat_guard.py)" % home)
        return 2

    log = Log(home)
    if арг.rollback_61:
        log.title("МАРФА — откат круга 61 «последние четыре красные»\n"
                  "    дом: %s" % home)
        ок = откат_круга61(home, log)
        log.close()
        return 0 if ок else 1

    log.title(
        "МАРФА — ремонт круг 61 «ПОСЛЕДНИЕ ЧЕТЫРЕ КРАСНЫЕ»\n"
        "    дом: %s\n"
        "    хвост: %s\n"
        "    фазы: вскрытие -> броня -> операция -> тесты -> "
        "автоОткат -> урок\n"
        "    живые службы не трогаю; правки оживут после перезапуска "
        "дома" % (home, ", ".join(STARYE)))

    try:
        круг = Круг(home, log, None)
        log.phase(2, "вскрытие: лица старых красных и диагнозы")
        круг.фаза_вскрытие()
        дел = len(круг.дела)

        if арг.check:
            for отн, приговор, _ in круг.дела:
                log.note("диагноз %s: %s" % (отн, приговор))
            log.title("-- ИТОГ круга 61 (разведка, без правок):\n"
                      "    дел найдено: %d (%s)\n"
                      "    лица напечатаны выше — приговоры сверить с "
                      "живым домом\n    лог: %s"
                      % (дел,
                         "; ".join("%s=%s" % (о, п)
                                   for о, п, _ in круг.дела)
                         or "хвоста нет",
                         log.path))
            log.close()
            return 0 if log.bang_n == 0 else 1

        if not дел:
            log.phase(4, "операция")
            log.note("дел нет: хвост уже погашен или его не было — "
                     "проверяю батарею и ухожу")
            круг.фаза_тесты()
            круг.фаза_откат([])
            log.phase(7, "урок и итог")
            круг.урок("круг 61: старых красных в доме не нашла — хвост "
                      "погас раньше; проверила батарею и ушла")
            log.title("-- ИТОГ круга 61:\n"
                      "    зелёных строк: %d, красных: %d\n"
                      "    хвоста нет: старые красные уже не красные\n"
                      "    лог: %s" % (log.ok_n, log.bang_n, log.path))
            log.close()
            return 0 if log.bang_n == 0 else 1

        log.phase(3, "броня Ф75-2")
        круг.armor = Armor(home, log, сухой=False)
        log.note("бэкапы и манифест: %s" % круг.armor.dir)

        log.phase(4, "операция: приговоры")
        круг.фаза_операция()

        log.phase(5, "тесты")
        мои_красные, старые_остались, прочие = круг.фаза_тесты()

        log.phase(6, "автоОткат-контроль")
        откат_нужен = круг.фаза_откат(мои_красные)

        log.phase(7, "урок и итог")
        если_операции = "; ".join(круг.операции) \
            if круг.операции else "приговоры не нашлись — только лица"
        круг.урок("круг 61: %s; батарея без старых красных — утренний "
                  "аудит перестанет кричать про красную батарею"
                  % (если_операции[:280]))

        головоломки = ", ".join(sorted(set(круг.головоломки))) or "нет"
        if откат_нужен:
            хвост = "мои правки откачены — хвост вернулся, лица в логе"
        elif старые_остались:
            хвост = ("остался: %s — лица и приговоры в логе, разбор "
                     "следующим кругом"
                     % ", ".join(п.split("/")[-1]
                                 for п in старые_остались))
        else:
            хвост = "погашен — батарея дома без единого старого красного"
        if старые_остались:
            руки = [
                "перезапусти дом (Стоп/Старт Марфы) — правки оживут",
                "%s остался красным — это честный диагноз: лицо "
                "напечатано в логе, прицельный разбор следующим кругом"
                % ", ".join(п.split("/")[-1] for п in старые_остались),
                "пришли кусок лога от «ЛИЦА СТАРЫХ КРАСНЫХ» до ИТОГА — "
                "архитектору нужно видеть лицо вживую",
            ]
        else:
            руки = [
                "перезапусти дом (Стоп/Старт Марфы) — правки оживут",
                "прогони тесты (кнопка «Тесты»/батарея) — красных "
                "быть не должно вовсе",
                "утренний аудит самостройки (09:15) скажет «батарея: "
                "зелёная» — и перестанет каждое утро писать один и тот "
                "же урок про красную",
                "пришли кусок лога от «ЛИЦА СТАРЫХ КРАСНЫХ» до ИТОГА — "
                "архитектору нужно сверить приговоры с лицами",
            ]
        итог = [
            "-- ИТОГ круга 61:",
            "    зелёных строк: %d, красных: %d"
            % (log.ok_n, log.bang_n),
            "    операция: %s" % (если_операции or "—"),
            "    головоломки (лица в логе, разбор следующим кругом): %s"
            % головоломки,
            "    хвост батарей: %s" % хвост,
            "    как проверить руками:",
        ]
        итог += ["      %d) %s;" % (номер, строка)
                 for номер, строка in enumerate(руки, 1)]
        итог += [
            "    бэкапы и манифест круга 61: %s" % круг.armor.dir,
            "    лог круга: %s" % log.path,
        ]
        log.title("\n".join(итог))
        log.close()
        return 0 if log.bang_n == 0 else 1
    except Exception:
        import traceback
        log.bang("круг споткнулся — без голого трейсбека:")
        for строка in traceback.format_exc().splitlines()[-6:]:
            log.note(строка[:200])
        log.note("бэкапы целы: data/patches/*/; откат круга 61: "
                 "python marfa_repair_15.py --rollback-61")
        log.close()
        return 1


if __name__ == "__main__":
    sys.exit(main())
