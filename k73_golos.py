# -*- coding: utf-8 -*-
"""k73_golos.py — МАРФА, круг 73 «ГОЛОС» (язык дома, имя собеседника,
честность стража к числам).

Хвост круга 72 «ПОЛЁТ»: операция отменена, якоря стража не совпали
(h_words/new_normalized — не те имена), закон охрип на «новом числе»
(семантика звала «урок №492» повтором «урока №491»), BOM×4 и почти-эхо
агента откатились в музей. Круг 73 режет по координатам из его лога:

  А. СТРАЖ ЧЕСТЕН К ЧИСЛАМ (core/repeat_guard.py). Стежок не угадывает
     имена: он сам находит вердикт-функцию по её собственным словам
     (is_repeat + semantic/similar_to) и кладёт сверху закон чисел:
     числа в ответе — часть смысла, новое число = новое действие,
     не повтор. Закон гоняю на живом страже отдельным питоном:
     дубль ловится, новое число идёт, почти-эхо без чисел ловится.
  Б. ПОЧТИ-ЭХО АГЕНТА (core/agent.py, _is_echo_soft) — тот же закон
     чисел; стежок круга 72, свёрнутый в музей, возвращается на место
     (якоря wa, wb = set( и def _is_echo_soft ему совпали).
  В. ЯЗЫК ДОМА — РУССКИЙ. Правило R16 — слово в слово от Архитектора —
     в data/marfa_procedures.md. Языковая страховка в core/agent.py:
     пробежка английских слов (не имена инструментов) в готовом ответе
     -> модель получает просьбу переформулировать; всё пишется в
     logs/k73_язык.csv. Это не цензура — грамматическая проверка языка.
  Г. КТО ПИШЕТ. Поле в панели (web/templates/chat.html: Илья / Алёна /
     Гость / своё имя) -> web/app.py пишет data/кто_пишет.json ->
     стежок агента кладёт имя в системный промпт («Собеседник сейчас:
     Алёна»). Марфа знает, кто говорит, и обращается по имени.
  Д. ХВОСТЫ ШЕРШНЯ 72: BOM (U+FEFF) с 4 живых файлов, живой поиск
     python% (примета кругов 65-67), тень «history» — охотник в разведке.

Дисциплина: всё обратимое (музей «до операции»), незнакомое тело —
отказ с координатами (тела стража, панели и агента — в лог целиком),
терпение перезапуска 300 сек.

Запуск:  python k73_golos.py             (дом: аргумент / MARFA_HOME /
                                            папка скрипта / C:\\Marfa)
         python k73_golos.py --сухой     (только разведка, правок нет)
         python k73_golos.py --rollback-73  (честный откат круга целиком)
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

КРУГ = "73"
ИМЯ = "ГОЛОС"
ТЕРПЕНИЕ_СЕК = 300
ШАГ_ЖДАТЬ_СЕК = 5
ФАЙЛ_КТО = "кто_пишет.json"
ФАЙЛ_МЕТКА_ПАНЕЛИ = "g73_панель_стежок.json"

# ---------------------------------------------------------------- утилиты --

def найти_дом(argv):
    if argv:
        p = Path(argv[0]).expanduser().resolve()
        if (p / "core" / "repeat_guard.py").exists():
            return p
    env = os.environ.get("MARFA_HOME")
    if env and (Path(env) / "core" / "repeat_guard.py").exists():
        return Path(env).expanduser().resolve()
    here = Path(__file__).resolve().parent
    if (here / "core" / "repeat_guard.py").exists():
        return here
    for к in (Path("C:/Marfa"),):
        if (к / "core" / "repeat_guard.py").exists():
            return к
    return here


def читать(путь):
    """(строки, eol, хвост_перевода, bom) — терпимо к BOM и CRLF."""
    сырой = путь.read_bytes()
    bom = сырой.startswith(b"\xef\xbb\xbf")
    текст = сырой.decode("utf-8-sig", errors="replace")
    eol = "\r\n" if "\r\n" in текст else "\n"
    return текст.splitlines(), eol, текст.endswith(("\n", "\r")), bom


def писать(путь, строки, eol, хвост):
    текст = eol.join(строки) + (eol if хвост else "")
    путь.write_bytes(текст.encode("utf-8"))          # БЕЗ BOM — так здорова


def синтаксис_жив(путь):
    try:
        compile(путь.read_text(encoding="utf-8-sig", errors="replace"),
                str(путь), "exec")
        return True, ""
    except SyntaxError as e:
        return False, "строка %s: %s" % (e.lineno, e.msg)
    except Exception as e:
        return False, str(e)


def порт_жив(порт):
    try:
        with socket.create_connection(("127.0.0.1", порт), timeout=1):
            return True
    except OSError:
        return False


def порт_конфига(дом):
    p = дом / "core" / "config.py"
    if p.exists():
        m = re.search(r"PORT_WEB\s*=\s*(\d+)",
                      p.read_text(encoding="utf-8", errors="replace"))
        if m:
            return int(m.group(1))
    return 5001


def музейный_экспонат(путь) -> bool:
    """Летопись операций дома — ремонтёры и круг-скрипты kNN_*: их читаем,
    тела в лог отдаём, но швов не накладываем — экспонат не оперируют."""
    имя = путь.name
    return (имя.startswith("marfa_repair")
            or имя.startswith("marfa_selfheal")
            or re.match(r"^k\d+_", имя) is not None)


def живые_py(дом):
    """Живые .py: корень и подпапки; музеи/мусор/копии — не экспонаты."""
    стоп = {"_trash", "_музей", "copy", ".git", "whisper.cpp",
            "__pycache__", "logs", "node_modules"}
    for p in sorted(дом.rglob("*.py")):
        rel = p.relative_to(дом)
        if any(часть in стоп for часть in rel.parts):
            continue
        if ".bak_" in p.name or p.name.endswith(".bak"):
            continue
        yield p, rel


def дамп(лог, строки, низ, верх):
    for j in range(max(0, низ), min(len(строки), верх)):
        лог("  ", "   %s|%s" % (j + 1, строки[j]))


def функция_регион(строки, имя, потолок=60):
    """Границы верхнего def по имени: (начало, конец) или None."""
    начало = next((i for i, с in enumerate(строки)
                   if re.match(r"^(?:async )?def\s+%s\s*\(" % re.escape(имя), с)),
                  None)
    if начало is None:
        return None
    конец = next((j for j in range(начало + 1, len(строки))
                  if re.match(r"^(?:async )?def\s+\w+\s*\(", строки[j])
                  or re.match(r"^class\s+\w+", строки[j])
                  or re.match(r"^if __name__", строки[j])),
                 len(строки))
    return (начало, min(конец, начало + потолок))


# ---------------------------------------------------------- журнал и музей --

class Журнал:
    def __init__(self, путь):
        self.путь = путь
        self.путь.parent.mkdir(parents=True, exist_ok=True)

    def строка(self, s):
        print(s)
        try:
            with self.путь.open("a", encoding="utf-8") as f:
                f.write(s + "\n")
        except OSError:
            pass

    def __call__(self, метка, текст):
        self.строка("%-4s %s" % (метка, текст))

    def раздел(self, название):
        self.строка("")
        self.строка("-- %s" % название)


class Музей:
    def __init__(self, дом, лог):
        штамп = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.корень = дом / "_музей" / ("k%s_golos_%s" % (КРУГ, штамп))
        self.дом = дом
        self.лог = лог
        self.взято = []

    def взять(self, путь):
        if путь in self.взято:
            return True
        try:
            цель = self.корень / путь.relative_to(self.дом)
            цель.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(путь, цель)
            self.взято.append(путь)
            return True
        except OSError as e:
            self.лог("!!", "музей не смог взять %s: %s" % (путь, e))
            return False

    def список(self):
        if not self.взято:
            return "—"
        return "; ".join(str(p.relative_to(self.дом)) for p in self.взято)

    def вернуть(self, путь):
        """Возврат до-операционной копии поверх (откат стежка)."""
        if путь not in self.взято:
            return False
        try:
            цель = self.корень / путь.relative_to(self.дом)
            shutil.copy2(цель, путь)
            return True
        except OSError as e:
            self.лог("!!", "откат не смог вернуть %s: %s" % (путь, e))
            return False


# --------------------------------------------- охотник за тенью «history» ----

_ОБЛАСТИ = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
_КОМПЫ = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
_ВЕТКИ = (ast.If, ast.Try, ast.For, ast.AsyncFor, ast.While,
          ast.With, ast.AsyncWith, ast.ExceptHandler)


def _арги(fn):
    a = getattr(fn, "args", None)
    if a is None:
        return set()
    имена = set()
    for поле in ("posonlyargs", "args", "kwonlyargs"):
        for arg in getattr(a, поле, []) or []:
            имена.add(arg.arg)
    if a.vararg:
        имена.add(a.vararg.arg)
    if a.kwarg:
        имена.add(a.kwarg.arg)
    return имена


def _обойти(узел, события, глубина):
    if узел is None or isinstance(узел, _ОБЛАСТИ + _КОМПЫ):
        return
    if isinstance(узел, ast.Name):
        род = "load" if isinstance(узел.ctx, ast.Load) else "store"
        события.append((узел.id, род, узел, глубина))
        return
    if isinstance(узел, ast.AugAssign) and isinstance(узел.target, ast.Name):
        события.append((узел.target.id, "load", узел.target, глубина))
        события.append((узел.target.id, "store", узел.target, глубина))
        _обойти(узел.value, события, глубина)
        return
    if isinstance(узел, (ast.Global, ast.Nonlocal)):
        for имя in узел.names:
            события.append((имя, "declare", узел, глубина))
        return
    if isinstance(узел, (ast.Import, ast.ImportFrom)):
        for al in узел.names:
            события.append((al.asname or al.name.split(".")[0], "declare",
                            узел, глубина))
        return
    if isinstance(узел, ast.ExceptHandler):
        if узел.name:
            события.append((узел.name, "declare", узел, глубина + 1))
        _обойти(узел.type, события, глубина + 1)
        for u in узел.body:
            _обойти(u, события, глубина + 1)
        return
    if isinstance(узел, _ВЕТКИ):
        for ребёнок in ast.iter_child_nodes(узел):
            _обойти(ребёнок, события, глубина)
        return
    for ребёнок in ast.iter_child_nodes(узел):
        _обойти(ребёнок, события, глубина)


def тень_history(файл):
    """Находки по «history»: (класс, функция, детали, стр_чтения, стр_кладок)."""
    try:
        дерево = ast.parse(файл.read_text(encoding="utf-8-sig",
                                          errors="replace"), filename=str(файл))
    except SyntaxError:
        return []
    находки = []
    виденные = set()
    for fn in ast.walk(дерево):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        ключ = (fn.name, fn.lineno)
        if ключ in виденные:
            continue
        виденные.add(ключ)
        if "history" in _арги(fn):
            continue
        события = []
        for u in fn.body:
            _обойти(u, события, 0)
        объявленные = {и for и, род, _, _ in события if род == "declare"}
        if "history" in объявленные:
            continue
        кладки = [(поз, г, у.lineno)
                  for поз, (н, род, у, г) in enumerate(события)
                  if род == "store" and н == "history"]
        чтения = [(поз, г, у.lineno)
                  for поз, (н, род, у, г) in enumerate(события)
                  if род == "load" and н == "history"]
        if not кладки or not чтения:
            continue
        первая = min(k[0] for k in кладки)
        стр_кладки = [k[2] for k in кладки]
        для_а = [ч for ч in чтения if ч[0] < первая]
        если_а = для_а[0] if для_а else None
        все_в_ветках = all(k[1] > 0 for k in кладки)
        для_б = None
        if все_в_ветках:
            тело_чтения = [ч for ч in чтения if ч[1] == 0 and ч[0] > первая]
            если_тело = тело_чтения[0] if тело_чтения else None
            для_б = если_тело
        if если_а is not None:
            находки.append(("А", fn.name,
                            "чтение стр.%s, кладка стр.%s"
                            % (если_а[2], стр_кладки),
                            если_а[2], стр_кладки))
        elif для_б is not None:
            находки.append(("Б", fn.name,
                            "кладка в ветке стр.%s, чтение на теле стр.%s"
                            % (стр_кладки, для_б[2]),
                            для_б[2], стр_кладки))
    return находки


# ------------------------------------------------------------- стежки дома --

СТЕЖОК_СТРАЖА = r'''
# ===================== КРУГ 73 «ГОЛОС» — стежок честности к числам =====================
# Круг 72 нашёл болезнь, но его якоря не совпали — рез вслепую запрещён.
# Здесь стежок сам находит вердикт-функцию по её собственным словам
# (is_repeat + semantic/similar_to) и кладёт сверху закон чисел: числа в
# ответе — часть смысла, новое число = новое действие, не повтор.
# («записала урок №492» не повтор «урока №491»). Новый ответ среди
# аргументов узнаётся по близости к «similar_to» (порог 0.5 — метки
# сессий далеко от него и отбрасываются). Сбой страховки молча
# пропускает исходный вердикт — страж не падает из-за страховки.
# Снятие: убрать блок до строки «— конец стежка 73 (страж) —».

try:
    import difflib as _g73_difflib
    import functools as _g73_functools
    import inspect as _g73_inspect
    import re as _g73_re

    _g73_ре_цифры = _g73_re.compile(r"\d+")

    def _g73_цифры(текст):
        if not isinstance(текст, str):
            return ()
        return tuple(м.group(0) for м in _g73_ре_цифры.finditer(текст))

    def _g73_норм(текст):
        if not isinstance(текст, str):
            return ""
        с = _g73_re.sub(r"[^0-9a-zа-яё]+", " ", текст.lower())
        return " ".join(с.split())

    def _g73_новый_текст(аргументы, именованные, старый):
        норм_старый = _g73_норм(старый)
        лучший = None
        лучшая_мера = 0.0
        for значение in list(аргументы) + list(именованные.values()):
            if not isinstance(значение, str):
                continue
            если_тот_же = _g73_норм(значение) == норм_старый
            if если_тот_же:
                continue
            мера = _g73_difflib.SequenceMatcher(
                None, _g73_норм(значение), норм_старый).ratio()
            if мера > лучшая_мера:
                лучшая_мера = мера
                лучший = значение
        if лучший is None or лучшая_мера < 0.5:
            return None
        return лучший

    def _g73_обернуть_если_вердикт(об):
        try:
            исходник = _g73_inspect.getsource(об)
        except Exception:
            return None
        if "is_repeat" not in исходник:
            return None
        если_семантика = (("semantic" in исходник)
                          or ("similar_to" in исходник)
                          or ("similar" in исходник and "ratio" in исходник))
        if not если_семантика:
            return None

        @_g73_functools.wraps(об)
        def _g73_обёртка(*аргументы, **именованные):
            вердикт = об(*аргументы, **именованные)
            try:
                if isinstance(вердикт, dict) and вердикт.get("is_repeat"):
                    старый = вердикт.get("similar_to")
                    if isinstance(старый, str) and старый.strip():
                        новый = _g73_новый_текст(аргументы, именованные,
                                                 старый)
                        если_новые_числа = (
                            новый is not None
                            and _g73_цифры(новый) != _g73_цифры(старый))
                        if если_новые_числа:
                            вердикт = dict(вердикт)
                            вердикт["is_repeat"] = False
                            вердикт["g73_пояснение"] = (
                                "числа нового ответа отличаются от чисел "
                                "старого — новое действие, не повтор")
            except Exception:
                pass
            return вердикт

        return _g73_обёртка

    _g73_обёрнуто_стражем = []
    for _g73_имя in list(globals().keys()):
        if _g73_имя.startswith("_g73_"):
            continue
        _g73_об = globals().get(_g73_имя)
        if callable(_g73_об) and not isinstance(_g73_об, type):
            _g73_нов = _g73_обернуть_если_вердикт(_g73_об)
            if _g73_нов is not None:
                globals()[_g73_имя] = _g73_нов
                _g73_обёрнуто_стражем.append(_g73_имя)
    for _g73_имя in list(globals().keys()):
        if _g73_имя.startswith("_g73_"):
            continue
        _g73_класс = globals().get(_g73_имя)
        if isinstance(_g73_класс, type):
            for _g73_метод in list(vars(_g73_класс).keys()):
                if _g73_метод.startswith("_g73_"):
                    continue
                _g73_об = vars(_g73_класс).get(_g73_метод)
                if callable(_g73_об):
                    _g73_нов = _g73_обернуть_если_вердикт(_g73_об)
                    if _g73_нов is not None:
                        setattr(_g73_класс, _g73_метод, _g73_нов)
                        _g73_обёрнуто_стражем.append(
                            _g73_имя + "." + _g73_метод)
except Exception:
    pass
# — конец стежка 73 (страж) —
'''

СТЕЖОК_АГЕНТА = r'''
# ===================== КРУГ 73 «ГОЛОС» — язык и собеседник =====================
# Правило R16 (язык дома — русский): если в готовом ответе пробежка
# английских слов (не имена инструментов) — модель получает просьбу
# переформулировать, и в чат уходит русская версия. Имя собеседника
# («кто пишет», data/кто_пишет.json из панели) подкладывается в системный
# промпт. Вся страховка молча отступает: сбой страховки не должен ломать
# агент — ответ идёт как был. Снятие: убрать блок до «— конец стежка 73
# (агент) —». Это не цензура — грамматическая проверка языка.

try:
    import functools as _g73_functools
    import inspect as _g73_inspect
    import json as _g73_json
    import re as _g73_re
    import time as _g73_время
    from pathlib import Path as _g73_Path

    _g73_ДОМ = _g73_Path(__file__).resolve().parent.parent
    _g73_ЖУРНАЛ = _g73_ДОМ / "logs" / "k73_язык.csv"
    _g73_КТО_ФАЙЛ = _g73_ДОМ / "data" / "кто_пишет.json"

    _g73_белые = set(("write_file apply_patch subprocess read_file "
        "delete_file move_file list_dir pathlib ast json python "
        "powershell flask git github http https api url uri utf bom exe "
        "cli txt md csv pdf log logs echo main true false null none id "
        "ok ui web app key windows linux cpu gpu ram port pid bat ps "
        "tmp dir stdout stderr").split())

    def _g73_журнал(что, фрагмент=""):
        try:
            with open(_g73_ЖУРНАЛ, "a", encoding="utf-8") as ж:
                ж.write("%s | %s | %s\n" % (
                    _g73_время.strftime("%Y-%m-%d %H:%M:%S"),
                    что, str(фрагмент).replace("\n", " ")
                    .replace("|", " ")[:120]))
        except Exception:
            pass

    def _g73_лат_слово(токен):
        # латинское слово, не имя инструмента/файла и не акроним
        с = (токен or "").strip(".,;:!?()[]{}\"«»—*")
        if len(с) < 1:
            return False
        if any(ч.isdigit() or ч in "._" for ч in с):
            return False
        if not с.isascii():
            return False
        чистое = с.replace("-", "").replace("'", "")
        if not чистое.isalpha():
            return False
        if "_" in токен:
            return False
        if с.lower() in _g73_белые:
            return False
        if с.isupper() and len(с) <= 4:
            return False
        return True

    def _g73_пробежки(текст, порог=4):
        # пробежки из >= порог английских слов подряд; код вынут заранее;
        # пунктуация — клей, кириллица и числа пробежку рвут
        if not isinstance(текст, str) or not текст.strip():
            return []
        т = _g73_re.sub(r"```.*?```", " ", текст, flags=_g73_re.S)
        т = _g73_re.sub(r"`[^`\n]*`", " ", т)
        т = _g73_re.sub(r"\S*://\S*", " ", т)
        найдено = []
        for линия in т.split("\n"):
            if линия.startswith("    ") or линия.startswith("\t"):
                continue
            ход = []
            for токен in _g73_re.findall(
                    r"[A-Za-z][A-Za-z0-9_\-'.]*|[А-Яа-яЁё]+|[0-9]+"
                    r"|[^A-Za-zА-Яа-яЁё0-9]+", линия):
                первый = токен[0]
                если_лат = ("A" <= первый <= "z") and _g73_лат_слово(токен)
                если_лат_но_инструмент = (
                    ("A" <= первый <= "z") and not _g73_лат_слово(токен))
                если_кирилл = ("А" <= первый <= "ё")
                если_число = первый.isdigit()
                if если_лат:
                    ход.append(токен)
                elif если_лат_но_инструмент or если_кирилл or если_число:
                    if len(ход) >= порог:
                        найдено.append(" ".join(ход)[:120])
                    ход = []
                # иначе — клей (пунктуация, пробелы): пробежка живёт
            if len(ход) >= порог:
                найдено.append(" ".join(ход)[:120])
        return найдено[:8]

    def _g73_кто_пишет():
        try:
            данные = _g73_json.loads(
                _g73_КТО_ФАЙЛ.read_text(encoding="utf-8"))
            кто = str(данные.get("кто") or "").strip()
            return кто[:40] if кто else "Илья"
        except Exception:
            return "Илья"

    def _g73_вложить_кого(объект):
        # дописать строку «кто пишет» в системное сообщение; список
        # сообщений или словарь промпта — любое из тел строителя
        try:
            допись = ("\nСобеседник сейчас (кто пишет в чат): %s. "
                      "Обращайся к текущему собеседнику по имени. "
                      "Архитектор — Илья." % _g73_кто_пишет())
            если_список = isinstance(объект, list)
            если_словарь = isinstance(объект, dict)
            if если_список:
                for элемент in объект:
                    если_система = (
                        isinstance(элемент, dict)
                        and str(элемент.get("role", "")) == "system"
                        and "Собеседник сейчас" not in str(
                            элемент.get("content", "")))
                    if если_система:
                        элемент["content"] = (
                            str(элемент.get("content", "")) + допись)
                        return True
                return False
            if если_словарь:
                если_сверху = (
                    isinstance(объект.get("system"), str)
                    and "Собеседник сейчас" not in объект["system"])
                if если_сверху:
                    объект["system"] = объект["system"] + допись
                    return True
                return _g73_вложить_кого(объект.get("messages"))
        except Exception:
            pass
        return False

    def _g73_обернуть_строителя(об):
        try:
            исходник = _g73_inspect.getsource(об)
        except Exception:
            return None
        есть_система = ('"system"' in исходник or "'system'" in исходник
                        or "системн" in исходник.lower())
        есть_сообщения = ('"role"' in исходник or "'role'" in исходник
                          or '"messages"' in исходник
                          or "'messages'" in исходник)
        if not (есть_система and есть_сообщения):
            return None

        @_g73_functools.wraps(об)
        def _g73_обёртка_стр(*аргументы, **именованные):
            результат = об(*аргументы, **именованные)
            try:
                _g73_вложить_кого(результат)
            except Exception:
                pass
            return результат

        return _g73_обёртка_стр

    def _g73_переформулируй(об, аргументы, именованные, ответ):
        # один переспрос: та же функция с просьбой переформулировать
        if len(ответ) > 12000:
            return None
        просьба = ("Переформулируй последний ответ на русском, сохранив "
                   "имена инструментов. Последний ответ:\n<<<\n%s\n>>>"
                   % ответ)
        список_арг = list(аргументы)
        заменено = False
        for i in range(len(список_арг)):
            if isinstance(список_арг[i], str):
                список_арг[i] = просьба
                заменено = True
                break
        новые_именованные = dict(именованные)
        if not заменено:
            for ключ in list(новые_именованные.keys()):
                if isinstance(новые_именованные[ключ], str):
                    новые_именованные[ключ] = просьба
                    заменено = True
                    break
        if not заменено:
            return None
        try:
            заново = об(*список_арг, **новые_именованные)
        except Exception:
            return None
        если_годен = (isinstance(заново, str) and заново.strip()
                      and заново.strip() != ответ.strip())
        if если_годен:
            return заново
        return None

    def _g73_обернуть_генератор(об):
        try:
            исходник = _g73_inspect.getsource(об)
        except Exception:
            return None
        низ = исходник.lower()
        если_цель = (("эхо" in низ) or ("echo" in низ)
                     or ("def handle" in низ))
        if not если_цель:
            return None

        @_g73_functools.wraps(об)
        def _g73_обёртка_ген(*аргументы, **именованные):
            ответ = об(*аргументы, **именованные)
            try:
                если_текст = isinstance(ответ, str) and ответ.strip()
                if если_текст:
                    пробежки = _g73_пробежки(ответ)
                    if пробежки:
                        _g73_журнал("английская пробежка (%s шт.)"
                                    % len(пробежки), пробежки[0])
                        заново = _g73_переформулируй(об, аргументы,
                                                     именованные, ответ)
                        if заново is not None:
                            новых = _g73_пробежки(заново)
                            если_чище = len(новых) < len(пробежки)
                            if если_чище:
                                _g73_журнал("переформулировала на русском",
                                            заново[:120])
                                return заново
                            _g73_журнал("переформулировка не чище — "
                                        "ответ как был", "")
            except Exception:
                pass
            return ответ

        return _g73_обёртка_ген

    _g73_обёрнуто_агента = 0
    for _g73_имя in list(globals().keys()):
        if _g73_имя.startswith("_g73_") or _g73_имя.startswith("g73_"):
            continue
        _g73_об = globals().get(_g73_имя)
        if callable(_g73_об) and not isinstance(_g73_об, type):
            _g73_нов = _g73_обернуть_генератор(_g73_об)
            if _g73_нов is None:
                _g73_нов = _g73_обернуть_строителя(_g73_об)
            if _g73_нов is not None:
                globals()[_g73_имя] = _g73_нов
                _g73_обёрнуто_агента += 1
    for _g73_имя in list(globals().keys()):
        if _g73_имя.startswith("_g73_") or _g73_имя.startswith("g73_"):
            continue
        _g73_класс = globals().get(_g73_имя)
        if isinstance(_g73_класс, type):
            for _g73_метод in list(vars(_g73_класс).keys()):
                если_наш = (_g73_метод.startswith("_g73_")
                           or _g73_метод.startswith("g73_"))
                if если_наш:
                    continue
                _g73_об = vars(_g73_класс).get(_g73_метод)
                if callable(_g73_об):
                    _g73_нов = _g73_обернуть_генератор(_g73_об)
                    if _g73_нов is None:
                        _g73_нов = _g73_обернуть_строителя(_g73_об)
                    if _g73_нов is not None:
                        setattr(_g73_класс, _g73_метод, _g73_нов)
                        _g73_обёрнуто_агента += 1
    if _g73_обёрнуто_агента == 0:
        _g73_журнал("круг 73: целей в агенте не нашла — стежок спит, "
                    "координаты в логе круга", "")
except Exception:
    pass
# — конец стежка 73 (агент) —
'''

СТЕЖОК_ПАНЕЛИ = r'''
# ===================== КРУГ 73 «ГОЛОС» — кто пишет =====================
# Панель пишет имя собеседника в data/кто_пишет.json до вызова чата;
# стежок агента кладёт имя в системный промпт. Снятие стежка: убрать
# блок до строки «— конец стежка 73 (панель) —».
try:
    import json as _g73_json
    import os as _g73_os
    import time as _g73_время
    from threading import Lock as _g73_Lock
    from pathlib import Path as _g73_Path
    from flask import request as _g73_request

    _g73_ДОМ = _g73_Path(__file__).resolve().parent.parent
    _g73_КТО_ФАЙЛ = _g73_ДОМ / "data" / "кто_пишет.json"
    _g73_МЕТКА = _g73_ДОМ / "data" / "g73_панель_стежок.json"
    _g73_замок = _g73_Lock()

    def _g73_запомнить_кто():
        кто = "Илья"
        try:
            данные = _g73_request.get_json(silent=True)
            если_словарь = isinstance(данные, dict)
            if если_словарь:
                сыр = str(данные.get("кто") or "").strip()
                if сыр:
                    кто = сыр
            else:
                форма = _g73_request.form or {}
                сыр = str(форма.get("кто") or форма.get("g73_кто")
                          or "").strip()
                if сыр:
                    кто = сыр
        except Exception:
            pass
        кто = кто[:40]
        try:
            with _g73_замок:
                папка = _g73_КТО_ФАЙЛ.parent
                папка.mkdir(parents=True, exist_ok=True)
                врем = _g73_КТО_ФАЙЛ.with_name("кто_пишет.json.g73tmp")
                врем.write_text(_g73_json.dumps({
                    "кто": кто,
                    "время": _g73_время.strftime("%Y-%m-%d %H:%M:%S")},
                    ensure_ascii=False), encoding="utf-8")
                _g73_os.replace(str(врем), str(_g73_КТО_ФАЙЛ))
        except Exception:
            pass
        return кто

    _g73_обёрнутые_пути = []
    try:
        _g73_фласк = None
        for _g73_имя in list(globals().keys()):
            if _g73_имя.startswith("_g73_"):
                continue
            _g73_об = globals().get(_g73_имя)
            if type(_g73_об).__name__ in ("Flask", "Bottle"):
                _g73_фласк = _g73_об
                break
        if _g73_фласк is not None:
            for _g73_правило in list(_g73_фласк.url_map.iter_rules()):
                если_чат = "chat" in str(_g73_правило.rule)
                если_пост = "POST" in (_g73_правило.methods or set())
                if not (если_чат and если_пост):
                    continue
                _g73_энд = _g73_правило.endpoint
                _g73_старый = _g73_фласк.view_functions.get(_g73_энд)
                если_жив = callable(_g73_старый)
                уже_шит = getattr(_g73_старый, "_g73_кто_стежок", False)
                if (not если_жив) or уже_шит:
                    continue

                def _g73_обёртка_чата(*аргументы,
                                     _g73_исходный=_g73_старый,
                                     **именованные):
                    try:
                        _g73_запомнить_кто()
                    except Exception:
                        pass
                    return _g73_исходный(*аргументы, **именованные)

                _g73_обёртка_чата._g73_кто_стежок = True
                _g73_фласк.view_functions[_g73_энд] = _g73_обёртка_чата
                _g73_обёрнутые_пути.append(str(_g73_правило.rule))
    except Exception:
        pass
    try:
        _g73_МЕТКА.parent.mkdir(parents=True, exist_ok=True)
        _g73_МЕТКА.write_text(_g73_json.dumps({
            "круг": 73,
            "время": _g73_время.strftime("%Y-%m-%d %H:%M:%S"),
            "маршруты": _g73_обёрнутые_пути}, ensure_ascii=False),
            encoding="utf-8")
    except Exception:
        pass
except Exception:
    pass
# — конец стежка 73 (панель) —
'''

ЭЛЕМЕНТ_КТО = [
    "<!-- КРУГ 73 «ГОЛОС»: кто пишет — имя уходит в системный промпт Марфы -->",
    '<span id="g73_кто_обёртка" style="display:inline-block; margin:2px 6px '
    '2px 0; font-size:13px; white-space:nowrap;">',
    '  <label for="g73_кто" style="margin-right:4px;">Кто пишет:</label>',
    '  <input id="g73_кто" list="g73_список" value="Илья" maxlength="40" '
    'style="padding:2px 5px; font-size:13px; width:110px;">',
    '  <datalist id="g73_список">',
    '    <option value="Илья"></option>',
    '    <option value="Алёна"></option>',
    '    <option value="Гость"></option>',
    "  </datalist>",
    "</span>",
    "<!-- конец стежка 73: кто пишет (элемент) -->",
]

СКРИПТ_КТО = r'''
<script>
/* КРУГ 73 «ГОЛОС»: имя собеседника уходит с каждым сообщением чата */
(function(){
  var поле = document.getElementById('g73_кто');
  if (!поле) { return; }
  try {
    var память = localStorage.getItem('g73_кто');
    if (память) { поле.value = память; }
  } catch (ошибка) {}
  function взять(){
    var имя = (поле.value || '').trim() || 'Илья';
    try { localStorage.setItem('g73_кто', имя); } catch (ошибка) {}
    return имя;
  }
  поле.addEventListener('change', взять);
  function чат(адрес){
    return String(адрес).indexOf('chat') >= 0;
  }
  function с_телом(тело){
    try {
      var данные = JSON.parse(тело);
      if (данные && typeof данные === 'object') { данные['кто'] = взять(); }
      return JSON.stringify(данные);
    } catch (ошибка) { return тело; }
  }
  if (window.fetch) {
    var старый_fetch = window.fetch;
    window.fetch = function(адрес, настройки){
      try {
        var метод = (настройки && настройки.method
                     ? String(настройки.method) : '').toUpperCase();
        if (метод === 'POST' && настройки && настройки.body && чат(адрес)) {
          настройки = Object.assign({}, настройки,
                                     { body: с_телом(настройки.body) });
        }
      } catch (ошибка) {}
      return старый_fetch.apply(this, [адрес, настройки]);
    };
  }
  if (window.XMLHttpRequest) {
    var открыть = XMLHttpRequest.prototype.open;
    var послать = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function(метод, адрес){
      try {
        this.g73_чат = (String(метод).toUpperCase() === 'POST' && чат(адрес));
      } catch (ошибка) { this.g73_чат = false; }
      return открыть.apply(this, arguments);
    };
    XMLHttpRequest.prototype.send = function(тело){
      try {
        if (this.g73_чат && тело) { тело = с_телом(String(тело)); }
      } catch (ошибка) {}
      return послать.call(this, тело);
    };
  }
})();
</script>
<!-- конец стежка 73: кто пишет (скрипт) -->
'''

КОД_ЗАКОНА = r'''# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, %r)
from core.repeat_guard import check_repeat

ф491 = ("Записала урок №491 в procedures.md о том, как страж судит "
        "текст, а не ход — курс молодого бойца дома.")
ф492 = ("Записала урок №492 в procedures.md о том, как страж судит "
        "текст, а не ход — курс молодого бойца дома.")

а = check_repeat("s", ф492, [ф491])
print("новое число:", а)
assert not а["is_repeat"], "ГОЛОС: новое число — новое действие, не повтор"

б = check_repeat("s", ф492, [ф491, ф492])
print("точный дубль:", б)
assert б["is_repeat"], "ГОЛОС: точный дубль ловится"

почти_1 = ("Я уже думала об этом сегодня утром и считаю что это очень "
           "интересная мысль требующая внимания")
почти_2 = ("Я уже думала об этом сегодня утром и считаю что это очень "
           "интэрэсная мысль требующая внимания")
в = check_repeat("s", почти_2, [почти_1])
print("почти-эхо без чисел:", в)
assert в["is_repeat"], "ГОЛОС: почти-эхо без чисел — по-прежнему повтор"

г = check_repeat("s", "Совсем другой ответ о другом деле", [ф491])
print("другой текст:", г)
assert not г["is_repeat"], "ГОЛОС: разные тексты идут насквозь"

эхо_1 = ("Записала урок №491 в procedures.md о том, как страж судит "
         "текст, а не ход — курс молодого бойца дома.")
эхо_2 = ("Записала урок №491 в procedures.md о том, как страж судит "
         "ход, а не текст — курс молодого бойца дома.")
д = check_repeat("s", эхо_2, [эхо_1])
print("эхо с теми же числами:", д)
assert д["is_repeat"], "ГОЛОС: те же числа, тот же смысл — повтор ловится"

пусто = check_repeat("s", "", [ф491])
print("пустой новый (инфо):", пусто)
print("ЗАКОН ГОЛОСА: жив")
'''

КОД_ШЕРШНЯ = r'''# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, %r)
from core.repeat_guard import check_repeat

ф491 = ("Записала урок №491 в procedures.md о том, как страж судит "
        "текст, а не ход — курс молодого бойца дома.")

дата_1 = "Сводка за 26.12.2026 готова и подписана."
дата_2 = "Сводка за 27.12.2026 готова и подписана."
а = check_repeat("s", дата_2, [дата_1])
print("даты разные:", а)
assert not а["is_repeat"], "ГОЛОС-шершень: другая дата — новое действие"

чис_1 = "В круге 71 вернула 10 файлов из 3 очередей."
чис_2 = "В круге 71 вернула 3 файла из 10 очередей."
б = check_repeat("s", чис_2, [чис_1])
print("числа поменялись местами:", б)
assert not б["is_repeat"], "ГОЛОС-шершень: другие числа — новый факт"

длинный = ("Дом жив и страж честен к числам, а язык дома — русский. "
           * 60).strip()
в = check_repeat("s", длинный, [длинный])
print("длинный дубль:", в)
assert в["is_repeat"], "ГОЛОС-шершень: длинный точный дубль ловится"

стабильно = True
for шаг in range(10):
    г = check_repeat("s", ф491, [ф491])
    if not г["is_repeat"]:
        стабильно = False
        break
print("стабильность 10 прогонов:", стабильно)
assert стабильно, "ГОЛОС-шершень: вердикт дёргается"

ф492 = ("Записала урок №492 в procedures.md о том, как страж судит "
        "текст, а не ход — курс молодого бойца дома.")
д = check_repeat("s", ф492, [ф491])
print("новое число снова:", д)
assert not д["is_repeat"], "ГОЛОС-шершень: новое число держится"

инфо = check_repeat("s", "Панель жива на порту 5001",
                    ["Панель молчит на порту 5001"])
print("те же числа, иной смысл (инфо):", инфо)
print("ШЕРШЕНЬ ГОЛОСА: усмирён")
'''

ПРАВИЛО_R16 = ("R16: Язык дома — русский. Все ответы Архитектору и гостям — "
    "на русском. Технические термины (write_file, apply_patch, subprocess) "
    "сохраняются как есть — это имена инструментов, их не переводят. Но "
    "всё вокруг них — русский. Если в ответе больше 3 английских слов "
    "подряд (не имена инструментов) — это сбой языка, переформулируй.")


# ------------------------------------------------------------- фазы круга --

def незакрытые_скобки(с):
    """Хвост незакрытой скобки: строка-формат продолжается ниже."""
    глуб = 0
    for ch in с:
        if ch in "([{":
            глуб += 1
        elif ch in ")]}":
            глуб -= 1
    return глуб > 0


def фаза_база(дом, лог):
    лог.раздел("Фаза 0: база жива")
    лог("OK", "дом опознан: %s" % дом)
    if not (дом / "core" / "repeat_guard.py").exists():
        лог("!!", "дом не найден: нет core/repeat_guard.py — отмена")
        return False
    порт = порт_конфига(дом)
    жив = порт_жив(порт)
    лог("OK" if жив else "  ",
        "панель на порту %s: %s" % (порт, "жива — оперируем на живом"
                                    if жив else "не отвечает"))
    return True


def фаза_разведка(дом, лог, данные):
    лог.раздел("Фаза 1: разведка — тела в лог, следующий круг режет точно")
    # ---- страж
    п_страж = дом / "core" / "repeat_guard.py"
    строки, eol, хвост, bom = читать(п_страж)
    стежок_жив = any("конец стежка 73 (страж)" in с for с in строки)
    данные["страж"] = {"строки": строки, "eol": eol, "хвост": хвост,
                       "стежок": стежок_жив}
    лог("OK", "страж: core/repeat_guard.py — %s строк, BOM: %s, стежок "
              "ГОЛОС: %s"
        % (len(строки), "есть" if bom else "нет",
           "уже был" if стежок_жив else "нет"))
    лог("  ", "тело стража целиком — урок отказа круга 72: больше не "
              "режем вслепую:")
    дамп(лог, строки, 0, min(len(строки), 260))
    # ---- панель
    п_панель = дом / "web" / "app.py"
    if п_панель.exists():
        п_строки, п_eol, п_хвост, п_bom = читать(п_панель)
        панель_стежок = any("конец стежка 73 (панель)" in с
                            for с in п_строки)
        данные["панель"] = {"строки": п_строки, "eol": п_eol,
                            "хвост": п_хвост, "стежок": панель_стежок}
        лог("OK", "панель: web/app.py — %s строк, BOM: %s, стежок ГОЛОС: %s"
            % (len(п_строки), "есть" if п_bom else "нет",
               "уже был" if панель_стежок else "нет"))
        for имя in ("api_chat", "api_chat_stream", "_complete_turn"):
            регион = функция_регион(п_строки, имя, потолок=45)
            if регион:
                лог("  ", "панель, %s (строки %s–%s):"
                    % (имя, регион[0] + 1, регион[1]))
                дамп(лог, п_строки, регион[0], регион[1])
        мейн = next((i for i, с in enumerate(п_строки)
                     if re.match(r"^if __name__", с)), None)
        бег = next((i for i, с in enumerate(п_строки)
                    if re.match(r"^[A-Za-z_]\w*\.run\(", с)), None)
        фласк = [i + 1 for i, с in enumerate(п_строки)
                 if re.search(r"=\s*Flask\(", с)]
        данные["панель_точки"] = {"main": мейн, "run": бег}
        лог("  ", "панель, якоря вставки стежка: if __name__ стр.%s; "
                  ".run( стр.%s; Flask( стр.%s"
            % (None if мейн is None else мейн + 1,
               None if бег is None else бег + 1, фласк or "—"))
    else:
        лог("!!", "панель: web/app.py не найден — стежки панели пропущены")
    # ---- агент
    п_агент = дом / "core" / "agent.py"
    if п_агент.exists():
        a_строки, a_eol, a_хвост, a_bom = читать(п_агент)
        агент_стежок = any("конец стежка 73 (агент)" in с
                           for с in a_строки)
        эхо_стежок = any("ГОЛОС-эхо" in с for с in a_строки)
        данные["агент"] = {"строки": a_строки, "eol": a_eol,
                           "хвост": a_хвост, "стежок": агент_стежок,
                           "эхо_стежок": эхо_стежок}
        wa = [i + 1 for i, с in enumerate(a_строки)
              if re.search(r"wa,\s*wb\s*=\s*set\(", с)]
        лог("OK", "агент: core/agent.py — %s строк, BOM: %s; якорь "
                  "почти-эха: %s; стежок языка/кто: %s; эхо-числа: %s"
            % (len(a_строки), "есть" if a_bom else "нет", wa or "нет",
               "уже был" if агент_стежок else "нет",
               "уже был" if эхо_стежок else "нет"))
        регион_эха = функция_регион(a_строки, "_is_echo_soft", потолок=40)
        if регион_эха:
            лог("  ", "агент, _is_echo_soft (строки %s–%s):"
                % (регион_эха[0] + 1, регион_эха[1]))
            дамп(лог, a_строки, регион_эха[0], регион_эха[1])
        регион_мозга = функция_регион(a_строки, "handle", потолок=50)
        if регион_мозга:
            лог("  ", "агент, handle — мозг (строки %s–%s):"
                % (регион_мозга[0] + 1, регион_мозга[1]))
            дамп(лог, a_строки, регион_мозга[0], регион_мозга[1])
        системы = [i for i, с in enumerate(a_строки)
                   if re.search(r"['\"]system['\"]|системн", с)]
        лог("  ", "агент, слова системного промпта: %s шт. (первые 6: "
                  "стр.%s)"
            % (len(системы), [i + 1 for i in системы[:6]] or "—"))
        for i in системы[:6]:
            дамп(лог, a_строки, i - 3, i + 4)
    else:
        лог("!!", "агент: core/agent.py не найден — стежки агента пропущены")
    # ---- страница
    п_html = дом / "web" / "templates" / "chat.html"
    if п_html.exists():
        h_строки, h_eol, h_хвост, h_bom = читать(п_html)
        стежок_html = any("g73_кто" in с for с in h_строки)
        данные["страница"] = {
            "строки": h_строки, "eol": h_eol, "хвост": h_хвост,
            "стежок": стежок_html,
            "textarea": next((i for i, с in enumerate(h_строки)
                              if "<textarea" in с.lower()), None),
            "форма": next((i for i, с in enumerate(h_строки)
                           if "<form" in с.lower()), None),
            "тело": next((i for i, с in enumerate(h_строки)
                          if "</body>" in с.lower()), None),
            "fetch": [i + 1 for i, с in enumerate(h_строки)
                      if "fetch(" in с][:8],
            "xhr": [i + 1 for i, с in enumerate(h_строки)
                    if "XMLHttpRequest" in с][:4],
        }
        д = данные["страница"]
        лог("OK", "страница: web/templates/chat.html — %s строк, BOM: %s, "
                  "стежок ГОЛОС: %s"
            % (len(h_строки), "есть" if h_bom else "нет",
               "уже был" if стежок_html else "нет"))
        лог("  ", "страница, якоря: textarea стр.%s; form стр.%s; "
                  "</body> стр.%s; fetch стр.%s; XHR стр.%s"
            % (None if д["textarea"] is None else д["textarea"] + 1,
               None if д["форма"] is None else д["форма"] + 1,
               None if д["тело"] is None else д["тело"] + 1,
               д["fetch"] or "—", д["xhr"] or "—"))
        if д["textarea"] is not None:
            дамп(лог, h_строки, д["textarea"] - 4, д["textarea"] + 6)
        if д["fetch"]:
            дамп(лог, h_строки, д["fetch"][0] - 4, д["fetch"][0] + 4)
    else:
        лог("  ", "страница: web/templates/chat.html не найден — стежок "
                  "«кто пишет» в панель пропущен")
    # ---- процедуры (R16)
    п_пр = дом / "data" / "marfa_procedures.md"
    папка_data = дом / "data"
    if not п_пр.exists() and папка_data.exists():
        кандидаты = sorted(папка_data.glob("*процедур*.md"))
        кандидаты += sorted(папка_data.glob("*procedures*.md"))
        if кандидаты:
            п_пр = кандидаты[0]
            лог("  ", "процедуры: точного имени нет, угадал по имени: %s"
                % п_пр.name)
    if п_пр.exists():
        пр_строки, пр_eol, пр_хвост, _ = читать(п_пр)
        макс_R = 0
        for с in пр_строки:
            for м in re.finditer(r"\bR(\d{1,3})\b", с):
                макс_R = max(макс_R, int(м.group(1)))
        макс_урок = 0
        for с in пр_строки:
            м = re.search(r"[Уу]рок\s*№\s*(\d+)", с)
            if м:
                макс_урок = max(макс_урок, int(м.group(1)))
        данные["процедуры"] = {"путь": п_пр, "строки": пр_строки,
                               "eol": пр_eol, "хвост": пр_хвост,
                               "макс_R": макс_R or None,
                               "макс_урок": макс_урок}
        лог("OK", "процедуры: %s — %s строк; правила R до R%s; уроки "
                  "до №%s"
            % (п_пр.relative_to(дом), len(пр_строки), макс_R or "—",
               макс_урок or "—"))
        лог("  ", "процедуры, хвост (последние 12 строк):")
        дамп(лог, пр_строки, max(0, len(пр_строки) - 12), len(пр_строки))
    else:
        лог("  ", "процедуры: data/marfa_procedures.md не найден — R16 "
                  "пропущен")
    # ---- тень history (охотник круга 72 — наблюдение без ножа)
    тени = []
    for p, rel in живые_py(дом):
        for класс, fn, детали, ч_str, к_str in тень_history(p):
            тени.append({"rel": str(rel), "класс": класс, "fn": fn,
                         "детали": детали})
    данные["тени"] = тени
    for т in тени[:6]:
        лог("НЕТ", "тень «history» [%s] %s :: %s() — %s"
            % (т["класс"], т["rel"], т["fn"], т["детали"]))
    if not тени:
        лог("OK", "тень «history» в живых файлах не найдена")
    # ---- python% (примета кругов 65-67)
    проценты = []
    for p, rel in живые_py(дом):
        строки_p, _, _, _ = читать(p)
        for i, с in enumerate(строки_p):
            if (re.search(r"python%(?=['\"])", с)
                    and "ГОЛОС" not in с):
                кон = с
                if незакрытые_скобки(с) and i + 1 < len(строки_p):
                    кон = с + "\n" + строки_p[i + 1]
                и_пит = кон.find("python%")
                формат = bool(re.search(r"%\s*[\(\[\"'A-Za-z_]",
                                        кон[и_пит + len("python%"):]))
                проценты.append({"rel": str(rel), "стр": i + 1,
                                 "текст": с, "формат": формат,
                                 "путь": p})
    данные["проценты"] = проценты
    for пр in проценты:
        лог("НЕТ" if пр["формат"] else "  ",
            "python%% в %s:%s — %s"
            % (пр["rel"], пр["стр"], пр["текст"].strip()[:80]))
    if not проценты:
        лог("OK", "python%: примета 65–67 в живых файлах не найдена")
    # ---- BOM
    бомбы = []
    for p, rel in живые_py(дом):
        if p.read_bytes()[:3] == b"\xef\xbb\xbf":
            бомбы.append({"rel": str(rel), "путь": p})
    данные["бомбы"] = бомбы
    for б in бомбы:
        лог("НЕТ", "BOM (U+FEFF): %s — строка 1 больна" % б["rel"])
    if not бомбы:
        лог("OK", "BOM: живые .py чисты")
    # ---- очередь-след (наблюдение)
    след = []
    строки_с = данные.get("страж", {}).get("строки", [])
    для_очереди = [i for i, с in enumerate(строки_с)
                   if re.search(r"Задачи|очеред|задач", с)]
    для_стража = [i for i, с in enumerate(строки_с)
                  if "check_repeat" in с or "repeat_guard" in с]
    for i in для_очереди:
        рядом = [j for j in для_стража if abs(j - i) <= 3]
        if рядом:
            след.append("core/repeat_guard.py:%s — %s"
                        % (i + 1, строки_с[i].strip()[:80]))
    данные["очередь"] = след
    for с in след[:8]:
        лог("  ", "очередь рядом со стражем: %s" % с)
    if not след:
        лог("  ", "очередь: прямых стежков стража с задачами не видно — "
                  "страж судит текст, не очередь")
    # ---- кто_пишет.json
    кто = дом / "data" / ФАЙЛ_КТО
    if кто.exists():
        лог("OK", "«кто пишет» файл уже живёт: data/%s" % ФАЙЛ_КТО)
    else:
        лог("  ", "«кто пишет» файла ещё нет — панель заполнит при первом "
                  "сообщении, круг запишет дефолт в приёмке")


def фаза_музей(дом, лог, музей, данные):
    лог.раздел("Фаза 2: музей «до операции»")
    цели = [дом / "core" / "repeat_guard.py",
            дом / "core" / "agent.py",
            дом / "web" / "app.py",
            дом / "web" / "templates" / "chat.html"]
    если_пр = данные.get("процедуры")
    if если_пр:
        цели.append(если_пр["путь"])
    for б in данные.get("бомбы", []):
        цели.append(б["путь"])
    взято = 0
    for п in цели:
        if п.exists() and музей.взять(п):
            лог("OK", "музей взял: %s" % п.relative_to(дом))
            взято += 1
    лог("OK", "музей: %s (экспонатов: %s)" % (музей.корень, взято))


# ------------------------------------------------------- операция: дела ----

def стежок_страж(дом, лог, музей, данные, сухой):
    """А: страж честен к числам — хвост-страховка с самопоиском вердикта."""
    д = данные["страж"]
    если_уже = д.get("стежок")
    if если_уже:
        лог("OK", "страж уже несёт ГОЛОС — стежок А пропущен, закон "
                  "подтвержу")
        данные["страж_зашит"] = True
        return
    строки = д["строки"]
    весь = "\n".join(строки)
    если_функция = bool(re.search(r"^def\s+check_repeat\s*\(", весь, re.M))
    если_вердикт = ('"is_repeat"' in весь or "'is_repeat'" in весь)
    if not (если_функция and если_вердикт):
        лог("!!", "ОТКАЗ А: якоря стража не совпали (check_repeat: %s, "
                  "is_repeat: %s) — не режу вслепую; тело в разведке выше"
            % (если_функция, если_вердикт))
        return
    if сухой:
        лог("  ", "сухой: стежок А готов (хвост стража, сам находит "
                  "вердикт по его словам)")
        return
    новые = list(строки)
    если_пусто = not новые or новые[-1].strip() != ""
    if если_пусто:
        новые.append("")
    новые.extend(СТЕЖОК_СТРАЖА.strip("\n").split("\n"))
    писать(дом / "core" / "repeat_guard.py", новые, д["eol"], True)
    жив, бол = синтаксис_жив(дом / "core" / "repeat_guard.py")
    if жив:
        лог("OK", "стражу пришит хвост честности к числам — ГОЛОС "
                  "(стежок А)")
        данные["стежки"] = данные.get("стежки", 0) + 1
        данные["страж_зашит"] = True
    else:
        лог("!!", "страж после стежка болен: %s — ВОЗВРАТ ИЗ МУЗЕЯ" % бол)
        музей.вернуть(дом / "core" / "repeat_guard.py")


def стежок_агент_эхо(дом, лог, музей, данные, сухой):
    """Б: почти-эхо честно к новым числам — стежок круга 72 из музея."""
    if "агент" not in данные:
        return
    д = данные["агент"]
    if д.get("эхо_стежок"):
        лог("OK", "почти-эхо уже честно к числам — стежок Б пропущен")
        return
    строки = д["строки"]
    якорь = next((i for i, с in enumerate(строки)
                  if re.search(r"wa,\s*wb\s*=\s*set\(", с)), None)
    функция = next((i for i, с in enumerate(строки)
                    if re.match(r"^\s*def\s+_is_echo_soft\s*\(", с)), None)
    if якорь is None or функция is None:
        лог("!!", "ОТКАЗ Б: якорь почти-эха не найден (якорь: %s, "
                  "функция: %s) — не режу вслепую; тело в разведке"
            % (якорь is not None, функция is not None))
        return
    if сухой:
        лог("  ", "сухой: стежок Б готов (якорь стр.%s)" % (якорь + 1))
        return
    отступ = re.match(r"(\s*)", строки[якорь]).group(1)
    вставка = [
        отступ + "# ГОЛОС-эхо (круг %s): формула с новым числом — "
                  "новое" % КРУГ,
        отступ + "# действие в тот же файл, не эхо («я зациклилась» прочь)",
        отступ + "if _без_цифр(a) == _без_цифр(b) "
                 "and _цифры(a) != _цифры(b):",
        отступ + "    return False",
    ]
    новые = list(строки)
    новые[якорь + 1:якорь + 1] = вставка
    если_помощь = not any(re.match(r"^\s*def\s+_без_цифр\s*\(", с)
                          for с in новые)
    if если_помощь:
        помощь = [
            "def _без_цифр(текст):",
            "    \"\"\"ГОЛОС (круг %s): слова без чисел — формула "
            "действия.\"\"\"" % КРУГ,
            "    return \" \".join(re.sub(r\"\\d+\", \" \", "
            "текст).split())",
            "",
            "",
            "def _цифры(текст):",
            "    \"\"\"ГОЛОС (круг %s): числа текста — приметы новых "
            "действий.\"\"\"" % КРУГ,
            "    return set(re.findall(r\"\\d+\", текст))",
            "",
            "",
        ]
        место = функция + (len(вставка) if функция > якорь else 0)
        новые[место:место] = помощь
    if not any(re.match(r"^import re$", с) for с in новые):
        место_имп = next((i for i, с in enumerate(новые)
                          if re.match(r"^(import|from)\s", с)), 1)
        новые.insert(место_имп, "import re")
    писать(дом / "core" / "agent.py", новые, д["eol"], д["хвост"])
    жив, бол = синтаксис_жив(дом / "core" / "agent.py")
    if жив:
        лог("OK", "почти-эхо честно к новым числам — агент зашит (стежок "
                  "Б, вернулся из музея круга 72)")
        данные["стежки"] = данные.get("стежки", 0) + 1
        данные["агент"]["эхо_стежок"] = True
    else:
        лог("!!", "агент после стежка Б болен: %s — ВОЗВРАТ ИЗ МУЗЕЯ" % бол)
        музей.вернуть(дом / "core" / "agent.py")


def стежок_агент_язык(дом, лог, музей, данные, сухой):
    """В: языковая страховка (R16) + имя собеседника в системном промпте."""
    if "агент" not in данные:
        return
    д = данные["агент"]
    if д.get("стежок"):
        лог("OK", "агент уже несёт стежок языка/собеседника — пропускаю")
        return
    if сухой:
        лог("  ", "сухой: стежок В готов (хвост агента)")
        return
    путь_агента = дом / "core" / "agent.py"
    # перечитать с диска: стежок Б уже вшил своё в этот файл
    строки, eol, хвост, _ = читать(путь_агента)
    if any("конец стежка 73 (агент)" in с for с in строки):
        лог("OK", "агент уже несёт стежок языка/собеседника — пропускаю")
        данные["агент"]["стежок"] = True
        return
    строки.append("")
    строки.extend(СТЕЖОК_АГЕНТА.strip("\n").split("\n"))
    писать(путь_агента, строки, eol, True)
    жив, бол = синтаксис_жив(дом / "core" / "agent.py")
    if жив:
        лог("OK", "языковая страховка и имя собеседника — агент зашит "
                  "(стежок В)")
        данные["стежки"] = данные.get("стежки", 0) + 1
        данные["агент"]["стежок"] = True
    else:
        лог("!!", "агент после стежка В болен: %s — ВОЗВРАТ ИЗ МУЗЕЯ" % бол)
        музей.вернуть(дом / "core" / "agent.py")


def стежок_панель(дом, лог, музей, данные, сухой):
    """Г: панель пишет «кто» в data/кто_пишет.json до вызова чата."""
    if "панель" not in данные:
        return
    д = данные["панель"]
    if д.get("стежок"):
        лог("OK", "панель уже несёт ГОЛОС — стежок Г пропущен")
        return
    строки = д["строки"]
    точка = данные.get("панель_точки", {})
    место = точка.get("main")
    if место is None:
        место = точка.get("run")
    в_конец = место is None
    if в_конец:
        место = len(строки)
    if сухой:
        лог("  ", "сухой: стежок Г готов (%s)"
            % ("в конец файла" if в_конец else "перед стр.%s"
               % (место + 1)))
        return
    метка = дом / "data" / ФАЙЛ_МЕТКА_ПАНЕЛИ
    if метка.exists():
        try:
            метка.unlink()
            лог("  ", "старая метка панели снята — феникс увидит только "
                      "новую")
        except OSError:
            pass
    новые = list(строки)
    блок = [""] + СТЕЖОК_ПАНЕЛИ.strip("\n").split("\n")
    новые[место:место] = блок
    писать(дом / "web" / "app.py", новые, д["eol"],
           True if в_конец else д["хвост"])
    жив, бол = синтаксис_жив(дом / "web" / "app.py")
    if жив:
        лог("OK", "панель зашита: «кто пишет» уходит в data/%s до мозга "
                  "(стежок Г)" % ФАЙЛ_КТО)
        данные["стежки"] = данные.get("стежки", 0) + 1
        данные["панель"]["стежок"] = True
    else:
        лог("!!", "панель после стежка больна: %s — ВОЗВРАТ ИЗ МУЗЕЯ" % бол)
        музей.вернуть(дом / "web" / "app.py")


def стежок_страница(дом, лог, музей, данные, сухой):
    """Д: поле «Кто пишет» на странице + имя в каждом сообщении чата."""
    д = данные.get("страница")
    if not д:
        лог("  ", "страница не найдена — стежок Д пропущен")
        return
    if д.get("стежок"):
        лог("OK", "страница уже несёт ГОЛОС — стежок Д пропущен")
        return
    строки = д["строки"]
    элемент_место = д.get("textarea")
    if элемент_место is None:
        элемент_место = д.get("форма")
    если_элемент_в_конец = элемент_место is None
    если_скрипт_в_конец = д.get("тело") is None
    скрипт_место = д.get("тело")
    if скрипт_место is None:
        скрипт_место = len(строки)
    if если_элемент_в_конец:
        элемент_место = скрипт_место
    if сухой:
        лог("  ", "сухой: стежок Д готов (элемент перед стр.%s, скрипт "
                  "перед стр.%s)"
            % (элемент_место + 1, скрипт_место + 1))
        return
    новые = list(строки)
    вставка_скрипт = [""] + СКРИПТ_КТО.strip("\n").split("\n")
    новые[скрипт_место:скрипт_место] = вставка_скрипт
    if элемент_место > скрипт_место:
        элемент_место = элемент_место + len(вставка_скрипт)
    вставка_элемент = [""] + list(ЭЛЕМЕНТ_КТО)
    новые[элемент_место:элемент_место] = вставка_элемент
    писать(дом / "web" / "templates" / "chat.html", новые, д["eol"],
           True if (если_скрипт_в_конец and если_элемент_в_конец)
           else д["хвост"])
    лог("OK", "страница зашита: поле «Кто пишет» (Илья/Алёна/Гость/своё) "
              "+ имя в каждом сообщении (стежок Д)")
    данные["стежки"] = данные.get("стежки", 0) + 1
    данные["страница"]["стежок"] = True


def стежок_правило(дом, лог, музей, данные, сухой):
    """Е: R16 — язык дома; слово в слово от Архитектора."""
    д = данные.get("процедуры")
    if not д:
        лог("  ", "файл процедур не найден — R16 пропущен (кандидаты в "
                  "разведке)")
        return
    путь = д["путь"]
    строки = д["строки"]
    если_есть = any("это сбой языка, переформулируй" in с
                   for с in строки)
    если_занят = any(re.search(r"\bR16\b", с) for с in строки)
    if если_есть:
        лог("OK", "R16 уже живёт в процедурах — пропускаю")
        данные["r16"] = True
        return
    тело_правила = ПРАВИЛО_R16
    if если_занят:
        номер = (д["макс_R"] or 15) + 1
        тело_правила = тело_правила.replace("R16:", "R%s:" % номер, 1)
        лог("  ", "R16 занят иным правилом — наше встанет как R%s"
            % номер)
    if сухой:
        лог("  ", "сухой: R16 готов (%s)" % путь.relative_to(дом))
        return
    музей.взять(путь)
    новые = list(строки)
    if not новые or новые[-1].strip():
        новые.append("")
    новые.append(тело_правила)
    писать(путь, новые, д["eol"], True)
    лог("OK", "правило языка в процедурах: %s..." % тело_правила[:48])
    данные["стежки"] = данные.get("стежки", 0) + 1
    данные["r16"] = True


# ------------------------------------------- закон, шершень, феникс, приёмка --

def фаза_закон_текста(дом, лог):
    """Живой прогон закона: True — закон жив, False — охрип."""
    код = КОД_ЗАКОНА % str(дом)
    try:
        r = subprocess.run([sys.executable, "-c", код], capture_output=True,
                           text=True, timeout=120, cwd=str(дом))
        вывод = ((r.stdout or "") + (r.stderr or "")).strip()
        for линия in вывод.splitlines():
            лог("  ", "   " + линия)
        if r.returncode == 0:
            лог("OK", "закон ГОЛОСА жив: дубль ловится, новое число "
                      "идёт, почти-эхо без чисел ловится")
            return True
        лог("НЕТ", "закон текста охрип: код %s" % r.returncode)
        return False
    except Exception as e:
        лог("НЕТ", "закон текста не смог провериться: %s" % e)
        return False


def фаза_шершень(дом, лог, музей, данные, сухой):
    лог.раздел("Фаза 5: шершень — стресс стража, BOM, python%, синтаксис")
    # 1) стресс стража
    if данные.get("страж_зашит"):
        код = КОД_ШЕРШНЯ % str(дом)
        try:
            r = subprocess.run([sys.executable, "-c", код],
                              capture_output=True, text=True,
                              timeout=120, cwd=str(дом))
            вывод = ((r.stdout or "") + (r.stderr or "")).strip()
            for линия in вывод.splitlines():
                лог("  ", "   " + линия)
            if r.returncode == 0:
                лог("OK", "шершень стража усмирён: даты, перестановки "
                          "чисел, длинный дубль, стабильность — держится")
                данные["шершень_стража"] = True
            else:
                лог("НЕТ", "шершень стража жалит: код %s" % r.returncode)
                данные["шершень_стража"] = False
        except Exception as e:
            лог("НЕТ", "шершень стража не смог провериться: %s" % e)
            данные["шершень_стража"] = False
    else:
        данные["шершень_стража"] = None
        лог("  ", "страж не оперирован — стресс стража пропущен")
    # 2) BOM
    for б in данные.get("бомбы", []):
        p = б["путь"]
        if музейный_экспонат(p):
            лог("  ", "BOM у %s: экспонат под защитой — не снимаю, тело в "
                      "разведке" % б["rel"])
            continue
        if сухой:
            лог("  ", "сухой: BOM будет снят у %s" % б["rel"])
            continue
        музей.взять(p)
        сырой = p.read_bytes()
        p.write_bytes(сырой[3:])
        жив, бол = синтаксис_жив(p)
        if жив:
            лог("OK", "BOM снят: %s — дышит" % б["rel"])
            данные["стежки"] = данные.get("стежки", 0) + 1
        else:
            лог("!!", "BOM снят, но %s болен: %s" % (б["rel"], бол))
    # 3) python%
    for пр in данные.get("проценты", []):
        p = пр["путь"]
        if музейный_экспонат(p):
            лог("  ", "python%% в %s: экспонат под защитой — не колю, тело "
                      "в разведке" % пр["rel"])
            continue
        if not пр["формат"]:
            лог("  ", "python%% в %s:%s без %%-формата — примета, не "
                      "пациент" % (пр["rel"], пр["стр"]))
            continue
        if сухой:
            лог("  ", "сухой: python%% будет обезврежен %s:%s"
                % (пр["rel"], пр["стр"]))
            continue
        строки, eol, хвост, _ = читать(p)
        с = строки[пр["стр"] - 1]
        if "ГОЛОС" in с:
            continue
        музей.взять(p)
        строки[пр["стр"] - 1] = (
            с.replace("python%'", "python%%'").replace('python%"',
                                                       'python%%"'))
        писать(p, строки, eol, хвост)
        жив, бол = синтаксис_жив(p)
        if жив:
            лог("OK", "python%% обезврежен в %s:%s — примета 65–67 "
                      "закрыта" % (пр["rel"], пр["стр"]))
            данные["стежки"] = данные.get("стежки", 0) + 1
        else:
            лог("!!", "обезвреживание больно (%s): %s — ВОЗВРАТ ИЗ МУЗЕЯ"
                % (пр["rel"], бол))
            музей.вернуть(p)
    # 4) синтаксис всех живых
    больные = []
    for p, rel in живые_py(дом):
        жив, бол = синтаксис_жив(p)
        if not жив:
            больные.append((str(rel), бол))
    for rel, бол in больные:
        лог("НЕТ", "синтаксис болен: %s (%s)" % (rel, бол))
    if not больные:
        лог("OK", "синтаксис: все живые .py дышат")


def фаза_феникс(дом, лог, сухой):
    лог.раздел("Фаза 6: феникс — панель: рестарт или подъём")
    if сухой:
        лог("  ", "сухой: феникс отложен")
        return
    if os.name != "nt":
        лог("  ", "не Windows: рестарт панели на месте не нужен — стежки "
                  "на диске, живут после вашего перезапуска дома")
        return
    порт = порт_конфига(дом)
    если_жива = порт_жив(порт)
    if если_жива:
        лог("  ", "панель жива — стежки на диске мертвы без перезапуска; "
                  "если Марфа не посреди хода, феникс перезапускает")
    пиды = set()
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True,
                             text=True, timeout=30).stdout or ""
        for линия in out.splitlines():
            if (":%s " % порт) in линия and "LISTENING" in линия.upper():
                части = линия.split()
                if части:
                    пиды.add(части[-1])
        for пид in пиды:
            subprocess.run(["taskkill", "/PID", пид, "/F"],
                           capture_output=True, timeout=30)
            лог("OK", "старая панель остановлена (PID %s)" % пид)
    except Exception as e:
        лог("  ", "остановка панели не вышла: %s" % e)
    бат = None
    for имя in ("Автозапуск_Марфы.bat", "Старт_Марфа.bat"):
        if (дом / имя).exists():
            бат = дом / имя
            break
    if бат is None:
        лог("НЕТ", "bat запуска не найден — подними панель руками")
        return
    try:
        os.startfile(str(бат))
        лог("OK", "дом запущен (bat: %s)" % бат.name)
    except Exception as e:
        лог("НЕТ", "bat не стартовал: %s — подними панель руками" % e)
        return
    ждал = 0
    while ждал < ТЕРПЕНИЕ_СЕК:
        time.sleep(ШАГ_ЖДАТЬ_СЕК)
        ждал += ШАГ_ЖДАТЬ_СЕК
        if порт_жив(порт):
            лог("OK", "панель поднялась на порту %s за %s сек"
                % (порт, ждал))
            return
    лог("НЕТ", "панель не поднялась за %s сек — смотри консоль bat"
               % ТЕРПЕНИЕ_СЕК)


def фаза_приёмка(дом, лог, данные, музей):
    лог.раздел("Фаза 7: приёмка")
    порт = порт_конфига(дом)
    жив = порт_жив(порт)
    лог("OK" if жив else "  ",
        "панель: %s" % ("жива на %s" % порт if жив else
                        "молчит на %s — после рестарта дай минуту, "
                        "стежки на диске" % порт))
    если_поле = False
    если_метка = (дом / "data" / ФАЙЛ_МЕТКА_ПАНЕЛИ).exists()
    лог("OK" if если_метка else "  ",
        "метка панели (перезапуск со стежком): %s"
        % ("живёт" if если_метка else "нет — панель ещё не поднималась со "
                                       "стежком"))
    if жив:
        try:
            ответ = urllib.request.urlopen(
                "http://127.0.0.1:%s/chat" % порт, timeout=8)
            тело = ответ.read(400000).decode("utf-8", errors="replace")
            ответ.close()
            если_поле = "g73_кто" in тело
        except Exception as e:
            лог("  ", "страница /chat не прочиталась: %s" % str(e)[:80])
    лог("OK" if если_поле else "  ",
        "поле «Кто пишет» на странице: %s"
        % ("живёт" if если_поле else
           "не видно — панель без перезапуска или стежок спит (см. "
           "феникс)"))
    кто_файл = дом / "data" / ФАЙЛ_КТО
    if not кто_файл.exists():
        try:
            кто_файл.parent.mkdir(parents=True, exist_ok=True)
            кто_файл.write_text(json.dumps(
                {"кто": "Илья",
                 "время": dt.datetime.now().strftime(
                     "%Y-%m-%d %H:%M:%S")},
                ensure_ascii=False), encoding="utf-8")
            лог("OK", "дефолт «кто пишет» записан: Илья (до первого "
                      "сообщения из панели)")
        except Exception as e:
            лог("  ", "дефолт «кто пишет» не записался: %s" % e)
    else:
        лог("OK", "«кто пишет» файл живёт: data/%s" % ФАЙЛ_КТО)
    лог("  ", "журнал языка: logs/k73_язык.csv — заполнит агент при живом "
              "разговоре; английские пробежки и переформулировки — там")
    for имя in ("core/repeat_guard.py", "web/app.py", "core/agent.py"):
        p = дом / имя
        if p.exists():
            живой, бол = синтаксис_жив(p)
            лог("OK" if живой else "НЕТ",
                "%s — %s" % (имя, "дышит" if живой else бол))
    лог("OK", "стежков ГОЛОС: %s" % данные.get("стежки", 0))
    лог("OK", "музей «до операции»: %s" % музей.корень)
    лог("  ", "возврат руками: скопируй из музея поверх, панель "
              "перезапусти; либо python k73_golos.py --rollback-73")


def фаза_урок(дом, лог, данные):
    лог.раздел("Фаза 8: урок")
    лог("OK", "урок круга %s: числа в ответе — часть смысла: новое число "
              "в той же формуле есть новое действие, не повтор; язык дома "
              "— русский (R16), имена инструментов не переводят; у "
              "каждого голоса есть имя — «кто пишет» доходит до "
              "системного промпта" % КРУГ)
    if not данные.get("тени"):
        лог("  ", "урок-хвост: тень «history» в живых файлах не найдена — "
                  "приди живой стек ошибки, следящий круг увидит орган")
    if данные.get("очередь"):
        лог("  ", "урок-хвост: очередь-след у стража (%s шт.) — читаю как "
                  "примету, не как диагноз" % len(данные["очередь"]))


def фаза_сводка(дом, лог, данные, музей, начало):
    лог.раздел("Фаза 9: сводка")
    сек = int(time.time() - начало)
    лог("OK", "СВОДКА круг %s «ГОЛОС» (%s): стежков %s, время %s сек"
        % (КРУГ, dt.date.today(), данные.get("стежки", 0), сек))
    лог("  ", "музей: %s" % (музей.корень if музей.взято else "—"))
    лог("  ", "взято в музей: %s" % музей.список())
    лог("  ", "дела: страж-числа=%s; почти-эхо=%s; язык+кто-в-агенте=%s; "
              "панель-кто=%s; страница-кто=%s; R16=%s"
        % ("да" if данные.get("страж_зашит") else "нет",
           "да" if данные.get("агент", {}).get("эхо_стежок")
                or данные.get("эхо_нашито") else "—",
           "да" if данные.get("агент", {}).get("стежок") else "нет",
           "да" if данные.get("панель", {}).get("стежок") else "нет",
           "да" if данные.get("страница", {}).get("стежок") else "нет",
           "да" if данные.get("r16") else "нет"))
    лог("  ", "тени «history»: %s; python%%: %s; BOM: %s; очередь-след: %s"
        % (len(данные.get("тени", [])), len(данные.get("проценты", [])),
           len(данные.get("бомбы", [])), len(данные.get("очередь", []))))
    if данные.get("страж_откачен"):
        лог("НЕТ", "страж при прежнем законе — но его тело теперь целиком "
                   "в этом логе; следующий круг режет по нему без "
                   "вслепую")
    elif данные.get("страж_зашит"):
        лог("OK", "страж честен к числам и по-прежнему ловит дубли — "
                  "Марфа свободна писать урок №492, №493 и дальше")
    лог("  ", "проверить руками: выбрать «Алёна» в «Кто пишет» и "
              "написать — Марфа должна обратиться к ней по имени; "
              "английские пробежки — в logs/k73_язык.csv")
    лог("  ", "если что не так: python k73_golos.py --rollback-73 вернёт "
              "всё как было")


# ------------------------------------------------------------------ откат --

def откат_круга(дом, лог):
    корни = sorted((дом / "_музей").glob("k%s_golos_*" % КРУГ))
    if not корни:
        лог("НЕТ", "музея круга 73 не нашла — откатывать нечего")
        return False
    корень = корни[-1]
    вернуто = 0
    for p in sorted(корень.rglob("*")):
        if p.is_file():
            rel = p.relative_to(корень)
            цель = дом / rel
            try:
                цель.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(p), str(цель))
                вернуто += 1
                лог("OK", "вернула: %s" % rel)
            except OSError as e:
                лог("!!", "не смогла вернуть %s: %s" % (rel, e))
    стёрто = 0
    for имя in (ФАЙЛ_КТО, ФАЙЛ_МЕТКА_ПАНЕЛИ):
        p = дом / "data" / имя
        if p.exists():
            try:
                p.unlink()
                стёрто += 1
                лог("OK", "убрала новый файл: data/%s" % имя)
            except OSError:
                pass
    лог("OK", "-- ИТОГ (откат круга 73): возвращено файлов: %s, новых "
              "файлов убрано: %s; музей цел: %s"
        % (вернуто, стёрто, корень))
    return True


# ------------------------------------------------------------------ главная --

def main():
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    сухой = "--сухой" in sys.argv[1:]
    откат = "--rollback-73" in sys.argv[1:]
    дом = найти_дом(argv)
    (дом / "logs").mkdir(parents=True, exist_ok=True)
    лог = Журнал(дом / "logs" / ("k%s_golos_%s.log"
                % (КРУГ, dt.datetime.now().strftime("%Y%m%d_%H%M%S"))))
    начало = time.time()
    лог("", "МАРФА — круг %s «ГОЛОС» (%s)"
        % (КРУГ, dt.datetime.now().strftime("%d.%m.%Y %H:%M")))
    лог("", "ревизия 1: всё обратимое, музей «до операции», "
            "терпение перезапуска %s сек" % ТЕРПЕНИЕ_СЕК)
    лог("", "дела: 1) страж честен к числам; 2) почти-эхо агента (из "
            "музея круга 72); 3) язык дома: R16 + страховка в агенте; "
            "4) «кто пишет»: панель -> системный промпт; 5) BOM и "
            "python%")
    лог("", "дом: %s" % дом)
    лог("", "python: %s" % sys.executable)
    лог("", "лог: %s" % лог.путь)
    лог("", "фазы: база -> разведка -> музей -> операция -> закон-текста "
            "-> шершень -> феникс -> приёмка -> урок -> сводка")
    if откат:
        лог("", "режим: честный откат круга 73 целиком")
        лог.раздел("Откат круга %s «ГОЛОС»" % КРУГ)
        откат_круга(дом, лог)
        return
    if сухой:
        лог("", "режим: сухой — только разведка, правок нет")
    музей = Музей(дом, лог)
    данные = {"стежки": 0}
    if not фаза_база(дом, лог):
        return
    фаза_разведка(дом, лог, данные)
    if сухой:
        фаза_сводка(дом, лог, данные, музей, начало)
        return
    фаза_музей(дом, лог, музей, данные)
    лог.раздел("Фаза 3: операция «ГОЛОС» — страж, агент, панель, "
               "страница, правило")
    стежок_страж(дом, лог, музей, данные, сухой)
    стежок_агент_эхо(дом, лог, музей, данные, сухой)
    стежок_агент_язык(дом, лог, музей, данные, сухой)
    стежок_панель(дом, лог, музей, данные, сухой)
    стежок_страница(дом, лог, музей, данные, сухой)
    стежок_правило(дом, лог, музей, данные, сухой)
    # ---- закон стража
    закон_жив = None
    if данные.get("страж_зашит"):
        закон_жив = фаза_закон_текста(дом, лог)
        if not закон_жив:
            лог.раздел("Фаза 4-откат: закон охрип — страж домой из музея")
            if музей.вернуть(дом / "core" / "repeat_guard.py"):
                лог("OK", "откат: core/repeat_guard.py вернулся до "
                          "операции")
            данные["страж_откачен"] = True
            данные["страж_зашит"] = False
            данные["стежки"] = max(0, данные.get("стежки", 0) - 1)
            лог("НЕТ", "страж при прежнем законе; его тело — в разведке "
                       "целиком, следующий круг режет точно")
    else:
        лог.раздел("Фаза 4: закон-текста")
        лог("  ", "страж не оперирован (ОТКАЗ в фазе 3) — закон не гоняю")
    данные["закон_жив"] = закон_жив
    # ---- шершень
    фаза_шершень(дом, лог, музей, данные, сухой)
    if (данные.get("страж_зашит")
            and данные.get("шершень_стража") is False):
        лог.раздел("Фаза 5-откат: шершень жалит — страж домой из музея")
        if музей.вернуть(дом / "core" / "repeat_guard.py"):
            лог("OK", "откат: core/repeat_guard.py вернулся до операции")
        данные["страж_откачен"] = True
        данные["страж_зашит"] = False
        данные["стежки"] = max(0, данные.get("стежки", 0) - 1)
    # ---- хвосты фаз
    фаза_феникс(дом, лог, сухой)
    фаза_приёмка(дом, лог, данные, музей)
    фаза_урок(дом, лог, данные)
    фаза_сводка(дом, лог, данные, музей, начало)


if __name__ == "__main__":
    main()
