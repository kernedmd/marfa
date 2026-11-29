# -*- coding: utf-8 -*-
"""evolution/journal.py — ЖУРНАЛ СОБЫТИЙ ЭВОЛЮЦИИ (Эволюционер v0, Круг Д).

Каждый сбой дома — событие с датой и сортом. Файл: journal\\events.jsonl
(круг 40, аудит 479: прежде data\\evolution\\journal.jsonl — data\\ открыта
write_file мозга, и он мог затереть историю собственных ошибок одной
пустой записью; журнал переехал под замок стража — journal/ неприкосновенен
для инструментов с круга 37, туда же смотрит конституция lessons.json;
старый файл переезжает сам при первом касании, история не теряется).

КРУГ 40 (аудит Создателя №445, 454-456, 469-470, 446):
- СОРТЫ ОТКРЫТЫ (№445): прежде закрытый KINDS из 8 имён сваливал ~30 живых
  сортов дома («сенсор-упал», «быстрая-упала», «мозг-попугай», «кодер-брак»,
  «руки-не-видят», «мастерская-завис»…) в безликое «прочее» — метрика
  эволюции была слепа с рождения: digest показывал одну корзину, «чему
  учишься» не различало болезней. Теперь сорт — ЛЮБАЯ нормализованная
  строка (strip, нижний регистр, пробелы схлопнуты, ё→е): « Страж-Отказ »
  и «страж-отказ» — один сорт, незнакомый сорт живёт под своим именем.
  KNOWN_KINDS — порядок витрины digest, НЕ фильтр.
- ОДНА ДВЕРЬ ПИСАТЕЛЯ (№454, закон Ф96): журнал — копилка, пишется через
  loghygiene.append_line с ротацией (8 МБ × 3 архива), как brain/ears/
  monitor/repair/hands. Прежде единственный писатель дома ходил мимо
  двери голым open("a") — файл рос без потолка, а читатель тянул его
  целиком. Читатель — по recent_paths (Ф98): «сегодня» переживает ротацию,
  цена чтения ограничена законом, а не календарём жизни организма.
- ТОРМОЗ ПОВТОРОВ (№455): одинаковый урок (сорт+текст) не пишется дважды
  в течение часа — упавший сенсор не раздувает журнал тысячами близнецов,
  «дом учится» не превращается в «дом повторяется». Счёт повторов для
  моста «событие → правило» ведёт repeated(). Тормоз живёт в памяти
  процесса: рестарт его сбрасывает — честная цена против файла-состояния.
- ЧЕСТНЫЕ ГРАНИЦЫ ПАРАМЕТРОВ (№456/469): recent(0) больше не отдаёт ВЕСЬ
  журнал ([-0:] — ловушка среза: [0:]); limit<=0 — пусто, потолок 500.
  digest(days<=0) не молчит загадочно — параметр проверяется (1..90).
- ДАТЫ — ДАТАМИ (№470): прежде ISO-строки сравнивались лексикографически:
  запись с микросекундами или смещением часового пояса выпадала из окна.
  Теперь штамп парсится в datetime честно (fromisoformat + Z + запасной
  формат), сравнение — датами; битый штамп не роняет подсчёт.
- МОСТ (№446): repeated() группирует одинаковые события за окно —
  lessons.propose_from_journal() превращает повторы в ПРЕДЛОЖЕНИЕ правила
  Создателю (N близнецов за сутки → готовая фраза «запиши правило: …»).
  Дом предлагает факты; закон диктует Создатель — авто-законов нет.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path
from typing import Optional

from core import config

# Сорта, которые дом УЖЕ шлёт (собрано по живым местам вызова log_lesson:
# агент, ремонт, руки, моторика, мастерская, память, вопросы, расписание).
# Это ПОРЯДОК витрины digest, не фильтр: незнакомый сорт проходит под
# своим именем (№445) — иначе метрика эволюции слепа к новым болезням.
KNOWN_KINDS = (
    "страж-отказ", "неизвестный-инструмент", "мозг-недоступен",
    "расписание-сбой", "ошибка-глаз", "ошибка-ушей", "процедура-стоп",
    "сенсор-упал", "орган-упал", "инструмент-упал", "диспетчер-упал",
    "калитка-сбой", "быстрая-упала", "слова-без-дела", "мозг-попугай",
    "контекст-обрезан", "контекст-сбой", "контекст-диета",
    "инструмент-аргументы", "руки-не-по-формату", "руки-не-видят",
    "кодер-брак", "кодер-ошибка", "кодер-без-полей",
    "кодер-шаблон-вместо-требования", "мастерская-завис", "мастерская-упал",
    "мастерская-модуль-болен", "память-фоллбэк", "вопросы-дедуп",
    "конституция-карантин", "журнал-уроков-беда", "эволюция-предложение",
    "прочее",
)

KIND_FALLBACK = "прочее"          # пустой сорт — честное «прочее»
REPEAT_COOLDOWN_SEC = 3600.0      # тормоз повторов: близнец живёт час (№455)
TEXT_CAP = 500                    # текст урока — не трактат
CONTEXT_CAP = 200                 # контекст — подпись места, не рассказ
RECENT_DEFAULT = 20
RECENT_MAX = 500
DIGEST_DAYS_MAX = 90

# Тормоз повторов: {(путь журнала, сорт, текст): monotonic-штамп}.
# Путь в ключе — песочницы тестов не спорят друг с другом.
_last_seen: dict[tuple, float] = {}

_migrated = False


def _norm_kind(kind) -> str:
    """Нормальный вид сорта: « Страж-Отказ » → «страж-отказ» (№445).
    Пусто после чистки — честное «прочее». Ё→е: живой syslog дома пишет
    и так, и так — это один сорт, а не два."""
    t = re.sub(r"\s+", " ", str(kind or "").strip().lower())
    return t.replace("ё", "е") or KIND_FALLBACK


def _legacy_path() -> Path:
    """Прежний дом журнала (до круга 40): data\\evolution\\journal.jsonl."""
    return Path(config.EVOLUTION_DIR) / "journal.jsonl"


def _migrate_legacy() -> None:
    """Переезд истории (один раз за жизнь процесса): старый файл есть,
    нового нет — перенести. История ошибок дома не теряется при переезде
    под замок; не вышло (права, диск) — пишем в новый, старый остаётся
    Илье для ручного переезда."""
    global _migrated
    if _migrated:
        return
    _migrated = True
    try:
        old = _legacy_path()
        new = Path(config.JOURNAL_DIR) / "events.jsonl"
        if old.is_file() and not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            old.replace(new)
    except OSError:
        pass


def journal_path() -> Path:
    """Путь журнала событий — ЛЕНИВО от config (закон песочниц: тесты
    дома не протекают в живой журнал), с самопереездом старого файла."""
    _migrate_legacy()
    return Path(config.JOURNAL_DIR) / "events.jsonl"


def log_lesson(kind: str, text: str, context: str = "") -> bool:
    """Записать событие. True — записано; False — тормоз повторов (близнец
    в течение часа, №455), пустой текст или больной диск. Файл не рвёт дом.

    Пишет через ЕДИНУЮ дверь журналов-копилок (Ф96, №454): ротация до
    записи, как у brain/ears/monitor/repair/hands.
    """
    kind = _norm_kind(kind)
    text = str(text or "").strip()
    if not text:
        return False
    key = (str(journal_path()), kind, text[:TEXT_CAP])
    now = time.monotonic()
    prev = _last_seen.get(key)
    if prev is not None and now - prev < REPEAT_COOLDOWN_SEC:
        return False                      # близнец: час тишины для него
    rec = {"ts": dt.datetime.now().isoformat(timespec="seconds"),
           "kind": kind, "text": text[:TEXT_CAP]}
    ctx = str(context or "").strip()      # №478: пробел — не контекст
    if ctx:
        rec["context"] = ctx[:CONTEXT_CAP]
    try:
        from core import loghygiene
        loghygiene.append_line(journal_path(),
                               json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        return False
    _last_seen[key] = now
    return True


def _iter_records(reverse: bool = False):
    """Записи по закону Ф98: текущий файл + архивы старшинством; каждая
    строка — JSON, битая строка молча пропускается (как было). reverse —
    от свежих к старым (для recent: не читать весь архив ради десяти)."""
    from core import loghygiene
    paths = loghygiene.recent_paths(journal_path())
    for p in (reversed(paths) if reverse else paths):
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in (reversed(lines) if reverse else lines):
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                yield rec


def _parse_ts(value) -> Optional[dt.datetime]:
    """ISO-штамп → datetime (№470): микросекунды, Z и смещения часовых
    поясов — честный парс, не лексикографическая рулетка. Битый — None.
    Поясное время приводится к наивным локальным часам — окно digest
    живёт в часах дома."""
    s = str(value or "").strip()
    if not s:
        return None
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        ts = dt.datetime.fromisoformat(s)
    except ValueError:
        try:
            ts = dt.datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return None
    if ts.tzinfo is not None:
        try:
            ts = ts.astimezone().replace(tzinfo=None)
        except (OSError, ValueError):
            ts = ts.replace(tzinfo=None)
    return ts


def recent(limit: int = RECENT_DEFAULT) -> list[dict]:
    """Последние события (для «чему ты учишься?» и панели).

    №456: границы параметра честны — limit<=0 даёт пустоту (прежде
    recent(0) отдавал ВЕСЬ журнал: [-0:] — это [0:]), None — норма 20,
    потолок 500. Читает от свежих к старым и СТОИТ на limit — цена не
    зависит от календаря жизни организма."""
    try:
        n = RECENT_DEFAULT if limit is None else int(limit)
    except (TypeError, ValueError):
        n = RECENT_DEFAULT
    if n <= 0:
        return []
    n = min(n, RECENT_MAX)
    out: list[dict] = []
    for rec in _iter_records(reverse=True):
        out.append(rec)
        if len(out) >= n:
            break
    out.reverse()
    return out


def _known_order(kind: str):
    try:
        return (0, KNOWN_KINDS.index(kind))
    except ValueError:
        return (1, kind)                  # незнакомые — после известных


def digest(days: int = 7, now: Optional[dt.datetime] = None) -> dict:
    """Сколько каких уроков за последние N дней (№469: дни проверяются —
    1..90; days<=0 прежде молча давал пустоту, горизонт «сейчас»).

    Сорта — под своими именами (№445): витрина различает болезни.
    Порядок — известные сорта по KNOWN_KINDS, незнакомые после них."""
    try:
        d = 1 if days is None else int(days)
    except (TypeError, ValueError):
        d = 1
    d = max(1, min(d, DIGEST_DAYS_MAX))
    now = now or dt.datetime.now()
    horizon = now - dt.timedelta(days=d)
    counts: dict[str, int] = {}
    for rec in _iter_records():
        ts = _parse_ts(rec.get("ts"))
        if ts is None or ts <= horizon:
            continue                      # битой дате верить нельзя
        kind = str(rec.get("kind") or KIND_FALLBACK)
        counts[kind] = counts.get(kind, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: _known_order(kv[0])))


def repeated(window_hours: int = 24, min_count: int = 3,
             now: Optional[dt.datetime] = None) -> list[dict]:
    """Одинаковые события за окно — топливо моста «событие → правило»
    (№446): N близнецов за сутки — системная беда, а не шум.

    Возвращает [{kind, text, count, first, last}] с count >= min_count,
    по убыванию count. Тексты нормализованы как при записи (первые
    TEXT_CAP символов) — ключ повтора совпадает с ключом тормоза."""
    try:
        w = max(1, int(window_hours))
    except (TypeError, ValueError):
        w = 24
    try:
        mc = max(1, int(min_count))
    except (TypeError, ValueError):
        mc = 3
    now = now or dt.datetime.now()
    horizon = now - dt.timedelta(hours=w)
    groups: dict[tuple, dict] = {}
    for rec in _iter_records():
        ts = _parse_ts(rec.get("ts"))
        if ts is None or ts <= horizon:
            continue
        kind = str(rec.get("kind") or KIND_FALLBACK)
        text = str(rec.get("text") or "")[:TEXT_CAP]
        key = (kind, text)
        g = groups.get(key)
        if g is None:
            g = {"kind": kind, "text": text, "count": 0,
                 "first": rec.get("ts", ""), "last": rec.get("ts", "")}
            groups[key] = g
        g["count"] += 1
        g["last"] = rec.get("ts", g["last"])
    out = [g for g in groups.values() if g["count"] >= mc]
    out.sort(key=lambda g: -g["count"])
    return out
