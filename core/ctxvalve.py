# -*- coding: utf-8 -*-
r"""core/ctxvalve.py — Ф185 «КРАН» (круг 31 «Живая правда»): дом спрашивает
у сервера мозга его ЖИВОЙ контекст и верит органу, а не файлу.

ЗАКОН, КОТОРЫЙ КРАН ЗАКРЫВАЕТ (№481, «честный остаток» — записан в
config.py 0.3 самим домом): худший случай бюджетов 5500+1000+1700+768+200
= 9168 номинально выше 8192 — закон держался на том, что живая статика
ниже потолка. КРАН пересчитывает потолок хвоста от НАСТОЯЩЕЙ статики.

БОЛЬ, КОТОРУЮ КРАН ЛЕЧИТ (живой журнал 30.11, 19:27: «Context size has
been exceeded» дважды): закон v1.12 обновляет файлы, но не процессы.
Сервер мог остаться жить в старом узком контексте (например -c 4096),
а дом по файлам считает, что у него 8192 — и промпт влезает «на бумаге»,
но сервер отвечает 500. КРАН спрашивает у llama-server его n_ctx (GET
/props, llama-server отвечает сам — сборка дома свежая, 2025+); не
ответил — честно живём по закону дома (поведение прежнее, регрессии нет).

ДОКТРИНА: узкий сервер — не авария, а диагноз. КРАН пишет событие
«мозг-узок» (тормоз повторов журнала держит час — дребезга нет) и
говорит Создателю правду в «вес промпта» и «здоровье мозга»: перезапусти
дом — Стоп_Марфа.bat → Старт_Марфа.bat, терапия ctx 8192 дождётся.

Кэш — data\brain_ctx.json (10 минут): /props дёшев, но каждый ход
спрашивать нечестно перед CPU-мозгом; контекст меняется только со
сменой процесса, а её дом всё равно переживает перезапуском.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Optional

from core import config

CACHE_MAX_AGE_SEC = 600      # живая истина живёт 10 минут, дальше — спросить заново
MIN_TURN_CHARS = 900         # ниже этого хвост хода не режется: диета не глотает смысл
PROBE_TIMEOUT_SEC = 5        # мёртвый сервер отвечает мгновенно, живой — мгновенно тоже


def _lesson(kind: str, text: str) -> None:
    """Урок эволюционеру: тот же канал, что у всех органов дома.
    Тормоз повторов журнала (час на сорт+текст) — защита от дребезга."""
    try:
        from evolution.journal import log_lesson
        log_lesson(kind, text)
    except Exception:
        pass


def ctx_file() -> Path:
    """Кэш живой правды — лениво от DATA_DIR (закон песочницы тестов)."""
    return Path(config.DATA_DIR) / "brain_ctx.json"


def _load() -> Optional[dict]:
    try:
        rec = json.loads(ctx_file().read_text(encoding="utf-8"))
        return rec if isinstance(rec, dict) else None
    except (OSError, ValueError):
        return None


def _save(rec: dict) -> None:
    try:
        ctx_file().parent.mkdir(parents=True, exist_ok=True)
        ctx_file().write_text(json.dumps(rec, ensure_ascii=False),
                              encoding="utf-8")
    except OSError:
        pass   # кэш не дороже правды: не записался — спросим снова


def _n_ctx_from_props(data) -> Optional[int]:
    """Достать n_ctx из ответа /props llama-server. Поля — как у живого
    сервера: default_generation_settings.n_ctx (свежие сборки), n_ctx /
    total_ctx (запасные имена старых). Не нашли — None, честно."""
    if not isinstance(data, dict):
        return None
    node = data.get("default_generation_settings")
    if isinstance(node, dict) and isinstance(node.get("n_ctx"), int) \
            and node["n_ctx"] > 0:
        return node["n_ctx"]
    for key in ("n_ctx", "total_ctx"):
        if isinstance(data.get(key), int) and data[key] > 0:
            return data[key]
    return None


def probe(base_url: str = "") -> dict:
    """Спросить сервер мозга его живой контекст. Ответ — честный словарь:
    {"ok": True, "n_ctx": 8192, ...} или {"ok": False, "reason": ...}.
    Успех пишется в кэш; узкий сервер — событие «мозг-узок»."""
    url = (base_url or config.BRAIN_URL).rstrip("/") + "/props"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT_SEC) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"ok": False,
                "reason": "%s: %s" % (type(e).__name__, e)}
    n_ctx = _n_ctx_from_props(data)
    if n_ctx is None:
        return {"ok": False, "reason": "сервер ответил, но n_ctx не назвал"}
    rec = {"ok": True, "n_ctx": int(n_ctx), "ts": time.time(),
           "wall": time.strftime("%H:%M")}
    _save(rec)
    if n_ctx < config.CONTEXT_TOKENS:
        # тормоз повторов журнала (час на сорт+текст) — дребезга нет
        _lesson("мозг-узок",
                "сервер мозга живёт в %d ток, законы дома рассчитаны на %d "
                "— перезапусти дом (Стоп_Марфа.bat → Старт_Марфа.bat)"
                % (n_ctx, config.CONTEXT_TOKENS))
    return rec


def live_limit(max_age: int = CACHE_MAX_AGE_SEC) -> dict:
    """Живая правда о контексте сервера — для людей и органов.

    Возвращает {"n_ctx": int|None, "source": "props"|"кэш"|"закон",
    "wall": "HH:MM", "stale": bool}. Кэш свежий — верим ему; протух —
    спрашиваем заново; сервер спит, но кэш был — отдаём кэш с пометкой
    (правда «сервер вчера был широким» лучше выдумки); ни кэша, ни
    сервера — закон дома (n_ctx None: потолок из config.CONTEXT_TOKENS).
    """
    rec = _load()
    fresh = bool(rec and rec.get("ok")
                 and time.time() - float(rec.get("ts") or 0) <= max_age)
    if fresh:
        return {"n_ctx": int(rec["n_ctx"]), "source": "props",
                "wall": str(rec.get("wall") or ""), "stale": False}
    probed = probe()
    if probed.get("ok"):
        return {"n_ctx": int(probed["n_ctx"]), "source": "props",
                "wall": str(probed.get("wall") or ""), "stale": False}
    if rec and rec.get("ok"):
        return {"n_ctx": int(rec["n_ctx"]), "source": "кэш",
                "wall": str(rec.get("wall") or ""), "stale": True}
    return {"n_ctx": None, "source": "закон", "wall": "", "stale": False}


def live_pot_tokens() -> int:
    """ЖИВОЙ КОТЁЛ (круг 46 «ВОССОЕДИНЕНИЕ») — общий бюджет системы+хвоста
    в токенах, глазами крана Ф185.

    Номинал — закон дома PROMPT_TAIL_POT_TOKENS (система+хвост делят один
    котёл, круг 41 №481). Живой сервер назвал контекст УЖЕ номинала
    (старая сборка, узкий n_ctx) — котёл сжимается до живого остатка:
    история + слова Создателя + генерация + оверхед шаблона вычитаются
    первыми, котёл ест только то, что после них. Сервер молчит (спал,
    кэша нет) — номинал: поведение дома не меняется молча (закон Ф185).
    """
    ll = live_limit()
    if ll.get("source") == "закон":
        # КРУГ 46: кэш пуст (процесс свежий) — спроси ЖИВОЙ сервер сам:
        # успех ляжет в кэш на 10 минут, отказ мгновенен — номинал закона.
        # Так НЕТ хода, который живёт на номинальном котле при живом сервере.
        try:
            probe()
            ll = live_limit()
        except Exception:
            pass
    n_ctx = ll.get("n_ctx")
    pot = int(config.PROMPT_TAIL_POT_TOKENS)
    if n_ctx and ll.get("source") == "props":
        residue = (int(n_ctx)
                   - int(config.HISTORY_BUDGET_TOKENS)
                   - int(config.USER_TEXT_RESERVE_TOKENS)
                   - int(config.GENERATION_BUDGET_TOKENS)
                   - int(config.CHAT_OVERHEAD_TOKENS))
        pot = min(pot, residue)
    return max(0, pot)


def turn_cap_chars(static_tokens: Optional[int]) -> tuple:
    """Живой потолок хвоста хода в СИМВОЛАХ — сердце №481.

    КРУГ 46 «ВОССОЕДИНЕНИЕ»: потолок — ИЗ КОТЛА, как у агента и
    brain.ask_json — ОДИН закон на дом (прежде кран жил своей формулой
    без резерва слов Создателя): котёл (производная инварианта 8192,
    узким сервером — ещё уже, live_pot_tokens) минус настоящая статика,
    кламп [MIN_TURN_CHARS, TURN_CONTEXT_ABS_MAX_CHARS]. Сервер молчит —
    котёл производный (5824), ДОКАЗАН безопасным без сервера: поведение
    меняется законом круга 46 с пометкой в якорях, а не молча (Ф185
    жив: узкий сервер — узкий котёл, событие «мозг-узок» пишет probe()).
    Возвращает (cap_символы, живая_правда_live_limit()).
    """
    ll = live_limit()
    static = int(static_tokens) if static_tokens else 0
    pot = live_pot_tokens()      # кран внутри: узкий сервер сузит котёл
    chars = (pot - static) * int(config.CHARS_PER_TOKEN_EST)
    cap = max(MIN_TURN_CHARS,
              min(int(config.TURN_CONTEXT_ABS_MAX_CHARS), max(0, chars)))
    return cap, ll


def truth_line() -> str:
    """Одна строка правды для «вес промпта» и «здоровье мозга»."""
    ll = live_limit()
    if ll["source"] == "закон":
        return ("живой контекст сервера не знаю (сервер спал, кэша нет) — "
                "держу закон дома: %d ток" % config.CONTEXT_TOKENS)
    if ll["source"] == "кэш":
        line = ("живой контекст сервера: %d ток — по кэшу (спрошено в %s, "
                "сейчас сервер не отвечает)" % (ll["n_ctx"], ll["wall"]))
    else:
        line = ("живой контекст сервера: %d ток — истина /props "
                "(спрошено в %s)" % (ll["n_ctx"], ll["wall"]))
    if ll["n_ctx"] and ll["n_ctx"] < config.CONTEXT_TOKENS:
        line += (" — мозг живёт в УЗКОМ контексте, законы дома рассчитаны "
                 "на %d: перезапусти дом (Стоп_Марфа.bat → Старт_Марфа.bat)"
                 % config.CONTEXT_TOKENS)
    return line
