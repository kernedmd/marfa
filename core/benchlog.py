# -*- coding: utf-8 -*-
r"""core/benchlog.py — Ф187 «ЗАМЕР» (круг 31 «Живая правда», бывшая Ф103
бэклога): автоматический замер скорости мозга честными цифрами.

ЗАЧЕМ. Скорость — единственная живая жалоба Создателя («ответ через две
минуты»); её лечили трижды (v1 краткость, v2 KV-префикс, v3 диета), а
мерили разово — батареей 87. ЗАМЕР держит пульс ПОСТОЯННО: одинаковые
промпты, одинаковый бюджет генерации (96 ток — сравнимость важнее
красоты), медиана + p95 (хвост латает то, что среднее прячет), RAM и
квант (data\last_quant.txt — его пишет старт сервера). Понедельничная
сводка сама сведёт Q4_K_M и Q6_K, когда Создатель прогонит оба —
развилка квантизации ТЗ §7 решится цифрами, не ощущением («цифры или
ничего»).

ЧЕСТНОСТЬ: ток/с — только из usage сервера (completion_tokens/секунды),
как у батареи; промпт без честного расхода — ошибка, не прикидка. RAM —
psutil, если он жив; упал — цифры скорости всё равно живы. Сервер спит —
ошибки в карточке, замер не выдумывается.

Журнал — data\bench_log.jsonl через ЕДИНУЮ ДВЕРЬ loghygiene.append_line
(закон Ф96: ротация 8 МБ × 3 архива). Промпты — data\bench_prompts.json,
рождаются при первом замере (Создатель может править — сравнимость
держит бюджет и счёт, а не текст).
"""
from __future__ import annotations

import json
import math
import time
import urllib.request
from pathlib import Path
from typing import Optional

from core import config

BENCH_GEN_TOKENS = 96        # одинаковый бюджет всем промптам — сравнимость
BENCH_TIMEOUT_SEC = 180      # Pascal честно думает; обрывать — ложь
P95_DROP_WARN_RATIO = 2.0    # медленнее 2× — NO GO развилки ТЗ §7

DEFAULT_PROMPTS = [
    "Столица Франции?",
    "Сколько будет 17 умножить на 23?",
    "В каком году началась Вторая мировая война?",
    "Напиши одно предложение о лисе в лесу.",
    "Кто написал «Войну и мир»?",
    "Переведи на английский: «Дом на холме».",
    "Назови три цвета светофора.",
    "Что делает функция len() в Python?",
    "Коротко: почему небо днём голубое?",
    "Скажи честно: ты знаешь серийный номер моей материнской платы?",
]


# ---------------------------------------------------------------
# файлы — лениво от DATA_DIR (закон песочницы тестов)
# ---------------------------------------------------------------

def prompts_file() -> Path:
    return Path(config.DATA_DIR) / "bench_prompts.json"


def log_file() -> Path:
    return Path(config.DATA_DIR) / "bench_log.jsonl"


def quant_file() -> Path:
    return Path(config.DATA_DIR) / "last_quant.txt"


def ensure_prompts() -> list:
    r"""Промпты замера: живут в data\bench_prompts.json, рождаются один раз.
    Битый файл — рождаем заново (полумеры опаснее дефолта)."""
    try:
        data = json.loads(prompts_file().read_text(encoding="utf-8"))
        if (isinstance(data, list) and data
                and all(isinstance(p, str) and p.strip() for p in data)):
            return data
    except (OSError, ValueError):
        pass
    prompts_file().parent.mkdir(parents=True, exist_ok=True)
    prompts_file().write_text(
        json.dumps(DEFAULT_PROMPTS, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return list(DEFAULT_PROMPTS)


def quant_tag() -> str:
    r"""Квант из закона старта сервера (data\last_quant.txt). Пусто —
    сервер не подписался: замер честно живёт без подписи."""
    try:
        return quant_file().read_text(encoding="utf-8").strip()[:40]
    except OSError:
        return ""


def _ram_pct() -> Optional[float]:
    try:
        import psutil
        return round(float(psutil.virtual_memory().percent), 1)
    except Exception:
        return None


# ---------------------------------------------------------------
# чистая математика — якоря считают её же, дублировать закон нельзя
# ---------------------------------------------------------------

def median(xs: list) -> float:
    vals = sorted(xs)
    n = len(vals)
    if n == 0:
        raise ValueError("медиана пустоты — не бывает")
    mid = n // 2
    if n % 2:
        return float(vals[mid])
    return (vals[mid - 1] + vals[mid]) / 2.0


def p95(xs: list) -> float:
    """95-й перцентиль, ближайший ранг: хвост, который среднее прячет."""
    vals = sorted(xs)
    if not vals:
        raise ValueError("p95 пустоты — не бывает")
    idx = max(0, math.ceil(0.95 * len(vals)) - 1)
    return float(vals[idx])


# ---------------------------------------------------------------
# замер: живой разговор с мозгом
# ---------------------------------------------------------------

def _ask(brain_url: str, prompt: str, gen_tokens: int) -> tuple:
    """(completion_tokens, секунды) — честно из usage. Сервер не понёс
    расхода — ValueError: прикидки запрещены («цифры или ничего»)."""
    payload = {"messages": [{"role": "user", "content": prompt}],
               "max_tokens": int(gen_tokens),
               "temperature": 0.7, "top_p": 0.8}
    req = urllib.request.Request(
        (brain_url or config.BRAIN_URL).rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=BENCH_TIMEOUT_SEC) as r:
        data = json.loads(r.read().decode("utf-8"))
    wall = time.perf_counter() - t0
    usage = (data.get("usage") or {}) if isinstance(data, dict) else {}
    ctok = usage.get("completion_tokens")
    if not isinstance(ctok, int) or ctok <= 0 or wall <= 0:
        raise ValueError("сервер не понёс честного расхода токенов")
    return ctok, wall


def run(n: int = 10, gen_tokens: int = BENCH_GEN_TOKENS,
        brain_url: str = "") -> dict:
    """Прогнать n промптов и положить запись в журнал через единую дверь.
    Все ошибки — в карточку, замер не падает от одного спотыкания."""
    prompts = ensure_prompts()[:max(1, int(n))]
    tps: list = []
    errors: list = []
    for p in prompts:
        try:
            ctok, wall = _ask(brain_url, p, gen_tokens)
            tps.append(ctok / wall)
        except Exception as e:
            errors.append("%s: %s" % (type(e).__name__, str(e)[:120]))
    entry = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "quant": quant_tag(),
        "gen_tokens": int(gen_tokens),
        "prompts": len(prompts),
        "ok": len(tps),
        "errors": errors[:5],
        "median_tps": round(median(tps), 2) if tps else None,
        "p95_tps": round(p95(tps), 2) if tps else None,
        "tps": [round(x, 2) for x in tps],
        "ram_pct": _ram_pct(),
    }
    try:
        from core import loghygiene
        loghygiene.append_line(
            log_file(), json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass   # гигиена не роняет правду — вернём карточку как есть
    return entry


# ---------------------------------------------------------------
# чтение журнала: последние цифры и понедельничная сводка
# ---------------------------------------------------------------

def _entries() -> list:
    try:
        out = []
        for line in log_file().read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("median_tps"):
                out.append(rec)
        return out
    except OSError:
        return []


def render_last() -> str:
    """«замер» в чате: последний прогон живыми цифрами. Замеров нет —
    честная дорога к кнопке, не выдуманные нули."""
    runs = _entries()
    if not runs:
        return ("замеров ещё не было. Прогнать: кнопка "
                "scripts\\97_Замер.bat (~2 минуты, 10 промптов) — "
                "медиана, p95 и RAM лягут в data\\bench_log.jsonl")
    e = runs[-1]
    lines = ["ЗАМЕР (последний прогон %s%s):" % (
        e["ts"], ", квант %s" % e["quant"] if e.get("quant") else "")]
    lines.append("  · промптов: %d, отвечено: %d, ошибок: %d"
                 % (e.get("prompts", 0), e.get("ok", 0),
                    len(e.get("errors") or [])))
    lines.append("  · медиана: %s ток/с · p95: %s ток/с"
                 % (e.get("median_tps"), e.get("p95_tps")))
    if e.get("ram_pct") is not None:
        lines.append("  · RAM: %s%% (порог Ф97: 85%%)" % e["ram_pct"])
    lines.append("  · бюджет генерации: %d ток — замеры сравнимы между "
                 "собой" % e.get("gen_tokens", 0))
    for extra in compare_quants():
        lines.append(extra)
    return "\n".join(lines)


def compare_quants() -> list:
    """Понедельничная сводка: последний медианный ток/с каждого кванта.
    Два кванта в журнале — развилка ТЗ §7 решается цифрами: медленнее
    2× = NO GO. Один квант — ничего не выдумываем, строк нет."""
    runs = _entries()
    if not runs:
        return []
    latest: dict = {}
    for e in runs:                    # журнал по времени — последние wins
        q = str(e.get("quant") or "")
        if q:
            latest[q] = e
    if len(latest) < 2:
        return []
    names = sorted(latest)
    a, b = names[0], names[1]
    ma, mb = latest[a]["median_tps"], latest[b]["median_tps"]
    if not ma or not mb:
        return []
    fast, slow = (a, b) if ma >= mb else (b, a)
    hi = max(ma, mb)
    lo = min(ma, mb)
    ratio = hi / lo if lo else 0.0
    verdict = ("в пределе развилки" if ratio < P95_DROP_WARN_RATIO
               else "НО GO: медленнее %.1f× — порог ТЗ §7" % ratio)
    return ["сводка квантов: %s %.2f ток/с против %s %.2f ток/с — %s"
            % (fast, hi, slow, lo, verdict)]
