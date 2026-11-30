# -*- coding: utf-8 -*-
"""evolution/procedure.py — ПРОЦЕДУРА ДО ДЕЙСТВИЯ (круг 37, день-19).

Родилась не на станции — в разговоре Создателя с Марфой. Марфа сказала:
«процедура существует, но не включена в процесс». Создатель ответил
механизмом, а не уговором: чек-лист Марфы ложится файлом
data\\procedure.json (формат: {"steps": [...], "when": "перед любым
действием", "author": "Марфа"}), а дом читает его ПЕРЕД каждым
действием и останавливает действие без подтверждённых шагов. Цикл
эволюции замыкается кодом: она создала процедуру → дом встроил чтение →
она применяет → видит последствия → создаёт новую. Не в промпте —
в цикле.

ТРИ ЗАКОНА ОРГАНА (отличие от lessons — принципиальное):

1. НЕТ САМОРОЖДЕНИЯ. lessons.ensure_file() рождает скелет сам — журнал
   обязан существовать всегда. Процедуру рождает ТОЛЬКО Марфа, своим
   write_file: файл без автора — не процедура, а заготовка станции.
   Нет файла — ворота спят, молча (это не ошибка и не урок: состояние
   «ещё не создала»). Появился — ворота просыпаются СЛЕДУЮЩИМ же
   действием, без рестарта: файл читается у каждого действия, как
   lessons читается у каждого хода.

2. ДОМ НЕ ПИШЕТ В ФАЙЛ НИКОГДА. Орган — читатель. Правит процедуру
   сама Марфа (через те же ворота: чтобы сменить чек-лист, его надо
   пройти — закон един для всех путей, включая её собственный файл;
   цикл эволюции не обходит свои ворота). Сменить процедуру может и
   Создатель — руками, файл лежит в data\\.

3. ПОДТВЕРЖДЕНИЕ — ЦИТАТА. Шаг считается пройденным, когда действие
   несёт поле "procedure" (список подтверждений), в котором текст шага
   ЦЕЛИКОМ содержится в одном из подтверждений (нормализованная
   свёрка: регистр, ё→е, пунктуация и пробелы не важны — «Прочитала:
   прочитай путь!» закрывает шаг «прочитай путь»). Номер шага или
   «✓» подтверждением не считается: процедура — ритуал чтения своего
   закона перед делом, а не галочка. Форма щедра (строка, список,
   словари с ключами step/text/confirm — мозг 30B не обязан помнить
   JSON-схему наизусть), суть строга (цитата шага, все шаги).

Броня органа — как у lessons: битый JSON не роняет ворота (честный
None + урок архитектору), OSError — тоже. Ворота — орган, не страж:
собственный крах не запирает дом (действие едет дальше с уроком), в
отличие от замка стража, который fail-closed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from core import config

# Ворота стоят на этих инструментах (протокол Создателя, дословно):
# запись файлов и моторика рук — действия, меняющие мир. Чтение и
# разговор воротами не обложены: процедура — «перед ДЕЙСТВИЕМ», не
# «перед словом».
GATED_TOOLS = ("write_file", "ui_action")

# Ключи словаря-подтверждения: мозг может назвать поле по-своему,
# читаем щедро (закон «переводчик ключа» Ф83 — ответ под чужим ключом
# всё равно ответ).
_CONFIRM_KEYS = ("step", "text", "confirm", "confirmation", "name",
                 "value", "check")

# Нормализация сверки: ё→е (урок В8 круга 33 — «ещё» и «еще» один
# закон), нижний регистр, пунктуация в пробел, пробелы схлопываются.
_PUNCT_RX = re.compile(r"[^\w\s]+", re.UNICODE)
_SPACES_RX = re.compile(r"\s+")


def _norm(s: str) -> str:
    t = _PUNCT_RX.sub(" ", str(s or "").lower().replace("ё", "е"))
    return _SPACES_RX.sub(" ", t).strip()


def procedure_path() -> Path:
    """Путь к органу — ЛЕНИВО от config (закон reminders: Path(
    config.DATA_DIR) / «…» следует за песочницей тестов; константа на
    импорте протекла бы в живой дом — урок автопесочницы дня-9)."""
    return Path(config.DATA_DIR) / "procedure.json"


def _tell_architect(text: str) -> None:
    """Урок в журнал событий (правило 6.6). Сам журнал упал — молчим:
    один орган не тянет за собой другой."""
    try:
        from evolution import journal
        journal.log_lesson("прочее", text)
    except Exception:
        pass


def load() -> Optional[dict]:
    """Читать процедуру Марфы: {steps, when, author} или None.

    None — честное «ворота спят» в трёх случаях: файла нет (процедуру
    ещё не создали), JSON битый (расскажу архитектору — файл трогать
    НЕ буду: правит его Марфа, не дом), шагов нет после чистки
    ({"steps": []} — Марфа сама сняла чек-лист; её право, видно в
    файле). Пустая процедура — не сломанная процедура.
    """
    try:
        raw = procedure_path().read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        rec = json.loads(raw)
    except ValueError:
        _tell_architect("процедура: procedure.json битый — ворота "
                        "спят, расскажи архитектору (файл не трогаю)")
        return None
    if not isinstance(rec, dict):
        return None
    return rec


def steps(proc: Optional[dict]) -> list[str]:
    """Шаги процедуры непустыми строками. Мусор (числа, None, пустые)
    вычищается молча: некорректный шаг не тормозит валидные."""
    if not isinstance(proc, dict):
        return []
    raw = proc.get("steps")
    if not isinstance(raw, list):
        return []
    return [str(s).strip() for s in raw
            if isinstance(s, str) and s.strip()]


def when_text(proc: Optional[dict]) -> str:
    """Заявка процедуры «когда» — для шапки блока. Декларация, не
    код: ворота дома — код (директива мягка, замок твёрд — как R1)."""
    w = str((proc or {}).get("when") or "").strip()
    return w or "перед любым действием"


def author_text(proc: Optional[dict]) -> str:
    """Автор процедуры — для шапки блока (правило №40: у закона есть
    автор). Пусто — честно «не назван»."""
    a = str((proc or {}).get("author") or "").strip()
    return a or "не назван"


def _confirmations(action: dict) -> list[str]:
    """Достать подтверждения из действия. Форма щедрая: строка (все
    шаги одной строкой), список (строки или словари с ключами
    step/text/confirm/...), словарь целиком (список под steps/checked/
    confirmations). Всё прочее — пусто: отсутствие подтверждений не
    ошибка формата, а не пройденная процедура."""
    def _strings(v) -> list[str]:
        if isinstance(v, str):
            return [v] if v.strip() else []
        if isinstance(v, list):
            out: list[str] = []
            for item in v:
                out.extend(_strings(item))
            return out
        if isinstance(v, dict):
            out = []
            for key in ("steps", "checked", "confirmations",
                        "procedure", "list"):
                if key in v:
                    out.extend(_strings(v[key]))
            for key in _CONFIRM_KEYS:
                if isinstance(v.get(key), str) and v[key].strip():
                    out.append(v[key])
            return out
        return []

    if not isinstance(action, dict):
        return []
    return _strings(action.get("procedure"))


def unconfirmed_steps(action: dict, proc_steps: list[str]) -> list[str]:
    """Какие шаги НЕ подтверждены этим действием. Порядок — файла:
    стоп-текст перечисляет непройденное в порядке чек-листа."""
    confirms = [_norm(c) for c in _confirmations(action) if _norm(c)]
    missing: list[str] = []
    for st in proc_steps:
        ns = _norm(st)
        if not ns:                      # шаг из одних знаков — не шаг
            continue
        if not any(ns in c for c in confirms):
            missing.append(st)
    return missing


def prompt_block() -> str:
    """Блок процедуры для подвижного хвоста хода (как уроки — К10
    круга 33: статика не рвёт KV-префикс; процедура меняется редко, а
    когда меняется — это событие эволюции, хвост для того и хвост).

    Нет файла — пустая строка (№38: пустому органу в эфире делать
    нечего). Есть — чек-лист и ЗАКАЗ формата подтверждения: мозг
    должен знать, ЧТО приложить к действию, до того как ворота
    остановят его первым же стопом.
    """
    proc = load()
    ps = steps(proc)
    if not ps:
        return ""
    lines = [
        "ПРОЦЕДУРА ДО ДЕЙСТВИЯ (моя — data\\procedure.json, автор: %s; "
        "когда: %s). Перед КАЖДЫМ действием (write_file, ui_action) "
        "обязана пройти все шаги и приложить к действию поле "
        "\"procedure\" — список подтверждений, каждое ЦЕЛИКОМ содержит "
        "текст шага. Без поля дом остановит действие:"
        % (author_text(proc), when_text(proc)),
    ]
    cap_chars = int(config.PROCEDURE_PROMPT_CAP_TOKENS) \
        * int(config.CHARS_PER_TOKEN_EST)
    shown = 0
    used = 0
    for i, st in enumerate(ps, 1):
        line = "%d. %s" % (i, st)
        if used + len(line) > cap_chars and shown >= 1:
            break
        lines.append(line)
        used += len(line) + 1
        shown += 1
    rest = len(ps) - shown
    if rest > 0:
        lines.append("…и ещё %d шаг(а/ов): процедура длиннее потолка "
                     "хвоста — прочитай файл data\\procedure.json "
                     "целиком, ворота проверяют ВСЕ шаги." % rest)
    return "\n".join(lines)


def stop_text(missing: list[str]) -> str:
    """Голос Марфы на непройденную процедуру. Начало — дословно из
    протокола Создателя («Процедура не пройдена: остановилась»),
    дальше — чему дом её учит: какие шаги не подтверждены и каким
    полем их нести. Список — до 5 шагов + честный счёт (длинная
    процедура не загромождает чат, счёт говорит о размере)."""
    head = "Процедура не пройдена: остановилась."
    if not missing:
        return head
    shown = missing[:5]
    body = "\n".join("%d. %s" % (i, st)
                     for i, st in enumerate(shown, 1))
    if len(missing) > len(shown):
        body += "\n…и ещё %d шаг(а/ов) — прочитай data\\procedure.json." \
            % (len(missing) - len(shown))
    return (
        head + "\nПеред этим действием я не прошла шаги своего чек-"
        "листа (data\\procedure.json, автор — я):\n" + body +
        "\nДом остановил выполнение: к действию (write_file, ui_action) "
        "я обязана приложить поле \"procedure\" — список подтверждений, "
        "каждое ЦЕЛИКОМ содержит текст шага. Повтори просьбу — пройду "
        "чек-лист и приложу подтверждения."
    )
