# -*- coding: utf-8 -*-
"""evolution/lessons.py — ЖУРНАЛ УРОКОВ И ПРАВИЛ (круг 20, Ф112-Ф113; круг 40).

Родился на дому (день-13): C:\\Marfa\\journal\\lessons.json — свод
правил (R0-R13) и уроков, эволюция из ошибок. Круг 20 замкнул цикл
двумя законами: Ф113 САМОРОЖДЕНИЕ (ensure_file создаёт папку и скелет
ТОЛЬКО если файла нет — контент Создателя неприкосновенен) и Ф112
УРОКИ В ХОДЕ (девять заповедей грузятся в контекст КАЖДОГО хода).

КРУГ 40 (аудит Создателя №446-448, 465-468, 480) — КОНСТИТУЦИЯ:
- ЗАПАСНОЕ ЯДРО В КОДЕ (№447): FALLBACK_CORE_RULES — девять заповедей
  дословно из живого журнала Создателя, константой, как FALLBACK_DOCTRINE
  у доктрины. Прежде ядро жило ТОЛЬКО в файле: файл потерялся/обнулился —
  ensure_file рождал пустой скелет, и девять заповедей исчезали молча и
  навсегда, Ф112 тихо выключался. Теперь файл ДОПОЛНЯЕТ и УТОЧНЯЕТ:
  чистая правка ядра из файла едет (Создатель правит формулировки),
  потерянное — восстанавливается из кода. Конституция переживает файл.
- КОНСТИТУЦИЯ НЕ ПИШЕТСЯ ИЗ ЧАТА (№448): замок стража (круг 37) уже
  запрещает write_file в journal\\, AST-граница run_python не даёт
  open() вовсе — здесь ТРЕТИЙ слой: каждый текст ядра из файла проходит
  guard.check_injection и потолки длины. Грязный или жирный текст —
  КАРАНТИН: едет запасная заповедь из кода, урок летит архитектору.
  Три слоя, потому что описание инструмента — не граница, а замок —
  не описание (урок круга 39).
- МОСТ «СОБЫТИЕ → ПРАВИЛО» (№446): цикл эволюции прежде был разомкнут —
  journal.py писал события, lessons.py читал правила, между ними не
  было ни строки кода: «ошибка → урок» упиралась в файл, «правило →
  проверка» начиналась с руками написанных строк. Теперь
  propose_from_journal() превращает повторы событий (N близнецов за
  сутки — журнал.repeated) в ПРЕДЛОЖЕНИЯ Создателю: факты + готовая
  форма «запиши правило: …». Дом предлагает — закон диктует Создатель;
  авто-законов нет и не будет (правило №40: автор закона != исполнитель).
- ПОТОЛКИ (№465): одна жирная строка не вытесняет остальных — блок
  сам садится на диету ЦЕЛЫМИ правилами с конца (закон L2: полузакон
  опаснее отсутствия), правило длиннее потолка не едет вовсе.
- КЭШ ЧТЕНИЯ (№466): файл перечитывается только когда изменился
  (mtime+размер) — prompt_lines и stats_line в одном ходе не платят
  дважды за один и тот же JSON.
- ensure_file ТРЁХЗНАЧЕН (№467): True — создал, False — уже был,
  None — НЕ СМОГ (отказ прав больше не маскируется под норму; урок
  летит архитектору).
- БИТЫЙ ФАЙЛ ГОВОРИТ (№468): прежде тихая пустота; теперь заповеди едут
  из кода, а статус честно называет беду — «журнал битый, несу ядро
  из кода, скажи архитектору».

Формат файла (дом, день-13): author/executor в шапке (правило №40);
rules — id + rule + logic + check; lessons — topic/error/rule/logic.
Диета день-11: в контекст едет директива и проверка (rule + check);
логика (почему) — в файле, для человека и архитектора.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from core import config

EXECUTOR = "Марфа"          # кто читает правила до действия и отвечает

# ---------------------------------------------------------------
# ЗАПАСНОЕ ЯДРО КОНСТИТУЦИИ (№447): девять заповедей дословно из
# journal/lessons.json Создателя (день-19). Меняется — только правкой
# кода через Архитектора; файл Создателя УТОЧНЯЕТ тексты (чистая правка
# едет), но потеряться конституция больше не может.
# ---------------------------------------------------------------
FALLBACK_CORE_RULES = (
    {"id": "R0", "author": "Илья",
     "rule": "Ошибка — не позор, а урок. Без урока ошибка повторится.",
     "logic": "Метаправило. Из него растут все остальные. Ошибся — "
              "запиши урок: что случилось, почему, как проверить.",
     "check": "Ошибся — запиши урок. Урок без правила — история. "
              "Правило без проверки — теория."},
    {"id": "R1", "author": "Илья",
     "rule": "Путь — только с подпапкой (journal, data, logs). "
             "Корень C:\\Marfa — стоп.",
     "logic": "Корень — ядро, страж блокирует. Журнал в journal, данные "
              "в data, логи в logs.",
     "check": "Путь без подпапки — стоп."},
    {"id": "R2", "author": "Илья",
     "rule": "Нет внешней проверки — нет действия.",
     "logic": "Уверенность — внутреннее убеждение, проверка — внешнее "
              "подтверждение. Это разные вещи.",
     "check": "Уверенность ≠ проверка. Проверки нет — стоп."},
    {"id": "R4", "author": "Илья",
     "rule": "Повтор — эхо, не ответ.",
     "logic": "Эхо означает, что я не обработала новый вопрос.",
     "check": "Ответ = прошлый — стоп, скажи «я зациклилась»."},
    {"id": "R5", "author": "Илья",
     "rule": "На вопрос — ответ, не файл.",
     "logic": "Запись файла — уход от ответа.",
     "check": "Вопрос → текст, не write_file."},
    {"id": "R7", "author": "Илья",
     "rule": "Баг дома ≠ моя ошибка.",
     "logic": "Слух не улучшают усилием, его чинят в коде.",
     "check": "Не работает — чей это баг: мой или инструмента?"},
    {"id": "R11", "author": "Илья",
     "rule": "Не знаю — скажи «не знаю». Не выдумывай.",
     "logic": "Закон фактов. Выдумка — единственный грех. Честное "
              "«не знаю» лучше красивой догадки.",
     "check": "Нет факта — нет ответа. Скажи «не знаю»."},
    {"id": "R12", "author": "Илья",
     "rule": "Молчание — не разрешение.",
     "logic": "Если ответа нет N циклов — это не «да», это тишина. "
              "Действие без разрешения — ошибка.",
     "check": "Нет ответа N циклов — стоп, фиксируй в лог, жди."},
    {"id": "R13", "author": "Илья",
     "rule": "Цифра без источника и окна — шум.",
     "logic": "14 за сутки и 2 в цикле — разные срезы. Число без окна "
              "нельзя проверить.",
     "check": "Называю число — называю источник и период."},
)

# Потолки текста правила из файла (№465): девятка из кода заведомо
# короткая; жирная правка файла не едет вовсе — карантин, едет ядро.
RULE_TEXT_MAX_CHARS = 600
RULE_CHECK_MAX_CHARS = 300

# Мост «событие → правило» (№446): порог и окно повторов.
PROPOSAL_THRESHOLD = 3          # близнецов за окно → предложение
PROPOSAL_WINDOW_HOURS = 24
_PROPOSALS_CAP = 100            # книга предложений — не летопись

_cache: dict = {"stamp": None, "rec": None, "health": ""}


def lessons_path() -> Path:
    """Путь к органу — лениво от config (закон песочниц: тесты дома
    не протекают в живой журнал, как reminders и answer_cache)."""
    return Path(config.LESSONS_FILE)


def _skeleton() -> dict:
    """Скелет пустого органа: шапка по правилу №40 (автор — Создатель,
    исполнитель — Марфа) и пустые секции. Только для РОЖДЕНИЯ файла:
    никакая перезапись существующего недопустима (Ф113)."""
    return {"author": "Илья", "executor": EXECUTOR,
            "rules": [], "lessons": []}


def ensure_file():
    """Саморождение органа: папка + скелет, ТОЛЬКО если файла нет.

    КРУГ 40 (№467): возврат ТРЁХЗНАЧЕН — True (создал), False (уже
    был), None (не смог: диск/права — отказ прав больше не выглядит
    как норма, урок летит архитектору). Битый существующий файл НЕ
    трогаем (лечение отсутствия, не перезапись незнания).
    """
    try:
        p = lessons_path()
        if p.exists():
            return False
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(_skeleton(), ensure_ascii=False,
                                indent=1), encoding="utf-8")
        return True
    except OSError:
        _tell_architect("журнал-уроков-беда",
                        "lessons.json не смогла родить (диск/права?) — "
                        "расскажи архитектору")
        return None


def _tell_architect(kind: str, text: str) -> None:
    """Урок в журнал событий (правило 6.6: логи — истина), честным
    сортом (№445: у бед журнала своё имя, не безликое «прочее»).
    Журнал событий сам упал — молчим: один орган не тянет за собой
    другой."""
    try:
        from evolution import journal
        journal.log_lesson(kind, text)
    except Exception:
        pass


def load() -> dict:
    """Читать журнал: словарь с rules/lessons (может быть пустым).

    КЭШ (№466): перечитываем только изменившийся файл (mtime+размер).
    Битый JSON — честная пустота + урок архитектору; здоровье органа
    запоминается для stats_line (№468: дом говорит, что несёт ядро
    из кода, а не молчит)."""
    ensure_file()
    p = lessons_path()
    try:
        st = p.stat()
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        return {"rules": [], "lessons": []}
    if _cache["rec"] is not None and _cache["stamp"] == stamp:
        return _cache["rec"]
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError:
        return {"rules": [], "lessons": []}
    try:
        rec = json.loads(raw)
    except ValueError:
        _tell_architect("журнал-уроков-беда",
                        "lessons.json битый — несу заповеди из кода, "
                        "расскажи архитектору")
        _cache.update(stamp=stamp, rec={"rules": [], "lessons": []},
                      health="битый")
        return _cache["rec"]
    if not isinstance(rec, dict):
        _tell_architect("журнал-уроков-беда",
                        "lessons.json не словарь — несу заповеди из "
                        "кода, расскажи архитектору")
        _cache.update(stamp=stamp, rec={"rules": [], "lessons": []},
                      health="не словарь")
        return _cache["rec"]
    _cache.update(stamp=stamp, rec=rec, health="")
    return rec


def _norm_id(v) -> str:
    """Нормальный вид id правила: R1, без регистра и пробелов —
    «r1 » и «R1» один закон (журнал пишет человек, не парсер)."""
    return str(v or "").strip().upper()


def _rule_text_ok(r: dict) -> tuple:
    """Чист ли текст правила из файла (№448/465): непустой, в потолках
    длины, без команд для меня (guard.check_injection — третий слой
    после замка journal/ и AST run_python). Страж недоступен — карантин
    fail-closed: едет ядро из кода, проверенное построением."""
    text = str(r.get("rule") or r.get("text") or "").strip()
    if not text:
        return False, "пустой текст"
    if len(text) > RULE_TEXT_MAX_CHARS:
        return False, "текст длиннее %d симв" % RULE_TEXT_MAX_CHARS
    check = str(r.get("check") or "").strip()
    if len(check) > RULE_CHECK_MAX_CHARS:
        return False, "проверка длиннее %d симв" % RULE_CHECK_MAX_CHARS
    try:
        from safety import guard
        v = guard.check_injection(text + (" " + check if check else ""))
        if not v.allowed():
            return False, "в тексте команды для меня (%s)" % v.reason
    except Exception:
        return False, "страж недоступен"
    return True, ""


def core_rules() -> list[dict]:
    """Девять заповедей — в каноническом порядке закона
    (config.LESSONS_CORE_IDS), НЕ в порядке файла.

    КРУГ 40 (№447): файл УТОЧНЯЕТ, код ГАРАНТИРУЕТ. Чистая правка ядра
    из журнала едет (Создатель правит формулировки своими руками);
    грязная (инъекция, потолок длины) — КАРАНТИН с уроком архитектору;
    отсутствующая — едет из FALLBACK_CORE_RULES. Ядро полно ВСЕГДА."""
    fallback = {r["id"]: r for r in FALLBACK_CORE_RULES}
    rec = load()
    rules = rec.get("rules")
    by_id: dict[str, dict] = {}
    if isinstance(rules, list):
        for r in rules:
            if isinstance(r, dict):
                rid = _norm_id(r.get("id"))
                if rid:
                    by_id[rid] = r
    out: list[dict] = []
    for want in config.LESSONS_CORE_IDS:
        rid = _norm_id(want)
        r = by_id.get(rid)
        if r is not None:
            ok, why = _rule_text_ok(r)
            if ok:
                out.append(r)
                continue
            _tell_architect("конституция-карантин",
                            "%s из журнала не прошёл проверку (%s) — "
                            "несу заповедь из кода" % (rid, why))
        base = fallback.get(rid)
        if base is not None:
            out.append(base)
    return out


def prompt_lines() -> list[str]:
    """Ядерные правила строками промпта: «R1: текст — проверка: …».

    Диета день-11: директива + проверка; логика (почему) остаётся в
    файле — человеку. Поле text понимается как синоним rule (журнал
    диктуется Создателем, формат мягкий). Разрезания правил НЕТ:
    длинное правило либо едет целиком, либо не едет вовсе — потолок
    блока (config.LESSONS_PROMPT_CAP_TOKENS) снимает ЦЕЛЫЕ правила
    с конца (№465: одна жирная строка не вытесняет остальных;
    полузакон опаснее отсутствия — закон L2)."""
    out: list[str] = []
    for r in core_rules():
        rid = _norm_id(r.get("id"))
        text = str(r.get("rule") or r.get("text") or "").strip()
        check = str(r.get("check") or "").strip()
        line = "%s: %s" % (rid, text)
        if check:
            line += " — проверка: %s" % check
        out.append(line)
    cap = int(config.LESSONS_PROMPT_CAP_TOKENS)
    while out and config.token_estimate("\n".join(out)) > cap:
        out.pop()
    return out


def _plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return few
    return many


# ---------------------------------------------------------------
# МОСТ «СОБЫТИЕ → ПРАВИЛО» (№446): повторы → предложения Создателю
# ---------------------------------------------------------------

def proposals_path() -> Path:
    """Книга предложений — data\\evolution\\proposals.json (НЕ журнал
    Создателя: lessons.json неприкосновенен, круг 37; предложения —
    факты дома, а не законы)."""
    return Path(config.EVOLUTION_DIR) / "proposals.json"


def _load_proposals() -> list:
    try:
        rec = json.loads(proposals_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return rec if isinstance(rec, list) else []


def _save_proposals(items: list) -> None:
    """Атомарно (tmp + replace): крах посреди записи не оставляет
    полкниги; потолок — последние _PROPOSALS_CAP записей."""
    p = proposals_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(items[-_PROPOSALS_CAP:],
                              ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(p)


def propose_from_journal() -> list:
    """МОСТ: N одинаковых событий за сутки → ПРЕДЛОЖЕНИЕ Создателю.

    Дом НЕ пишет законы (правило №40): предложение несёт факты — сорт,
    сколько раз, окно, первый и последний штамп — и готовую форму
    «запиши правило: …» для органов Создателя. Повторно один и тот же
    (сорт, текст) не предлагается — книга помнит всё, что уже было."""
    from evolution import journal
    book = _load_proposals()
    seen = {(str(p.get("kind")), str(p.get("text")))
            for p in book if isinstance(p, dict)}
    fresh: list = []
    for g in journal.repeated(window_hours=PROPOSAL_WINDOW_HOURS,
                              min_count=PROPOSAL_THRESHOLD):
        key = (g["kind"], g["text"])
        if key in seen:
            continue
        seen.add(key)
        rec = {"id": "P%04d" % (len(book) + len(fresh) + 1),
               "kind": g["kind"], "text": g["text"], "count": g["count"],
               "window_hours": PROPOSAL_WINDOW_HOURS,
               "first": g.get("first", ""), "last": g.get("last", ""),
               "created": dt.datetime.now().isoformat(timespec="seconds"),
               "status": "ждёт Создателя"}
        book.append(rec)
        fresh.append(rec)
        _tell_architect("эволюция-предложение",
                        "%s ×%d за сутки — предлагаю Создателю правило"
                        % (g["kind"], g["count"]))
    if fresh:
        _save_proposals(book)
    return fresh


def pending_proposals() -> list:
    """Предложения, ждущие слова Создателя."""
    return [p for p in _load_proposals()
            if isinstance(p, dict) and p.get("status") == "ждёт Создателя"]


def proposals_line() -> str:
    """Строка для статуса (№38: пусто — молчу)."""
    n = len(pending_proposals())
    if n <= 0:
        return ""
    return ("эволюция: %d %s ждёт Создателя — «чему ты учишься»"
            % (n, _plural(n, "предложение", "предложения", "предложений")))


def stats_line() -> str:
    """Строка для панели и статуса: сколько правил и уроков живёт.

    №38: пустому органу в эфире делать нечего — чистый скелет молчит
    (заповеди из кода едут контекстом, им статус не нужен). Но беда —
    ГОВОРИТ (№468): битый журнал честно назван, ядро — из кода."""
    rec = load()
    rules = rec.get("rules")
    lessons_list = rec.get("lessons")
    n_rules = len(rules) if isinstance(rules, list) else 0
    n_lessons = len(lessons_list) if isinstance(lessons_list, list) else 0
    pend = len(pending_proposals())
    if n_rules <= 0 and n_lessons <= 0 and pend <= 0 and not _cache["health"]:
        return ""
    s = ("журнал уроков: %d заповедей несу в каждом ходе; рабочий журнал: "
         "%d правил, %d уроков"
         % (len(core_rules()), n_rules, n_lessons))
    if _cache["health"]:
        s += ("; файл %s — несу заповеди из кода, скажи архитектору"
              % _cache["health"])
    if pend:
        s += "; %s" % proposals_line()
    return s
