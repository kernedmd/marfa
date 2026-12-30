# -*- coding: utf-8 -*-
"""core/doctrine_hygiene.py — КРУГ 43 «ЧЕРДАК ДОКТРИНЫ» (№488).

ЧП дня-23 (03.12.2026, живой лог): доктрина Создателя росла записями и
ядро+доктрина = 4150 ток > бюджета L0 4078 (4300 минус преамбула 222) —
закон дома (context.build_system, 0.3) честно поднял ЧП, Марфа сутки
жила во фоллбэке. «Минус 0 на историю» — чистка чата не лечит: история
ездит отдельными сообщениями и в этом ЧП ни при чём. Прежний текст
закона звал «чинить руками Ильи» — но Создатель пользуется одной
кнопкой, а доктрина — живой орган: она обязана убираться сама, как
журнал и логи.

ЗАКОН УБОРКИ (по-русски, семь правил):
  1. Записи НЕ УДАЛЯЮТСЯ — переезжают на чердак
     (data/doctrine_archive.txt, дозапись с датой и причиной). Перед
     первой же уборкой файл бэкапится целиком
     (data/doctrine_backup_*.json, хранятся последние
     DOCTRINE_BACKUP_KEEP) — «ничего не удаляется насовсем» (закон
     дома, M9).
  2. Запись = абзац (блок между пустыми строками). Полузапись не
     режем: полузакон опаснее отсутствия (L2, как правила генома).
  3. Старейшие = ПОСЛЕДНИЕ абзацы (журнальный порядок: новое
     дописывается вниз — так растут journal и lessons дома). Создатель
     ведёт доктрину иначе (новое сверху) — скажи архитектору: сторона
     выноса — константа DOCTRINE_TRIM_SIDE, переворачивается одной
     строкой.
  4. Дубликаты (одинаковые абзацы после нормализации регистра/пробелов/
     ё) выносятся первыми — в каком бы порядке ни лежала доктрина.
  5. Будильник: ядро+доктрина > DOCTRINE_TRIM_TRIGGER_RATIO бюджета L0
     (97%) — выносим хвостами до DOCTRINE_TRIM_TARGET_RATIO (85%).
     Ниже будильника дом не трогаем: здоровый дом живёт молча (урок
     тревоги №481: реветь на каждом рестарте — шум, глухий к росту).
     ЧП (l0 > бюджета) — тоже выше будильника: одна и та же уборка
     лечит и аварию, и приближение к ней.
  6. Не разобрали структуру (доктрина — один абзац-монолит) или после
     выноса всего лишнего всё равно не влезаем — уборка честно
     отказывается (план None, файлы не трогаем): ЧП остаётся ЧП, закон
     не врёт. Режем ТОЛЬКО когда чердак реально записан: без архива
     резать нельзя (молчаливая потеря — худший полузакон).
  7. Поле mood и прочие ключи creator_doctrine.json (темперамент
     мозга, brain.mood_params) переезжают в новую версию файла
     нетронутыми: уборка — про текст доктрины, не про файл целиком.

БРОНЯ (закон №10 р3): сломалась уборка — дом живёт как жил. Без
уборки ЧП остаётся честным ValueError закона контекста; урок летит
архитектору. Уборка — орган, а не страж: её сбой не запирает дом.

Архив, бэкапы и сам файл читаются ЛЕНИВО (Path(config.DATA_DIR)/…,
Path(config.DOCTRINE_FILE)) — автопесочница тестов (conftest) ложится
поверх, как у reminders и уроков.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
from pathlib import Path
from typing import Optional

from core import config

# Урок архитектору — той же дверью Ф96, что и весь дом (сбой двери
# не роняет уборку: орган, не страж).
def _lesson(kind: str, text: str) -> None:
    try:
        from evolution.journal import log_lesson
        log_lesson(kind, text)
    except Exception:
        pass


def _doctrine_file() -> Path:
    """Лениво (закон песочницы): тесты патчат DOCTRINE_FILE поверх."""
    return Path(config.DOCTRINE_FILE)


def _archive_file() -> Path:
    """Чердак: data/doctrine_archive.txt, лениво от DATA_DIR."""
    return Path(config.DATA_DIR) / "doctrine_archive.txt"


def _split_records(text: str) -> list:
    """Доктрина — список записей-абзацев (правило 2).

    Пустые строки между абзацами — единственный разделитель, который
    мы понимаем БЕЗ риска разрезать чужую мысль посередине.
    """
    parts = re.split(r"\n[ \t]*\n+", (text or "").strip())
    out = []
    for p in parts:
        p = p.strip()
        if p:
            out.append(p)
    return out


def _norm_key(record: str) -> str:
    """Ключ дубля: регистр, ё→е, схлопнутая пунктуация/пробелы."""
    t = re.sub(r"[\s\W_]+", " ", record.lower().replace("ё", "е"))
    return t.strip()


def _l0_tokens(core_text: str, doctrine: str) -> int:
    """Ядро+доктрина — ТА ЖЕ арифметика, что в context.build_system:
    c_tok + d_tok + 1 на перевод между ними. Один счётчик (K2 круга 38).
    """
    c_tok = config.token_estimate(core_text or "")
    d_tok = config.token_estimate(doctrine or "")
    return c_tok + d_tok + (1 if core_text else 0)


def plan_trim(doctrine: str, core_text: str, budget: int) -> Optional[dict]:
    """План уборки БЕЗ записи файлов (чистая функция — тестам и зерку).

    None — уборка не нужна (тихий дом) или честно невозможна (монолит,
    безнадёжный размер, не улучшает). Иначе план: что остаётся, что едет
    на чердак.

    ЦЕЛЬ и ДОСТАТОЧНОСТЬ (ЧП дня-23 научило: ядро 3804 ток само по себе
    93% бюджета L0 4078 — цель 85% недостижима В ПРИНЦИПЕ, и слепое
    вырезание до пустоты — не уборка, а выпотрошение). Цель —
    DOCTRINE_TRIM_TARGET_RATIO (85%, запас на рост); достаточность —
    ниже будильника DOCTRINE_TRIM_TRIGGER_RATIO (97%: следующий старт
    молчит). Достигли цели — хорошо; не достигли, но ниже будильника —
    достаточно, план едет с честным флагом degraded: ядро большое,
    запас мал, архитектор должен знать. Ниже будильника не выходим и
    с одной записью — ЧП честной уборки, а не петля записи на чердак.
    """
    trigger = int(budget * config.DOCTRINE_TRIM_TRIGGER_RATIO)
    target = int(budget * config.DOCTRINE_TRIM_TARGET_RATIO)
    doctrine_cap = config.PROMPT_BUDGET_TOKENS // 2   # круг 38: доктрина <= половины закона
    l0_before = _l0_tokens(core_text, doctrine)
    d_before = config.token_estimate(doctrine or "")
    if l0_before <= trigger and d_before <= doctrine_cap:
        return None                       # здоровый дом молчит (правило 5)

    records = _split_records(doctrine)
    if len(records) < 2:
        # Монолит: единственный абзац нельзя резать по-живому (правило 2),
        # выносить нечего — весь текст и есть одна запись.
        _lesson("доктрина-структура",
                "доктрина %d ток = %d абзац(а): резать вслепую нельзя, "
                "архитектору — разбить записи пустыми строками"
                % (config.token_estimate(doctrine), len(records)))
        return None

    # Правило 4: дубликаты — первыми на чердак, в любом порядке роста.
    keep: list = []
    dupes: list = []
    seen = set()
    for r in records:
        key = _norm_key(r)
        if key in seen:
            dupes.append(r)
            continue
        seen.add(key)
        keep.append(r)

    # Правило 3: дальше — старейшие (хвост). Выносим до ЦЕЛИ, а цель
    # недостижима (ядро большое) — до ДОСТАТОЧНОСТИ (ниже будильника);
    # потолок доктрины (круг 38) — второй член: маленькое ядро не
    # легализует доктрину-трактат, которую build_system поднимет как
    # «раздулась». Keep не пустеет: последняя запись не выносится,
    # дом без доктрины — не дом.
    tail: list = []
    while keep:
        joined = "\n\n".join(keep)
        l0 = _l0_tokens(core_text, joined)
        d_tok = config.token_estimate(joined)
        if d_tok <= doctrine_cap and l0 <= target:
            break                                        # цель
        if d_tok <= doctrine_cap and l0 <= trigger:
            break                                        # достаточность
        tail.append(keep.pop())
    if not keep:
        # Даже одна запись не влезает ниже будильника — это уже не про
        # уборку: ядро само по себе почти бюджет, ЧП честнее плана (6).
        return None

    new_doctrine = "\n\n".join(keep)
    l0_after = _l0_tokens(core_text, new_doctrine)
    d_after = config.token_estimate(new_doctrine)
    if l0_after >= l0_before:
        return None                       # не улучшает — тишина, не петля
    if l0_after > budget or d_after > doctrine_cap:
        return None                       # страховка: план обязан влезать

    moved = dupes + list(reversed(tail))  # в исходном порядке следования
    moved_tokens = sum(config.token_estimate(r) for r in moved)
    return {
        "was": doctrine,                   # сверка файла (правило 6)
        "keep": new_doctrine,
        "moved": moved,
        "moved_tokens": moved_tokens,
        "l0_before": l0_before,
        "l0_after": l0_after,
        "budget": budget,
        "trigger": trigger,
        "target": target,
        # цель 85% не достигнута (ядро большое): дотянули ниже будильника
        "degraded": l0_after > target,
    }


def _rotate_backups() -> None:
    """Держать последние DOCTRINE_BACKUP_KEEP бэкапов доктрины.

    Ротация — не удаление данных: чердак хранит всё, бэкап — страховка
    последней мили (M9: «прошлый не удаляется, а переезжает»).
    """
    keep = getattr(config, "DOCTRINE_BACKUP_KEEP", 10)
    try:
        backups = sorted(_doctrine_file().parent.glob("doctrine_backup_*.json"))
        for old in backups[:-keep] if keep >= 0 else []:
            old.unlink()
    except Exception:
        pass                              # мусор не роняет уборку


def _append_archive(plan: dict) -> None:
    """Записать вынесенное на чердак (дозапись, с датой и причиной)."""
    stamp = _dt.datetime.now().strftime("%d.%m.%Y %H:%M")
    lines = [
        "",
        "============================================================",
        "ЧЕРДАК ДОКТРИНЫ — %s" % stamp,
        ("Причина: ядро+доктрина %d ток > %d%% бюджета %d (закон дома) — "
         "автоуборка круга 43 вынесла %d запис(~и) (~%d ток) до %d ток."
         % (plan["l0_before"], int(config.DOCTRINE_TRIM_TRIGGER_RATIO * 100),
            plan["budget"], len(plan["moved"]), plan["moved_tokens"],
            plan["l0_after"])),
        "Записи не удалены — переносятся сюда целиком; вернуть — руками",
        "Создателя (перенести абзац обратно в доктрину).",
        "============================================================",
        "",
    ]
    for r in plan["moved"]:
        lines.append(r)
        lines.append("")
    path = _archive_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip("\n") + "\n")


def apply_plan(plan: dict) -> bool:
    """Исполнить план на диске: бэкап -> чердак -> новый файл доктрины.

    False — честный отказ (файла нет / доктрина в файле уже другая /
    файл не читается): ничего не записано. Режем только когда чердак
    реально записан (правило 6): без архива резать нельзя.
    """
    path = _doctrine_file()
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("doctrine") != plan["was"]:
            return False                   # файл не тот — план устарел
    except Exception:
        return False                       # нет файла или битый JSON

    # 1. Бэкап оригинальных байтов — до первой же записи (правило 1).
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = path.parent / ("doctrine_backup_%s.json" % stamp)
    try:
        shutil.copy2(path, backup)
        _rotate_backups()
    except Exception as e:
        _lesson("доктрина-уборка",
                "бэкап не записался (%s: %s) — уборка отменилась, "
                "файл не тронут" % (type(e).__name__, e))
        return False

    # 2. Чердак — ДО перезаписи: упала запись архива — файл не трогаем.
    try:
        _append_archive(plan)
    except Exception as e:
        _lesson("доктрина-уборка",
                "чердак не записался (%s: %s) — уборка отменилась, "
                "файл не тронут" % (type(e).__name__, e))
        return False

    # 3. Новый файл: доктрина меняется, mood и прочие ключи — нетронуты
    #    (правило 7). Атомарно: tmp + os.replace — полузаписи не бывает.
    try:
        data["doctrine"] = plan["keep"]
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        os.replace(tmp, path)
    except Exception as e:
        _lesson("доктрина-уборка",
                "файл доктрины не записался (%s: %s) — чердак уже писал, "
                "скажи архитектору сверить" % (type(e).__name__, e))
        return False

    _lesson("доктрина-уборка",
            "ядро+доктрина %d -> %d из бюджета %d: на чердак вынесено "
            "%d запис(~и) (~%d ток) — data/doctrine_archive.txt; бэкап: "
            "%s" % (plan["l0_before"], plan["l0_after"], plan["budget"],
                    len(plan["moved"]), plan["moved_tokens"], backup.name))
    return True


def ensure_budget(doctrine: str, core_text: str, budget: int) -> str:
    """Уборка доктрины до бюджета L0 — орган дома с бронёй.

    Возвращает доктрину: подрезанную (чердачная запись прошла) или
    исходную (уборка не нужна / честно невозможна / сломалась — дом
    живёт как жил, ЧП остаётся честным ValueError).
    """
    try:
        plan = plan_trim(doctrine, core_text, budget)
        if plan is None:
            return doctrine
        if apply_plan(plan):
            return plan["keep"]
        # Файла нет (доктрина параметром/тестами) или он уже другой —
        # без чердака не режем: молчаливая потеря хуже ЧП (правило 6).
        return doctrine
    except Exception as e:
        _lesson("доктрина-уборка",
                "сбой органа (%s: %s) — дом живёт как жил" %
                (type(e).__name__, e))
        return doctrine
