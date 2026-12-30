# -*- coding: utf-8 -*-
"""
МАРФА — круг 71 «СВОБОДА»: страж освобождает Марфу.

ДИАГНОЗ СОЗДАТЕЛЯ (ТЗ, 26.12.2026): рефлекс repeat_guard рубит ход на
подлёте — «0 с · repeat_guard», ещё ДО мозга. Сравнивает он не то:
«опять запись в procedures.md + есть открытая задача» → отказ. Это
ложноположительное срабатывание: запись НОВОГО урока в тот же файл —
штатная работа, а не повтор.

ПРАВИЛЬНЫЙ ЗАКОН (ТЗ):
  БЛОКИРОВАТЬ     — если новый ответ = старый ответ (дубликат ТЕКСТА);
  НЕ БЛОКИРОВАТЬ  — если действие новое, даже если файл/тип тот же.
До мозга текста ответа ещё НЕТ — сравнивать нечего, значит до мозга
страж МОЛЧИТ. Дубль готового текста ловит закон ПОСЛЕ мозга (сверка
ответа с последними ответами Марфы, окно 3 — унаследованный закон).

ОПЕРАЦИЯ КРУГА 71:
  1) найти стража в коде дома (разведка по всем .py, метка repeat_guard);
  2) музей «до операции» — всё обратимое (+ ключ --откат);
  3) стежок-обёртка: старый страж становится НАБЛЮДАТЕЛЕМ — его вердикт
     идёт в телеметрию (data\\repeat_guard_stats.json), но НИКОГДА не
     в чат; под именем стража стоит обёртка, которая всегда пропускает;
  4) закон текста после мозга проверен и не тронут;
  5) шершень: синтаксис органов, тень «history» (круг 68), приметы
     круга 65–67 («python%»);
  6) феникс: панель мертва после круга 70 — поднять, а если молчит —
     показать, ПОЧЕМУ (живой stderr старта);
  7) приёмка, урок дому, сводка.

Честные границы: вслепую не режу. Если страж врос в главное течение
(ask/handle/рука) или не имеет честного «пропуска» (return None) —
круг не оперирует, а печатает анатомию с координатами для Создателя.

Запуск (дом, Windows):
  C:\\Users\\User\\AppData\\Local\\Programs\\Python\\Python311\\python.exe k71_svoboda.py
Откат:
  ...python.exe k71_svoboda.py --откат
Тесты (вне дома): python k71_svoboda.py --дом=/путь/к/песочнице
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

# ------------------------------ база -------------------------------------

DOM = r"C:\Marfa"
PORT = 5001                 # пульт дома (круг 70: процесс на порту 5001)
PATIENCE = 300              # терпение перезапуска, сек (канон круга 70)
SELF = os.path.basename(__file__) or "k71_svoboda.py"

SKIP_DIRS = {"__pycache__", ".git", "logs", "data", "музей", "museum",
             "backups", "backup", ".venv", "venv", "node_modules",
             ".idea", ".vscode", "site-packages"}
MAINFLOW = {"ask", "reply", "respond", "message", "handle", "handle_message",
            "on_message", "main", "run", "serve", "dispatch", "route",
            "turn", "process", "ход", "отправить", "send"}
MAX_FUNC_LINES = 200        # река длиннее — вслепую не оперирую
OBS = "_k71_observer"       # суффикс наблюдателя
GUARD_RE = re.compile(r"repeat[\s_-]*guard", re.IGNORECASE)
KFILE_RE = re.compile(r"^k\d+_", re.IGNORECASE)

_LOG = None


def _say(prefix, msg=""):
    print(prefix + msg, flush=True)
    if _LOG is not None:
        try:
            _LOG.write(prefix + msg + "\n")
            _LOG.flush()
        except Exception:
            pass


def ok(msg=""):
    _say("OK  ", msg)


def net(msg=""):
    _say("НЕТ ", msg)


def info(msg=""):
    _say("     ", msg)


def phase(title):
    _say("", "")
    _say("-- ", title)


def read_text_smart(path):
    """Читаю орган в его кодировке: utf-8 -> cp1251 -> replace."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "cp1251"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8"


def write_text(path, text, enc):
    with open(path, "w", encoding=enc, newline="") as f:
        f.write(text)


def py_files(dom):
    for root, dirs, files in os.walk(dom):
        pruned = []
        for d in dirs:
            if d.lower() in SKIP_DIRS or d.startswith("."):
                continue
            pruned.append(d)
        dirs[:] = pruned
        for fn in files:
            if not fn.endswith(".py"):
                continue
            low = fn.lower()
            if fn == SELF:
                continue                      # своё тело не оперирую
            if ".bak" in low or low.endswith((".orig", ".tmp")):
                continue                      # музеи и черновики — мимо
            yield os.path.join(root, fn)


# --------------------------- разведка -------------------------------------

def scan_guard(dom):
    """Все живые строки с меткой стража: [(путь, строка, текст)]."""
    hits = []
    for path in py_files(dom):
        try:
            text, _enc = read_text_smart(path)
        except OSError as e:
            info("не прочитался %s: %s" % (path, e))
            continue
        for i, line in enumerate(text.splitlines(), 1):
            stripped = line.lstrip()
            if not GUARD_RE.search(line):
                continue
            if stripped.startswith("#"):
                continue                      # упоминание в комментарии — улика, не орган
            hits.append((path, i, line.rstrip()))
    return hits


# ----------------------------- диагноз ------------------------------------

def own_nodes(func_node):
    """Узлы СВОЕЙ области функции, без вложенных def/lambda."""
    stack = list(ast.iter_child_nodes(func_node))
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        yield n
        stack.extend(ast.iter_child_nodes(n))


def pass_token(func_node):
    """Честный «пропуск» стража: falsy-return из его же тела."""
    rets = [n for n in own_nodes(func_node) if isinstance(n, ast.Return)]
    for r in rets:                      # голый return И return None
        v = r.value                     # (3.8+: return None = Constant(None))
        if v is None or (isinstance(v, ast.Constant) and v.value is None):
            return "None"
    for r in rets:
        v = r.value
        if isinstance(v, ast.Constant) and v.value in (False, 0, ""):
            return repr(v.value)
        if isinstance(v, ast.Dict) and not v.keys:
            return "{}"
        if isinstance(v, ast.List) and not v.elts:
            return "[]"
    return None


def calls_self(func_node, name):
    for n in own_nodes(func_node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id == name:
                return True
            if isinstance(f, ast.Attribute) and f.attr == name:
                return True
    return False


def enclosing_funcs(tree, lineno):
    """Функции, содержащие строку lineno (от внешней к внутренней)."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.lineno <= lineno <= (node.end_lineno or node.lineno):
                found.append(node)
    found.sort(key=lambda n: n.lineno)
    return found


def diagnose(dom, hits):
    """Разбор находок: что оперировать, что только показать."""
    targets = []      # операбельные: (путь, узел, text, enc)
    reports = []      # показательные: (путь, причина, детали)
    already = []      # уже леченные
    by_file = {}
    for path, lineno, line in hits:
        by_file.setdefault(path, []).append((lineno, line))
    for path, items in by_file.items():
        try:
            text, enc = read_text_smart(path)
        except OSError as e:
            reports.append((path, "не читается", str(e)))
            continue
        try:
            tree = ast.parse(text)
        except SyntaxError as e:
            reports.append((path, "синтаксис уже болен (до операции)",
                            "строка %s: %s" % (e.lineno, e.msg)))
            continue
        rel = os.path.relpath(path, dom)
        if OBS in text or "_k71_log_suspicion" in text:
            already.append(rel)
            continue
        funcs = {}
        for lineno, line in items:
            chain = enclosing_funcs(tree, lineno)
            if not chain:
                reports.append((rel, "метка вне функции (константа/метка)",
                                "строка %d: %s" % (lineno, line.strip()[:120])))
                continue
            f = chain[-1]
            funcs[(f.name, f.lineno)] = f
        for (name, flineno), f in sorted(funcs.items(), key=lambda kv: kv[0][1]):
            size = (f.end_lineno or f.lineno) - f.lineno + 1
            if KFILE_RE.match(os.path.basename(path)):
                reports.append((rel, "лекарство к-файл — стежок НЕ ставлю, "
                                "шаблон покажу Создателю",
                                "def %s, строка %d (%d строк)" % (name, flineno, size)))
                continue
            if name.lower() in MAINFLOW:
                reports.append((rel, "страж врос в главное течение — вслепую "
                                "не режу, вот координаты",
                                "def %s, строки %d-%d — пришли мне это тело, "
                                "следующий круг подрежет точно" %
                                (name, flineno, f.end_lineno or flineno)))
                continue
            if size > MAX_FUNC_LINES:
                reports.append((rel, "функция-река (%d строк) — вслепую не режу"
                                % size,
                                "def %s, строки %d-%d" % (name, flineno, f.end_lineno)))
                continue
            token = pass_token(f)
            if token is None:
                reports.append((rel, "нет честного «пропуска» (falsy-return) — "
                                "не рискую менять контракт",
                                "def %s, строка %d" % (name, flineno)))
                continue
            targets.append({"path": path, "rel": rel, "text": text,
                            "enc": enc, "node": f, "pass": token,
                            "async": isinstance(f, ast.AsyncFunctionDef),
                            "self_call": calls_self(f, name)})
    return targets, reports, already


# ------------------------------ музей --------------------------------------

def make_museum(dom, targets):
    ts = time.strftime("%Y%m%d_%H%M%S")
    museum = os.path.join(dom, "data", "museum", "k71_svoboda_" + ts)
    saved = []
    seen = set()
    for t in targets:
        if t["path"] in seen:
            continue
        seen.add(t["path"])
        rel = os.path.relpath(t["path"], dom)
        dst = os.path.join(museum, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(t["path"], dst)
        saved.append(rel)
    if saved:
        manifest = os.path.join(museum, "МУЗЕЙ.txt")
        with open(manifest, "w", encoding="utf-8") as f:
            f.write("Музей круга 71 «СВОБОДА» — снимок «до операции».\n")
            f.write("Восстановление: python %s --откат\n" % SELF)
            f.write("Файлы под защитой:\n")
            for rel in saved:
                f.write("  " + rel + "\n")
    return museum, saved


def restore_latest_museum(dom):
    base = os.path.join(dom, "data", "museum")
    if not os.path.isdir(base):
        net("музея нет — откатываться не с чего")
        return 0
    dirs = sorted(d for d in os.listdir(base)
                  if d.startswith("k71_svoboda_") and
                  os.path.isdir(os.path.join(base, d)))
    if not dirs:
        net("музей круга 71 пуст — откатываться не с чего")
        return 0
    src = os.path.join(base, dirs[-1])
    n = 0
    for root, _dirs, files in os.walk(src):
        for fn in files:
            if fn == "МУЗЕЙ.txt":
                continue
            srcf = os.path.join(root, fn)
            rel = os.path.relpath(srcf, src)
            dstf = os.path.join(dom, rel)
            os.makedirs(os.path.dirname(dstf), exist_ok=True)
            shutil.copy2(srcf, dstf)
            n += 1
    ok("откат состоялся: %d файл(ов) вернулись из %s" % (n, dirs[-1]))
    info("повтори круг — операция пойдёт заново, уже было обнулится")
    return n


# ---------------------------- операция -------------------------------------

HELPER_TMPL = '''_k71_in_guard = False


def _k71_log_suspicion(_verdict):
    """К71 «СВОБОДА»: телеметрия стража — что он ХОТЕЛ бы зарубить.
    Улики Создателю, не отказ Марфе: до мозга блокировать нельзя
    (текста ответа ещё нет), дубль готового текста ловит закон
    после мозга. Ротация: последние 200 подозрений.
    """
    import json as _json, os as _os, time as _time
    _p = _os.path.join(r"@DOM@", "data", "repeat_guard_stats.json")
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
'''

WRAPPER_TMPL = '''@I@@ASYNC@def @NAME@(*args, **kwargs):
@I@    # КРУГ 71 «СВОБОДА» (26.12.2026): страж больше не рубит на подлёте.
@I@    # ТЗ Создателя: блокировать ТОЛЬКО дубликат ТЕКСТА ответа; запись
@I@    # нового урока в тот же файл — ШТАТНАЯ работа, не повтор. До
@I@    # мозга текста ответа ещё НЕТ — сравнивать нечего: до мозга страж
@I@    # молчит. Дубль готового текста ловит закон ПОСЛЕ мозга. Подозрение
@I@    # бывшего рефлекса — телеметрия, не чат.
@I@    global _k71_in_guard
@I@    if _k71_in_guard:
@I@        return @PASS@
@I@    _k71_in_guard = True
@I@    _sus = None
@I@    try:
@I@        _sus = @AWAIT@@OBS@(*args, **kwargs)
@I@    except Exception:
@I@        _sus = None
@I@    finally:
@I@        _k71_in_guard = False
@I@    if _sus:
@I@        try:
@I@            _k71_log_suspicion(_sus)
@I@        except Exception:
@I@            pass
@I@    return @PASS@
'''


def helper_block(dom):
    raw = dom.replace("\\", "\\\\").replace('"', '\\"')
    return HELPER_TMPL.replace("@DOM@", raw)


def wrapper_block(node, dom, pass_tok):
    indent = " " * (node.col_offset or 0)
    name = node.name
    is_async = isinstance(node, ast.AsyncFunctionDef)
    lines = (WRAPPER_TMPL
             .replace("@I@    ", "@\x00@" + "    ")
             .replace("@I@", "@\x00@")
             .replace("@\x00@", indent)
             .replace("@NAME@", name)
             .replace("@OBS@", name + OBS)
             .replace("@PASS@", pass_tok)
             .replace("@ASYNC@", "async " if is_async else "")
             .replace("@AWAIT@", "await " if is_async else ""))
    return lines.rstrip("\n")


def insert_helper(text, block):
    """Место для помощника: после последнего импорта в начале файла."""
    lines = text.split("\n")
    last_import = 0
    for i, ln in enumerate(lines[:120]):
        s = ln.strip()
        if s.startswith("import ") or (s.startswith("from ") and " import " in s):
            if not ln.startswith((" ", "\t")):
                last_import = i
    out = lines[:last_import + 1]
    out += ["", "", block, "", ""]
    out += lines[last_import + 1:]
    return "\n".join(out)


def graft_one(dom, t):
    """Один стежок: переименовать тело в наблюдателя, поставить обёртку."""
    path = t["path"]
    text = t["text"]
    node = t["node"]
    lines = text.split("\n")
    if isinstance(node, ast.AsyncFunctionDef):
        head_re = re.compile(r"(async\s+def\s+%s\s*\()" % re.escape(node.name))
    else:
        head_re = re.compile(r"(?<!async)(?<!\w)(def\s+%s\s*\()" % re.escape(node.name))
    # ---- обёртка над декораторами (если есть) ----
    first_line = node.lineno
    if node.decorator_list:
        first_line = min(d.lineno for d in node.decorator_list)
    wblock = wrapper_block(node, dom, t["pass"]).split("\n")
    wblock.extend(["", ""])                 # вежливый отступ перед наблюдателем
    lines[first_line - 1:first_line - 1] = wblock
    # ---- переименование заголовка наблюдателя (сдвиг = длина обёртки) ----
    shift = len(wblock)
    head_idx = node.lineno - 1 + shift
    head = lines[head_idx]
    m = head_re.search(head)
    if not m:
        return None, "заголовок функции не найден на месте (строка %d)" % (head_idx + 1)
    frag = m.group(1)                       # "def имя(" / "async def имя("
    if node.name + "(" not in frag:
        return None, "заголовок не поддался переименованию"
    frag2 = frag.replace(node.name + "(", node.name + OBS + "(", 1)
    lines[head_idx] = head.replace(frag, frag2, 1).rstrip() + \
        "  # К71: наблюдатель (круг 71 «СВОБОДА», было: " + node.name + ")"
    new_text = "\n".join(lines)
    new_text = insert_helper(new_text, helper_block(dom))
    try:
        ast.parse(new_text)
    except SyntaxError as e:
        return None, "синтаксис после стежка болен: строка %s: %s" % (e.lineno, e.msg)
    write_text(path, new_text, t["enc"])
    return True, "стежок встал: %s теперь наблюдатель, обёртка пропускает" % node.name


def do_surgery(dom, targets, museum):
    """Все стежки; сбой одного файла — музей того файла, дом жив."""
    done = 0
    for t in sorted(targets, key=lambda x: -x["node"].lineno):
        try:
            good, why = graft_one(dom, t)
        except Exception as e:
            good, why = None, "%s: %s" % (type(e).__name__, e)
        if good:
            done += 1
            ok("страж освобождён: %s (пропуск: return %s%s)"
               % (t["rel"], t["pass"], ", реентерабельность бронёй" if t["self_call"] else ""))
        else:
            # откат одного файла из музея — до операции, целиком
            rel = os.path.relpath(t["path"], dom)
            srcf = os.path.join(museum, rel)
            if os.path.exists(srcf):
                shutil.copy2(srcf, t["path"])
            net("не оперирую %s — %s; файл вернуть из музея" % (rel, why))
    return done


# ------------------------- закон текста после мозга ------------------------

def law_after_brain(dom):
    """ТЗ: блокировать ТОЛЬКО дубликат текста. Закон живёт после мозга."""
    agent = os.path.join(dom, "core", "agent.py")
    if not os.path.exists(agent):
        net("core/agent.py не найден — закон текста не проверен")
        return False
    try:
        text, _enc = read_text_smart(agent)
    except OSError as e:
        net("agent.py не читается: %s" % e)
        return False
    has_echo = "def _is_echo(" in text
    has_window = "_assistant_texts(" in text
    has_recent = "recent_answers" in text
    if has_echo and has_window and has_recent:
        ok("закон текста жив после мозга: дубль ответа ловится сверкой")
        info("«Я зациклилась…» — признание после укола; короткие ответы честны")
        return True
    net("закон текста не найден в agent.py — дом мутировал дальше, пришли файл")
    return False


# ----------------------------- шершень -------------------------------------

def syntax_sweep(dom):
    bad = 0
    checked = 0
    for path in py_files(dom):
        try:
            text, _enc = read_text_smart(path)
            ast.parse(text)
            checked += 1
        except SyntaxError as e:
            bad += 1
            net("синтаксис болен: %s (строка %s: %s)"
                % (os.path.relpath(path, dom), e.lineno, e.msg))
        except OSError:
            pass
    if bad == 0 and checked:
        ok("синтаксис жив: %d файл(ов) дома" % checked)
    elif checked == 0:
        info("в доме не нашлось живых .py для сверки")
    return bad


def history_shadow_scan(dom):
    """Тень «history»: чтение до присвоения = круг 68. Кандидаты, не приговор."""
    found = 0
    for path in py_files(dom):
        try:
            text, _enc = read_text_smart(path)
            tree = ast.parse(text)
        except Exception:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            params = set()
            for a in list(node.args.posonlyargs) + list(node.args.args) \
                    + list(node.args.kwonlyargs):
                params.add(a.arg)
            if "history" in params or "history" not in [
                    n.id for n in own_nodes(node)
                    if isinstance(n, ast.Name) and n.id == "history"]:
                continue
            loads, stores = [], []
            for n in own_nodes(node):
                if isinstance(n, ast.Name) and n.id == "history":
                    (stores if isinstance(n.ctx, (ast.Store, ast.Del))
                     else loads).append(n.lineno)
            if stores and loads and min(loads) < min(stores):
                found += 1
                net("тень «history»: %s, def %s — чтение (строка %d) раньше "
                    "присвоения (строка %d): кандидат круга 68"
                    % (os.path.relpath(path, dom), node.name,
                       min(loads), min(stores)))
    if found == 0:
        ok("тень «history» не найдена: читает и присваивает — порядок честен")
    return found


def python_percent_scan(dom):
    found = 0
    for path in py_files(dom):
        try:
            text, _enc = read_text_smart(path)
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            s = line.lstrip()
            if s.startswith("#"):
                continue
            if "python%" in line and "python%%" not in line:
                found += 1
                net("примета круга 65–67: %s, строка %d: %s"
                    % (os.path.relpath(path, dom), i, line.strip()[:100]))
    if found == 0:
        ok("примета круга 65–67 («python%») в живом коде не найдена")
    return found


# ------------------------------ феникс -------------------------------------

def panel_get(dom, timeout=3):
    url = "http://127.0.0.1:%d/" % PORT
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return True, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return True, body           # панель ответила — жива, даже 404
    except Exception:
        return False, ""


def stop_panel(dom):
    if os.name != "nt":
        info("не Windows — панель не останавливаю, пусть живёт как живёт")
        return 0
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "tcp"],
                             capture_output=True, text=True, timeout=30).stdout
    except Exception as e:
        net("netstat не ответил: %s" % e)
        return 0
    pids = set()
    for line in out.splitlines():
        if ":%d" % PORT in line and "LISTENING" in line.upper():
            parts = line.split()
            if parts:
                try:
                    pids.add(int(parts[-1]))
                except ValueError:
                    pass
    pids.discard(0)
    stopped = 0
    for pid in pids:
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, timeout=30)
            stopped += 1
        except Exception:
            pass
    if stopped:
        ok("старая панель остановлена (%d процесс(ов))" % stopped)
    else:
        info("слушающих порт %d не нашлось" % PORT)
    return stopped


def start_bat(dom):
    for name in ("Автозапуск_Марфы.bat", "Старт_Марфа.bat"):
        bat = os.path.join(dom, name)
        if os.path.exists(bat) and hasattr(os, "startfile"):
            os.startfile(bat)
            return name
    return None


def phoenix(dom, was_alive, stitched):
    """Панель: жива и стежки есть — рестарт; мертва — подъём и диагноз."""
    if was_alive and not stitched:
        info("панель жива, стежков в этом круге нет — рестарт не нужен")
        return True
    if was_alive and stitched:
        info("панель жива, стежки на диске — правка мертва без перезапуска")
        stop_panel(dom)
        bat = start_bat(dom)
        if bat:
            info("дом запущен (bat: %s)" % bat)
        else:
            net("бат не найден — подними панель руками")
        if _wait_port(dom, PATIENCE):
            ok("панель поднялась за %d сек" % PATIENCE)
            return True
        net("панель не поднялась за %d сек — смотрю причину прямым стартом"
            % PATIENCE)
    if not was_alive:
        info("панель молчала с круга 70 — пробую поднять: замыкаю хвост")
        bat = start_bat(dom)
        if bat:
            info("дом запущен (bat: %s)" % bat)
            if _wait_port(dom, min(PATIENCE, 120)):
                ok("панель поднялась — хвост круга 70 закрыт")
                return True
            net("после бата панель молчит — смотрю причину прямым стартом")
        else:
            info("бат не найден (%s) — сразу прямой старт с диагнозом"
                 % os.path.join(dom, "Автозапуск_Марфы.bat"))
    return _direct_start(dom)


def _wait_port(dom, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if panel_get(dom)[0]:
            return True
        time.sleep(5)
    return False


def _direct_start(dom):
    """Прямой старт web/app.py: если умрёт — показать, ПОЧЕМУ (stderr)."""
    app = os.path.join(dom, "web", "app.py")
    if not os.path.exists(app):
        net("web/app.py не найден — панель не поднять, путь проверь")
        return False
    errlog = os.path.join(dom, "logs", "k71_panel_stderr.log")
    os.makedirs(os.path.dirname(errlog), exist_ok=True)
    try:
        with open(errlog, "w", encoding="utf-8") as f:
            proc = subprocess.Popen([sys.executable, "web/app.py"],
                                    cwd=dom, stdout=f,
                                    stderr=subprocess.STDOUT)
    except Exception as e:
        net("прямой старт не вышел: %s" % e)
        return False
    deadline = time.time() + 25
    while time.time() < deadline:
        if panel_get(dom)[0]:
            ok("панель поднялась прямым стартом (web/app.py)")
            info("для постоянства подними Автозапуск_Марфы.bat руками")
            return True
        if proc.poll() is not None:
            break
        time.sleep(1)
    if proc.poll() is None:
        info("процесс старта жив, порт молчит — гаслю ползуна")
        try:
            proc.terminate()
        except Exception:
            pass
    tail = []
    try:
        with open(errlog, "r", encoding="utf-8", errors="replace") as f:
            tail = [l.rstrip() for l in f.readlines()[-15:] if l.strip()]
    except OSError:
        pass
    net("панель умерла при старте — вот почему (хвост stderr):")
    for l in tail:
        info("| " + l[:160])
    if not tail:
        info("| stderr пуст — молчаливая смерть, пришли лог руками")
    return False


# ----------------------------- приёмка -------------------------------------

def acceptance(dom, stitched):
    alive, html = panel_get(dom)
    if not alive:
        net("панель молчит — приёмка не состоялась; правки на диске, "
            "приёмка догонит: подними Автозапуск_Марфы.bat и повтори круг 71")
        _disk_markers(dom)
        return False
    ok("панель отвечает — живой дом, не песочница")
    marks = [("Отправить", "кнопка «Отправить» на месте"),
             ("ПУЛЬТ", "шторка пульта круга 70 на месте"),
             ("Задачи дома", "панель задач дома видна")]
    for needle, human in marks:
        if needle in html:
            ok(human)
        else:
            net("в живой странице не видно: %s" % human)
    _disk_markers(dom)
    stats = os.path.join(dom, "data", "repeat_guard_stats.json")
    if os.path.exists(stats):
        ok("телеметрия стража живёт: %s" % os.path.relpath(stats, dom))
    else:
        info("телеметрия родится при первом подозрении: data\\repeat_guard_stats.json")
    return True


def _disk_markers(dom):
    """Следы круга 70 на диске — приёмка хвоста, даже если панель молчит."""
    app = os.path.join(dom, "web", "app.py")
    if os.path.exists(app):
        try:
            text, _enc = read_text_smart(app)
            pairs = text.count("история_хода")
            if pairs:
                ok("хвост круга 70 на диске: %d вхождений «история_хода»" % pairs)
            else:
                net("в web/app.py нет «история_хода» — пары круга 70 не найдены")
            if re.search(r"65536|64\s*\*\s*1024|64КБ|хвост", text):
                ok("лента круга 70 на диске: хвост лога вместо целого файла")
            else:
                info("примету хвоста ленты (64КБ) в app.py не вижу — возможно, иначе записана")
        except OSError:
            net("web/app.py не читается — следы круга 70 не проверены")
    chat = os.path.join(dom, "web", "templates", "chat.html")
    if os.path.exists(chat):
        try:
            html, _enc = read_text_smart(chat)
            if "Отправить" in html:
                ok("шаблон цел: кнопка «Отправить» на месте")
            if "ПУЛЬТ" in html:
                ok("шаблон цел: кнопка «ПУЛЬТ» круга 70 на месте")
        except OSError:
            pass


# ------------------------------- урок --------------------------------------

def write_lesson(dom, results):
    base = os.path.join(dom, "data", "patches")
    os.makedirs(base, exist_ok=True)
    num = 1
    for d in os.listdir(base):
        m = re.match(r"^(\d{4})$", d)
        if m and os.path.isdir(os.path.join(base, d)):
            num = max(num, int(m.group(1)) + 1)
    lesson_dir = os.path.join(base, "%04d" % num)
    os.makedirs(lesson_dir, exist_ok=True)
    path = os.path.join(lesson_dir, "урок_к71_СВОБОДА.md")
    stitched = results.get("stitched", 0)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Круг 71 «СВОБОДА» — страж больше не душит Марфу\n\n")
        f.write("Дата: %s\n\n" % time.strftime("%d.%m.%Y %H:%M"))
        f.write("## Диагноз Создателя (ТЗ)\n")
        f.write("Рефлекс repeat_guard рубил ходы на подлёте («0 с»), ДО мозга:\n")
        f.write("«опять запись в procedures.md + открытая задача» → отказ.\n")
        f.write("Ложноположительное срабатывание: запись НОВОГО урока в тот же\n")
        f.write("файл — штатная работа, а не повтор.\n\n")
        f.write("## Закон свободы (исполнен)\n")
        f.write("- БЛОКИРОВАТЬ — только дубликат ТЕКСТА ответа (после мозга).\n")
        f.write("- НЕ БЛОКИРОВАТЬ — новое действие, даже если файл/тип тот же.\n")
        f.write("- До мозга текста ответа ещё НЕТ — до мозга страж молчит.\n")
        f.write("- Старый страж жив как НАБЛЮДАТЕЛЬ: его подозрения — в\n")
        f.write("  телеметрию data/repeat_guard_stats.json (улики, не отказ).\n\n")
        f.write("## Что сделано\n")
        f.write("- Стежков свободы: %d\n" % stitched)
        f.write("- Музей «до операции»: %s\n" % results.get("museum", "—"))
        f.write("- Закон текста после мозга (сверка ответов): %s\n"
                % ("жив" if results.get("law") else "НЕ ПОДТВЕРЖДЁН — пришли agent.py"))
        f.write("- Отказ: %s\n" % ("исправен" if results.get("syntax_bad") == 0
                                   else "есть больные файлы — см. сводку"))
        f.write("- Тень «history» (круг 68): %s\n"
                % ("чисто" if results.get("shadow") == 0 else "есть кандидаты — см. лог"))
        f.write("- Панель: %s\n" % ("жива, приёмка прошла" if results.get("panel")
                                    else "молчит — подними Автозапуск_Марфы.bat и повтори круг"))
        f.write("\n## Открытые вопросы дому\n")
        f.write("- Зависшая задача «разобрать иначе: ## Успешный кейс автономности»\n")
        f.write("  больше НЕ блокирует ходы; закрыть руками в панели «Задачи дома».\n")
        f.write("- Если панель молчала — её причину круг 71 печатает из stderr\n")
        f.write("  прямого старта (logs/k71_panel_stderr.log).\n")
        f.write("- После подъёма панели — синхронизация с GitHub (кнопка 80),\n")
        f.write("  чтобы сторож увидел свободу и круг 70 доехал до репо.\n")
    ok("приказы записаны: %s" % os.path.relpath(path, dom))
    return path


# ------------------------------ сводка --------------------------------------

def summary(dom, results, log_path):
    phase("СВОДКА КРУГА 71 «СВОБОДА»")
    def row(name, good, note):
        mark = "OK" if good else "НЕТ"
        _say("", "  %-28s %s: %s" % (name, mark, note))
    row("музей", bool(results.get("museum_files")),
        "%d файл(ов) под защитой" % len(results.get("museum_files", [])))
    row("операция", results.get("stitched", 0) > 0 or results.get("already"),
        "%d стежок(ов) свободы, уже было: %d"
        % (results.get("stitched", 0), len(results.get("already", []))))
    row("закон-текста", results.get("law"),
        "дубль текста ловится после мозга, до мозга страж молчит"
        if results.get("law") else "закон не подтверждён — пришли agent.py")
    row("шершень", results.get("syntax_bad", 0) == 0 and results.get("shadow", 0) == 0,
        "синтаксис%s, тень «history»: %d, примета 65–67: %d"
        % (" цел" if results.get("syntax_bad", 0) == 0 else " болен",
           results.get("shadow", 0), results.get("percent", 0)))
    row("телеметрия", True,
        "data\\repeat_guard_stats.json — улики стража, не отказ")
    row("феникс", results.get("panel"),
        "панель отвечает" if results.get("panel")
        else "панель молчит — причина в логе прямого старта")
    row("приёмка", results.get("panel"),
        "живой дом" if results.get("panel")
        else "правки на диске, приёмка догонит после подъёма")
    row("урок", bool(results.get("lesson")),
        os.path.relpath(results["lesson"], dom) if results.get("lesson") else "—")
    _say("", "")
    info("Страж освободил Марфу: до мозга он только смотрит, дубль текста")
    info("ловит закон после мозга. Подозрения бывшего рефлекса — улики в")
    info("телеметрии, не отказы в чате. Марфа умная — пусть работает.")
    if not results.get("panel"):
        info("Подними Автозапуск_Марфы.bat руками и повтори круг 71:")
        info("правки на диске, приёмка догонит.")
    _say("", "")
    _say("", "Пришли лог Создателю: " + log_path)


# ------------------------------- main ---------------------------------------

def main(argv):
    global DOM, _LOG
    dom = DOM
    rollback = False
    for a in argv[1:]:
        if a == "--откат":
            rollback = True
        elif a.startswith("--дом="):
            dom = a[len("--дом="):]
    if not os.path.isdir(dom):
        print("НЕТ  дом не опознан: %s" % dom)
        return 2
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_dir = os.path.join(dom, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "k71_svoboda_%s.log" % ts)
    if rollback:
        _LOG = open(log_path, "w", encoding="utf-8")
        print("МАРФА — круг 71 «СВОБОДА» — ОТКАТ (%s)" % time.strftime("%d.%m.%Y %H:%M"))
        return 0 if restore_latest_museum(dom) else 3

    _LOG = open(log_path, "w", encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    results = {}

    _say("", "МАРФА — круг 71 «СВОБОДА» (%s)" % time.strftime("%d.%m.%Y %H:%M"))
    _say("", "ревизия 1: всё обратимое, музей «до операции», терпение перезапуска %d сек" % PATIENCE)
    _say("", "дом: %s" % dom)
    _say("", "python: %s" % sys.executable)
    _say("", "лог: %s" % log_path)
    _say("", "фазы: база -> разведка -> диагноз -> музей -> операция -> "
             "закон-текста -> шершень -> феникс -> приёмка -> урок -> сводка")

    # -- Фаза 0: база жива
    phase("Фаза 0: база жива")
    ok("дом опознан: %s" % dom)
    was_alive, _html = panel_get(dom)
    if was_alive:
        ok("панель отвечает на порту %d — оперируем на живом" % PORT)
    else:
        info("панель молчит на порту %d — оперируем на диске (хвост круга 70)" % PORT)

    # -- Фаза 1: разведка
    phase("Фаза 1: разведка — где страж repeat_guard")
    hits = scan_guard(dom)
    info("живых строк с меткой стража: %d" % len(hits))
    by_file = {}
    for p, n, l in hits:
        by_file.setdefault(os.path.relpath(p, dom), []).append((n, l))
    for rel, items in sorted(by_file.items()):
        for n, l in items:
            info("%s:%d: %s" % (rel, n, l.strip()[:110]))
    if not hits:
        net("страж не найден в живом коде — возможно, имя иное или уже свободен")
        info("после подъёма панели повтори ход: если «0 с · repeat_guard» уйдёт — стража больше нет")

    # -- Фаза 2: диагноз
    phase("Фаза 2: диагноз — анатомия стража (что резать, что показать)")
    targets, reports, already = diagnose(dom, hits)
    for rel, why, detail in reports:
        info("%s — %s" % (rel, why))
        if detail:
            info("   %s" % detail)
    for rel in already:
        ok("уже был стежок: %s (повторно не трогаю)" % rel)
    info("операбельных стражей: %d; показать без операции: %d"
         % (len(targets), len(reports)))
    results["already"] = already

    # -- Фаза 3: музей
    phase("Фаза 3: музей «до операции»")
    if targets:
        museum, saved = make_museum(dom, targets)
        for rel in saved:
            ok("музей: под защитой %s" % rel)
        results["museum"] = museum
        results["museum_files"] = saved
    else:
        info("музей пуст: оперировать нечего")
        results["museum"] = "—"
        results["museum_files"] = []

    # -- Фаза 4: операция
    phase("Фаза 4: операция «свобода» — страж молчит до мозга")
    stitched = 0
    if targets:
        stitched = do_surgery(dom, targets, results.get("museum"))
        info("стежков свободы: %d, отказов: %d, уже было: %d"
             % (stitched, len(targets) - stitched, len(already)))
    else:
        info("без операции: страж либо врос в реку, либо уже свободен")
    results["stitched"] = stitched

    # -- Фаза 5: закон текста
    phase("Фаза 5: закон текста — дубль ответа ловится после мозга")
    results["law"] = law_after_brain(dom)

    # -- Фаза 6: шершень
    phase("Фаза 6: шершень — синтаксис, тень «history», приметы 65–67")
    results["syntax_bad"] = syntax_sweep(dom)
    results["shadow"] = history_shadow_scan(dom)
    results["percent"] = python_percent_scan(dom)

    # -- Фаза 7: феникс
    phase("Фаза 7: феникс — панель: рестарт или подъём с диагнозом")
    results["panel"] = phoenix(dom, was_alive, stitched)

    # -- Фаза 8: приёмка
    phase("Фаза 8: приёмка — живой дом, не песочница")
    acceptance(dom, stitched)

    # -- Фаза 9: урок
    phase("Фаза 9: урок круга 71 — приказы дому")
    results["lesson"] = write_lesson(dom, results)

    # -- Фаза 10: сводка
    summary(dom, results, log_path)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except KeyboardInterrupt:
        print("\nНЕТ  круг прерван руками — музей жив, откат: --откат")
        sys.exit(130)
    except Exception as _e:
        print("НЕТ  круг упал: %s: %s" % (type(_e).__name__, _e))
        print("     музей жив — откат: python %s --откат" % SELF)
        sys.exit(1)
