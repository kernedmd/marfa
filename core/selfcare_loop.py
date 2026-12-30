# -*- coding: utf-8 -*-
r"""core/selfcare_loop.py — ЦИКЛ САМОИНИЦИАЦИИ (Путь 3, Этап 3; ТЗ 14.12).

ОДИН ЛЕКАРЬ НА ДОМ: лечение делает доктор (doctor.tick_auto: служба,
мёртвая ДВА осмотра подряд, поднимается командой ТОЛЬКО из
start_marfa.json; кулдаун 30 минут на слугу — разгружающийся мозг
спавнами не дёргаем). Цикл НЕ плодит второго лекаря (двойной спавн =
драка двух llama-server за порт — урок M7 аудита), он — ГОЛОС И
ПАМЯТЬ самоинициации: дифф памяти доктора до/после тика и
машиночитаемый журнал heal-событий по формату ТЗ (дословно):

    {"ts": "...", "event": "heal", "service": "ears", "result": "ok"}

Whitelist безопасных действий (ТЗ): только перезапуск служб из
start_marfa.json — и ничего больше: никаких удалений, конфигов и
произвольных команд. Закон исполнения сидит в самом докторе (heal
берёт команды только из start_marfa.json), а не в фильтре сверху —
снять фильтр не значит расширить права.

ЖУРНАЛ: journal\selfcare.jsonl (config.SELFCARE_JOURNAL_FILE) — единая
папка журналов дома (круг 40: журнал эволюционера переехал из
data\evolution в journal\; путь ТЗ data\journal\evolution.jsonl живёт
здесь своей наследницей). Запись с блокировкой, дозаписью; больной
журнал не роняет цикл — сердце самоинициации важнее его бумаги.

РАСПИСАНИЕ: тот же тик, что у автодоктора (schedule.py, раз в 5 минут,
AUTO_INTERVAL_SECS) — цикл подключён ВМЕСТО голого doctor.tick_auto(),
чтобы один такт = один осмотр = один лекарь.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
from typing import Optional

from core import config, doctor

_LOCK = threading.Lock()


def _healed_snapshot() -> dict:
    r"""Копия памяти доктора «кого лечили и когда» (data\doctor_state.json).
    Битый/отсутствующий файл — пусто: цикл не выдумывает лечения."""
    try:
        data = json.loads(
            config.DOCTOR_STATE_FILE.read_text(encoding="utf-8"))
        healed = data.get("healed")
        return dict(healed) if isinstance(healed, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _has_start_command(sid: str, cfg: dict) -> bool:
    """Есть ли у службы команда лечения в start_marfa.json. Ключи — из
    таблиц доктора: HTTP (sid, порт, путь, КЛЮЧ, крит) и не-HTTP
    (sid, КЛЮЧ, крит, сердце, свежесть). Свои модули — свои тайны."""
    for row in doctor.SERVICES:
        if row[0] == sid:
            return bool((cfg.get(row[3]) or "").strip())
    for row in doctor._non_http_services():
        if row[0] == sid:
            return bool((cfg.get(row[1]) or "").strip())
    return False


def log_event(event: str, service: str, result: str,
              now: Optional[dt.datetime] = None) -> bool:
    """Событие самоинициации в журнал (формат ТЗ — машиночитаемо).
    False — диск/путь больны: цикл это переживёт, журнал не роняет ход."""
    rec = {"ts": (now or dt.datetime.now()).isoformat(timespec="seconds"),
           "event": str(event), "service": str(service),
           "result": str(result)}
    try:
        with _LOCK:
            path = config.SELFCARE_JOURNAL_FILE
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def tick(now: Optional[dt.datetime] = None) -> str:
    """Один такт самоинициации: тик доктора + журнал heal-событий.

    Возвращает доклад тика (строка doctor.tick_auto — «мёртвые: ...;
    поднято: N»). Новые healed-штампы = лечения, которых не было ДО
    тика: каждое — событие {"event": "heal", "service": ...,
    "result": "ok"} в журнал («ok» = лечение назначено и команда
    отдана; результат спавна смотрит следующий осмотр — врач не
    хоронит и не хвалит вслепую, урок M7: разогревающийся мозг
    «мёртв» по факту нескольких секунд назад).
    """
    now = now or dt.datetime.now()
    before = _healed_snapshot()
    note = doctor.tick_auto(now=now)
    after = _healed_snapshot()
    # повторное лечение той же службы — ТОЖЕ событие: дифф не по ключам,
    # а по штампам (10:05 и 10:35 — два heal'а мозга, не один)
    fresh = [sid for sid in sorted(after) if after[sid] != before.get(sid)]
    if fresh:
        try:
            cfg = doctor._load_start_config()
        except Exception:
            cfg = {}
        for sid in fresh:
            # «ok» = лечение назначено и команда отдана; команды нет —
            # честный «no_command»: журнал не рисует зелёных галочек
            # там, где лечить нечем (закон N5 аудита: «не смогли» ≠ «ок»)
            result = "ok" if _has_start_command(sid, cfg) else "no_command"
            log_event("heal", sid, result, now)
    return note
