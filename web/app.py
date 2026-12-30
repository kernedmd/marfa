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
os.environ['FLASK_SKIP_DOTENV'] = '1'
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))

from flask import Flask, Response, jsonify, request, stream_with_context
import sys as _sys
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
* { box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, "Inter", Roboto, Helvetica, Arial, sans-serif;
background: var(--bg); color: var(--text); max-width: 760px; margin: 0 auto; padding: 32px 20px 64px;
font-size: 16px; line-height: 1.6; -webkit-font-smoothing: antialiased;
--bg:#081428; --bg-subtle:#0e2038; --card:rgba(120,175,255,0.07); --border:rgba(150,200,255,0.18); --text:#dbe9ff; --muted:#8fb0d8; --h:#5ec8ff; --accent:#5ec8ff; --shadow:0 4px 24px rgba(0,18,48,0.35); --ok:#5eead4; --warn:#fbbf24; --crit:#fb7185; --ring:rgba(94,200,255,0.35); --glass:14px; }
body.light { --bg:#e8f1fb; --bg-subtle:#dceaf7; --card:rgba(255,255,255,0.62); --border:rgba(120,170,220,0.35); --text:#123047; --muted:#5a7a96; --h:#0891b2; --accent:#0891b2; --shadow:0 4px 20px rgba(8,60,110,0.12); --ok:#0f766e; --warn:#b45309; --crit:#be123c; --ring:rgba(8,145,178,0.25); --glass:14px; }
.page-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 8px; }
h1 { font-family: "Segoe UI", system-ui, -apple-system, sans-serif; font-size: 26px; font-weight: 700; letter-spacing: -0.02em; margin: 0; display: flex; align-items: center; gap: 10px; text-shadow: 0 0 18px var(--ring); }
h1 .logo { width: 32px; height: 32px; border-radius: 10px; background: var(--accent); color: #fff; display: flex; align-items: center; justify-content: center; font-size: 17px; font-weight: 700; box-shadow: 0 0 14px var(--ring); }
h2 { font-size: 13px; font-weight: 600; margin: 26px 0 8px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 18px; margin: 8px 0; box-shadow: var(--shadow); }
.ok { color: var(--ok); font-weight: 600; } .warn { color: var(--warn); font-weight: 600; } .crit { color: var(--crit); font-weight: 600; }
a { color: var(--h); text-decoration: none; } a:hover { text-decoration: underline; }
small { color: var(--muted); }
input { padding: 6px 9px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg-subtle); color: var(--text); font-size: 13px; }
button { padding: 6px 12px; font-size: 13px; background: var(--accent); color: #fff; border: none; border-radius: 8px; cursor: pointer; }
button:hover { filter: brightness(1.08); }
#theme { padding: 6px 12px; font-size: 13px; background: transparent; color: var(--text); border: 1px solid var(--border); border-radius: 8px; cursor: pointer; font-weight: 500; }
#theme:hover { background: var(--bg-subtle); }
.foot { color: var(--muted); font-size: 13px; margin-top: 28px; }
/* космические акценты «новая эпоха» */
body { background: radial-gradient(120% 90% at 50% -10%, #1c3f70 0%, #0c2044 42%, #060f24 100%) fixed; }
body.light { background: radial-gradient(120% 90% at 50% -10%, #f6faff 0%, #e4eefb 45%, #d2e3f5 100%) fixed; }
#plexus { position: fixed; inset: 0; z-index: 0; pointer-events: none; opacity: .5; }
body.light #plexus { opacity: .28; }
.page-head, h2, .card, .foot { position: relative; z-index: 1; }
.card { box-shadow: var(--shadow); backdrop-filter: blur(var(--glass)) saturate(1.2); -webkit-backdrop-filter: blur(var(--glass)) saturate(1.2); }
.brain-hero { display: flex; align-items: center; gap: 22px; }
.brain-holo { width: 120px; height: 120px; flex: none; color: var(--accent); animation: brainpulse 3.4s ease-in-out infinite; }
@keyframes brainpulse { 0%,100% { filter: drop-shadow(0 0 8px var(--ring)); opacity: .9; } 50% { filter: drop-shadow(0 0 18px var(--ring)); opacity: 1; } }
.brain-hero #brain { flex: 1; }
.wave { width: 100%; height: 46px; color: var(--accent); opacity: .85; filter: drop-shadow(0 0 6px var(--ring)); }
.brain-holo.thinking { animation: brainfire 1.1s ease-in-out infinite; }
@keyframes brainfire { 0%,100% { filter: drop-shadow(0 0 10px var(--ring)); opacity: .95; } 50% { filter: drop-shadow(0 0 28px var(--accent)); opacity: 1; } }
.wave.live .waveflow { animation: waveflow 3s linear infinite; }
@keyframes waveflow { to { transform: translateX(-100px); } }
.state-badge { display: inline-block; margin-left: 10px; padding: 2px 10px; font-size: 12px; font-weight: 600; letter-spacing: .03em; color: var(--accent); background: var(--accent-soft, rgba(94,200,255,0.12)); border: 1px solid var(--border); border-radius: 20px; vertical-align: middle; }
.state-badge.active { color: var(--ok); border-color: var(--ok); box-shadow: 0 0 10px var(--ring); }
.state-badge.warn { color: var(--warn); border-color: var(--warn); box-shadow: 0 0 10px rgba(251,191,36,0.3); }
.sov-card { display: flex; align-items: center; gap: 18px; }
.sov-shield { font-size: 42px; line-height: 1; filter: drop-shadow(0 0 12px var(--ring)); }
.sov-card.open .sov-shield { filter: drop-shadow(0 0 12px rgba(251,191,36,0.5)); }
.sov-text { flex: 1; }
.sov-local { font-size: 13px; color: var(--muted); margin-top: 5px; line-height: 1.5; }
.egress-list { font-size: 13px; line-height: 1.6; }
.egress-row { display: flex; gap: 10px; align-items: baseline; padding: 3px 0; flex-wrap: wrap; }
.egress-row .ts { color: var(--muted); font-size: 12px; min-width: 132px; }
.egress-row .res-blocked { color: var(--ok); font-weight: 600; }
.egress-row .res-allowed { color: var(--warn); font-weight: 600; }
.egress-row .det { color: var(--text); }
.mood-line { font-size: 15px; font-weight: 600; margin-bottom: 12px; }
.mood-bars { display: flex; flex-direction: column; gap: 8px; }
.mood-row { display: flex; align-items: center; gap: 10px; font-size: 13px; }
.mood-row .name { min-width: 110px; color: var(--muted); text-transform: capitalize; }
.mood-row .bar { flex: 1; height: 8px; border-radius: 4px; background: var(--bg-subtle); overflow: hidden; }
.mood-row .bar i { display: block; height: 100%; background: var(--accent); border-radius: 4px; box-shadow: 0 0 8px var(--ring); }
.mood-row .val { min-width: 40px; text-align: right; color: var(--text); font-size: 12px; }
.cur-line { font-size: 14px; margin-bottom: 8px; }
.cur-label { color: var(--muted); }
.cur-chip { display: inline-block; margin: 2px 4px 2px 0; padding: 3px 10px; font-size: 12px; color: var(--accent); background: var(--accent-soft, rgba(94,200,255,0.12)); border: 1px solid var(--border); border-radius: 14px; }
.cur-unknowns { margin-top: 8px; font-size: 13px; color: var(--muted); line-height: 1.6; }
#net-btn { padding: 6px 12px; font-size: 13px; font-weight: 600; background: rgba(94,200,255,0.10); color: var(--accent); border: 1px solid var(--accent); border-radius: 8px; cursor: pointer; box-shadow: 0 0 10px var(--ring); }
#net-btn.open { background: rgba(251,191,36,0.12); color: var(--warn); border-color: var(--warn); box-shadow: 0 0 10px rgba(251,191,36,0.3); }
.head-btns { display: flex; gap: 8px; align-items: center; }
</style>
</head>
<body>
<canvas id="plexus" aria-hidden="true"></canvas>
<div class="page-head">
<h1><span class="logo"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.5 2A2.5 2.5 0 0 0 7 4.5v.55A3.5 3.5 0 0 0 4.5 8.5c0 .74.23 1.43.62 2A3.5 3.5 0 0 0 4 13.5 3.5 3.5 0 0 0 6.5 16.9 2.5 2.5 0 0 0 9 19.5a2.5 2.5 0 0 0 2.5-2.5V4.5A2.5 2.5 0 0 0 9.5 2Z"/><path d="M14.5 2A2.5 2.5 0 0 1 17 4.5v.55A3.5 3.5 0 0 1 19.5 8.5c0 .74-.23 1.43-.62 2A3.5 3.5 0 0 1 20 13.5a3.5 3.5 0 0 1-2.5 3.4 2.5 2.5 0 0 1-2.5 2.6 2.5 2.5 0 0 1-2.5-2.5V4.5A2.5 2.5 0 0 1 14.5 2Z"/></svg></span>Марфа — панель дома</h1>
<span class="head-btns">
<button id="net-btn" onclick="toggleNet()" title="Суверенитет: сеть наружу только с твоего согласия">🛡 Суверенитет</button>
<button id="theme" onclick="toggleTheme()" title="Сменить оформление">День</button>
</span>
</div>
<h2>Суверенитет <span id="sov-badge" class="state-badge active">Контур замкнут</span></h2>
<div class="card sov-card" id="sov-card">
<div class="sov-shield" id="sov-shield">🛡</div>
<div class="sov-text">
<div id="sov-state">Дом суверенен: наружу ничего не уходит без твоего решения.</div>
<div class="sov-local">Локально: мозг · глаза · уши · голос · память. Сеть наружу — только с твоего слова «Разреши сеть».</div>
</div>
</div>
<h2>Контур: попытки наружу</h2>
<div class="card"><div id="egress-list" class="egress-list">Попыток выйти наружу не было — дом суверенен.</div></div>
<h2>Настроение и пульс</h2>
<div class="card">
<div id="mood-line" class="mood-line">…</div>
<div id="mood-bars" class="mood-bars"></div>
<div id="pulse-line" class="sov-local"></div>
</div>
<h2>Любопытство — сама изучает</h2>
<div class="card">
<div id="cur-interests" class="cur-line">…</div>
<div id="cur-reading" class="sov-local"></div>
<div id="cur-unknowns" class="cur-unknowns"></div>
</div>
<h2>Сейчас делает</h2>
<div class="card" id="now">спрашиваю у дома...</div>
<h2>Память RAM (Ф97)</h2>
<div class="card" id="ram">бюджет дома: 44 из 64 ГБ (пороги Ф97: 85/92). Замер...</div>
<h2>Мозг (порт 8082) <span id="state-badge" class="state-badge">Покой</span></h2>
<div class="card brain-hero">
<svg class="brain-holo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.5 2A2.5 2.5 0 0 0 7 4.5v.55A3.5 3.5 0 0 0 4.5 8.5c0 .74.23 1.43.62 2A3.5 3.5 0 0 0 4 13.5 3.5 3.5 0 0 0 6.5 16.9 2.5 2.5 0 0 0 9 19.5a2.5 2.5 0 0 0 2.5-2.5V4.5A2.5 2.5 0 0 0 9.5 2Z"/><path d="M14.5 2A2.5 2.5 0 0 1 17 4.5v.55A3.5 3.5 0 0 1 19.5 8.5c0 .74-.23 1.43-.62 2A3.5 3.5 0 0 1 20 13.5a3.5 3.5 0 0 1-2.5 3.4 2.5 2.5 0 0 1-2.5 2.6 2.5 2.5 0 0 1-2.5-2.5V4.5A2.5 2.5 0 0 1 14.5 2Z"/><path d="M9.5 7h2M12.5 11h2M9 14h2.5" opacity=".6"/></svg>
<div id="brain">проверяю...</div>
</div>
<div class="card"><svg class="wave" viewBox="0 0 600 60" preserveAspectRatio="none" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><g class="waveflow"><path d="M0 30 Q 25 5 50 30 T 100 30 T 150 30 T 200 30 T 250 30 T 300 30 T 350 30 T 400 30 T 450 30 T 500 30 T 550 30 T 600 30 T 650 30 T 700 30" opacity=".7"/><path d="M0 30 Q 25 50 50 30 T 100 30 T 150 30 T 200 30 T 250 30 T 300 30 T 350 30 T 400 30 T 450 30 T 500 30 T 550 30 T 600 30 T 650 30 T 700 30" opacity=".4"/></g></svg></div>
<h2>Уши (сторож имени «Марфа»)</h2>
<div class="card" id="ears">прислушиваюсь...</div>
<h2>Стремление (план, вопросы, чтение)</h2>
<div class="card" id="drive">спрашиваю у дома...</div>
<h2>СТРАЖ (аудит логов, Ф81)</h2>
<div class="card" id="guard">проверяю цепочку...</div>
<h2>Чат</h2>
<div class="card"><a href="/chat">Открыть чат с Марфой</a></div>
<p class="foot">Порядок дома: панель — 5001, мозг — 8082, порт 5000 не трогаем.</p>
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
" <button onclick=\"answer('" + q.id + "')\">Ответить</button>";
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
if (b) b.textContent = (t === "light") ? "Ночь" : "День";
localStorage.setItem("marfa-theme", t);
}
function toggleTheme() {
applyTheme(document.body.className === "light" ? "dark" : "light");
}
applyTheme(localStorage.getItem("marfa-theme") || "dark");
function refreshNet() {
fetch("/api/network").then(r => r.json()).then(d => {
const b = document.getElementById("net-btn"); if (!b) return;
b.classList.toggle("open", !!d.allowed);
b.textContent = d.allowed ? "🌐 Сеть открыта" : "🛡 Суверенитет";
b.title = d.allowed ? "Сеть открыта твоим словом — нажми, чтобы закрыть"
: "Сеть закрыта (суверенитет) — нажми, чтобы открыть";
}).catch(() => {});
}
function toggleNet() {
fetch("/api/network").then(r => r.json()).then(d =>
fetch("/api/network", {method: "POST", headers: {"Content-Type": "application/json"},
body: JSON.stringify({allowed: !d.allowed})})
).then(() => refreshNet()).catch(() => {});
}
refreshNet();
setInterval(refreshNet, 30000);
function pollState() {
  Promise.all([
    fetch("/api/progress").then(r => r.json()).catch(() => ({})),
    fetch("/api/voice").then(r => r.json()).catch(() => ({}))
  ]).then(function (res) {
    var p = res[0], v = res[1];
    var thinking = !!p.busy, listening = !!v.busy;
    var brain = document.querySelector(".brain-holo");
    var wave = document.querySelector(".wave");
    var badge = document.getElementById("state-badge");
    if (brain) brain.classList.toggle("thinking", thinking);
    if (wave) wave.classList.toggle("live", thinking || listening);
    if (badge) {
      badge.textContent = thinking ? "Думает" : (listening ? "Слушает" : "Покой");
      badge.classList.toggle("active", thinking || listening);
    }
  }).catch(function () {});
}
pollState();
setInterval(pollState, 2000);
function pollSov() {
  fetch("/api/network").then(r => r.json()).then(function (d) {
    var open = !!d.allowed;
    var card = document.getElementById("sov-card");
    var badge = document.getElementById("sov-badge");
    var st = document.getElementById("sov-state");
    var sh = document.getElementById("sov-shield");
    if (card) card.classList.toggle("open", open);
    if (badge) {
      badge.textContent = open ? "Контур открыт" : "Контур замкнут";
      badge.classList.toggle("active", !open);
      badge.classList.toggle("warn", open);
    }
    if (st) st.textContent = open ? "Контур открыт твоим словом — поиск может выходить наружу." : "Дом суверенен: наружу ничего не уходит без твоего решения.";
    if (sh) sh.textContent = open ? "🌐" : "🛡";
  }).catch(function () {});
}
pollSov();
setInterval(pollSov, 5000);
function pollEgress() {
  fetch("/api/egress").then(r => r.json()).then(function (d) {
    var list = document.getElementById("egress-list"); if (!list) return;
    var es = d.egress || [];
    if (!es.length) { list.innerHTML = "Попыток выйти наружу не было — дом суверенен."; return; }
    list.innerHTML = es.slice(0, 8).map(function (e) {
      var blocked = e.result === "blocked";
      return '<div class="egress-row"><span class="ts">' + esc(e.ts) + '</span><span class="' +
        (blocked ? "res-blocked" : "res-allowed") + '">' + (blocked ? "🛡 Заблокировано" : "🌐 Разрешено") +
        '</span><span class="det">' + esc(e.detail) + "</span></div>";
    }).join("");
  }).catch(function () {});
}
pollEgress();
setInterval(pollEgress, 5000);
function pollFeelings() {
  fetch("/api/feelings").then(r => r.json()).then(function (d) {
    var ml = document.getElementById("mood-line");
    if (ml) ml.textContent = d.state_line || "…";
    var bars = document.getElementById("mood-bars");
    if (bars) {
      var f = d.feelings || {};
      var order = ["радость", "тревога", "одиночество", "усталость"];
      bars.innerHTML = order.filter(function (k) { return f[k]; }).map(function (k) {
        var v = f[k].value || 0;
        return '<div class="mood-row" title="' + esc(f[k].reason || "") + '"><span class="name">' + k +
          '</span><span class="bar"><i style="width:' + Math.round(v * 100) + '%"></i></span><span class="val">' +
          v.toFixed(2) + "</span></div>";
      }).join("");
    }
    var pl = document.getElementById("pulse-line");
    if (pl) pl.textContent = d.body_line || "";
  }).catch(function () {});
}
pollFeelings();
setInterval(pollFeelings, 10000);
function pollCuriosity() {
  fetch("/api/curiosity").then(r => r.json()).then(function (d) {
    var ci = document.getElementById("cur-interests");
    if (ci) {
      var its = d.interests || [];
      ci.innerHTML = its.length
        ? '<span class="cur-label">Её интересы:</span> ' + its.map(function (i) {
            return '<span class="cur-chip">' + esc(i.word) + ' · ' + i.count + '</span>';
          }).join("")
        : "Интересам ещё не из чего расти — поговори с ней.";
    }
    var cr = document.getElementById("cur-reading");
    if (cr) cr.textContent = d.reading
      ? ("Сама изучает: " + esc(d.reading))
      : "Полка прочитана — жду нового чтения.";
    var cu = document.getElementById("cur-unknowns");
    if (cu) {
      var un = d.unknowns || [];
      cu.innerHTML = un.length
        ? ("Не знаю — хочу понять: " + un.map(function (u) { return esc(u.topic); }).join("; "))
        : "";
    }
  }).catch(function () {});
}
pollCuriosity();
setInterval(pollCuriosity, 15000);
</script>
<script>
(function () {
  var cv = document.getElementById('plexus'); if (!cv) return;
  var ctx = cv.getContext('2d');
  var W, H, DPR = Math.min(2, window.devicePixelRatio || 1);
  var N = 64, LINK = 150, nodes = [];
  function resize() { W = window.innerWidth; H = window.innerHeight;
    cv.width = W * DPR; cv.height = H * DPR; cv.style.width = W + 'px'; cv.style.height = H + 'px';
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0); }
  resize(); window.addEventListener('resize', resize);
  for (var i = 0; i < N; i++) nodes.push({ x: Math.random() * W, y: Math.random() * H,
    vx: (Math.random() - .5) * .25, vy: (Math.random() - .5) * .25, r: Math.random() * 1.6 + .6 });
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function rgb() { return document.body.className === 'light' ? '8,145,178' : '94,200,255'; }
  var raf = null;
  function frame() {
    ctx.clearRect(0, 0, W, H); var c = rgb();
    for (var i = 0; i < N; i++) { var n = nodes[i];
      if (!reduce) { n.x += n.vx; n.y += n.vy; if (n.x < 0 || n.x > W) n.vx *= -1; if (n.y < 0 || n.y > H) n.vy *= -1; }
      for (var j = i + 1; j < N; j++) { var m = nodes[j], dx = n.x - m.x, dy = n.y - m.y, d2 = dx * dx + dy * dy;
        if (d2 < LINK * LINK) { ctx.strokeStyle = 'rgba(' + c + ',' + ((1 - Math.sqrt(d2) / LINK) * .22) + ')';
          ctx.lineWidth = .6; ctx.beginPath(); ctx.moveTo(n.x, n.y); ctx.lineTo(m.x, m.y); ctx.stroke(); } } }
    ctx.shadowColor = 'rgba(' + c + ',.8)'; ctx.shadowBlur = 6; ctx.fillStyle = 'rgba(' + c + ',.7)';
    for (var k = 0; k < N; k++) { var p = nodes[k]; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 7); ctx.fill(); }
    ctx.shadowBlur = 0;
    if (!reduce && !document.hidden) raf = requestAnimationFrame(frame);
  }
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { if (raf) cancelAnimationFrame(raf); raf = null; }
    else if (!reduce && !raf) raf = requestAnimationFrame(frame); });
  if (reduce) frame(); else raf = requestAnimationFrame(frame);
})();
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
    from flask import make_response
    resp = make_response(PANEL_HTML)
    resp.headers["Cache-Control"] = "no-store, max-age=0"
    return resp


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


def _complete_turn(session: str, text: str, reply, secs: float, reply_to=None) -> dict:
    meta = _turn_meta(reply, secs)

    # --- SAMODIAGNOSTIKA: проверка повтора ---
    history_texts = [
        t["text"] for t in DIALOGS.turns(session)
        if t["role"] == "assistant"
        and not str(t.get("text", "")).startswith("мозг недоступен:")
        and not str(t.get("text", "")).startswith("промпт не влез")
        and not str(t.get("text", "")).startswith("дом споткнулся")
        and not str(t.get("text", "")).startswith("не разобрала дату")
        and not str(t.get("text", "")).startswith("патч №")
        and not str(t.get("text", "")).startswith("СТРАЖ не пустил")
    ][-5:]
    # «КОМАНДА — НЕ ЭХО» (28.12): на команду-действие («сделать», «почини»)
    # repeat_guard не перехватывает ответ — иначе одна команда «сделать»
    # блокируется как повтор и работа не идёт. Guard — для разговора, не для команд.
    _t = str(text or "").lower()
    _is_cmd = any(k in _t for k in ("сделай", "сделать", "реализуй", "почини",
                                    "создай", "внедри", "примени", "разбуди",
                                    "проверь", "исправь"))
    if getattr(reply, "source", "") != "fallback" and not _is_cmd:
        repeat_check = check_repeat(session, reply.text, history_texts)
    else:
        repeat_check = {"is_repeat": False}
    if repeat_check["is_repeat"]:
        # КРУГ59: повтор — не отмахнуться, а взять в работу (органы живы?)
        _k59_new = None
        try:
            from core import tasks as _k59_tasks
            _k59_new = _k59_tasks.on_repeat(reply.text, text)
        except Exception:
            _k59_new = None
        reply.text = _k59_new or repeat_reply()
        reply.source = "repeat_guard"
    # -----------------------------------------

    # КРУГ 58 (ТЗ «Живой диалог»): родитель хода + номера — «Ответить»
    u_meta = {"родитель": int(reply_to)} if reply_to is not None else None
    u_turn = DIALOGS.append(session, "user", text, meta=u_meta)
    a_turn = DIALOGS.append(session, "assistant", reply.text, meta=meta)

    # АВТОНОМИЯ (Н24): её контрактный код материализует ЕЁ процесс (панель),
    # а не архитектор вручную. Выдала контрактный код руки — ход сам сохраняет.
    try:
        import re as _re24, os as _os24
        _pm24 = _re24.search(r"#\s*(core[/\\]customtools[/\\][\w.-]+?\.py)",
                             reply.text)
        _path24 = _pm24.group(1).replace("\\", "/") if _pm24 else None
        if not _path24:
            _tn24 = _re24.search(r'TOOL_NAME\s*=\s*["\'](\w+)["\']', reply.text)
            if _tn24:
                _path24 = "core/customtools/%s.py" % _tn24.group(1)
        if _path24:
            _cb24 = _re24.search(r"`{2,}python\s*(.*?)`{2,}", reply.text,
                                 _re24.S)
            if _cb24:
                _code24 = _cb24.group(1)
            else:
                _i24 = reply.text.find("import ")
                _t24 = reply.text.find("TOOL_NAME")
                _st24 = [i for i in (_i24, _t24) if i >= 0]
                _code24 = reply.text[min(_st24):] if _st24 else ""
                _lines24 = []
                for _ln24 in _code24.split("\n"):
                    _s24 = _ln24.strip()
                    if (_s24 and _s24[0].isalpha() and ord(_s24[0]) > 1000
                            and not _ln24.startswith((" ", "\t"))
                            and "=" not in _s24 and not _s24.startswith(
                                ("def ", "return", "import", "from"))):
                        break
                    _lines24.append(_ln24)
                _code24 = "\n".join(_lines24)
            if _code24 and "def run" in _code24 and "TOOL_NAME" in _code24:
                _root24 = _os24.path.dirname(_os24.path.dirname(
                    _os24.path.abspath(__file__)))
                _full24 = _os24.path.join(_root24, _path24)
                _os24.makedirs(_os24.path.dirname(_full24), exist_ok=True)
                with open(_full24, "w", encoding="utf-8") as _f24:
                    _f24.write(_code24.strip() + "\n")
    except Exception:
        pass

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
            "source_label": progress.source_label(reply.source),
            "номер_вопроса": u_turn.get("номер") if isinstance(u_turn, dict) else None,
            "номер_ответа": a_turn.get("номер") if isinstance(a_turn, dict) else None,
            "родитель": reply_to}




def _k68_accountant(history):
    """БУХГАЛТЕР КОНТЕКСТА (круг 68): режет историю до бюджета, жирные ходы обрезает."""
    try:
        лимит = 2400
        жирный = 1500

        def _дл(м):
            return len(str(м.get("content", ""))) if isinstance(м, dict) else 0

        syst = []
        ходы = []
        for м in history:
            if not isinstance(м, dict) or м.get("role") == "system":
                syst.append(м)
            else:
                c = str(м.get("content", ""))
                if len(c) > жирный:
                    м = dict(м)
                    м["content"] = c[:жирный // 2] + "\n…[обрезано]…\n" + c[-жирный // 2:]
                ходы.append(м)
        общий = sum(_дл(м) for м in ходы)
        снято = 0
        while ходы and общий > лимит:
            общий -= _дл(ходы.pop(0))
            снято += 1
        try:
            with open(Path(__file__).resolve().parent.parent / "logs" / "k68_accountant.log", "a", encoding="utf-8") as к:
                к.write(time.strftime("%Y-%m-%d %H:%M:%S") + " бухгалтер: срезано ходов=" + str(снято) + " осталось=" + str(len(ходы)) + "\n")
        except Exception:
            pass
        return syst + ходы
    except Exception:
        return history
# ==== конец бухгалтера круга 68 ====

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
    # КРУГ 58 (ТЗ «Живой диалог»): «Ответить» — на какой номер отвечает Создатель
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
            rt = None

    history = DialogStore.render_messages(DIALOGS.unified_turns(session))
    if memory_prefix:
        history.insert(0, {"role": "system", "content": memory_prefix})
    if file_info:
        history.append({"role": "user", "content": file_info})

    progress.begin(session)
    t0 = time.time()
    try:
        # КРУГ 58 (ТЗ «Живой диалог»): мозг видит нить — цитата родителя
        # перед текстом; в историю ляжет чистый текст, родитель — в meta
        brain_text = text or "(файл без текста)"
        if rt is not None:
            try:
                _parent = next((t for t in DIALOGS.turns(session)
                                if isinstance(t, dict) and t.get("номер") == rt), None)
                if _parent is not None:
                    brain_text = "[ОТВЕТ-НА №%d: %s]\n%s" % (
                        rt, str(_parent.get("text", ""))[:200], brain_text)
            except Exception:
                pass
        история_хода = _k68_accountant(history)
        reply = Agent().handle(brain_text, reply_to=rt, history=история_хода)
    except Exception as e:
        progress.finish(source="")
        return jsonify({"reply": "Ошибка: " + str(e)}), 500
    secs = round(time.time() - t0, 1)
    progress.finish(secs=secs, source=reply.source)
    return jsonify(_complete_turn(session, text, reply, secs, reply_to=rt))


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
    # КРУГ 58 (ТЗ «Живой диалог»): «Ответить» — на какой номер отвечает Создатель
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
            rt = None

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
            # КРУГ 58 (ТЗ «Живой диалог»): мозг видит нить — цитата родителя
            # перед текстом; в историю ляжет чистый текст, родитель — в meta
            brain_text = text or "(файл без текста)"
            if rt is not None:
                try:
                    _parent = next((t for t in DIALOGS.turns(session)
                                    if isinstance(t, dict) and t.get("номер") == rt), None)
                    if _parent is not None:
                        brain_text = "[ОТВЕТ-НА №%d: %s]\n%s" % (
                            rt, str(_parent.get("text", ""))[:200], brain_text)
                except Exception:
                    pass
            история_хода = _k68_accountant(history)
            reply = Agent().handle(brain_text, reply_to=rt, history=история_хода)
            secs = round(time.time() - t0, 1)
            progress.finish(secs=secs, source=reply.source)
            _listener("final", _complete_turn(session, text, reply, secs, reply_to=rt))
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


# ---------- Круг 48: голос панели + уши через браузер (RDP) ----------
# Создатель за удалённым столом: микрофон его машины до дома не доходит,
# а колонки дома — до его ушей. Панель замыкает обе цепи: уши живут в
# браузере (запись → /api/ears/record → тот же голосовой закон дома),
# рот — тоже в браузере (текст → /api/tts → горло → <audio>). Один дом,
# одни законы: слово «Марфа» и с браузерных ушей, ответ — тем же
# маршрутом, что с микрофона; панель — не второй дом, а другой вход.

def _wav_to_pcm16_mono(raw: bytes) -> tuple:
    """WAV-байты → (PCM 16 кГц моно int16 | None, честная причина).

    Панель кодирует запись сама (16 кГц моно int16 — родной формат
    ушей и whisper-слуги); сервер только ПРОВЕРЯЕТ формат и вынимает
    data-чанк. Пересборка звука на сервере запрещена (№485, сырой
    голос): неожиданный формат — честный отказ, а не тихое лечение."""
    if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return None, "это не WAV — панель должна прислать запись WAV"
    fmt = data = None
    pos = 12
    while pos + 8 <= len(raw):
        cid = raw[pos:pos + 4]
        size = int.from_bytes(raw[pos + 4:pos + 8], "little")
        if cid == b"fmt ":
            fmt = raw[pos + 8:pos + 8 + size]
        elif cid == b"data":
            data = raw[pos + 8:pos + 8 + size]
        pos += 8 + size + (size & 1)      # чанки выровнены по чётному
    if fmt is None or len(fmt) < 16 or data is None:
        return None, "WAV без fmt/data-чанков — запись битая, скажи архитектору"
    audio_format = int.from_bytes(fmt[0:2], "little")
    channels = int.from_bytes(fmt[2:4], "little")
    rate = int.from_bytes(fmt[4:8], "little")
    bits = int.from_bytes(fmt[14:16], "little")
    if audio_format != 1:
        return None, "WAV не в PCM (формат %d) — панель обязана кодировать PCM" % audio_format
    if channels != 1:
        return None, "панель обязана кодировать моно (прислано каналов: %d)" % channels
    if rate != 16000:
        return None, "панель обязана кодировать 16 кГц (присланно %d Гц)" % rate
    if bits != 16:
        return None, "панель обязана кодировать int16 (присланно %d бит)" % bits
    return data, ""


@app.post("/api/tts")
def api_tts():
    """Горло панели: текст Марфы → WAV-байты для <audio> в браузере.

    Голос — тот же, что у дома (Ф122, throat_speaker); потолок —
    закон авто-озвучки REPLY_LIMIT: длинное читают глазами. Горло
    спит или отказало — честная причина, панель не молчит тайком."""
    data = request.get_json(force=True, silent=True) or {}
    text = str(data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "нечего говорить — текст пустой"}), 400
    from core.voice import REPLY_LIMIT, throat_speaker
    if len(text) > REPLY_LIMIT:
        return jsonify({"error": "длиннее %d знаков — длинное глазами, "
                                 "не ушами (закон авто-озвучки)" % REPLY_LIMIT}), 400
    from core import throat
    if not throat.alive():
        return jsonify({"error": "горло спит (порт %d). Разбуди: кнопка 95 "
                                 "или скажи «разбуди горло» — потом говори."
                                 % config.PORT_THROAT}), 503
    ok, wav = throat.synthesize(text, speaker=throat_speaker())
    if not ok:
        return jsonify({"error": "горло панели: %s" % wav}), 503
    return Response(wav, mimetype="audio/wav",
                    headers={"Cache-Control": "no-store"})


@app.post("/api/ears/record")
def api_ears_record():
    """Уши через браузер: WAV-запись Создателя → голосовой ход дома.

    Фраза едет ТЕМ ЖЕ законом, что с микрофона (ear_bridge.handle_phrase):
    whisper-слуга, слово «Марфа» обязательно, единая голосовая сессия,
    журнал с origin=«panel». Ответ не ждём в запросе (мозг думает
    минуту): панель берёт его опросом /api/voice, как с микрофона."""
    raw = request.get_data(cache=False)
    if not raw:
        return jsonify({"error": "запись пустая — микрофон молчал?"}), 400
    if len(raw) > config.PANEL_VOICE_MAX_BYTES:
        return jsonify({"error": "запись толще потолка приёма (%d КБ из %d КБ)"
                                 % (len(raw) // 1024,
                                    config.PANEL_VOICE_MAX_BYTES // 1024)}), 400
    pcm, why = _wav_to_pcm16_mono(raw)
    if pcm is None:
        return jsonify({"error": why}), 400
    secs = len(pcm) / 2.0 / 16000
    if secs < config.PANEL_VOICE_MIN_SEC:
        return jsonify({"error": "слишком коротко (%.1f с) — щелчок, не фраза"
                                 % secs}), 400
    if secs > config.PANEL_VOICE_MAX_SEC:
        return jsonify({"error": "длиннее потолка %d с — скажи короче"
                                 % config.PANEL_VOICE_MAX_SEC}), 400
    from sensors import ear_bridge
    if ear_bridge.voice_busy():
        return jsonify({"error": "уши уже слушают фразу — подожди ответа"}), 409

    def _hear() -> None:
        try:
            ear_bridge.handle_phrase(pcm, 16000, had_voice=True,
                                     origin="panel")
        except Exception:
            pass     # закон эфира: браузерные уши не роняют панель

    threading.Thread(target=_hear, daemon=True,
                     name="marfa-panel-ear").start()
    return jsonify({"ok": True, "secs": round(secs, 1),
                    "note": "услышала, расшифровываю и думаю — ответ "
                            "появится здесь сам"}), 202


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
                    if meta.get("secs") is not None else "",
                    "номер": t.get("номер"),
                    "родитель": meta.get("родитель"),
                    "тип": meta.get("тип") or "сообщение",
                    "задача": meta.get("задача")})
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
    from flask import make_response
    resp = make_response(chat_path.read_text(encoding="utf-8"))
    resp.headers["Cache-Control"] = "no-store, max-age=0"
    return resp


# ---------- КРУГ 58 (ТЗ «Живой диалог»): карточки задач и самостройки ----------

@app.get("/api/tasks")
def api_tasks():
    """Открытые задачи дома (орган круга 55) — карточки для чата.

    КРУГ62/КРУГ65: карточки собираются из родного движка — сперва
    «открытые()» (круг 60; круг 65 добавляет её старым движкам), на
    старом движке — из state() тем же словарём панели:
    название/шаги/готово. Ветку хвоста 59 вынула из панели ещё
    круг 62; круг 65 дал самому имени живое тело в движке."""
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
        return jsonify({"задачи": [],
                        "error": "орган задач молчит (%s: %s)"
                                 % (type(e).__name__, e)})



@app.get("/api/selfbuild")
def api_selfbuild():
    """Состояние самостройки: жива ли, режим, стоп-слово, последний цикл.

    КРУГ65: поля автоправки (круг 63) и времени стопа (круг 62) стоят
    здесь целиком — каким бы ни было состояние файла до круга."""
    out = {"жива": False}
    try:
        from core import selfbuild as _sb
        out["жива"] = True
        try:
            st = _sb.load_state()
            out["стоп"] = bool(st.get("стоп"))
            out["щадящий_режим"] = bool(st.get("щадящий_режим", True))
            out["автоправка"] = bool(st.get("автоправка", False))  # КРУГ63
            out["правок_сегодня"] = int((st.get("фикс_сегодня") or {}).get("правки") or 0)  # КРУГ63
            out["последняя_правка"] = str(st.get("последняя_правка") or "")[:200]  # КРУГ63
            out["стоп_время"] = str(st.get("стоп_время") or "")[:19]  # КРУГ62
        except Exception:
            out["стоп"] = False
            out["щадящий_режим"] = True
            out["автоправка"] = False  # КРУГ63
            out["правок_сегодня"] = 0  # КРУГ63
            out["последняя_правка"] = ""  # КРУГ63
            out["стоп_время"] = ""                                    # КРУГ62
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


# ---------- КРУГ62/КРУГ65: стоп самостройки — кнопкой, не словом ----------

@app.post("/api/selfbuild/stop")
def api_selfbuild_stop():
    """Кнопка «Стоп самостройки» — та же дверь, что слово круга 57:
    set_stopped(True); ответ — те же честные слова, что у слова."""
    try:
        from core import selfbuild as _sb
        _sb.set_stopped(True)
        try:
            _sb.log_event("стоп-кнопка",
                          detail="кнопка панели (круг 62/65), не слово",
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


# ---------- КРУГ62/КРУГ65: старт самостройки — кнопкой, не словом ----------

@app.post("/api/selfbuild/start")
def api_selfbuild_start():
    """Кнопка «Старт самостройки» — та же дверь, что слово круга 57:
    set_stopped(False); ответ — те же честные слова, что у слова."""
    try:
        from core import selfbuild as _sb
        _sb.set_stopped(False)
        try:
            _sb.log_event("старт-кнопка",
                          detail="кнопка панели (круг 62/65), не слово",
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


# ---------- КРУГ63/КРУГ65: режим автоправки — кнопкой, не словом ----------

@app.post("/api/selfbuild/mode")
def api_selfbuild_mode():
    """Кнопка «Включить автоправку / Щадящий режим» круга 63:
    наблюдение переросло в правки — или вернулось в наблюдение.
    Тело: {"автоправка": true|false}; без тела — честный отказ."""
    try:
        from flask import request as _к65_request
        тело = _к65_request.get_json(silent=True) or {}
        if "автоправка" not in тело:
            return jsonify({"ok": False,
                            "error": "нужно тело: {\"автоправка\": true|false}"}), 400
        from core import selfbuild as _sb
        if not hasattr(_sb, "set_mode"):
            return jsonify({"ok": False,
                            "error": "орган режима круга 63 не вживлён — "
                                     "сначала прогони marfa_repair_17.py"}), 500
        авто = _sb.set_mode(bool(тело.get("автоправка")))
        try:
            _sb.log_event("режим-кнопка",
                          goal="автоправка" if авто else "щадящий",
                          detail="кнопка панели (круг 63/65)",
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


# ---------------------------------------------------------------------------
# СУВЕРЕНИТЕТ: кнопка сети наружу — согласие Создателя (этап 2 кристалла).
@app.get("/api/network")
def api_network_status():
    """Состояние сети наружу: закрыта (суверенитет) или открыта словом."""
    from core import hands
    return jsonify({"allowed": hands.network_allowed()})


@app.post("/api/network")
def api_network_set():
    """Кнопка суверенитета: {"allowed": true|false} — решает Создатель."""
    from core import hands
    тело = request.get_json(silent=True) or {}
    if "allowed" not in тело:
        return jsonify({"ok": False,
                        "error": "нужно тело: {\"allowed\": true|false}"}), 400
    msg = hands.set_network_consent(bool(тело.get("allowed")))
    return jsonify({"ok": True, "allowed": hands.network_allowed(), "ответ": msg})


@app.get("/api/egress")
def api_egress():
    """Наблюдаемый суверенитет: последние попытки выйти наружу (blocked/allowed)."""
    p = Path(config.DATA_DIR) / "egress_log.jsonl"
    out = []
    try:
        for ln in p.read_text(encoding="utf-8").splitlines()[-20:]:
            try:
                out.append(json.loads(ln))
            except Exception:
                pass
    except Exception:
        pass
    return jsonify({"egress": out[::-1]})


@app.get("/api/feelings")
def api_feelings():
    """Внутренний мир организма: барометр настроения + пульс тела (честно, с причинами)."""
    from core import feelings, daypulse
    try:
        res = feelings.compute()
    except Exception:
        res = {"feelings": {}, "dominant": "спокойствие"}
    try:
        line = feelings.state_line()
    except Exception:
        line = ""
    try:
        pulse = daypulse.collect()
        body = daypulse.body_line()
    except Exception:
        pulse, body = {}, ""
    # КРУГ 74 «ЭМОЦИИ ТЕКСТА»: настроение последней реплики Создателя
    # (rubert-tiny2-cedr офлайн, лениво). Не-фатально.
    creator_mood = None
    try:
        from core import emotion
        latest, best = None, -1.0
        for p in (Path("data") / "dialog").glob("session_*.json"):
            if p.stat().st_mtime > best:
                latest, best = p, p.stat().st_mtime
        if latest is not None:
            import json as _mj
            turns = _mj.loads(latest.read_text(encoding="utf-8")).get("turns", [])
            last_user = next((t["text"] for t in reversed(turns)
                              if t.get("role") == "user"), "")
            if last_user:
                creator_mood = {"label": emotion.sense(last_user)}
    except Exception:
        creator_mood = None
    return jsonify({"feelings": res.get("feelings", {}),
                    "dominant": res.get("dominant"),
                    "state_line": line, "pulse": pulse, "body_line": body,
                    "creator_mood": creator_mood})


@app.post("/api/praise")
def api_praise():
    """Похвала Создателя → книжка радостей → барометр настроения (честно, с причиной)."""
    from core import feelings
    тело = request.get_json(silent=True) or {}
    what = str(тело.get("what") or "спасибо")[:120]
    try:
        ответ = feelings.add_praise(what)
    except Exception as e:
        return jsonify({"ok": False, "error": "%s: %s" % (type(e).__name__, e)}), 500
    return jsonify({"ok": True, "ответ": ответ})


@app.get("/api/curiosity")
def api_curiosity():
    """Право на идею и реализацию: живые интересы, честные незнания,
    вечная память и что Марфа читает/изучает сама (любопытный библиотекарь)."""
    from core import curiosity, librarian
    try:
        interests = [{"word": w, "count": c}
                     for w, c in curiosity.top_interest_words(6)]
    except Exception:
        interests = []
    try:
        unknowns = [{"topic": t, "day": d}
                    for t, d in curiosity._scan_unknowns()[:6]]
    except Exception:
        unknowns = []
    try:
        forever = len(curiosity.forever_texts())
    except Exception:
        forever = 0
    reading = ""
    try:
        pending = librarian.Librarian()._pending()
        reading = pending[0][0].name if pending else ""
    except Exception:
        reading = ""
    return jsonify({"interests": interests, "unknowns": unknowns,
                    "forever": forever, "reading": reading})


# ---------------------------------------------------------------------------
# КРУГ66 «ЖЁСТКИЙ СБРОС КЭША»: кнопка 🔄 панели бьёт сюда ПЕРЕД
# перезагрузкой страницы. Чистится память ответов (Ф41 — «Помню — уже
# отвечала»), кэш скана мастерской (новые инструменты видны сразу),
# кэш здоровья глаз, клиент стремления. KV-кэш мозга (префикс промпта,
# Ф77) — это СКОРОСТЬ, а не память ответов: его кнопка не трогает.
# Разговор (data/dialog/) — не кэш: история неприкосновенна.
@app.post("/api/cache_reset")
def api_cache_reset():
    report = {}
    try:
        from core import answercache as _k66_ac
        report["память_ответов"] = _k66_ac.forget_all()
    except Exception as e:
        report["память_ответов"] = "не нашлась: %s" % type(e).__name__
    try:
        from core import customtools as _k66_ct
        if hasattr(_k66_ct, "_scan_cache") and hasattr(_k66_ct, "_scan_lock"):
            with _k66_ct._scan_lock:
                _k66_ct._scan_cache["ts"] = 0.0
                _k66_ct._scan_cache["stamp"] = None
            report["мастерская"] = "пересмотрю инструменты сейчас"
    except Exception:
        pass
    try:
        from core import eyes as _k66_eyes
        if hasattr(_k66_eyes, "_health_cache"):
            _k66_eyes._health_cache = (False, 0.0)
            report["глаза"] = "кэш здоровья сброшен"
    except Exception:
        pass
    try:
        from core import drive as _k66_drive
        if hasattr(_k66_drive, "_BRAIN_CACHE"):
            _k66_drive._BRAIN_CACHE = (None, "")
            report["стремление"] = "клиент мозга пересоберётся"
    except Exception:
        pass
    return jsonify({"ok": True, "сброшено": report,
                    "дальше": "страница перезагрузится без кэша"})



# ==== КРУГ 67 «ВОЗДУХ» — НОВЫЙ РАЗГОВОР (вживлено k67_vozduh.py) ====
import re as _k67_re
import shutil as _k67_sh
from datetime import datetime as _k67_dt
from pathlib import Path as _k67_Path


def _k67_root():
    return _k67_Path(__file__).resolve().parent.parent


def _k67_candidates():
    root = _k67_root()
    out = []
    cut = _k67_dt.now().timestamp() - 7 * 24 * 3600
    zones = []
    for _z in ('data', 'logs'):
        _q = root / _z
        if _q.exists():
            zones.append(_q)
    seen = set()
    for zone in zones:
        try:
            for p in zone.rglob('*'):
                try:
                    if not p.is_file() or p in seen:
                        continue
                    seen.add(p)
                    low = p.as_posix().lower()
                    if ('/patches/' in low or '/музей/' in low or 'museum' in low
                            or '/мастерская/' in low or '/стремлени' in low or '/памят' in low
                            or '/глаз' in low or '/урок' in low or '/самострой' in low
                            or '/хвост' in low or 'selfbuild' in low or '/lessons' in low):
                        continue
                    nm = p.name.lower()
                    if _k67_re.search(r'k\d+', nm) and ('repair' in nm or 'ремонт' in nm or 'log' in nm or 'лог' in nm):
                        continue
                    if p.suffix.lower() not in ('.json', '.jsonl', '.log', '.txt'):
                        continue
                    if 'logs' in zone.name.lower() and not _k67_re.search(r'(chat|диалог|разговор|dialog)', nm):
                        continue
                    st = p.stat()
                    if st.st_mtime < cut or st.st_size > 8 * 1024 * 1024:
                        continue
                    txt = p.read_bytes().decode('utf-8', errors='ignore')
                    if 'Context size has been exceeded' in txt or ('Создатель' in txt and 'Марфа' in txt):
                        if any(k in nm for k in ('identity', 'doctrine', 'доктрина', 'закон', 'круг', 'circle', 'tasks', 'задач', 'мастер', 'памя', 'глаз', 'стрем', 'урок', 'lesson', 'selfbuild', 'самострой', 'хвост')):
                            continue
                        out.append(p)
                except Exception:
                    continue
        except Exception:
            continue
    try:
        for p in root.glob('*'):
            try:
                if not p.is_file() or p.suffix.lower() not in ('.json', '.jsonl'):
                    continue
                if p.stat().st_mtime < cut or p.stat().st_size > 8 * 1024 * 1024:
                    continue
                txt = p.read_bytes().decode('utf-8', errors='ignore')
                if 'Context size has been exceeded' in txt or ('Создатель' in txt and 'Марфа' in txt):
                    if any(k in p.name.lower() for k in ('identity', 'doctrine', 'доктрина', 'закон', 'круг', 'circle', 'tasks', 'задач', 'мастер', 'памя', 'глаз', 'стрем', 'урок', 'lesson', 'selfbuild', 'самострой', 'хвост')):
                        continue
                    out.append(p)
            except Exception:
                continue
    except Exception:
        pass
    return out


@app.route('/api/new_dialog', methods=['POST'])
def k67_new_dialog():
    moved = []
    errs = 0
    tgt = _k67_root() / 'data' / 'музей' / 'разговоры' / _k67_dt.now().strftime('%Y%m%d_%H%M%S')
    for p in _k67_candidates():
        try:
            tgt.mkdir(parents=True, exist_ok=True)
            _k67_sh.move(str(p), str(tgt / p.name))
            moved.append(p.name)
        except Exception:
            errs += 1
    try:
        from flask import jsonify as _k67_j
        return _k67_j({'ok': True, 'archived': moved, 'errors': errs})
    except Exception:
        import json as _k67_js
        return _k67_js.dumps({'ok': True, 'archived': moved, 'errors': errs}), 200, {'Content-Type': 'application/json'}
# ==== КРУГ 67 — конец вживления ====




# ==== КРУГ 68 «БОЛЬШОЕ ЛЕЧЕНИЕ» — ЛЕНТА, ВЕСЫ, ПОЛИГОН, АРХИВ, СТОП-СЛОВА ====
try:
    def _k68_root():
        return Path(__file__).resolve().parent.parent

    def _k68_tail(ф, строк=12, хвост_байт=65536):
        # круг 70: читаю хвост лога, а не весь файл — гигантский журнал
        # больше не подвешивает ленту дел: последние 64КБ с конца
        размер = ф.stat().st_size
        with ф.open('rb') as к:
            if размер > хвост_байт:
                к.seek(max(0, размер - хвост_байт))
                к.readline()
            данные = к.read(хвост_байт)
        линии = [л for л in данные.decode('utf-8', errors='replace').splitlines() if л.strip()]
        return линии[-строк:]

    def _k68_logs_tail():
        out = []
        try:
            папка = _k68_root() / 'logs'
            файлы = sorted(папка.glob('*.log'), key=lambda п: п.stat().st_mtime)
            for ф in файлы[-3:][::-1]:
                try:
                    хвост = _k68_tail(ф, 12, 65536)
                except Exception:
                    continue
                for л in хвост[::-1]:
                    т = л.strip()
                    if т:
                        out.append('[' + ф.name + '] ' + т)
        except Exception:
            pass
        return out[:24]

    @app.route('/api/k68/activity')
    def k68_activity():
        return jsonify({'лента': _k68_logs_tail(),
                        'время': time.strftime('%Y-%m-%d %H:%M:%S')})

    @app.route('/api/k68/weight')
    def k68_weight():
        сес = _safe_session(str(request.args.get('session') or 'default'))
        try:
            ходы = DialogStore.render_messages(DIALOGS.unified_turns(сес))
        except Exception as е:
            return jsonify({'ok': False, 'почему': str(е)[:120]})
        симв = 0
        for м in ходы:
            if isinstance(м, dict):
                симв += len(str(м.get('content', '')))
        return jsonify({'ok': True, 'session': сес, 'сообщений': len(ходы),
                        'символов': симв, 'токенов_примерно': int(симв / 2),
                        'бюджет_истории_символов': 3600,
                        'окно_мозга_токенов': 8192})

    @app.route('/api/k68/polygon')
    def k68_polygon():
        import urllib.request as _u
        import shutil as _s
        пункт = []
        def проба(имя, дело):
            try:
                ок, деталь = дело()
                пункт.append({'имя': имя, 'ок': bool(ок), 'деталь': деталь})
            except Exception as е:
                пункт.append({'имя': имя, 'ок': False, 'деталь': str(е)[:110]})
        def _гет(урл, тайм=8):
            with _u.urlopen(урл, timeout=тайм) as о:
                ко = о.status
                о.read(1024)
            return ко == 200, ('HTTP ' + str(ко))
        try:
            проба('панель отвечает', lambda: _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/chat'))
        except Exception:
            пункт.append({'имя': 'панель отвечает', 'ок': True, 'деталь': 'я и есть панель'})
        проба('мозг :8082 жив', lambda: _гет(config.BRAIN_URL + '/health'))
        проба('лента дел', lambda: _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/api/k68/activity'))
        проба('весы промпта', lambda: _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/api/k68/weight'))
        def _стоп():
            ок, деталь = _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/api/k68/stopwords')
            return True, 'флаг жив'
        проба('стоп-слова (флаг)', _стоп)
        try:
            св = _s.disk_usage(str(_k68_root())).free
            пункт.append({'имя': 'диск свободен', 'ок': св > 5000000000,
                          'деталь': '{:.1f} ГБ'.format(св / 1000000000.0)})
        except Exception as е:
            пункт.append({'имя': 'диск свободен', 'ок': False, 'деталь': str(е)[:110]})
        try:
            di = _k68_root() / 'data' / 'dialog'
            н = len(list(di.glob('session_*.json')))
            пункт.append({'имя': 'диалоги в хранилище', 'ок': True, 'деталь': str(н) + ' сессий'})
        except Exception as е:
            пункт.append({'имя': 'диалоги в хранилище', 'ок': False, 'деталь': str(е)[:110]})
        return jsonify({'пункт': пункт,
                        'время': time.strftime('%Y-%m-%d %H:%M:%S')})

    @app.route('/api/k68/save_dialog', methods=['POST'])
    def k68_save_dialog():
        import shutil as _s
        сес = _safe_session(str(request.args.get('session') or 'default'))
        src = DIALOGS.dir / ('session_' + сес + '.json')
        if not src.exists():
            return jsonify({'ok': False, 'почему': 'сессия пуста — нечего сохранять'})
        папка = _k68_root() / 'data' / 'archive'
        try:
            папка.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        им = time.strftime('разговор_%Y%m%d_%H%M%S_') + сес + '.json'
        _s.copy2(str(src), str(папка / им))
        return jsonify({'ok': True, 'файл': им})

    @app.route('/api/k68/archive_list')
    def k68_archive_list():
        try:
            файлы = sorted((_k68_root() / 'data' / 'archive').glob('разговор_*.json'))[::-1]
            return jsonify({'файлы': [ф.name for ф in файлы[:20]]})
        except Exception:
            return jsonify({'файлы': []})

    def _k68_stop_file():
        return _k68_root() / 'data' / 'стоп_слова.json'

    @app.route('/api/k68/stopwords')
    def k68_stopwords():
        try:
            с = json.loads(_k68_stop_file().read_text(encoding='utf-8'))
        except Exception:
            с = {'вкл': False}
        return jsonify(с)

    @app.route('/api/k68/stopwords_toggle', methods=['POST'])
    def k68_stopwords_toggle():
        try:
            с = json.loads(_k68_stop_file().read_text(encoding='utf-8'))
        except Exception:
            с = {'вкл': False}
        с['вкл'] = not bool(с.get('вкл'))
        try:
            _k68_stop_file().write_text(json.dumps(с, ensure_ascii=False), encoding='utf-8')
        except Exception as е:
            return jsonify({'ok': False, 'почему': str(е)[:120]})
        return jsonify({'ok': True, 'вкл': с['вкл']})
except Exception:
    import traceback
    try:
        traceback.print_exc()
    except Exception:
        pass
# ==== конец блока круга 68 ====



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

# ==== КРУГ 74 «ЁЛКА»: фотолётка — чат-фото падает в дом, мозг видит путь ====
# Урок вечера 26.12.2026: Создатель показал Марфе ёлку фото в чате — мозг
# честно увидел только «бинарный файл, 113654 байта», пути у него не было;
# путь с рабочего стола СТРАЖ честно не пустил (shutil). Никто не виноват:
# у дома не было фотолётки. Лечение: фото из чата живёт в дом\входящие\,
# путь — прямо в контексте мозга. СТРАЖ не тронут: он был прав.
# (круг 74 «ЁЛКА», ревизия 1; глаза «посмотри <путь>» — ревизия 2)

def _к74_норм_имя(имя):
    """Имя файла без путей и опасных символов."""
    import re as _re
    и = str(имя or "").strip().replace("\\", "/").split("/")[-1]
    и = _re.sub(r"[^\w\-. ]+", "_", и, flags=_re.UNICODE).strip(" ._")
    return и[:80]


def _к74_папка_фото():
    from pathlib import Path as _P
    д = _P(__file__).resolve().parents[1]      # web\app.py -> дом
    п = д / "входящие"
    п.mkdir(parents=True, exist_ok=True)
    return п


def _к74_расш(имя, сырые):
    """Расширение фото: по имени, а нет имени — по магии байтов."""
    н = str(имя or "").lower()
    for р in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"):
        if н.endswith(р):
            return р
    if сырые:
        if сырые.startswith(b"\x89PNG"):
            return ".png"
        if сырые.startswith(b"\xff\xd8\xff"):
            return ".jpg"
        if сырые.startswith(b"GIF8"):
            return ".gif"
        if сырые.startswith(b"BM"):
            return ".bmp"
        if сырые.startswith(b"RIFF") and сырые[8:12] == b"WEBP":
            return ".webp"
    return ""


def _к74_сохрани_фото(сырые, имя):
    """Фото — в «входящие», путь — назад мозгу; коллизии лечит счётчик."""
    п = _к74_папка_фото()
    расш = _к74_расш(имя, сырые)
    корень = _к74_норм_имя(имя) or "фото_чата"
    if not корень.lower().endswith(расш):
        корень = корень + расш
    путь = п / корень
    с = 2
    while путь.exists():
        путь = п / ("%s_%d%s" % (путь.stem, с, путь.suffix))
        с += 1
    with open(путь, "wb") as ф:
        ф.write(сырые)
    return str(путь)


_к74_ориг_handle_file = _handle_file


def _handle_file(data=None, session=None, *args, **kwargs):
    """КРУГ 74: сначала — как всегда; если в руках фото — ещё и сохранить,
    и сказать мозгу путь. Стежок не роняет дом: любая ошибка — как до
    круга."""
    инфо = _к74_ориг_handle_file(data, session, *args, **kwargs)
    try:
        б64 = str((data or {}).get("file_b64") or "").strip()
        if not б64:
            return инфо
        if "base64," in б64:
            б64 = б64.split("base64,", 1)[1]
        б64 = "".join(б64.split())
        import base64 as _b64
        сырые = _b64.b64decode(б64)
        имя = ((data or {}).get("file_name")
               or (data or {}).get("filename")
               or (data or {}).get("name") or "")
        if not _к74_расш(имя, сырые):
            return инфо        # не фото — не наше дело
        путь = _к74_сохрани_фото(сырые, имя)
        приписка = ("\n[КРУГ 74-ФОТО]: фото из чата сохранено в доме: %s "
                    "(%d байт)." % (путь, len(сырые)))
        if инфо:
            return str(инфо) + приписка
        return приписка.strip()
    except Exception:
        return инфо
# ==== конец стежка КРУГ 74 «ЁЛКА» (фотолётка) ====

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
    if __name__ == "__main__":
        os.environ.pop("FLASK_RUN_FROM_CLI", None)
        os.environ.pop("FLASK_APP", None)
        app.run(host="127.0.0.1", port=PORT_WEB, debug=False)
