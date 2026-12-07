# -*- coding: utf-8 -*-
"""web/app.py — ПАНЕЛЬ ДОМА.
Чистая версия 08.12.2026. Интеграция: Память v2 + Самодиагностика v2 + R4 + Файлы.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import queue as _queue
import threading
import datetime as dt
import json
import time
import base64

from flask import Flask, Response, jsonify, request, stream_with_context, send_from_directory

from core import config, progress
from core.agent import Agent
from core.brain import BrainClient
from core.context_memory import load_context, save_context
from core.repeat_guard import check_repeat, repeat_reply
from core.dialog import DialogStore, _safe_session
from safety.log_audit import audit
from sensors.monitor import RAMMonitor
from web.markdown_render import to_safe_html

app = Flask(__name__)
PORT_WEB = config.PORT_WEB
DIALOGS = DialogStore()

from core import quiet as _quiet
_quiet.apply_saved()

PANEL_HTML = """
Марфа — панель дома
[Открыть чат с Марфой](/chat)
Порядок дома: панель — 5001, мозг — 8082.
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


@app.get("/chat")
def chat_page():
    templates_dir = Path(__file__).parent / "templates"
    return send_from_directory(templates_dir, "chat.html")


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
        return jsonify({"note": "", "active": "", "error": "%s: %s" % (type(e).__name__, e)})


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
                rec["src_label"] = progress.source_label(str(rec.get("src") or "")) if rec.get("secs") is not None else ""
            turns.append(rec)
        return jsonify({"seq": int(data.get("seq") or 0), "turns": turns, "busy": bool(ear_bridge.voice_busy())})
    except Exception as e:
        return jsonify({"seq": after, "turns": [], "busy": False, "error": "%s: %s" % (type(e).__name__, e)})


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
                    "src_label": progress.source_label(str(meta.get("src", ""))) if meta.get("secs") is not None else ""})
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


def _drive_alive() -> bool:
    try:
        rec = json.loads(Path(config.DRIVE_STATUS_FILE).read_text(encoding="utf-8"))
        ts = dt.datetime.fromisoformat(rec["ts"])
        return (dt.datetime.now() - ts).total_seconds() < 90
    except Exception:
        return False


@app.get("/api/drive")
def api_drive():
    alive = _drive_alive()
    return jsonify({"alive": alive, "ts": dt.datetime.now().isoformat()})


if __name__ == "__main__":
    print(f"Панель Марфы стартует на порту {PORT_WEB}")
    print(f"   Мозг: {config.BRAIN_URL}")
    print(f"   Память: data/context/ (модуль v2)")
    print(f"   Самодиагностика: core/repeat_guard.py (v2)")
    print(f"   Файлы: data/uploads/ (макс. 2 МБ)")
    app.run(host="0.0.0.0", port=PORT_WEB, debug=False)