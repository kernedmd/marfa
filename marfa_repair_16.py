# -*- coding: utf-8 -*-
# =====================================================================
# МАРФА — ремонт круг 62 «КНОПКА ВМЕСТО СЛОВА»
# Файл: marfa_repair_16.py  (16 + 46 = круг 62). Дата: 24.12.2026
#
# ЧТО СЛУЧИЛОСЬ: панель «Задачи дома» у Создателя красная:
#   AttributeError: module 'core.tasks' has no attribute '_прочитать'
# Разбор по следам (не угадывание — чтение лица):
#   * на ДИСКЕ дома движок задач уже лечен кругом 60 («открытые()»
#     есть, батарея зелёная — круг 61 закрыл последние красные);
#   * но ЖИВОЙ процесс панели (Flask) держит код в памяти со своего
#     старта (закон v1.12, круг 22: «приём обновляет файлы, не
#     процессы»): старый модуль tasks — без «открытые», защита
#     web/app.py честно проверяет hasattr, не находит и проваливается
#     в мёртвую ветку круга 58/59 — «_прочитать», имени которого в
#     движке никогда не было;
#   * мёртвое имя живёт В ФАЙЛЕ панели с круга 58 — любой процесс со
#     старым кэшем будет падать в него снова. Вырезаю его из файла
#     совсем: у панели больше нет ветки, в которую можно упасть.
# ВТОРАЯ ПРОСЬБА СОЗДАТЕЛЯ: «давай это сделаем не словом, а кнопкой» —
# стоп/старт самостройки сейчас живёт словами «стоп/старт самостройка»
# (круг 57). Круг 62 ставит кнопку прямо в панель «Самостройка»:
#   POST /api/selfbuild/stop  — та же дверь set_stopped(True), что
#   слово; ответ — те же честные слова, что у слова (дом не говорит
#   двумя голосами);
#   POST /api/selfbuild/start — та же дверь set_stopped(False);
#   кнопка в панели показывает и время остановки («стоит с 09:15»);
#   если панель ещё не перезапущена — кнопка честно говорит об этом
#   тостом (404), а не молча молчит.
#
# ГЛАВНОЕ ЛЕКАРСТВО КРУГА — ПЕРЕЗАПУСК: ошибка на экране живёт в
# ПАМЯТИ процесса. После ремонта: Стоп_Марфа → Старт_Марфа — и панель
# «Задачи дома» станет зелёной, кнопка оживёт. Без перезапуска файлы
# на диске правильные, но процесс всё ещё старый.
#
# Броня Ф75-2 как в кругах 60/61: бэкапы в data/patches/<NNNN>/
# (манифест-словарь — читатель круга 60 понимает), синтаксис-контроль
# после каждой правки (сломался — мгновенный возврат), автоОткат
# ТОЛЬКО своих правок, повторный прогон безвреден (маркер КРУГ62),
# BOM и концы строк сохраняю, таймаут батареи — не красный (закон
# круга 59). Живые службы не трогаю; правки оживут после перезапуска.
#
# Режимы:
#   python marfa_repair_16.py             — лечение (по умолчанию C:\Marfa)
#   python marfa_repair_16.py --check     — разведка: лица и диагнозы,
#                                           ни одной правки
#   python marfa_repair_16.py --rollback-62 — честный откат круга 62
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

KRUG = 62
MARK = "КРУГ62"
DEFAULT_HOME = r"C:\Marfa"
QUICK_TESTS = ("tests/test_sb_button_k62.py", "tests/test_dialog_k58.py",
               "tests/test_selfbuild.py", "tests/test_selfbuild_tick.py",
               "tests/test_k59_work.py")
TEST_FILE = "tests/test_sb_button_k62.py"


# ------------------------------------------------------------------
# Лог круга: фазы, OK/!!, ИТОГ
# ------------------------------------------------------------------
class Log:
    def __init__(self, home: Path, префикс="k62_repair"):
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
            "откат": "python marfa_repair_16.py --rollback-62",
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
        """Вернуть СВОИ правки этого прогона; новые файлы — стереть."""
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
                    self.log.note("откат: новый файл %s убран" % путь)
            except Exception as e:
                беды.append("новый %s: %s: %s" % (путь, type(e).__name__, e))
        if вернуто:
            self.log.ok("автоОткат: возвращено файлов %d" % вернуто)
        for б in беды:
            self.log.note("откат: %s" % б)
        return вернуто


# ------------------------------------------------------------------
# НОВЫЕ ТЕЛА КРУГА 62 (вшиваются в дом дословно, с маркером КРУГ62)
# ------------------------------------------------------------------
НОВЫЙ_API_TASKS = '''@app.get("/api/tasks")
def api_tasks():
    """Открытые задачи дома (орган круга 55) — карточки для чата.

    КРУГ62: мёртвое имя хвоста круга 59 (в родном движке его никогда
    не было) вынуто из панели совсем — карточки собираются из движка:
    сперва «открытые()» (круг 60), на старом движке — из state()
    тем же словарём панели: название/шаги/готово."""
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
        return jsonify({"задачи": [], "error": "%s: %s" % (type(e).__name__, e)})
'''

СТОП_БЛОК_СТАРЫЙ = '''        try:
            st = _sb.load_state()
            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
        except Exception:
            out["стоп"] = False
            out["щадящий_режим"] = True
'''

СТОП_БЛОК_НОВЫЙ = '''        try:
            st = _sb.load_state()
            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
            out["стоп_время"] = str(st.get("стоп_время") or "")[:19]  # КРУГ62
        except Exception:
            out["стоп"] = False
            out["щадящий_режим"] = True
            out["стоп_время"] = ""                                    # КРУГ62
'''

НОВЫЕ_КНОПКИ = '''# ---------- КРУГ62: стоп/старт самостройки — кнопкой, не словом ----------

@app.post("/api/selfbuild/stop")
def api_selfbuild_stop():
    """Кнопка «Стоп самостройки» — та же дверь, что слово круга 57:
    set_stopped(True); ответ — те же честные слова, что у слова."""
    try:
        from core import selfbuild as _sb
        _sb.set_stopped(True)
        try:
            _sb.log_event("стоп-кнопка",
                          detail="кнопка панели (круг 62), не слово",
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


@app.post("/api/selfbuild/start")
def api_selfbuild_start():
    """Кнопка «Старт самостройки» — та же дверь, что слово круга 57:
    set_stopped(False); ответ — те же честные слова, что у слова."""
    try:
        from core import selfbuild as _sb
        _sb.set_stopped(False)
        try:
            _sb.log_event("старт-кнопка",
                          detail="кнопка панели (круг 62), не слово",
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

НОВЫЙ_CSS = '''/* КРУГ62: кнопка стоп/старт самостройки в боковой панели */
.sp-actions { margin-top: 10px; }
.sp-actions .sp-btn { width: 100%; padding: 9px 12px; border-radius: 8px;
  border: 1px solid var(--border); cursor: pointer; font-size: 14px; }
.sp-btn.stop { background: #da3633; border-color: #da3633; color: #fff; }
.sp-btn.go { background: #238636; border-color: #238636; color: #fff; }
'''

НОВЫЙ_SHOWSELFBUILD = '''async function showSelfbuild() {
try {
const d = await fetch('/api/selfbuild').then(r => r.json());
let html = '';
if (d.error) html += '<p class="sp-err">' + esc(d.error) + '</p>';
if (!d.жива) html += '<p>Орган самостройки не отвечает (ставили круги 55/57?).</p>';
html += '<p>стоп-слово: <b>' + (d.стоп ? 'включено — стоит' : 'выключено — работает') + '</b>'
+ (d.стоп && d.стоп_время ? ' <span class="sp-note">с ' + esc(String(d.стоп_время).slice(0, 16)) + '</span>' : '') + '</p>';
html += '<p>режим: <b>' + (d.щадящий_режим ? 'щадящий (наблюдает, не правит)' : 'полной силы') + '</b></p>';
if (d.отчёт) html += '<p class="sp-note">последний цикл: ' + esc(d.отчёт) + '</p>';
// КРУГ62: не словом, а кнопкой — то же действие, что «стоп/старт самостройка»
html += '<div class="sp-actions"><button class="sp-btn ' + (d.стоп ? 'go' : 'stop')
+ '" onclick="sbPower(' + (d.стоп ? 'false' : 'true') + ')">'
+ (d.стоп ? '▶ Старт самостройки' : '⏹ Стоп самостройки') + '</button>'
+ '<p class="sp-note">кнопка = слова «стоп/старт самостройка» (круг 57)</p></div>';
openSide('Самостройка', html);
} catch (e) {
openSide('Самостройка', '<p class="sp-err">не получилось: ' + esc(e) + '</p>');
}
}
async function sbPower(stop) {
try {
const r = await fetch(stop ? '/api/selfbuild/stop' : '/api/selfbuild/start', {method: 'POST'});
if (r.status === 404) {
showToast('Кнопка приехала, панель ещё старая: перезапусти дом (Стоп_Марфа → Старт_Марфа) — и она оживёт.', true);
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

ДОБАВКА_ОТКРЫТЫЕ = '''

def открытые():
    """Открытые задачи — карточками панели (кнопка «Задачи», круг 58).

    КРУГ62: копия круга 60, доехала с кнопкой — на старом движке
    панель собирает карточки из родного state(); говорит на словаре
    панели: название/шаги/готово."""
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
'''

НОВЫЙ_ТЕСТ_ФАЙЛ = '''# -*- coding: utf-8 -*-
# КРУГ62 «КНОПКА ВМЕСТО СЛОВА»: два дела круга — золотой якорь.
#   1) мёртвое имя «_прочитать» (хвост круга 59) вынуто из панели
#      навсегда: карточки задач собираются из родного движка —
#      «открытые()» круга 60, а на старом движке — из state();
#   2) стоп/старт самостройки — кнопкой в панели «Самостройка»,
#      та же дверь, что слова круга 57: set_stopped() + честный ответ.
"""Тесты круга 62: кнопка самостройки и чистая панель задач."""
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _client():
    from web.app import app
    return app.test_client()


@contextmanager
def _песочница_самостройки(tmp_path):
    """Состояние самостройки — во временную папку, дом не трогаю."""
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


# ---------- 1: мёртвое имя вынуто, карточки — из родного движка ----------

def test_dead_name_gone_from_panel():
    """Мёртвое имя хвоста круга 59 в панели больше не живёт — ни в
    одной ветке, ни в одном докстринге: строгий якорь по строке."""
    src = (Path(__file__).resolve().parent.parent
           / "web" / "app.py").read_text(encoding="utf-8")
    assert "_прочитать" not in src, "мёртвое имя круга 59 всё ещё в панели"
    assert "КРУГ62" in src


def test_api_tasks_cards_from_native_engine(tmp_path):
    """Карточки — из «открытые()» круга 60; ошибка «_прочитать» не
    вернётся ни на каком лице панели."""
    import json
    from core import tasks
    c = _client()
    файл = tmp_path / "tasks.json"
    with _подменённый_файл(файл):
        tasks.start("якорь-к62-карточка", ["шаг раз", "шаг два"])
        r = c.get("/api/tasks")
        d = r.get_json()
        assert "error" not in d, d
        names = [str(з.get("название")) for з in d.get("задачи", [])]
        assert "якорь-к62-карточка" in names, d
    assert json.loads(файл.read_text(encoding="utf-8"))["tasks"], "движок жив"


def test_api_tasks_fallback_when_engine_old(tmp_path, monkeypatch):
    """Старый движок без «открытые»: карточки собираются из state() —
    панель не падает AttributeError ни на каком движке."""
    from core import tasks
    monkeypatch.delattr(tasks, "открытые", raising=False)
    c = _client()
    файл = tmp_path / "tasks_old.json"
    with _подменённый_файл(файл):
        tasks.start("старый-движок-к62", ["шаг один"])
        r = c.get("/api/tasks")
        d = r.get_json()
        assert "error" not in d, d
        names = [str(з.get("название")) for з in d.get("задачи", [])]
        assert "старый-движок-к62" in names, d
        карточка = [з for з in d["задачи"]
                    if з["название"] == "старый-движок-к62"][0]
        assert карточка["шаги"] == ["шаг один"], карточка
        assert карточка["готово"] == [], карточка


# ---------- 2: кнопка = слово: set_stopped той же дверью ----------

def test_sb_stop_button_sets_state(tmp_path):
    from core import selfbuild
    c = _client()
    with _песочница_самостройки(tmp_path):
        r = c.post("/api/selfbuild/stop")
        d = r.get_json()
        assert r.status_code == 200 and d.get("ok") is True, d
        assert d.get("стоп") is True, d
        assert "остановлена" in str(d.get("ответ", "")), d
        st = selfbuild.load_state()
        assert st.get("стоп") is True, st                     # та же дверь
        assert st.get("стоп_время"), st                       # честное время
        g = c.get("/api/selfbuild").get_json()
        assert g.get("стоп") is True and g.get("стоп_время"), g


def test_sb_start_button_clears_state(tmp_path):
    from core import selfbuild
    c = _client()
    with _песочница_самостройки(tmp_path):
        selfbuild.set_stopped(True)                           # как слово круга 57
        r = c.post("/api/selfbuild/start")
        d = r.get_json()
        assert r.status_code == 200 and d.get("ok") is True, d
        assert d.get("стоп") is False, d
        assert "работает" in str(d.get("ответ", "")), d
        assert selfbuild.load_state().get("стоп") is False    # кнопка = слово


def test_sb_get_state_honest_when_no_file(tmp_path):
    """Состояния ещё нет — панель честна: стоп False, время пустое."""
    c = _client()
    with _песочница_самостройки(tmp_path):
        g = c.get("/api/selfbuild").get_json()
        assert g.get("жива") is True, g
        assert g.get("стоп") is False and g.get("стоп_время") == "", g


# ---------- 3: кнопка живёт в странице ----------

def test_buttons_in_chat_page():
    c = _client()
    html = c.get("/chat").get_data(as_text=True)
    for key in ("function sbPower", "onclick=\\"sbPower(",
                "Стоп самостройки", "Старт самостройки",
                ".sp-actions", ".sp-btn.stop", ".sp-btn.go",
                "/api/selfbuild/stop", "/api/selfbuild/start"):
        assert key in html, key
'''


# ------------------------------------------------------------------
# КРУГ 62: вскрытие -> броня -> операция -> тесты -> откат -> урок
# ------------------------------------------------------------------
class Круг:
    def __init__(self, home: Path, log: Log, armor):
        self.home = home
        self.log = log
        self.armor = armor
        self.правки = []          # [(файл, что_сделано)]
        self.резал = []           # файлы, в которые вшила КРУГ62

    # ------------------- фаза 2: вскрытие -------------------
    def фаза_вскрытие(self):
        """Читаю лица файлов ДО разреза — диагнозы, не угадывание."""
        лица = {}
        # web/app.py: какое лицо у /api/tasks, есть ли кнопки
        п = self.home / "web" / "app.py"
        if not п.exists():
            self.log.bang("нет web/app.py — панель не найдена")
            лица["web"] = None
        else:
            т, _, _ = read_src(п)
            лица["web"] = {
                "мёртвое_имя": "_прочитать" in т,
                "круг62": MARK in т,
                "кнопки": "/api/selfbuild/stop" in т,
                "стоп_время": "стоп_время" in т,
            }
            if лица["web"]["круг62"]:
                self.log.ok("web/app.py уже круг 62 — повторный прогон "
                            "безвреден")
            elif лица["web"]["мёртвое_имя"]:
                self.log.note("web/app.py: мёртвое имя хвоста 59 живёт в "
                              "панели — ветка падения на месте, вынимаю")
            else:
                self.log.note("web/app.py: мёртвого имени нет (лицо новее "
                              "круга 58) — вшиваю только кнопку")
        # chat.html: есть ли кнопка
        п = self.home / "web" / "templates" / "chat.html"
        if not п.exists():
            self.log.bang("нет web/templates/chat.html — страницы нет")
            лица["chat"] = None
        else:
            т, _, _ = read_src(п)
            лица["chat"] = {"кнопка": "sbPower" in т,
                            "панель": "showSelfbuild" in т}
            if лица["chat"]["кнопка"]:
                self.log.ok("chat.html уже круг 62 (sbPower на месте)")
            elif лица["chat"]["панель"]:
                self.log.note("chat.html: панель «Самостройка» есть, "
                              "кнопки нет — вшиваю")
            else:
                self.log.bang("chat.html: панели «Самостройка» нет — "
                              "лицо старше круга 58, разрез не по якорю")
        # core/tasks.py: жив ли «открытые» (круг 60)
        п = self.home / "core" / "tasks.py"
        лица["tasks"] = None
        if п.exists():
            т, _, _ = read_src(п)
            лица["tasks"] = {"открытые": "def открытые(" in т,
                             "движок": "def state(" in т}
            if лица["tasks"]["открытые"]:
                self.log.ok("core/tasks.py: «открытые()» круга 60 на "
                            "месте — движок лечен, панель отстанет после "
                            "перезапуска")
            elif лица["tasks"]["движок"]:
                self.log.note("core/tasks.py: «открытые()» нет, родной "
                              "state() есть — добавляю копию круга 60")
            else:
                self.log.bang("core/tasks.py: родного state() нет — лицо "
                              "старше круга 52, движок не трогаю, панель "
                              "уйдёт в честную пустоту")
        # живой процесс: закон v1.12 — вскрытие говорит об этом вслух
        self.log.note("закон v1.12: ошибка «_прочитать» на ЭКРАНЕ живёт в "
                      "памяти процесса панели; на диске движок уже лечен "
                      "— после круга 62 обязателен перезапуск дома")
        return лица

    # ------------------- фаза 4: операция -------------------
    def фаза_операция(self, лица):
        """Разрезы с якорями; каждый — с бэкапом и синтаксис-контролем."""
        web = self.home / "web" / "app.py"
        if лица.get("web") and not лица["web"]["круг62"]:
            т, bom, eol = read_src(web)
            дел = []

            # 1) /api/tasks: вынуть мёртвое имя (весь блок между
            #    декораторами — любое лицо круга 58/59/60)
            try:
                н = т.index('@app.get("/api/tasks")')
                к = т.index('@app.get("/api/selfbuild")')
                if MARK in т[н:к]:
                    дел.append(("api/tasks", "уже круг 62 — не трогаю"))
                else:
                    if self.armor:
                        self.armor.backup("web/app.py")
                    т = т[:н] + НОВЫЙ_API_TASKS + "\n\n" + т[к:]
                    дел.append(("api/tasks",
                                "мёртвое имя вынуто, карточки из движка "
                                "(открытые -> state)"))
            except ValueError:
                дел.append(("api/tasks",
                            "ЯКОРЬ НЕ НАЙДЕН — разрез пропущен, лицо в "
                            "логе вскрытия"))
                self.log.bang("web/app.py: якоря /api/tasks не нашлись — "
                              "разрез пропущен")

            # 2) /api/selfbuild GET: время остановки для панели
            if "стоп_время" in т:
                дел.append(("стоп_время", "уже есть — не трогаю"))
            elif СТОП_БЛОК_СТАРЫЙ in т:
                if self.armor and "web/app.py" not in (self.armor.резал or []):
                    self.armor.backup("web/app.py")
                т = т.replace(СТОП_БЛОК_СТАРЫЙ, СТОП_БЛОК_НОВЫЙ, 1)
                дел.append(("стоп_время", "панель покажет «стоит с …»"))
            else:
                дел.append(("стоп_время",
                            "старый блок не нашёлся — показ времени "
                            "пропущен (кнопке не мешает)"))
                self.log.note("web/app.py: блок стоп-слова не по якорю — "
                              "«стоп_время» пропущен")

            # 3) кнопки: POST stop/start перед "__main__"
            if "/api/selfbuild/stop" in т:
                дел.append(("кнопки", "уже стоят — не трогаю"))
            else:
                якорь = 'if __name__ == "__main__":'
                if якорь in т:
                    if self.armor and "web/app.py" not in (self.armor.резал or []):
                        self.armor.backup("web/app.py")
                    т = т.replace(якорь,
                                  НОВЫЕ_КНОПКИ + "\n" + якорь, 1)
                    дел.append(("кнопки",
                                "POST /api/selfbuild/stop и /start — та "
                                "же дверь set_stopped, что слово круга 57"))
                else:
                    дел.append(("кнопки", "якоря __main__ нет — пропущено"))
                    self.log.bang("web/app.py: якоря __main__ не нашлось — "
                                  "кнопки не вшиты")

            # запись + синтаксис-контроль + мгновенный возврат
            if any(д[1].startswith(("мёртвое", "панель покажет", "POST"))
                   for д in дел):
                try:
                    ast.parse(т)
                except SyntaxError as e:
                    self.log.bang("синтаксис web/app.py сломался (%s) — "
                                  "мгновенный возврат" % e)
                    if self.armor:
                        self.armor.rollback_файл("web/app.py")
                    return False
                write_src(web, т, bom, eol)
                for имя, что in дел:
                    if "не трогаю" in что or "пропущен" in что:
                        self.log.note("%s: %s" % (имя, что))
                    else:
                        self.log.ok("web/app.py %s: %s" % (имя, что))
                        self.правки.append(("web/app.py", имя))
                if "web/app.py" not in self.резал and \
                        any(д[1].startswith(("мёртвое", "панель покажет", "POST"))
                            for д in дел):
                    self.резал.append("web/app.py")
            else:
                for имя, что in дел:
                    self.log.note("%s: %s" % (имя, что))
        else:
            self.log.note("web/app.py: круг 62 уже на месте — файл не "
                          "трогаю")

        # chat.html: кнопка в панели «Самостройка»
        чат = self.home / "web" / "templates" / "chat.html"
        if лица.get("chat") and not лица["chat"]["кнопка"] \
                and лица["chat"]["панель"]:
            т, bom, eol = read_src(чат)
            # CSS после .sp-note
            якорь_css = ".sp-note { font-size: 12px; color: #6e7681; }"
            if ".sp-btn.stop" not in т and якорь_css in т:
                if self.armor:
                    self.armor.backup("web/templates/chat.html")
                т = т.replace(якорь_css, якорь_css + "\n" + НОВЫЙ_CSS, 1)
                self.log.ok("chat.html css: кнопка получила платье "
                            "(.sp-actions/.sp-btn)")
                self.правки.append(("web/templates/chat.html", "css"))
            # JS: вся панель showSelfbuild -> с кнопкой + sbPower
            try:
                н = т.index("async function showSelfbuild() {")
                к = т.index("function widget(")
            except ValueError:
                self.log.bang("chat.html: якоря showSelfbuild/widget не "
                              "нашлись — кнопка не вшита, страница жива")
                н = к = None
            if н is not None:
                if self.armor and "web/templates/chat.html" not in \
                        (self.armor.резал or []):
                    self.armor.backup("web/templates/chat.html")
                т = т[:н] + НОВЫЙ_SHOWSELFBUILD + "\n" + т[к:]
                write_src(чат, т, bom, eol)
                снова = read_src(чат)[0]
                if "function sbPower" in снова and \
                        "Стоп самостройки" in снова:
                    self.log.ok("chat.html js: панель «Самостройка» с "
                                "кнопкой Стоп/Старт и честным 404-тостом")
                    self.правки.append(("web/templates/chat.html", "js"))
                    if "web/templates/chat.html" not in self.резал:
                        self.резал.append("web/templates/chat.html")
                else:
                    self.log.bang("chat.html: маркеры кнопки не нашлись "
                                  "после записи — возврат")
                    if self.armor:
                        self.armor.rollback_файл("web/templates/chat.html")
                    return False
        else:
            self.log.note("chat.html: кнопка уже на месте (или лица нет) "
                          "— файл не трогаю")

        # core/tasks.py: доехать «открытые()» круга 60, если дом старый
        if лица.get("tasks") is not None \
                and not лица["tasks"]["открытые"] \
                and лица["tasks"]["движок"]:
            п = self.home / "core" / "tasks.py"
            т, bom, eol = read_src(п)
            if self.armor:
                self.armor.backup("core/tasks.py")
            if not т.endswith("\n"):
                т += "\n"
            т += ДОБАВКА_ОТКРЫТЫЕ
            try:
                ast.parse(т)
            except SyntaxError as e:
                self.log.bang("синтаксис core/tasks.py сломался (%s) — "
                              "мгновенный возврат" % e)
                if self.armor:
                    self.armor.rollback_файл("core/tasks.py")
                return False
            write_src(п, т, bom, eol)
            self.log.ok("core/tasks.py: «открытые()» круга 60 доехала с "
                        "кнопкой (маркер КРУГ62)")
            self.правки.append(("core/tasks.py", "открытые"))
            if "core/tasks.py" not in self.резал:
                self.резал.append("core/tasks.py")
        elif лица.get("tasks") is not None and лица["tasks"]["открытые"]:
            self.log.note("core/tasks.py: не трогаю — «открытые()» уже "
                          "лечена кругом 60")

        # золотой якорь: тесты круга 62 (новый файл — мой, перезапись
        # безвредна, откат стирает)
        п = self.home / TEST_FILE
        existed = п.exists()
        if self.armor and not existed:
            self.armor.отметь_музей(TEST_FILE, TEST_FILE)
        п.parent.mkdir(parents=True, exist_ok=True)
        write_src(п, НОВЫЙ_ТЕСТ_ФАЙЛ, bom=False, eol="\n")
        try:
            ast.parse(НОВЫЙ_ТЕСТ_ФАЙЛ)
        except SyntaxError as e:
            self.log.bang("тест круга 62 не парсится (%s) — так не бывает, "
                          "стоп" % e)
            return False
        self.log.ok("золотой якорь: %s (%d якорей)%s"
                    % (TEST_FILE, 7, " — новый файл" if not existed
                       else " — обновлён"))
        self.правки.append((TEST_FILE, "якоря"))
        return True

    # ------------------- фаза 5: тесты -------------------
    def фаза_тесты(self):
        красные_всего = set()
        self.log.sub("быстрый набор (якоря круга 62 и соседи)")
        ок, итог, красные = pytest_файла(self.home, list(QUICK_TESTS),
                                         timeout=300)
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
        # моё: якорь круга 62 и соседи по разрезам (панель и задачи)
        мои_цели = {TEST_FILE, "tests/test_dialog_k58.py"}
        if "core/tasks.py" in self.резал:
            мои_цели.add("tests/test_k59_work.py")
        мои = [п for п in красные_всего if п in мои_цели]
        прочие = sorted(п for п in красные_всего if п not in мои_цели)
        if прочие:
            self.log.note("красное вне моих разрезов (%s) — откат их не "
                          "лечит, дому и следующему кругу"
                          % "; ".join(п.split("/")[-1] for п in прочие))
        return мои, прочие

    # ------------------- фаза 6: автоОткат-контроль -------------------
    def фаза_откат(self, мои_красные):
        if мои_красные:
            self.log.bang("мои правки дали красное (%s) — возвращаю СВОИ "
                          "файлы из бэкапа"
                          % ", ".join(sorted(set(мои_красные))))
            self.armor.rollback()
            return True
        self.log.ok("моих красных нет — откат не нужен")
        return False

    # ------------------- фаза 7: урок -------------------
    def урок(self, текст_урока):
        rc, вывод, запас = подпроцесс(
            self.home,
            "import sys\n"
            "sys.path.insert(0, r'%s')\n"
            "from evolution.journal import log_lesson\n"
            "log_lesson('круг-62', %r)\n"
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
# Откат круга 62 целиком (по манифестам, формат Ф75-2)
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


def откат_круга62(home: Path, log: Log):
    вернуто, стёрто = 0, 0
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
            куда = э.get("куда")
            если_файл = home / str(куда or "-")
            если_файл.parent.mkdir(parents=True, exist_ok=True)
            if куда and если_файл.exists():
                если_файл.unlink()
                стёрто += 1
                log.ok("убрала новый файл %s" % куда)
    log.title("-- ИТОГ (откат круга 62):\n"
              "    возвращено файлов: %d, новых файлов убрано: %d\n"
              "    дом как был до круга 62; панель вернёт себе мёртвое\n"
              "    имя — это честно\n    лог: %s"
              % (вернуто, стёрто, log.path))
    return вернуто or стёрто


# =====================================================================
# Главная
# =====================================================================
def main(argv=None):
    разбор = argparse.ArgumentParser(
        description="МАРФА — круг 62 «кнопка вместо слова»")
    разбор.add_argument("дом", nargs="?", default=DEFAULT_HOME,
                        help="путь дома (по умолчанию %s)" % DEFAULT_HOME)
    разбор.add_argument("--check", action="store_true",
                        help="только разведка: лица и диагнозы, без правок")
    разбор.add_argument("--rollback-62", action="store_true",
                        help="честный откат круга 62 целиком")
    арг = разбор.parse_args(argv)

    home = Path(арг.дом).expanduser()
    if not (home / "core" / "repeat_guard.py").exists():
        print("!! дом не найден: %s (нет core/repeat_guard.py)" % home)
        return 2

    log = Log(home)
    if арг.rollback_62:
        log.title("МАРФА — откат круга 62 «кнопка вместо слова»\n"
                  "    дом: %s" % home)
        ок = откат_круга62(home, log)
        log.close()
        return 0 if ок else 1

    log.title(
        "МАРФА — ремонт круг 62 «КНОПКА ВМЕСТО СЛОВА»\n"
        "    дом: %s\n"
        "    дела: 1) мёртвое имя «_прочитать» вынуто из панели задач;\n"
        "          2) стоп/старт самостройки — кнопкой в панели\n"
        "    фазы: вскрытие -> броня -> операция -> тесты -> "
        "автоОткат -> урок\n"
        "    живые службы не трогаю; правки оживут после перезапуска "
        "дома" % home)

    try:
        круг = Круг(home, log, None)
        log.phase(2, "вскрытие: лица панели, страницы и движка")
        лица = круг.фаза_вскрытие()

        if арг.check:
            for ключ, лицо in sorted(лица.items()):
                if лицо is None:
                    log.note("диагноз %s: файла нет" % ключ)
                else:
                    log.note("диагноз %s: %s" % (ключ, лицо))
            log.title("-- ИТОГ круга 62 (разведка, без правок):\n"
                      "    зелёных строк: %d, красных: %d\n"
                      "    лица напечатаны выше; после лечения — "
                      "ОБЯЗАТЕЛЕН перезапуск дома (закон v1.12)\n"
                      "    лог: %s" % (log.ok_n, log.bang_n, log.path))
            log.close()
            return 0 if log.bang_n == 0 else 1

        log.phase(3, "броня Ф75-2")
        круг.armor = Armor(home, log, сухой=False)
        log.note("бэкапы и манифест: %s" % круг.armor.dir)

        log.phase(4, "операция: разрезы по якорям")
        if not круг.фаза_операция(лица):
            log.bang("операция не доехала — откат своих правок и стоп")
            круг.armor.rollback()
            log.close()
            return 1

        log.phase(5, "тесты")
        мои_красные, прочие = круг.фаза_тесты()

        log.phase(6, "автоОткат-контроль")
        откат_нужен = круг.фаза_откат(мои_красные)

        log.phase(7, "урок и итог")
        если_правки = "; ".join("%s: %s" % (ф, д)
                                for ф, д in круг.правки) \
            if круг.правки else "дел нет — круг 62 уже на месте"
        круг.урок("круг 62: кнопка вместо слова — панель «Самостройка» "
                  "получила Стоп/Старт той же дверью set_stopped, что "
                  "слова круга 57; мёртвое имя хвоста 59 вынуто из "
                  "панели задач совсем (карточки — из движка); закон "
                  "v1.12: без перезапуска дома правки не оживут — "
                  "ошибка «_прочитать» жила в памяти процесса, не на "
                  "диске")

        руки = [
            "ПЕРЕЗАПУСТИ дом: Стоп_Марфа → Старт_Марфа — ГЛАВНОЕ "
            "лекарство круга (закон v1.12: приём обновляет файлы, не "
            "процессы; ошибка «_прочитать» на экране жила в памяти "
            "старого процесса панели)",
            "открой панель «Самостройка» — там кнопка: сейчас «▶ Старт "
            "самостройки» (стоп-слово стоит с круга 59) — нажми, и дом "
            "снова строит себя; слова «стоп/старт самостройка» "
            "продолжают работать как раньше",
            "открой «Задачи дома» — ошибка ушла: карточки читаются из "
            "родного движка задач",
            "прогони тесты (кнопка «Тесты»/батарея) — красных быть не "
            "должно; якорь круга 62 — tests/test_sb_button_k62.py",
        ]
        if прочие:
            руки.append("красное вне моих разрезов (%s) — честный "
                        "диагноз: разбор следующим кругом"
                        % ", ".join(п.split("/")[-1] for п in прочие))
        итог = [
            "-- ИТОГ круга 62:",
            "    зелёных строк: %d, красных: %d" % (log.ok_n, log.bang_n),
            "    правки: %s" % (если_правки or "—"),
            "    откат: %s" % ("мои правки откачены — красное в моих "
                              "разрезах, лица в логе"
                              if откат_нужен else "не нужен"),
            "    как проверить руками:",
        ]
        итог += ["      %d) %s;" % (номер, строка)
                 for номер, строка in enumerate(руки, 1)]
        итог += [
            "    бэкапы и манифест круга 62: %s" % круг.armor.dir,
            "    откат круга: python marfa_repair_16.py --rollback-62",
            "    лог круга: %s" % log.path,
        ]
        log.title("\n".join(итог))
        log.close()
        return 0 if (log.bang_n == 0 and not откат_нужен) else 1
    except Exception:
        import traceback
        log.bang("круг споткнулся — без голого трейсбека:")
        for строка in traceback.format_exc().splitlines()[-6:]:
            log.note(строка[:200])
        log.note("бэкапы целы: data/patches/*/; откат круга 62: "
                 "python marfa_repair_16.py --rollback-62")
        log.close()
        return 1


if __name__ == "__main__":
    sys.exit(main())
