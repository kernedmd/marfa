# -*- coding: utf-8 -*-
"""web/app.py — ПАНЕЛЬ ДОМА.
Мёрж 08.12.2026: бэкап 18.11 (стремление, вопросы, дневник, журнал)
              + Память v2 (context_memory)
              + Самодиагностика v2 (repeat_guard) + R4
              + Обработка прикреплённых файлов.
"""
from __future__ import annotations

import queue as _queue
import threading
from pathlib import Path
import datetime as dt
import json
import time
import base64
import sys
import os

from flask import Flask, Response, jsonify, request, stream_with_context
from core import config, progress
from core.agent import Agent
from core.brain import BrainClient
from core.context_memory import load_context, save_context
from core.repeat_guard import check_repeat, repeat_reply
from core.dialog import DialogStore, _safe_session
from core.questions import QuestionBank
from safety.log_audit import audit
from sensors.monitor import RAMMonitor
from web.markdown_render import to_safe_html

app = Flask(__name__)
# Порт старт-проверки — переменной среды CODER_SMOKE_PORT_ENV, без неё —
# config.PORT_WEB, как прежде, — контракт и API не меняются.
PORT_WEB = int(os.environ.get(config.CODER_SMOKE_PORT_ENV) or 0) \
    or config.PORT_WEB
DIALOGS = DialogStore()

from core import quiet as _quiet  # noqa: E402
_quiet.apply_saved()

PANEL_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Марфа — панель дома</title>
<style>
body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text);
max-width: 720px; margin: 40px auto; padding: 0 16px;
--bg:#10141c; --card:#181e2a; --border:#2a3244; --text:#e8eaf0; --h:#9fc1ff; }
body.light { --bg:#f4f6fa; --card:#ffffff; --border:#d0d7de; --text:#1f2328; --h:#3b5b8f; }
h1 { font-size: 22px; } h2 { font-size: 17px; margin-top: 28px; color: var(--h); }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 10px;
padding: 14px 18px; margin: 10px 0; }
.ok { color: #7fd88f; } .warn { color: #e6c86e; } .crit { color: #ff7f7f; }
a { color: var(--h); }
#theme { float: right; padding: 6px 12px; font-size: 13px; background: var(--card); color: var(--text);
border: 1px solid var(--border); border-radius: 8px; cursor: pointer; }
</style>
</head>
<body>
<button id="theme" onclick="toggleTheme()" title="сменить оформление">день</button>
<h1>Марфа — панель дома</h1>
<h2>Сейчас делает</h2>
<div class="card" id="now">спрашиваю у дома...</div>
<h2>Память RAM (Ф97)</h2>
<div class="card" id="ram">бюджет дома: 44 из 64 ГБ (пороги Ф97: 85/92). Замер...</div>
<h2>Мозг (порт 8082)</h2>
<div class="card" id="brain">проверяю...</div>
<h2>Уши (сторож имени «Марфа»)</h2>
<div class="card" id="ears">прислушиваюсь...</div>
<h2>Стремление (план, вопросы, чтение)</h2>
<div class="card" id="drive">спрашиваю у дома...</div>
<h2>СТРАЖ (аудит логов, Ф81)</h2>
<div class="card" id="guard">проверяю цепочку...</div>
<h2>Чат</h2>
<div class="card"><a href="/chat">Открыть чат с Марфой</a></div>
<p>Порядок дома: панель — 5001, мозг — 8082, порт 5000 не трогаем.</p>
<script>
function cls(level) { return level === "CRIT" ? "crit" : (level === "WARN" ? "warn" : "ok"); }
function esc(s) { return String(s == null ? "" : s)
.replace(/&/g, "&amp;").replace(/</g, "&lt;")
.replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
function fmtSecs(x) { return (Math.round(x * 10) / 10).toString().replace(".", ","); }
function refreshNow() {
fetch("/api/progress").then(r => r.json()).then(p => {
const el = document.getElementById("now");
if (p.busy) {
let s = "<b class='ok'>занята</b>: " + esc(p.stage) +
" <small>(уже " + fmtSecs(p.elapsed) + " с)</small>";
if (p.sid && !p.mine) s += " <small>— отвечает в другом разговоре</small>";
el.innerHTML = s;
} else {
let s = "свободна — жду в <a href='/chat'>чате</a>";
if (p.last && p.last.secs) {
s = "последний ответ: <b>" + fmtSecs(p.last.secs) + " с</b> (" +
esc(p.last.source) + ", " + esc(p.last.ts) + ") — " + s;
}
el.innerHTML = s;
}
}).catch(() => {});
}
setInterval(refreshNow, 5000);
refreshNow();
fetch("/api/status").then(r => r.json()).then(s => {
const ram = s.ram;
document.getElementById("ram").innerHTML =
"занято <b>" + ram.used_gb + " из " + ram.total_gb + " ГБ (" + ram.pct + "%)</b>, " +
"уровень <b class='" + cls(ram.level) + "'>" + ram.level + "</b> " +
"(бюджет 44 из 64, пороги Ф97: " + ram.warn_pct + "/" + ram.crit_pct + ")";
const b = s.brain;
document.getElementById("brain").innerHTML = b.healthy
? "<b class='ok'>жив</b> (" + b.url + ")"
: "<b class='crit'>не отвечает</b> (" + b.url + ") — грузится или выключен";
const e = s.ears;
if (e.state === "ok") {
document.getElementById("ears").innerHTML =
"<b class='ok'>слушают</b>" +
(e.device ? " («" + e.device + "»)" : "") +
(e.last_wake ? " — последний зов: " + e.last_wake : " — имени ещё не слышали");
} else if (e.state === "no_mic") {
document.getElementById("ears").innerHTML =
"<b class='warn'>микрофон не найден или занят</b> — воткни камеру/микрофон; " +
"служба перебирает устройства сама и проснётся" +
(e.error ? "<br><small>" + e.error + "</small>" : "");
} else if (e.state === "no_model") {
document.getElementById("ears").innerHTML =
"<b class='warn'>модель ушей не найдена</b> — нажми scripts\\85_fix_ears.bat";
} else if (e.state === "no_sounddevice") {
document.getElementById("ears").innerHTML =
"<b class='warn'>нет sounddevice</b> — pip install sounddevice в venv Марфы";
} else {
document.getElementById("ears").innerHTML =
"<b class='crit'>служба ушей не отвечает</b> — поднимается со стартом дома";
}
document.getElementById("guard").innerHTML =
"вердикт: <b class='" + (s.guard_audit_verdict === "OK" ? "ok" : "crit") + "'>" +
s.guard_audit_verdict + "</b>";
}).catch(e => {
document.getElementById("ram").textContent = "статус недоступен: " + e;
});
fetch("/api/drive").then(r => r.json()).then(d => {
const el = document.getElementById("drive");
const alive = d.drive_alive;
let html = alive
? "<b class='ok'>жива</b> — план, дневник, вопросы, чтение"
: "<b class='crit'>служба не отвечает</b> — поднимется со стартом дома";
if (d.plan && d.plan.open) {
html += "<br>План на " + d.plan.date + ": открыто " + d.plan.open + " из " + d.plan.total;
}
if (d.questions && d.questions.length) {
html += "<br><b>Хочет спросить:</b>";
d.questions.forEach(q => {
html += "<br>• " + q.text.replace(/</g, '&lt;') +
" <input id='ans-" + q.id + "' placeholder='ответ...' size='12'>" +
" <button onclick=\"answer('" + q.id + "')\">ответить</button>";
});
} else {
html += "<br>Открытых вопросов нет";
}
if (d.last_diary) {
html += "<br>Последний дневник: " + d.last_diary;
}
const lessons = d.lessons_7d || 0;
if (lessons) {
html += "<br>Уроков за неделю: " + lessons;
}
el.innerHTML = html;
}).catch(e => {
document.getElementById("drive").textContent = "стремление недоступно: " + e;
});
function answer(qid) {
const inp = document.getElementById("ans-" + qid);
const text = (inp && inp.value || "").trim();
if (!text) return;
fetch("/api/questions/answer", {
method: "POST", headers: {"Content-Type": "application/json"},
body: JSON.stringify({id: qid, text: text})
}).then(() => location.reload());
}
function applyTheme(t) {
document.body.className = (t === "light") ? "light" : "";
const b = document.getElementById("theme");
if (b) b.textContent = (t === "light") ? "ночь" : "день";
localStorage.setItem("marfa-theme", t);
}
function toggleTheme() {
applyTheme(document.body.className === "light" ? "dark" : "light");
}
applyTheme(localStorage.getItem("marfa-theme") || "dark");
</script>
</body>
</html>
"""


def _brain_health() -> dict:
    try:
        return {"healthy": BrainClient().health(), "url": config.BRAIN_URL}
    except Exception:
        return {"healthy": False, "url": config.BRAIN_URL}


def _ears_state() -> dict:
    try:
        rec = json.loads(Path(config.EARS_STATUS_FILE).read_text(encoding="utf-8"))
        return {"state": rec.get("state", "down"),
                "last_wake": rec.get("last_wake", ""),
                "device": rec.get("device", ""),
                "error": str(rec.get("error", ""))[:160],
                "ts": rec.get("ts", "")}
    except (OSError, ValueError):
        return {"state": "down", "last_wake": "", "device": "", "error": "", "ts": ""}


@app.get("/health")
def health():
    return jsonify({"status": "ok", "port": PORT_WEB})


@app.get("/api/health")
def api_health():
    from core.eyes import health_cached
    return jsonify({
        "status": "ok",
        "port": PORT_WEB,
        "panel": True,
        "brain": _brain_health()["healthy"],
        "eyes": health_cached(),
    })


@app.get("/api/eyes")
def api_eyes():
    from core.eyes import glance_with_preview
    try:
        return jsonify(glance_with_preview())
    except Exception as e:
        return jsonify({"ok": False, "error": "глаза не смогли: %s" % e})


@app.get("/api/status")
def api_status():
    ram = RAMMonitor().sample()
    return jsonify({
        "ram": ram,
        "brain": _brain_health(),
        "ears": _ears_state(),
        "guard_audit_verdict": audit()["verdict"],
    })


@app.get("/")
def panel():
    return PANEL_HTML


def _turn_meta(reply, secs: float) -> dict:
    tok = None
    ptok = None
    if isinstance(getattr(reply, "meta", None), dict):
        try:
            tok = int(reply.meta.get("tok")) or None
        except (TypeError, ValueError):
            tok = None
        try:
            ptok = int(reply.meta.get("ptok")) or None
        except (TypeError, ValueError):
            ptok = None
    meta = {"secs": secs, "src": reply.source}
    if tok:
        meta["tok"] = tok
    if ptok:
        meta["ptok"] = ptok
    return meta


def _handle_file(data: dict, session: str) -> str:
    """Обработка прикреплённого файла. Возвращает текст для промпта или пустую строку."""
    file_b64 = data.get("file_b64")
    file_name = data.get("file_name", "")
    file_is_text = data.get("file_is_text", False)
    if not file_b64 or not file_name:
        return ""
    try:
        upload_dir = Path("data/uploads") / session
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(c for c in file_name if c.isalnum() or c in "._- ")
        file_path = upload_dir / safe_name
        raw = base64.b64decode(file_b64)
        file_path.write_bytes(raw)
        if file_is_text:
            try:
                content = raw.decode("utf-8", errors="replace")
                if len(content) > 4000:
                    content = content[:4000] + "\n... (обрезано)"
                return f"\n[ФАЙЛ {file_name}]:\n{content}\n"
            except Exception:
                return f"\n[ФАЙЛ {file_name}]: не удалось прочитать как текст ({len(raw)} байт)\n"
        else:
            return f"\n[ФАЙЛ {file_name}]: бинарный, {len(raw)} байт. Сохранён, но я не умею смотреть такие файлы.\n"
    except Exception as e:
        return f"\n[ФАЙЛ {file_name}]: ошибка приёма — {e}\n"


def _complete_turn(session: str, text: str, reply, secs: float) -> dict:
    meta = _turn_meta(reply, secs)

    # --- SAMODIAGNOSTIKA: проверка повтора ---
    history_texts = [t["text"] for t in DIALOGS.turns(session) if t["role"] == "assistant"][-5:]
    repeat_check = check_repeat(session, reply.text, history_texts)
    if repeat_check["is_repeat"]:
        reply.text = repeat_reply()
        reply.source = "repeat_guard"
    # -----------------------------------------

    DIALOGS.append(session, "user", text)
    DIALOGS.append(session, "assistant", reply.text, meta=meta)

    # --- ПАМЯТЬ ДОМА ---
    try:
        ctx = load_context(session)
        old_summary = ctx.get("summary", "")
        new_summary = f"{old_summary}\n> {text} -> {reply.text}".strip()
        if len(new_summary) > 2000:
            new_summary = new_summary[-2000:]
        save_context(session, new_summary, ctx.get("turns_count", 0) + 1)
    except Exception:
        pass
    # -------------------

    try:
        from core import voice as _voice_mod
        if _voice_mod.out_enabled():
            _voice_mod.speak_async(reply.text)
    except Exception:
        pass

    tok = meta.get("tok")
    ptok = meta.get("ptok")
    return {"reply": reply.text, "html": to_safe_html(reply.text),
            "session": session, "secs": secs,
            "source": reply.source, "tok": tok, "ptok": ptok,
            "source_label": progress.source_label(reply.source)}


@app.post("/api/chat")
def api_chat():
    data = request.get_json(force=True, silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text and not data.get("file_b64"):
        return jsonify({"error": "empty"}), 400
    try:
        session = _safe_session(str(data.get("session") or "default"))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    ctx = load_context(session)
    memory_prefix = ""
    if ctx.get("summary"):
        memory_prefix = f"[КОНТЕКСТ ПАМЯТИ]: {ctx['summary']}\n\n"
    memory_prefix += "[ПРАВИЛО R4]: Не повторяй свои предыдущие ответы дословно. Если мысль уже высказана — скажи об этом прямо или углуби её.\n\n"

    file_info = _handle_file(data, session)

    history = DialogStore.render_messages(DIALOGS.unified_turns(session))
    if memory_prefix:
        history.insert(0, {"role": "system", "content": memory_prefix})
    if file_info:
        history.append({"role": "user", "content": file_info})

    progress.begin(session)
    t0 = time.time()
    try:
        reply = Agent().handle(text or "(файл без текста)", history=history)
    except Exception as e:
        progress.finish(source="")
        return jsonify({"reply": "Ошибка: " + str(e)}), 500
    secs = round(time.time() - t0, 1)
    progress.finish(secs=secs, source=reply.source)
    return jsonify(_complete_turn(session, text, reply, secs))


@app.post("/api/chat/stream")
def api_chat_stream():
    data = request.get_json(force=True, silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text and not data.get("file_b64"):
        return jsonify({"error": "empty"}), 400
    try:
        session = _safe_session(str(data.get("session") or "default"))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    ctx = load_context(session)
    memory_prefix = ""
    if ctx.get("summary"):
        memory_prefix = f"[КОНТЕКСТ ПАМЯТИ]: {ctx['summary']}\n\n"
    memory_prefix += "[ПРАВИЛО R4]: Не повторяй свои предыдущие ответы дословно. Если мысль уже высказана — скажи об этом прямо или углуби её.\n\n"

    file_info = _handle_file(data, session)

    history = DialogStore.render_messages(DIALOGS.unified_turns(session))
    if memory_prefix:
        history.insert(0, {"role": "system", "content": memory_prefix})
    if file_info:
        history.append({"role": "user", "content": file_info})

    events: "_queue.Queue" = _queue.Queue()
    _DONE = object()

    def _listener(kind: str, payload) -> None:
        events.put((kind, payload))

    def _worker() -> None:
        try:
            progress.begin(session)
            t0 = time.time()
            reply = Agent().handle(text or "(файл без текста)", history=history)
            secs = round(time.time() - t0, 1)
            progress.finish(secs=secs, source=reply.source)
            _listener("final", _complete_turn(session, text, reply, secs))
        except Exception as e:
            try:
                progress.finish(source="")
            except Exception:
                pass
            _listener("error", str(e))
        finally:
            progress.unsubscribe(_listener)
            events.put(_DONE)

    progress.subscribe(_listener)
    th = threading.Thread(target=_worker, daemon=True, name="marfa-stream-turn")
    th.start()

    hard_cap = max(360.0, 2 * getattr(config, "BRAIN_TIMEOUT_SEC", 300))

    def _gen():
        deadline = time.time() + hard_cap
        while True:
            try:
                item = events.get(timeout=max(1.0, deadline - time.time()))
            except _queue.Empty:
                yield "data: %s\n\n" % json.dumps({"type": "error", "error": "стрим завис"}, ensure_ascii=False)
                return
            if item is _DONE:
                return
            kind, payload = item
            if kind == "final":
                body = dict(payload)
                body["type"] = "final"
            elif kind == "error":
                body = {"type": "error", "error": str(payload)}
            else:
                body = {"type": kind, "text": str(payload)}
            yield "data: %s\n\n" % json.dumps(body, ensure_ascii=False)

    return Response(stream_with_context(_gen()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/progress")
def api_progress():
    sid = str(request.args.get("session") or "")
    try:
        sid = _safe_session(sid)
    except ValueError:
        sid = ""
    return jsonify(progress.snapshot(sid))


@app.get("/api/reminders")
def api_reminders():
    try:
        from core import reminders
        note = reminders.due_note()
        active = reminders.render_active()
        return jsonify({"note": note, "active": active})
    except Exception as e:
        return jsonify({"note": "", "active": "",
                        "error": "%s: %s" % (type(e).__name__, e)})


@app.get("/api/voice")
def api_voice():
    after = request.args.get("after", -1, type=int)
    if after is None:
        after = -1
    try:
        from sensors import ear_bridge
        data = ear_bridge.voice_recent(after=after)
        turns = []
        for t in data.get("turns") or []:
            if not isinstance(t, dict):
                continue
            rec = dict(t)
            if rec.get("event") == "exchange":
                rec["html"] = to_safe_html(str(rec.get("answer") or ""))
                rec["src_label"] = (
                    progress.source_label(str(rec.get("src") or ""))
                    if rec.get("secs") is not None else "")
            turns.append(rec)
        return jsonify({"seq": int(data.get("seq") or 0), "turns": turns,
                        "busy": bool(ear_bridge.voice_busy())})
    except Exception as e:
        return jsonify({"seq": after, "turns": [], "busy": False,
                        "error": "%s: %s" % (type(e).__name__, e)})


@app.get("/api/dialog/<session>")
def api_dialog(session):
    try:
        sid = _safe_session(session)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    turns = DIALOGS.turns(sid)
    out = []
    for t in turns:
        meta = t.get("meta") if isinstance(t.get("meta"), dict) else {}
        tok = meta.get("tok")
        ptok = meta.get("ptok")
        out.append({"role": t["role"], "text": t["text"],
                    "html": to_safe_html(t["text"]) if t["role"] == "assistant" else "",
                    "secs": meta.get("secs"),
                    "tok": int(tok) if isinstance(tok, (int, float)) else None,
                    "ptok": int(ptok) if isinstance(ptok, (int, float)) else None,
                    "src_label": progress.source_label(str(meta.get("src", "")))
                    if meta.get("secs") is not None else ""})
    return jsonify({"session": sid, "turns": out})


@app.get("/api/context/<session>")
def api_context(session):
    """Чтение контекста сессии — для клиента (Ctrl+S в чате)."""
    try:
        sid = _safe_session(session)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    ctx = load_context(sid)
    return jsonify({"session": sid, "context": ctx})


# ---------- Круг Д: стремление ----------
def _drive_alive() -> bool:
    try:
        rec = json.loads(Path(config.DRIVE_STATUS_FILE).read_text(encoding="utf-8"))
        ts = dt.datetime.fromisoformat(rec["ts"])
        return (dt.datetime.now() - ts).total_seconds() <= 180
    except (OSError, ValueError, KeyError):
        return False


@app.get("/api/drive")
def api_drive():
    from core.autonomy import DayPlanner
    from core.diary import Diary
    from evolution.journal import digest as journal_digest
    plan = DayPlanner().load_plan() or {}
    tasks = [t for t in plan.get("tasks", []) if isinstance(t, dict)]
    open_n = sum(1 for t in tasks if t.get("status") != "done")
    try:
        lessons = sum(journal_digest(7).values())
    except Exception:
        lessons = 0
    return jsonify({
        "drive_alive": _drive_alive(),
        "plan": {"date": plan.get("date", ""), "total": len(tasks),
                 "open": open_n,
                 "titles": [t.get("title", "") for t in tasks
                            if t.get("status") != "done"][:8]},
        "questions": QuestionBank().open_items(),
        "last_diary": Diary().last_diary(),
        "lessons_7d": lessons,
    })


@app.post("/api/questions/answer")
def api_questions_answer():
    data = request.get_json(force=True, silent=True) or {}
    qid = str(data.get("id") or "").strip()
    text = str(data.get("text") or "").strip()
    if not qid or not text:
        return jsonify({"error": "нужны id и text"}), 400
    item = QuestionBank().answer(qid, text)
    if item is None:
        return jsonify({"error": "вопрос не найден или уже закрыт"}), 404
    try:
        from core.memory import Memory
        Memory().remember("Илья ответил на «%s»: %s" % (item["text"], text),
                          tags=["ответ"], importance=3.5)
    except Exception:
        pass
    return jsonify({"ok": True, "question": item["text"], "answer": text})


@app.get("/chat")
def chat_page():
    chat_path = Path(__file__).parent / "templates" / "chat.html"
    return chat_path.read_text(encoding="utf-8")


if __name__ == "__main__":
    try:
        from evolution import lessons as _lessons
        _lessons.ensure_file()
    except Exception:
        pass
    print(f"Панель Марфы стартует на порту {PORT_WEB}")
    print(f"   Мозг: {config.BRAIN_URL}")
    print(f"   Память: data/context/ (модуль v2)")
    print(f"   Самодиагностика: core/repeat_guard.py (v2)")
    print(f"   Файлы: data/uploads/ (макс. 2 МБ)")
    app.run(host="127.0.0.1", port=PORT_WEB, debug=False)