# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 58 «ЖИВОЙ ДИАЛОГ: НОМЕРА, ОТВЕТ-НА, ПРОГРЕСС ЗАДАЧ»
(24.12.2026, marfa_repair_12.py)

Что делает (ТЗ «Живой диалог, задачи и ответы» — делания, что были
запланированы раньше; указ Создателя: «все остальные проблемы — за
один круг»). Пять малых разрезов по четырём файлам + два новых органа:

  1. core/dialog.py :: DialogStore.append — сквозной номер хода
     («номер» в каждом ходе сессии). Вставка перед turns.append(turn)
     по ast: точка вычисляется на месте, имена turns/turn — родные.
     Старые ходы без номера читаются как раньше, номера начинаются
     с max(существующих)+1 — история не ломается.
  2. web/app.py — «Ответить» (ТЗ: ответ-на):
       api_chat и api_chat/stream читают reply_to (или «ответ_на»)
       из запроса, проверяют, что номер существует в сессии (чужой
       номер — тихо None, калитка не врёт), и передают его агенту:
       Agent().handle(brain_text, reply_to=rt, history=...).
       Мозгу — цитата: «[ОТВЕТ-НА №N: <до 200 знаков>]» перед текстом
       (в диспетчере reply_to висел без смысла — теперь доедет и до
       мозга); в историю — чистый текст, без цитаты.
       _complete_turn хранит родителя в meta user-хода и возвращает
       «номер_вопроса»/«номер_ответа»/«родитель» — на этом стоит чат.
       /api/dialog отдаёт номер/родитель/тип/задача каждого хода.
  3. web/app.py — два новых маршрута (только добавление, ничего не
     ломаю): /api/tasks — открытые задачи дома (орган круга 55) для
     карточек; /api/selfbuild — состояние самостройки (режим,
     стоп-слово, последний отчёт) — «расписание» в панели.
  4. core/dialog_bridge.py — НОВЫЙ орган: мост «задачи -> живой
     диалог». Ход задачи (начало/шаг/финиш) ложится в свежайшую
     сессию записью meta.тип="прогресс" — Создатель видит в чате,
     что дом строит. Нет сессий — тихо мимо; сбой моста НИКОГДА не
     рвёт задачу.
  5. core/tasks.py :: start/step_done/finish — вживить вызов моста
     перед честным return (по ast: точка вставки — конкретный return
     успешного пути, имена параметров читаю из живого файла).
  6. web/templates/chat.html — живой чат (10 швов, дословные якоря):
     номер у каждого сообщения, кнопка «Ответить» (плашка «ответ на
     №N» над вводом, reply_to едет в оба канала — и стрим, и классика),
     стрелка «↩ №N» у ответов-на, прогресс-карточки (⟳ строки задач),
     кнопки «Задачи» и «Самостройка» (панель-карточки справа).
     Экспорт уже был («📜 Архив» Ctrl+E + «сохрани наш разговор») —
     не дублирую.

  Броня Ф75 как в круге 57: бэкапы в data/patches/0002/, манифест,
  автоОткат всего круга, если батарея покраснела; повторный прогон
  безвреден (каждый шов закрыт своим отпечатком); BOM и концы строк
  сохраняю; живые службы не трогаю — правки оживут после перезапуска.

Фазы:
  1. база жива            — импорт dialog/progress/tasks/web.app
  2. предоперационный     — якоря (ast + дословные строки из живого
                            кода), отпечатки; всё зелёное -> РАЗРЕШЕНА
  3. броня                — бэкапы оперируемых файлов, манифест
  4. операция            — швы с синтаксис-контролем, файл целиком
  5. контракт + тесты     — разрезы на местах (ast), новые тесты
                            test_dialog_k58.py + батарея всего дома
  6. автоОткат (Ф75)      — батарея красная -> возврат из бэкапа
  7. урок + ИТОГ

Запуск:
  python marfa_repair_12.py               (дом C:\\Marfa)
  python marfa_repair_12.py D:\\TestDom   (репетиция на копии дома)

Выход: rc=0 — всё зелёное, rc=1 — красное (смотри ИТОГ и лог).
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOUSE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(r"C:\Marfa")
KRUG = "58"
DATA_PATCHES = "data/patches/0002"

GREEN = 0
RED = 0
_LOG = None
EDITED_NOW = []      # что реально правила в этом прогоне (для автоОтката)
CREATED_NOW = []     # новые файлы этого прогона (для автоОтката)
BACKUPS = {}         # rel -> путь бэкапа (фаза 3, один на файл)
ROLLED_BACK = False


# ---------------- консоль и лог ----------------

def open_log():
    global _LOG
    d = HOUSE / "logs"
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("k" + KRUG + "_repair_" + time.strftime("%Y%m%d_%H%M%S") + ".log")
    _LOG = open(p, "w", encoding="utf-8")
    return p


def say(s=""):
    print(s)
    if _LOG is not None:
        _LOG.write(s + "\n")
        _LOG.flush()


def ok(t):
    global GREEN
    GREEN += 1
    say("OK  " + t)


def bad(t):
    global RED
    RED += 1
    say("!!  " + t)


def info(t):
    say("--  " + t)


ALREADY = 0


def ok_already(t):
    """«Уже стоит» — счётчик идемпотентности отдельной строкой."""
    global ALREADY
    ALREADY += 1
    ok(t)


def log_body(title, body_lines):
    """Тело органа — целиком в лог, одной строкой в консоль (медкарта)."""
    say("--  " + title + " (" + str(len(body_lines)) + " строк — полностью в логе)")
    if _LOG is not None:
        _LOG.write("----- " + title + " -----\n")
        for _i, _l in enumerate(body_lines, 1):
            _LOG.write("%d: %s\n" % (_i, _l))
        _LOG.flush()


# ---------------- чтение и запись файлов дома ----------------

def read_src(rel, strict=True):
    """Читает файл дома: BOM и концы строк помнит, ничего не портит."""
    p = HOUSE / rel
    if not p.exists():
        return None
    raw = p.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text = raw.decode("utf-8-sig", errors="strict" if strict else "replace")
    except UnicodeDecodeError as e:
        return {"error": "не читается как utf-8: " + str(e)}
    crlf = "\r\n" in text
    norm = text.replace("\r\n", "\n")
    return {"bom": bom, "crlf": crlf, "norm": norm, "lines": norm.split("\n")}


def write_src(rel, lines, bom, crlf):
    eol = "\r\n" if crlf else "\n"
    data = eol.join(lines)
    raw = data.encode("utf-8-sig" if bom else "utf-8")
    (HOUSE / rel).write_bytes(raw)


def syntax_ok(norm):
    try:
        ast.parse(norm)
        return True, ""
    except SyntaxError as e:
        return False, str(e)


def find_defs(tree, name):
    """Все функции/методы с таким именем (def и async def)."""
    return [n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name == name]


def fn_range(tree, name):
    """0-based (начало, конец) строк первой функции с этим именем."""
    for n in find_defs(tree, name):
        return n.lineno - 1, n.end_lineno
    return None


def find_lines(lines, block_lines, lo=0, hi=None):
    """Точное вхождение блока строк (окно [lo, hi) — для функций)."""
    hi = len(lines) if hi is None else hi
    n = len(block_lines)
    for i in range(lo, hi - n + 1):
        if lines[i:i + n] == block_lines:
            return i
    return -1


def gate_near(lines, idx, fp, before=2, after=12):
    """Отпечаток уже стоит рядом с местом шва? (идемпотентность)"""
    if idx < 0 or not fp:
        return False
    lo = max(0, idx - before)
    hi = min(len(lines), idx + after)
    zone = "\n".join(lines[lo:hi])
    return fp in zone


# ---------------- разрез 1: номера в DialogStore.append ----------------

DIALOG_FILE = "core/dialog.py"
DIALOG_FP = 'turn["номер"]'

DIALOG_NUM_BLOCK = '''            # КРУГ 58 (ТЗ «Живой диалог»): сквозной номер хода — опора «Ответить»
            try:
                _k58_n = [t.get("номер") for t in turns if isinstance(t, dict)]
                _k58_n = [n for n in _k58_n if isinstance(n, (int, float))]
                turn["номер"] = int(max(_k58_n) + 1) if _k58_n else 1
            except Exception:
                pass'''


def plan_dialog_num(src):
    """Разрез 1: где turns.append(turn) внутри DialogStore.append — туда номер."""
    tree = ast.parse(src["norm"])
    nodes = [n for n in find_defs(tree, "append")
             if n.end_lineno is not None]
    for node in nodes:
        inside = None
        for sub in ast.walk(node):
            if (isinstance(sub, ast.Call)
                    and isinstance(sub.func, ast.Attribute)
                    and sub.func.attr == "append"
                    and isinstance(sub.func.value, ast.Name)
                    and sub.func.value.id == "turns"
                    and len(sub.args) == 1
                    and isinstance(sub.args[0], ast.Name)
                    and sub.args[0].id == "turn"):
                inside = sub
                break
        if inside is None:
            continue
        lo = node.lineno - 1
        if gate_near(src["lines"], inside.lineno - 1, DIALOG_FP,
                     before=8, after=2):
            ok_already("номера ходов уже вживлены в DialogStore.append — не вставляю дважды")
            return "already"
        log_body(DIALOG_FILE + " :: DialogStore.append (до операции, медкарта)",
                 src["lines"][lo:node.end_lineno])
        ok("якорь: DialogStore.append, перед turns.append(turn) (строка "
           + str(inside.lineno) + ", ast-точка)")
        return {"rel": DIALOG_FILE, "kind": "dialog_num", "src": src,
                "idx": inside.lineno - 1,
                "indent": " " * (len(src["lines"][inside.lineno - 1])
                                 - len(src["lines"][inside.lineno - 1].lstrip())),
                "block": [l[12:] for l in DIALOG_NUM_BLOCK.split("\n")]}
    bad(DIALOG_FILE + " :: turns.append(turn) внутри append не найден — "
        "номера не вживляю, дом не трогаю")
    return None


# ---------------- разрез 2-3: панель web/app.py ----------------

APP_FILE = "web/app.py"

RT_READ_BLOCK = '''    # КРУГ 58 (ТЗ «Живой диалог»): «Ответить» — на какой номер отвечает Создатель
    rt = data.get("reply_to", data.get("ответ_на"))
    try:
        rt = int(rt) if rt is not None and str(rt).strip() != "" else None
    except (TypeError, ValueError):
        rt = None
    if rt is not None:
        try:
            if not any(isinstance(t, dict) and t.get("номер") == rt
                       for t in DIALOGS.turns(session)):
                rt = None
        except Exception:
            rt = None'''


def handle_block(base_ind, with_try):
    """Замена вызова агента: цитата-ответ-на + reply_to доезжает до агента.

    with_try=True  — якорь «try:» + строка вызова (api_chat);
    with_try=False — якорь только строка вызова, она уже внутри чужого try
    (worker стрима). Отступы беру из якоря, не предполагаю.
    """
    if with_try:
        t_ind = base_ind
        b_ind = base_ind + "    "
    else:
        t_ind = None
        b_ind = base_ind
    d_ind = b_ind + "    "
    L = []
    if t_ind is not None:
        L.append(t_ind + "try:")
    L += [
        b_ind + "# КРУГ 58 (ТЗ «Живой диалог»): мозг видит нить — цитата родителя",
        b_ind + "# перед текстом; в историю ляжет чистый текст, родитель — в meta",
        b_ind + "brain_text = text or \"(файл без текста)\"",
        b_ind + "if rt is not None:",
        d_ind + "try:",
        d_ind + "    _parent = next((t for t in DIALOGS.turns(session)",
        d_ind + "                    if isinstance(t, dict) and t.get(\"номер\") == rt), None)",
        d_ind + "    if _parent is not None:",
        d_ind + "        brain_text = \"[ОТВЕТ-НА №%d: %s]\\n%s\" % (",
        d_ind + "            rt, str(_parent.get(\"text\", \"\"))[:200], brain_text)",
        d_ind + "except Exception:",
        d_ind + "    pass",
        b_ind + "reply = Agent().handle(brain_text, reply_to=rt, history=history)",
    ]
    return L


ROUTES_BLOCK = '''

# ---------- КРУГ 58 (ТЗ «Живой диалог»): карточки задач и самостройки ----------

@app.get("/api/tasks")
def api_tasks():
    """Открытые задачи дома (орган круга 55) — карточки для чата."""
    try:
        from core import tasks as _tasks
        if hasattr(_tasks, "открытые"):
            данные = _tasks.открытые()
        else:
            данные = _tasks._прочитать().get("задачи", [])
        return jsonify({"задачи": данные})
    except Exception as e:
        return jsonify({"задачи": [], "error": "%s: %s" % (type(e).__name__, e)})


@app.get("/api/selfbuild")
def api_selfbuild():
    """Состояние самостройки: жива ли, режим, стоп-слово, последний цикл."""
    out = {"жива": False}
    try:
        from core import selfbuild as _sb
        out["жива"] = True
        try:
            st = _sb.load_state()
            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
        except Exception:
            out["стоп"] = False
            out["щадящий_режим"] = True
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

ANCHOR_CHAT_PAGE = '''@app.get("/chat")
def chat_page():
    chat_path = Path(__file__).parent / "templates" / "chat.html"
    return chat_path.read_text(encoding="utf-8")'''

APP_PATCHES = [
    # (kind, fn|None, anchor, block, fp, note)
    ("replace", None,
     ['def _complete_turn(session: str, text: str, reply, secs: float) -> dict:'],
     ['def _complete_turn(session: str, text: str, reply, secs: float,'
      ' reply_to=None) -> dict:'],
     "reply_to=None) -> dict:",
     "подпись _complete_turn: +reply_to"),
    ("replace", "_complete_turn",
     ['    DIALOGS.append(session, "user", text)',
      '    DIALOGS.append(session, "assistant", reply.text, meta=meta)'],
     ['    # КРУГ 58 (ТЗ «Живой диалог»): родитель хода + номера — «Ответить»',
      '    u_meta = {"родитель": int(reply_to)} if reply_to is not None else None',
      '    u_turn = DIALOGS.append(session, "user", text, meta=u_meta)',
      '    a_turn = DIALOGS.append(session, "assistant", reply.text, meta=meta)'],
     "u_turn = DIALOGS.append",
     "ходы с родителем и номерами"),
    ("replace", "_complete_turn",
     ['    return {"reply": reply.text, "html": to_safe_html(reply.text),',
      '            "session": session, "secs": secs,',
      '            "source": reply.source, "tok": tok, "ptok": ptok,',
      '            "source_label": progress.source_label(reply.source)}'],
     ['    return {"reply": reply.text, "html": to_safe_html(reply.text),',
      '            "session": session, "secs": secs,',
      '            "source": reply.source, "tok": tok, "ptok": ptok,',
      '            "source_label": progress.source_label(reply.source),',
      '            "номер_вопроса": u_turn.get("номер") if isinstance(u_turn, dict) else None,',
      '            "номер_ответа": a_turn.get("номер") if isinstance(a_turn, dict) else None,',
      '            "родитель": reply_to}'],
     '"номер_вопроса"',
     "ответ панели несёт номера хода"),
    ("insert_after", "api_chat",
     ['    file_info = _handle_file(data, session)'],
     RT_READ_BLOCK.split("\n"),
     'rt = data.get("reply_to"',
     "api_chat: читаю ответ-на"),
    ("insert_after", "api_chat_stream",
     ['    file_info = _handle_file(data, session)'],
     RT_READ_BLOCK.split("\n"),
     'rt = data.get("reply_to"',
     "api_chat_stream: читаю ответ-на"),
    ("replace", "api_chat",
     ['    try:',
      '        reply = Agent().handle(text or "(файл без текста)", history=history)'],
     None,   # блок строится на месте (отступ 8)
     "brain_text",
     "api_chat: цитата + reply_to агенту"),
    ("replace", "api_chat",
     ['    return jsonify(_complete_turn(session, text, reply, secs))'],
     ['    return jsonify(_complete_turn(session, text, reply, secs, reply_to=rt))'],
     "reply_to=rt)",
     "api_chat: _complete_turn с родителем"),
    ("replace", "api_chat_stream",
     ['            reply = Agent().handle(text or "(файл без текста)", history=history)'],
     None,   # блок строится на месте (отступ 12)
     "brain_text",
     "api_chat_stream: цитата + reply_to агенту"),
    ("replace", "api_chat_stream",
     ['            _listener("final", _complete_turn(session, text, reply, secs))'],
     ['            _listener("final", _complete_turn(session, text, reply, secs, reply_to=rt))'],
     "reply_to=rt)",
     "api_chat_stream: _complete_turn с родителем"),
    ("replace", "api_dialog",
     ['        out.append({"role": t["role"], "text": t["text"],',
      '                    "html": to_safe_html(t["text"]) if t["role"] == "assistant" else "",',
      '                    "secs": meta.get("secs"),',
      '                    "tok": int(tok) if isinstance(tok, (int, float)) else None,',
      '                    "ptok": int(ptok) if isinstance(ptok, (int, float)) else None,',
      '                    "src_label": progress.source_label(str(meta.get("src", "")))',
      '                    if meta.get("secs") is not None else ""})'],
     ['        out.append({"role": t["role"], "text": t["text"],',
      '                    "html": to_safe_html(t["text"]) if t["role"] == "assistant" else "",',
      '                    "secs": meta.get("secs"),',
      '                    "tok": int(tok) if isinstance(tok, (int, float)) else None,',
      '                    "ptok": int(ptok) if isinstance(ptok, (int, float)) else None,',
      '                    "src_label": progress.source_label(str(meta.get("src", "")))',
      '                    if meta.get("secs") is not None else "",',
      '                    "номер": t.get("номер"),',
      '                    "родитель": meta.get("родитель"),',
      '                    "тип": meta.get("тип") or "сообщение",',
      '                    "задача": meta.get("задача")})'],
     '"номер": t.get("номер")',
     "api_dialog: номер/родитель/тип/задача"),
    ("insert_after", None,
     ANCHOR_CHAT_PAGE.split("\n"),
     None,   # ROUTES_BLOCK
     "api_tasks",
     "маршруты /api/tasks и /api/selfbuild"),
]


def plan_app(src):
    """Разрезы 2-3: все швы web/app.py по дословным якорям живого файла."""
    plans = []
    tree = ast.parse(src["norm"])
    for kind, fn, anchor, block, fp, note in APP_PATCHES:
        lo, hi = 0, len(src["lines"])
        if fn:
            rng = fn_range(tree, fn)
            if rng is None:
                bad(APP_FILE + " :: " + fn + " не найдена — шов «"
                    + note + "» отменён")
                continue
            lo, hi = rng
        idx = find_lines(src["lines"], anchor, lo, hi)
        if idx < 0:
            # якорь мог быть заменён прошлым прогоном (replace-шов):
            # тогда на месте стоит отпечаток — это и есть «уже вживлено»
            if fp in "\n".join(src["lines"][lo:hi]):
                ok_already("уже вживлено: " + note + " — не вставляю дважды")
            else:
                bad(APP_FILE + " :: якорь не сошёлся («" + note + "», "
                    + ("в " + fn if fn else "в файле") + ") — шов пропущен, "
                    "вслепую не режу")
            continue
        if gate_near(src["lines"], idx, fp,
                     before=4, after=len(block or []) + 4 if block else 14):
            ok_already("уже вживлено: " + note + " — не вставляю дважды")
            continue
        real_block = block
        if real_block is None and kind == "replace":
            with_try = (len(anchor) == 2 and anchor[0].strip() == "try:")
            ind = anchor[0][:len(anchor[0]) - len(anchor[0].lstrip())]
            real_block = handle_block(ind, with_try)
        if real_block is None and kind == "insert_after" and fp == "api_tasks":
            real_block = ROUTES_BLOCK.split("\n")
        plans.append({"rel": APP_FILE, "kind": kind, "src": src,
                      "idx": idx, "anchor": anchor, "block": real_block,
                      "fp": fp, "note": note, "fn": fn})
        ok("якорь: " + note + " (строка " + str(idx + 1)
           + (", " + fn if fn else "") + ")")
    return plans


# ---------------- разрез 4: мост «задачи -> живой диалог» ----------------

BRIDGE_FILE = "core/dialog_bridge.py"

BRIDGE_BLOCK = '''# -*- coding: utf-8 -*-
"""core/dialog_bridge.py — КРУГ 58: мост «задачи -> живой диалог».

ТЗ «Живой диалог, задачи и ответы»: ходы задач (начало, шаг, финиш)
ложатся в историю диалога записями meta.тип="прогресс" — Создатель
видит в чате, что дом строит, не открывая консоль.

Законы моста:
- живой диалог — СВЕЖАЙШАЯ сессия (по времени файла): задача пишется
  туда, где Создатель разговаривает сейчас; сессий нет — тихо мимо
  (показывать некому);
- поломка моста НИКОГДА не рвёт задачу: любой сбой глотается —
  задача важнее отчёта о ней;
- запись — обычный ход ассистента: история, мозг, экспорт и страж
  видят её как родную, чат рисует карточкой (⟳ строка).
"""
from __future__ import annotations


def _живая_сессия():
    """Самая свежая сессия диалога (по времени файла) или None."""
    try:
        from core.dialog import DialogStore
        store = DialogStore()
        best, best_mt = None, -1.0
        for p in store.dir.glob("session_*.json"):
            mt = p.stat().st_mtime
            if mt > best_mt:
                best, best_mt = p.stem[len("session_"):], mt
        return best
    except Exception:
        return None


def записать(текст, задача=None):
    """Ход задачи — в живой диалог. Сбой — тихо: задача важнее."""
    try:
        sid = _живая_сессия()
        if not sid:
            return False
        from core.dialog import DialogStore
        meta = {"тип": "прогресс"}
        if задача:
            meta["задача"] = str(задача)[:32]
        DialogStore().append(sid, "assistant",
                             "⟳ " + str(текст)[:500], meta=meta)
        return True
    except Exception:
        return False
'''


def plan_bridge():
    p = HOUSE / BRIDGE_FILE
    if p.exists():
        try:
            text = p.read_text(encoding="utf-8-sig")
            if "КРУГ 58" in text and "def записать" in text:
                ok_already(BRIDGE_FILE + " уже стоит — не трогаю")
                return "already"
        except Exception:
            pass
        bad(BRIDGE_FILE + " уже есть, но не мой (нет маркера КРУГ 58) — "
            "не перезаписываю вслепую")
        return None
    ok("новый орган: " + BRIDGE_FILE + " (мост задач в живой диалог)")
    return {"rel": BRIDGE_FILE, "kind": "create", "block": BRIDGE_BLOCK}


# ---------------- разрез 5: задачи зовут мост ----------------

TASKS_FILE = "core/tasks.py"
TASKS_FP = "dialog_bridge"


def _params(node):
    args = list(getattr(node.args, "posonlyargs", [])) + list(node.args.args)
    names = [a.arg for a in args]
    if names and names[0] in ("self", "cls"):
        names = names[1:]
    return names


def _dict_var(node):
    """Имя переменной-словаря задачи: первый Assign со значением-Dict."""
    for sub in ast.walk(node):
        if (isinstance(sub, ast.Assign) and isinstance(sub.value, ast.Dict)
                and sub.targets and isinstance(sub.targets[0], ast.Name)):
            return sub.targets[0].id
    return None


def _target_return(node, want):
    """Return успешного пути: 'name' — первый Return с Name,
    'true' — Return с константой True."""
    for sub in ast.walk(node):
        if not isinstance(sub, ast.Return):
            continue
        if want == "true" and isinstance(sub.value, ast.Constant) \
                and sub.value.value is True:
            return sub
        if want == "name" and isinstance(sub.value, ast.Name):
            return sub
    return None


def tasks_snippet(fn_name, node, lines):
    """Строки шва для функции задач: имена — из живого файла, не мои догадки."""
    ps = _params(node)
    if not ps:
        return None
    p1 = ps[0]
    p2 = ps[1] if len(ps) > 1 else None
    ret_line = lines[_target_return(node, "true" if fn_name == "step_done"
                                    else "name").lineno - 1] \
        if _target_return(node, "true" if fn_name == "step_done" else "name") \
        else None
    if ret_line is None:
        return None
    ind = ret_line[:len(ret_line) - len(ret_line.lstrip())]
    q = ind + "    "
    if fn_name == "start":
        dv = _dict_var(node)
        if dv:
            call = (q + "_k58_db.записать(\"задача «%s» начата (%d шагов)\" % (",
                    q + "    str(" + p1 + "), len(" + dv + ".get(\"шаги\") or [])),",
                    q + "    задача=str(" + p1 + "))")
        else:
            call = (q + "_k58_db.записать(\"задача «%s» начата\" % str(" + p1 + "),",
                    q + "    задача=str(" + p1 + "))")
        head = "ход задачи — в живой диалог (мост)"
    elif fn_name == "step_done":
        if not p2:
            return None
        call = (q + "_k58_db.записать(\"задача «%s»: шаг «%s» готов\" % (",
                q + "    str(" + p1 + "), str(" + p2 + ")), задача=str(" + p1 + "))")
        head = "шаг задачи — в живой диалог (мост)"
    else:  # finish
        if p2:
            call = (q + "_k58_db.записать(\"задача «%s» закрыта%s\" % (",
                    q + "    str(" + p1 + "), (\": \" + str(" + p2 + ")) if " + p2 + " else \"\"),",
                    q + "    задача=str(" + p1 + "))")
        else:
            call = (q + "_k58_db.записать(\"задача «%s» закрыта\" % str(" + p1 + "),",
                    q + "    задача=str(" + p1 + "))")
        head = "карточка закрытой задачи — в живой диалог"
    L = [ind + "# КРУГ 58 (ТЗ «Живой диалог»): " + head,
         ind + "try:",
         ind + "    from core import dialog_bridge as _k58_db"]
    L += list(call)
    L += [ind + "except Exception:",
          ind + "    pass"]
    return L


def plan_tasks(src):
    """Разрез 5: start/step_done/finish зовут мост перед честным return."""
    plans = []
    tree = ast.parse(src["norm"])
    for fn_name in ("start", "step_done", "finish"):
        nodes = find_defs(tree, fn_name)
        if not nodes:
            bad(TASKS_FILE + " :: " + fn_name + " не найдена — мост не вживляю")
            continue
        node = nodes[0]
        rng = (node.lineno - 1, node.end_lineno)
        if TASKS_FP in "\n".join(src["lines"][rng[0]:rng[1]]):
            ok_already(TASKS_FILE + " :: " + fn_name + " уже зовёт мост — не вставляю дважды")
            continue
        block = tasks_snippet(fn_name, node, src["lines"])
        if block is None:
            bad(TASKS_FILE + " :: " + fn_name + " — не нашёл точки возврата "
                "успешного пути, вслепую не режу")
            continue
        ret = _target_return(node, "true" if fn_name == "step_done" else "name")
        ok("якорь: " + TASKS_FILE + " :: " + fn_name + ", перед return (строка "
           + str(ret.lineno) + "); параметры: " + ", ".join(_params(node)))
        plans.append({"rel": TASKS_FILE, "kind": "tasks_seam", "src": src,
                      "fn": fn_name, "block": block})
    return plans


# ---------------- разрез 6: живой чат (10 швов) ----------------

CHAT_FILE = "web/templates/chat.html"

CHAT_CSS = '''/* КРУГ 58 (ТЗ «Живой диалог»): номера, «Ответить», прогресс-карточки */
.mnum { display: inline-block; margin-left: 8px; padding: 0 6px; font-size: 11px;
color: #6e7681; border: 1px solid var(--border); border-radius: 6px; vertical-align: middle; }
.mnum.rparent { color: #39c5cf; }
.replybtn { display: inline-block; margin-left: 8px; padding: 0 8px; font-size: 11px;
color: #58a6ff; cursor: pointer; border: 1px solid var(--border); border-radius: 6px; }
.replybtn:hover { background: #30363d; }
.pcard { align-self: flex-start; max-width: 70%; padding: 6px 12px; font-size: 12px;
color: #39c5cf; background: var(--card); border: 1px dashed #39c5cf; border-radius: 10px; }
#reply-chip { display: none; align-items: center; gap: 8px; padding: 4px 10px; margin: 4px 0;
font-size: 12px; color: #39c5cf; background: var(--card); border: 1px dashed #39c5cf; border-radius: 8px; }
#reply-chip .fclear { cursor: pointer; color: #ff7f7f; }
#tasks-btn, #sb-btn { padding: 6px 12px; font-size: 13px; font-weight: normal; background: var(--card); color: var(--text);
border: 1px solid var(--border); border-radius: 8px; cursor: pointer; }
#tasks-btn:hover, #sb-btn:hover { background: #30363d; }
#side-panel { position: fixed; top: 60px; right: 16px; width: 320px; max-height: 70vh; overflow-y: auto;
background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px; z-index: 50; }
.sp-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.sp-head .fclear { cursor: pointer; color: #ff7f7f; }
.tcard { padding: 8px 10px; margin: 6px 0; border: 1px solid var(--border); border-radius: 8px; }
.tcard b { display: block; margin-bottom: 4px; }
.tstat { font-size: 12px; color: #6e7681; }
.sp-err { color: #ff7f7f; font-size: 13px; }
.sp-note { font-size: 12px; color: #6e7681; }'''

CHAT_JS = '''d.appendChild(b);
}
c.appendChild(d);
c.scrollTop = c.scrollHeight;
return d;
}
// КРУГ 58 (ТЗ «Живой диалог», 24.12.2026): номера, «Ответить», прогресс
let replyTo = null, lastUserEl = null;
function decorateMsg(el, info) {
if (!el || !info) return;
const n = parseInt(info.номер);
if (!n) return;
const num = document.createElement('span');
num.className = 'mnum';
num.textContent = '№' + n;
el.appendChild(num);
if (info.родитель) {
const rp = document.createElement('span');
rp.className = 'mnum rparent';
rp.textContent = '↩ №' + parseInt(info.родитель);
el.appendChild(rp);
}
const rb = document.createElement('span');
rb.className = 'replybtn';
rb.textContent = 'Ответить';
rb.title = 'ответить на №' + n;
rb.onclick = () => setReply(n, info.text || '');
el.appendChild(rb);
}
function setReply(n, text) {
replyTo = parseInt(n) || null;
const chip = document.getElementById('reply-chip');
if (!chip) return;
const t = String(text || '');
document.getElementById('reply-chip-text').textContent =
'ответ на №' + replyTo + (t ? ': «' + t.slice(0, 40) + (t.length > 40 ? '…' : '') + '»' : '');
chip.style.display = 'flex';
document.getElementById('inp').focus();
}
function clearReply() {
replyTo = null;
const chip = document.getElementById('reply-chip');
if (chip) chip.style.display = 'none';
}
function addProgressCard(t) {
const c = document.getElementById('chat');
const d = document.createElement('div');
d.className = 'pcard';
d.textContent = String(t.text || '⟳');
if (t.номер) {
const num = document.createElement('span');
num.className = 'mnum';
num.textContent = '№' + t.номер;
d.appendChild(num);
}
c.appendChild(d);
c.scrollTop = c.scrollHeight;
}
function closeSide() {
const p = document.getElementById('side-panel');
if (p) p.remove();
}
function openSide(title, html) {
closeSide();
const p = document.createElement('div');
p.id = 'side-panel';
p.innerHTML = '<div class="sp-head"><b>' + esc(title) + '</b>' +
'<span class="fclear" onclick="closeSide()" title="закрыть">✕</span></div>' +
'<div class="sp-body">' + html + '</div>';
document.body.appendChild(p);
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
html += '<p>стоп-слово: <b>' + (d.стоп ? 'включено — стоит' : 'выключено — работает') + '</b></p>';
html += '<p>режим: <b>' + (d.щадящий_режим ? 'щадящий (наблюдает, не правит)' : 'полной силы') + '</b></p>';
if (d.отчёт) html += '<p class="sp-note">последний цикл: ' + esc(d.отчёт) + '</p>';
openSide('Самостройка', html);
} catch (e) {
openSide('Самостройка', '<p class="sp-err">не получилось: ' + esc(e) + '</p>');
}
}'''

CHAT_PATCHES = [
    ("insert_after",
     ['.saybtn:hover { background: #30363d; }'],
     CHAT_CSS.split("\n"),
     ".mnum {",
     "стили круга 58"),
    ("insert_after",
     ['<button id="archive-btn" onclick="exportArchive()" title="Скачать архив разговора в JSON (Ctrl+E)">📜 Архив</button>'],
     ['<!-- КРУГ 58 (ТЗ «Живой диалог»): карточки задач и состояние самостройки -->',
      '<button id="tasks-btn" onclick="showTasks()" title="Задачи дома: что строится и сколько шагов готово">🗂 Задачи</button>',
      '<button id="sb-btn" onclick="showSelfbuild()" title="Самостройка: режим, стоп-слово, последний цикл">🧱 Самостройка</button>'],
     "tasks-btn",
     "кнопки «Задачи» и «Самостройка»"),
    ("replace",
     ['<div id="inp-wrap">', '<div id="file-preview">'],
     ['<div id="inp-wrap">',
      '<!-- КРУГ 58: плашка «ответ на №N» -->',
      '<div id="reply-chip"><span id="reply-chip-text"></span><span class="fclear" onclick="clearReply()" title="Отменить ответ-на — просто новое сообщение">✕</span></div>',
      '<div id="file-preview">'],
     "reply-chip",
     "плашка «ответ на №N»"),
    ("replace",
     ['d.appendChild(b);', '}', 'c.appendChild(d);', 'c.scrollTop = c.scrollHeight;', '}'],
     CHAT_JS.split("\n"),
     "function decorateMsg",
     "add() возвращает узел + функции круга 58"),
    ("replace",
     ['d.turns.forEach(t => {',
      'add(t.role, t.text, t.html);',
      "if (t.role === 'assistant') addStamp(t.secs, t.src_label, t.tok, t.ptok);",
      "if (t.tok) totalTokens += parseInt(t.tok);",
      "if (t.ptok) totalTokens += parseInt(t.ptok);",
      '});'],
     ['d.turns.forEach(t => {',
      "if (t.тип === 'прогресс') { addProgressCard(t); return; }",
      'const _el = add(t.role, t.text, t.html);',
      'decorateMsg(_el, t);',
      "if (t.role === 'assistant') addStamp(t.secs, t.src_label, t.tok, t.ptok);",
      "if (t.tok) totalTokens += parseInt(t.tok);",
      "if (t.ptok) totalTokens += parseInt(t.ptok);",
      '});'],
     "addProgressCard(t); return",
     "история: карточки прогресса + номера"),
    ("replace",
     ["add('user', displayText);"],
     ["lastUserEl = add('user', displayText);"],
     "lastUserEl = add(",
     "send() помнит узел вопроса"),
    ("replace",
     ['const body = { text: t, session: SID };'],
     ['const body = { text: t, session: SID };',
      'if (replyTo !== null) body.reply_to = replyTo; // КРУГ 58: классика'],
     "// КРУГ 58: классика",
     "классический канал несёт ответ-на"),
    ("replace",
     ['const d = await r.json();',
      "add('ai', d.reply || 'Нет ответа', d.html);"],
     ['const d = await r.json();',
      "const _el = add('ai', d.reply || 'Нет ответа', d.html);",
      'decorateMsg(_el, {номер: d.номер_ответа});',
      'if (lastUserEl) decorateMsg(lastUserEl, {номер: d.номер_вопроса, родитель: d.родитель});',
      'clearReply();'],
     "if (lastUserEl) decorateMsg(lastUserEl",
     "классика: номера на ходе"),
    ("replace",
     ["const body = { text: t || '(файл без текста)', session: SID };"],
     ["const body = { text: t || '(файл без текста)', session: SID };",
      'if (replyTo !== null) body.reply_to = replyTo; // КРУГ 58: стрим'],
     "// КРУГ 58: стрим",
     "стрим несёт ответ-на"),
    ("replace",
     ["} else if (d.type === 'final') {",
      'done = true;',
      "add('ai', d.reply || 'Нет ответа', d.html);"],
     ["} else if (d.type === 'final') {",
      'done = true;',
      "const _el = add('ai', d.reply || 'Нет ответа', d.html);",
      'decorateMsg(_el, {номер: d.номер_ответа});',
      'if (lastUserEl) decorateMsg(lastUserEl, {номер: d.номер_вопроса, родитель: d.родитель});',
      'clearReply();'],
     "if (lastUserEl) decorateMsg(lastUserEl",
     "стрим: номера на ходе"),
]


def plan_chat(src):
    """Разрез 6: десять швов живого чата по дословным якорям."""
    plans = []
    for kind, anchor, block, fp, note in CHAT_PATCHES:
        idx = find_lines(src["lines"], anchor)
        if idx < 0:
            if fp in src["norm"]:
                ok_already("уже вживлено: " + note + " — не вставляю дважды")
            else:
                bad(CHAT_FILE + " :: якорь не сошёлся («" + note + "») — шов "
                    "пропущен, вслепую не режу")
            continue
        if gate_near(src["lines"], idx, fp, before=3,
                     after=len(block) + 3):
            ok_already("уже вживлено: " + note + " — не вставляю дважды")
            continue
        plans.append({"rel": CHAT_FILE, "kind": kind, "src": src,
                      "idx": idx, "anchor": anchor, "block": block,
                      "fp": fp, "note": note})
        ok("якорь: " + note + " (строка " + str(idx + 1) + ")")
    return plans


# ---------------- новые тесты круга ----------------

TESTS_FILE = "tests/test_dialog_k58.py"

TESTS_BLOCK = '''# -*- coding: utf-8 -*-
"""Тесты круга 58 «Живой диалог»: номера, ответ-на, прогресс задач.

Без фикстур: сессии — свои имена, панель — flask test_client,
временные хранилища — tmp_path. В конце тесты убирают за собой
тестовые сессии и контексты дома.
"""
import sys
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


def test_chat_roundtrip_numbers_and_reply_to():
    c = _client()
    try:
        r1 = c.post("/api/chat", json={"text": "первый вопрос",
                                       "session": "test_k58_a"})
        d1 = r1.get_json()
        assert r1.status_code == 200, d1
        assert d1["номер_вопроса"] == 1 and d1["номер_ответа"] == 2, d1
        r2 = c.post("/api/chat", json={"text": "второй — ответ на первый",
                                       "session": "test_k58_a",
                                       "reply_to": 1})
        d2 = r2.get_json()
        assert d2["родитель"] == 1, d2
        assert d2["номер_вопроса"] == 3 and d2["номер_ответа"] == 4, d2
        from core import agent
        assert agent.LAST["reply_to"] == 1, agent.LAST
        assert "[ОТВЕТ-НА №1:" in agent.LAST["текст"], agent.LAST["текст"]
    finally:
        _cleanup("test_k58_a")


def test_invalid_reply_to_is_ignored():
    c = _client()
    try:
        r = c.post("/api/chat",
                   json={"text": "вопрос с битым ответом-на",
                         "session": "test_k58_b", "reply_to": 999})
        d = r.get_json()
        assert r.status_code == 200, d
        assert d["родитель"] is None, d
        from core import agent
        assert agent.LAST["reply_to"] is None, agent.LAST
        assert "ОТВЕТ-НА" not in str(agent.LAST["текст"])
    finally:
        _cleanup("test_k58_b")


def test_api_dialog_exposes_fields():
    c = _client()
    try:
        c.post("/api/chat", json={"text": "вопрос про поля",
                                  "session": "test_k58_c"})
        c.post("/api/chat", json={"text": "ответ-на вопрос",
                                  "session": "test_k58_c", "ответ_на": 1})
        r = c.get("/api/dialog/test_k58_c")
        turns = r.get_json()["turns"]
        assert turns[0]["номер"] == 1 and turns[0]["тип"] == "сообщение", turns[0]
        assert turns[2]["родитель"] == 1, turns[2]
    finally:
        _cleanup("test_k58_c")


def test_stream_final_carries_numbers():
    c = _client()
    try:
        r = c.post("/api/chat/stream",
                   json={"text": "стрим-вопрос", "session": "test_k58_d"})
        body = r.get_data(as_text=True)
        assert "final" in body, body[-400:]
        assert "номер_ответа" in body, body[-400:]
    finally:
        _cleanup("test_k58_d")


def test_tasks_write_progress_into_live_dialog():
    c = _client()
    try:
        c.post("/api/chat", json={"text": "живой диалог для задач",
                                  "session": "test_k58_e"})
        from core import tasks
        card = tasks.start("тест-задача-к58", ["шаг раз", "шаг два"])
        assert isinstance(card, dict)
        turns = c.get("/api/dialog/test_k58_e").get_json()["turns"]
        prog = [t for t in turns if t.get("тип") == "прогресс"]
        assert prog and "тест-задача-к58" in prog[0]["задача"], turns
        assert "начата" in prog[0]["text"]
        assert tasks.step_done("тест-задача-к58", "шаг раз") is True
        assert tasks.finish("тест-задача-к58", "проверка моста") is not None
        turns2 = c.get("/api/dialog/test_k58_e").get_json()["turns"]
        progs = [t["text"] for t in turns2 if t.get("тип") == "прогресс"]
        assert any("шаг «шаг раз» готов" in x for x in progs), progs
        assert any("закрыта" in x for x in progs), progs
    finally:
        _cleanup("test_k58_e")


def test_api_tasks_cards():
    c = _client()
    from core import tasks
    try:
        tasks.start("карточка-к58", ["шаг"])
        r = c.get("/api/tasks")
        d = r.get_json()
        names = [str(z.get("название")) for z in d.get("задачи", [])]
        assert "карточка-к58" in names, d
    finally:
        tasks.finish("карточка-к58", "уборка за тестом")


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


# ---------------- фазы ----------------

def phase1():
    info("фаза 1: база жива")
    sys.path.insert(0, str(HOUSE))
    for m in ("core.dialog", "core.progress", "core.tasks", "web.app"):
        try:
            __import__(m)
            ok("импорт " + m)
        except Exception as e:
            bad("импорт " + m + " — " + type(e).__name__ + ": " + str(e))
    try:
        import core.dialogue_ext  # noqa: F401
        ok("импорт core.dialogue_ext (библиотека круга 54 — здороваюсь, не режу)")
    except Exception:
        say("—  core.dialogue_ext не импортируется (круг 54?) — кругу 58 он не нужен, иду дальше")


def phase2():
    """Предоперационный контроль. Возвращает планы швов."""
    info("фаза 2: предоперационный контроль (якоря ast + дословные строки живого кода)")
    plans = []

    def _read(rel):
        src = read_src(rel)
        if src is None:
            bad(rel + " не найден — режу только то, что вижу")
            return None
        if "error" in src:
            bad(rel + " — " + src["error"])
            return None
        good, err = (syntax_ok(src["norm"]) if rel.endswith(".py")
                     else (True, ""))
        if not good:
            bad(rel + " не парсится — " + err)
            return None
        return src

    src = _read(DIALOG_FILE)
    if src is not None:
        plan = plan_dialog_num(src)
        if plan is not None and plan != "already":
            plans.append(plan)

    src = _read(APP_FILE)
    if src is not None:
        rng = fn_range(ast.parse(src["norm"]), "_complete_turn")
        if rng:
            log_body(APP_FILE + " :: _complete_turn (до операции, медкарта)",
                     src["lines"][rng[0]:rng[1]])
        plans.extend(plan_app(src))

    src = _read(TASKS_FILE)
    if src is not None:
        plans.extend(plan_tasks(src))

    plan = plan_bridge()
    if plan is not None and plan != "already":
        plans.append(plan)

    src = _read(CHAT_FILE)
    if src is not None:
        plans.extend(plan_chat(src))

    if plans:
        say("--  ОПЕРАЦИЯ РАЗРЕШЕНА: швов — " + str(len(plans))
            + (", уже стоит — " + str(ALREADY) if ALREADY else ""))
    elif ALREADY:
        say("--  ВСЁ УЖЕ СТОИТ: повторный прогон — проверяю только здоровье")
    else:
        bad("ОПЕРАЦИЯ ОТМЕНЕНА: живых якорей нет — дом не трогаю")
    return plans


def backup_rel(rel):
    """Бэкап файла в data/patches/0002/ (имя без папок, с датой)."""
    d = HOUSE / DATA_PATCHES
    d.mkdir(parents=True, exist_ok=True)
    flat = rel.replace("/", "__")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = d / (flat + ".до_операции_" + stamp)
    shutil.copy2(HOUSE / rel, dst)
    return dst


def phase3(plans):
    info("фаза 3: броня — бэкап каждого оперируемого файла")
    if not plans:
        say("    нечего бронировать: швов в этом прогоне нет")
        return
    manifest = {"круг": int(KRUG), "дата": time.strftime("%Y-%m-%d %H:%M:%S"),
                "файлы": [], "создано": []}
    seen = set()
    for p in plans:
        if p["kind"] == "create":
            manifest["создано"].append(p["rel"])
            continue
        if p["rel"] in seen:
            continue                  # много швов одного файла — один бэкап
        seen.add(p["rel"])
        dst = backup_rel(p["rel"])
        p["backup"] = dst
        BACKUPS[p["rel"]] = dst
        manifest["файлы"].append({"файл": p["rel"], "бэкап": dst.name})
        ok("бэкап: " + p["rel"] + " -> " + DATA_PATCHES + "/" + dst.name)
    mp = HOUSE / DATA_PATCHES / "manifest.json"
    old = []
    if mp.exists():
        try:
            old = json.loads(mp.read_text(encoding="utf-8-sig"))
        except Exception:
            old = []
    if isinstance(old, list):
        old.append(manifest)
    else:
        old = [old, manifest]
    mp.write_text(json.dumps(old, ensure_ascii=False, indent=1),
                  encoding="utf-8")
    ok("манифест брони: " + DATA_PATCHES + "/manifest.json")


def _find_turns_append(tree):
    """ast-точка turns.append(turn) внутри DialogStore.append."""
    for node in find_defs(tree, "append"):
        for sub in ast.walk(node):
            if (isinstance(sub, ast.Call)
                    and isinstance(sub.func, ast.Attribute)
                    and sub.func.attr == "append"
                    and isinstance(sub.func.value, ast.Name)
                    and sub.func.value.id == "turns"
                    and len(sub.args) == 1
                    and isinstance(sub.args[0], ast.Name)
                    and sub.args[0].id == "turn"):
                return sub
    return None


def apply_plan_on_lines(plan, lines):
    """Один шов на ТЕКУЩИХ строках файла. None — якорь пропал."""
    kind = plan["kind"]
    if kind == "dialog_num":
        tree = ast.parse("\n".join(lines))
        sub = _find_turns_append(tree)
        if sub is None:
            return None
        idx = sub.lineno - 1
        if gate_near(lines, idx, DIALOG_FP, before=8, after=2):
            return "gated"
        raw = lines[idx]
        ind = raw[:len(raw) - len(raw.lstrip())]
        block = [ind + l for l in plan["block"]]
        return lines[:idx] + block + lines[idx:]
    if kind == "tasks_seam":
        tree = ast.parse("\n".join(lines))
        nodes = find_defs(tree, plan["fn"])
        if not nodes:
            return None
        node = nodes[0]
        if TASKS_FP in "\n".join(lines[node.lineno - 1:node.end_lineno]):
            return "gated"
        block = tasks_snippet(plan["fn"], node, lines)
        if block is None:
            return None
        want = "true" if plan["fn"] == "step_done" else "name"
        ret = _target_return(node, want)
        if ret is None:
            return None
        idx = ret.lineno - 1
        return lines[:idx] + block + lines[idx:]
    # шов по дословным строкам
    lo, hi = 0, len(lines)
    if plan.get("fn"):
        rng = fn_range(ast.parse("\n".join(lines)), plan["fn"])
        if rng is None:
            return None
        lo, hi = rng
    idx = find_lines(lines, plan["anchor"], lo, hi)
    if idx < 0:
        return None
    if gate_near(lines, idx, plan["fp"], before=3,
                 after=len(plan["block"]) + 3):
        return "gated"
    if kind == "replace":
        return lines[:idx] + plan["block"] + lines[idx + len(plan["anchor"]):]
    return lines[:idx + len(plan["anchor"])] + plan["block"] \
        + lines[idx + len(plan["anchor"]):]


def phase4(plans):
    info("фаза 4: операция (швы с контролем, файл целиком)")
    global EDITED_NOW, CREATED_NOW
    if not plans:
        say("    швов нет — операция пропущена")
        return
    for p in [x for x in plans if x["kind"] == "create"]:
        target = HOUSE / p["rel"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(p["block"], encoding="utf-8")
        CREATED_NOW.append(p["rel"])
        good, err = syntax_ok(p["block"])
        if good:
            ok(p["rel"] + " — создан (" + str(len(p["block"].splitlines()))
               + " строк)")
        else:
            bad(p["rel"] + " — синтаксис: " + err)
    by_file = {}
    for p in plans:
        if p["kind"] != "create":
            by_file.setdefault(p["rel"], []).append(p)
    for rel, group in by_file.items():
        src = group[0]["src"]
        lines = list(src["lines"])
        applied = []
        for p in group:
            res = apply_plan_on_lines(p, lines)
            if res is None:
                bad(rel + " (" + str(p.get("note", p["kind"]))
                    + ") — якорь на месте не сошёлся; шов пропущен")
                continue
            if res == "gated":
                ok_already(rel + " (" + str(p.get("note", p["kind"]))
                           + ") — отпечаток на месте, не вставляю дважды")
                continue
            lines = res
            applied.append(p)
        if not applied:
            continue
        is_py = rel.endswith(".py")
        if is_py:
            good, err = syntax_ok("\n".join(lines))
            if not good:
                bad(rel + " — после швов не парсится (" + err
                    + "); откат этого файла из бэкапа")
                _bk = BACKUPS.get(rel)
                if _bk is not None:
                    shutil.copy2(_bk, HOUSE / rel)
                continue
        else:
            text = "\n".join(lines)
            missing = [p["fp"] for p in applied if p["fp"] not in text]
            if missing or "</html>" not in text:
                bad(rel + " — после швов страница не цела (нет: "
                    + ", ".join(missing or ["</html>"])
                    + "); откат этого файла из бэкапа")
                _bk = BACKUPS.get(rel)
                if _bk is not None:
                    shutil.copy2(_bk, HOUSE / rel)
                continue
        write_src(rel, lines, src["bom"], src["crlf"])
        EDITED_NOW.extend(applied)
        ok(rel + " — вживлено швов: " + str(len(applied)) + " из "
           + str(len(group)) + " (BOM "
           + ("сохранён" if src["bom"] else "не было")
           + ", концы строк " + ("CRLF" if src["crlf"] else "LF") + ")")


def _pytest(args, timeout_s):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=line"] + args,
                           cwd=str(HOUSE), capture_output=True, encoding="utf-8",
                           errors="replace", env=env, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return None, "", "не уложилась в " + str(timeout_s // 60) + " минут"
    except Exception as e:
        return None, "", type(e).__name__ + ": " + str(e)
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    last = ""
    for line in reversed(out.splitlines()):
        if line.strip():
            last = line.strip()
            break
    return r.returncode, out, last


def _report_pytest(title, args, timeout_s, fail_cap):
    info(title)
    rc, out, last = _pytest(args, timeout_s)
    if rc is None:
        bad(title.split(":")[0].strip() + " — " + last)
        return None, last
    if "No module named pytest" in out:
        bad("pytest не найден — его ставил круг 53; проверь python/PATH")
        return None, last
    if rc == 0:
        ok(title.split(":")[0].strip() + " — " + last)
        return rc, last
    if "no tests ran" in out:
        bad(title.split(":")[0].strip() + " — тесты не нашла: " + last)
        return rc, last
    bad(title.split(":")[0].strip() + " — есть падения:")
    shown = 0
    for line in out.splitlines():
        if ("FAILED" in line or "ERROR" in line.upper()) and line.strip():
            say("    " + line.strip())
            shown += 1
            if shown >= fail_cap:
                say("    … далее в логе тестов")
                break
    return rc, last


def create_tests_file():
    p = HOUSE / TESTS_FILE
    if p.exists():
        ok(TESTS_FILE + " уже стоит — не трогаю")
        return
    src = read_src(APP_FILE, strict=False)
    if src is None or "error" in src or "reply_to=rt" not in src["norm"]:
        say("    новые тесты не создаю: швов панели нет — проверять нечего")
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(TESTS_BLOCK, encoding="utf-8")
    CREATED_NOW.append(TESTS_FILE)
    good, err = syntax_ok(TESTS_BLOCK)
    n = len([l for l in TESTS_BLOCK.splitlines() if l.startswith("def test_")])
    if good:
        ok(TESTS_FILE + " — создан (" + str(n) + " тестов живого диалога, без фикстур)")
    else:
        bad(TESTS_FILE + " — синтаксис: " + err)


def contract_line(rel, func_name, needle):
    """После операции: строка-шов внутри нужной функции (ast-контроль)."""
    src = read_src(rel, strict=False)
    if src is None or "error" in src or needle not in src["norm"]:
        say("—  " + rel + ": шва «" + needle + "» нет (причину уже сказала фаза 2)")
        return
    try:
        tree = ast.parse(src["norm"])
    except SyntaxError as e:
        bad(rel + " — после операции не парсится: " + str(e))
        return
    m_idx = next((i for i, l in enumerate(src["lines"]) if needle in l), None)
    for node in find_defs(tree, func_name):
        if node.lineno - 1 <= m_idx <= node.end_lineno - 1:
            ok(rel + " :: шов внутри " + func_name + " (строка "
               + str(m_idx + 1) + " из " + str(node.lineno) + "-"
               + str(node.end_lineno) + ")")
            return
    bad(rel + " :: шов «" + needle + "» вне " + func_name
        + " — покажи это архитектору")


def phase5():
    info("фаза 5: контракт после операции + тесты (новые + батарея дома)")
    contract_line(DIALOG_FILE, "append", DIALOG_FP)
    contract_line(APP_FILE, "api_chat",
                  "        reply = Agent().handle(brain_text, reply_to=rt, history=history)")
    contract_line(APP_FILE, "api_chat_stream",
                  "            reply = Agent().handle(brain_text, reply_to=rt, history=history)")
    contract_line(APP_FILE, "_complete_turn", "номер_вопроса")
    contract_line(TASKS_FILE, "start", "начата")
    contract_line(TASKS_FILE, "step_done", "шаг «%s» готов")
    contract_line(TASKS_FILE, "finish", "закрыта")
    src = read_src(APP_FILE, strict=False)
    if src is not None and "error" not in src \
            and "def api_tasks" in src["norm"] and "def api_selfbuild" in src["norm"]:
        ok(APP_FILE + " :: маршруты /api/tasks и /api/selfbuild на месте")
    else:
        say("—  " + APP_FILE + ": новых маршрутов нет (причину уже сказала фаза 2)")
    if (HOUSE / BRIDGE_FILE).exists():
        try:
            __import__("core.dialog_bridge")
            ok(BRIDGE_FILE + " — создан и импортируется")
        except Exception as e:
            bad(BRIDGE_FILE + " не импортируется — " + type(e).__name__ + ": " + str(e))
    chat = read_src(CHAT_FILE, strict=False)
    if chat is not None and "error" not in chat:
        keys = ("function decorateMsg", "reply-chip", "tasks-btn",
                "body.reply_to", ".mnum {", "addProgressCard")
        missing = [k for k in keys if k not in chat["norm"]]
        if missing:
            bad(CHAT_FILE + " — не хватает: " + ", ".join(missing))
        else:
            ok(CHAT_FILE + " :: все швы живого чата на месте ("
               + str(len(keys)) + " отпечатков)")
    say()
    create_tests_file()
    new_rc = None
    if (HOUSE / TESTS_FILE).exists():
        new_rc, _ = _report_pytest(
            "тесты живого диалога (круг 58)", [TESTS_FILE], 600, 8)
        say()
    bat_rc, bat_last = _report_pytest(
        "батарея — весь дом (pytest tests/)", ["tests"], 1200, 12)
    return new_rc, bat_rc, bat_last


def phase6(bat_rc, bat_last):
    global ROLLED_BACK
    info("фаза 6: автоОткат-контроль (Ф75)")
    if bat_rc is None:
        say("    батарея не дошла до конца — откат не запускаю, решай по выводу выше")
        return
    if bat_rc == 0:
        ok("батарея зелёная — откат не нужен")
        return
    if not (EDITED_NOW or CREATED_NOW):
        say("    в этом прогоне я ничего не правила — красное не от меня, откат не нужен")
        return
    bad("батарея покраснела после операции (" + str(bat_last)
        + ") — ВОЗВРАЩАЮ ВСЁ ИЗ БЭКАПА")
    _seen = set()
    for p in EDITED_NOW:
        if p["rel"] in _seen:
            continue
        _seen.add(p["rel"])
        _bk = BACKUPS.get(p["rel"])
        if _bk is None:
            bad("бэкап " + p["rel"] + " не нашла — восстанови из "
                + DATA_PATCHES + " руками")
            continue
        shutil.copy2(_bk, HOUSE / p["rel"])
        say("    восстановлен: " + p["rel"])
    trash = HOUSE / "_trash" / (time.strftime("%Y-%m-%d") + "_k" + KRUG + "_откат")
    for rel in CREATED_NOW:
        p = HOUSE / rel
        if p.exists():
            trash.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(trash / Path(rel).name))
            say("    новый орган убран в _trash: " + rel)
    ROLLED_BACK = True
    rc2, last2 = _report_pytest("батарея после отката", ["tests"], 1200, 12)
    if rc2 == 0:
        ok("дом восстановлен, батарея снова зелёная")
    else:
        bad("после отката батарея всё ещё красная (" + str(last2)
            + ") — красное, похоже, старое, не от операции; пришли мне вывод")


def phase7(plans):
    info("фаза 7: урок и итог")
    lesson = None
    try:
        import core.selfbuild as sb
        import importlib
        try:
            sb = importlib.reload(sb)
        except Exception:
            pass
        if ROLLED_BACK:
            text = ("круг 58: автоОткат спас дом — батарея покраснела после "
                    "вживления живого диалога; якоря перепроверить, не давить")
        elif EDITED_NOW or CREATED_NOW:
            text = ("круг 58: живой диалог вживлён — номера ходов, «Ответить» "
                    "(цитата мозгу, родитель в истории), мост задач-прогресса "
                    "в чат, карточки задач и самостройка в панели; броня в "
                    "data/patches/0002")
        elif plans:
            text = "круг 58: операция отменена — якоря не сошлись, вслепую не режу"
        else:
            text = "круг 58: всё уже стояло — проверила здоровье и ушла"
        sb.write_lesson("круг", text)
        lesson = text
        ok("урок записан в journal/lessons.json")
    except Exception as e:
        bad("урок не записан — " + type(e).__name__ + ": " + str(e))
    say()
    say("-- ИТОГ круга 58:")
    say("    зелёных строк: " + str(GREEN) + ", красных: " + str(RED))
    if ROLLED_BACK:
        say("    операция: ОТКАЧЕНО, дом как был (бэкапы в " + DATA_PATCHES + ")")
    elif EDITED_NOW or CREATED_NOW:
        _rels = []
        for p in EDITED_NOW:
            if p["rel"] not in _rels:
                _rels.append(p["rel"])
        for rel in CREATED_NOW:
            if rel not in _rels:
                _rels.append(rel)
        say("    операция: ВЖИВЛЕНО — файлы: " + ", ".join(_rels))
        say("    живой диалог: у каждого хода номер; кнопка «Ответить» —")
        say("    мозг получает «[ОТВЕТ-НА №N: цитата]», история хранит родителя")
        say("    задачи: начало/шаг/финиш ложатся в чат карточками ⟳")
        say("    панель: «Задачи» и «Самостройка» в шапке чата; экспорт —")
        say("    как был («Архив» Ctrl+E и «сохрани наш разговор»)")
        say("    оживает после перезапуска дома (start_marfa.py)")
        say("    проверка пальцами: открой чат — номера у сообщений,")
        say("    «Ответить» ставит плашку «ответ на №N», у ответа — стрелка ↩")
    elif plans:
        say("    операция: ОТМЕНЕНА (якоря не сошлись) — дом не тронут")
    else:
        say("    операция: уже стояло, новых швов не было")
    if lesson:
        say("    урок: " + lesson[:100] + ("…" if len(lesson) > 100 else ""))
    say("    бэкапы и манифест: " + DATA_PATCHES + "/")
    say("    следующий шаг: живые ⟳-карточки без перезагрузки чата и")
    say("    голосовая сессия с номерами — круг 59, если Создатель скажет")


def main():
    if not HOUSE.exists():
        print("!!  дом не найден: " + str(HOUSE))
        return 1
    os.chdir(HOUSE)          # панель и диалог ходят по относительным путям
    sys.path.insert(0, str(HOUSE))   # фазы импортируют органы дома
    log_path = open_log()
    say("МАРФА — ремонт круг 58 «ЖИВОЙ ДИАЛОГ: номера, ответ-на, прогресс задач» (24.12.2026)")
    say("фазы: база -> контроль -> броня -> операция -> тесты -> автоОткат -> урок")
    say("дом: " + str(HOUSE))
    say("python: " + sys.executable)
    say("лог: logs/" + log_path.name)
    say("живые службы не трогаю; правки оживут после перезапуска дома")
    say()
    plans = []
    new_rc = bat = None
    bat_last = "?"
    steps = (("база", phase1), ("контроль", phase2),
             ("броня", phase3), ("операция", phase4))
    for name, fn in steps:
        try:
            if name == "контроль":
                plans = fn()
            elif name in ("броня", "операция"):
                fn(plans)
            else:
                fn()
        except Exception as e:
            bad("фаза «" + name + "» — падение: " + type(e).__name__ + ": " + str(e))
        say()
    try:
        new_rc, bat, bat_last = phase5()
    except Exception as e:
        bad("фаза «тесты» — падение: " + type(e).__name__ + ": " + str(e))
    say()
    try:
        phase6(bat, bat_last)
    except Exception as e:
        bad("фаза «автоОткат» — падение: " + type(e).__name__ + ": " + str(e))
    say()
    try:
        phase7(plans)
    except Exception as e:
        bad("фаза «урок и итог» — падение: " + type(e).__name__ + ": " + str(e))
    return 1 if RED else 0


if __name__ == "__main__":
    _rc = 1
    try:
        _rc = main()
    except Exception as _e:
        bad("круг упал целиком: " + type(_e).__name__ + ": " + str(_e))
        _rc = 1
    finally:
        if _LOG is not None:
            _LOG.close()
    sys.exit(_rc)
