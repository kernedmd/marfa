# -*- coding: utf-8 -*-
r"""core/interceptor.py — ЖЁСТКИЙ ПЕРЕХВАТЧИК ХОДА (Путь 3, Этап 4; ТЗ 14.12).

Порядок закона (ТЗ Этап 4, дословно):
1) КАРТА: точные триггеры interceptor_map.json (config.INTERCEPTOR_MAP_FILE)
   — ВЫШЕ всего. Триггер — ФРАЗА ЦЕЛИКОМ (lower/strip): подстроки не
   срабатывают в принципе, «перепиши screenshot.py» зовёт ремонт, а НЕ
   старый скриншот, даже если слово «скриншот» живёт в карте Создателя
   (приёмка ТЗ: старые кнопки не ломаются, новые мета-инструкции едут
   мимо старых кнопок);
2) classify() из Этапа 1: conversation — мгновенно (None, None), в мозг,
   без задержек (приёмка ТЗ: «обычный разговор идёт в мозг без задержек»);
3) route() из Этапа 2: intent != conversation получает жёсткий маршрут;
   каждый выбор — журнал journal\router.jsonl (риск-митигация №2 ТЗ);
4) execute(): ИСПОЛНЕНИЕ ОРГАНАМИ ДОМА, не фантазиями:
   - restart_service -> доктор: команды ТОЛЬКО из start_marfa.json,
     кулдаун 30 мин у него же — единый закон лечения (Этап 3);
   - read_file -> руки (страж check_path/check_secrets внутри hands);
   - repair -> конвейер ремонта (repair.make_patch): патч в песочницу,
     внедрение — за Создателем («примени патч №») или Марфой с бронёй.
     Без требования кодер не пишется: вопрос Создателю, не слепой патч;
   - analyze_file -> честный разбор: факты файла + компиляция .py
     (хвост ошибки компилятора = диагноз);
   - прочие имена (карта Создателя) -> мастерская Ф161 (core/customtools),
     нет инструмента — честный «не найден», дом не выдумывает.

ЖЁСТКОСТЬ — В КОДЕ: критические точки без вероятностей (принцип
Создателя из ТЗ). execute() отвечает СТРОКОЙ: Reply строит вставка в
agent.py — цикл импортов не заводим (интерсептор не знает агента).

СБОЙ ПЕРЕХВАТЧИКА ≠ СМЕРТЬ ХОДА: исключение ловит вставка в _dispatch,
урок летит архитектору, ход едет прежним трактом (fail-open, как у
калитки: доступность дома прежде запертости — выбор круга 33 осознан).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

from core import config, customtools, doctor, hands, intent, router

_LOCK = threading.Lock()

# пределы разбора файла (analyze_file):facts-часть честная, не лекция
_ANALYZE_HEAD = 2000
_ANALYZE_TIMEOUT_SECS = 60

# Ф187 «ШАБЛОН — НЕ ТРЕБОВАНИЕ» (день-18, тот же закон, что у рефлекса
# «почини» и code_patch): заглушка в угловых скобках — не заказ, кодер
# по ней писал бы мусор. Копия закона agent._TEMPLATE_RE — не импорт:
# перехватчик лёгкий, тяжёлый agent не тянет (цикл импортов не заводим)
_TEMPLATE_RE = re.compile(
    r"<(?:что|имя|файл|текст|путь|номер|твоими|N|№)[^<>]{0,24}>")


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _map_hit(text_norm: str):
    """(tool, args) по ТОЧНОЙ фразе из карты Создателя; None — мимо.

    Карта — ДАННЫЕ (config.INTERCEPTOR_MAP_FILE), формат:
        {"фраза": {"tool": "имя", "args": {}}}
    Битый/отсутствующий файл — мимо: свои кнопки дом не выдумывает."""
    try:
        data = json.loads(
            Path(config.INTERCEPTOR_MAP_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    for trigger, entry in data.items():
        if _norm(trigger) == text_norm and isinstance(entry, dict):
            tool = str(entry.get("tool") or "").strip()
            if tool:
                args = entry.get("args")
                return tool, (args if isinstance(args, dict) else {})
    return None


def _log_choice(intent_name: str, tool: str, args: dict,
                user_text: str) -> None:
    """Каждый выбор маршрутизатора — журнал (риск-митигация №2 ТЗ):
    «маршрутизатор выбирает неправильный инструмент» лечится следом,
    а не молчанием. Больной журнал не роняет ход."""
    rec = {"ts": dt.datetime.now().isoformat(timespec="seconds"),
           "intent": intent_name, "tool": tool, "args": args,
           "text": str(user_text or "")[:200]}
    try:
        with _LOCK:
            path = config.ROUTER_JOURNAL_FILE
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except (OSError, ValueError):
        pass


def try_intercept(user_text: str) -> tuple:
    """(tool, args) или (None, None) — управление в мозг. Решение — код.

    Приёмка Этапа 4 (ТЗ, дословно):
    - старые триггеры (карта) работают без изменений;
    - «перепиши X» едет repair'ом, НЕ старым скриншотом;
    - «привет» — (None, None), мозг, без задержек.
    """
    text_norm = _norm(user_text)
    if not text_norm:
        return (None, None)
    hit = _map_hit(text_norm)
    if hit is not None:
        return hit                    # карта Создателя выше (ТЗ)
    intent_name = intent.classify(user_text)
    if intent_name == intent.INTENT_CONVERSATION:
        return (None, None)           # разговор — в мозг (ТЗ)
    decision = router.route(intent_name, user_text)
    if decision is None:
        return (None, None)           # маршрута нет — мозг сам (ТЗ)
    _log_choice(intent_name, decision[0], decision[1], user_text)
    return decision


# ------------------ ИСПОЛНЕНИЕ: органы, не фантазии ------------------

def _s(args: dict, *keys: str) -> str:
    """Первый непустой аргумент из возможных ключей (мозг и карта
    равноправны в именовании полей — закон apply_patch-ветки: ход
    не должен ходить по кругу из-за чужого имени ключа)."""
    for key in keys:
        value = str(args.get(key) or "").strip()
        if value:
            return value
    return ""


def _restart_service(args: dict) -> str:
    sid = _s(args, "service", "sid", "name")
    known = ([row[0] for row in doctor.SERVICES]
             + [row[0] for row in doctor._non_http_services()])
    if sid not in known:
        return ("не знаю службы «%s» — знаю только: %s. Лечить можно "
                "только их" % (sid or "?", ", ".join(sorted(known))))
    actions = doctor.heal([sid])
    return "самоинициация: " + "; ".join(actions)


def _read_file(args: dict) -> str:
    path = _s(args, "path", "file", "filename")
    if not path:
        return "какой файл показать? назови путь внутри дома"
    return hands.read_file(path)      # страж и лимиты — внутри рук


def _repair(args: dict) -> str:
    from core import repair           # поздний импорт: конвейер тяжёл
    path = _s(args, "file", "path", "filename", "target")
    requirement = _s(args, "requirement", "req", "task", "content", "what")
    if not path:
        return ("какой файл переписать? Назови файл с подпапкой — например, "
                "core/customtools/x.py или scripts/97_Замер.bat")
    if not requirement:
        return ("приняла: чинить «%s». Скажи ЧТО именно сделать — «%s: <что "
                "сделать>» — и кодер напишет патч в песочницу. Без "
                "требования кодер не пишется: чинить вслепую = ломать"
                % (path, path))
    # Ф187: требование-заглушка — не требование (тот же закон, что у
    # рефлекса и code_patch: Создатель повторил совет дома дословно —
    # по «<что исправить>» кодер писал бы мусор)
    if _TEMPLATE_RE.search(requirement):
        return ("«%s» — это шаблон моего совета, а не требование. Скажи "
                "своими словами, ЧТО именно сделать с %s — например: "
                "«%s: поправь подсказку — пусть объясняет формат входа»"
                % (requirement.strip(), path, path))
    try:
        return repair.make_patch(path, requirement)
    except PermissionError as e:
        return ("СТРАЖ не пустил: %s\nПуть должен быть с подпапкой дома — "
                "например, core/customtools/%s" % (e, path))


def _analyze_file(args: dict) -> str:
    path = _s(args, "path", "file", "filename")
    if not path:
        return "какой файл разобрать? назови путь внутри дома"
    # чтение — через руки: страж резолвит путь (вне дома — отказ),
    # лимиты ответа и секрет-фильтр уже внутри
    text = hands.read_file(path)
    facts = ["строк: %d" % len(text.splitlines()),
             "символов: %d" % len(text)]
    if path.lower().endswith(".py"):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "py_compile", path],
                capture_output=True, text=True,
                timeout=_ANALYZE_TIMEOUT_SECS, cwd=str(config.HOME_DIR))
            if r.returncode == 0:
                facts.append("компиляция: чисто")
            else:
                tail = (r.stderr or r.stdout or "").strip()
                facts.append("компиляция: ОШИБКА — %s"
                             % (tail[-800:] if tail else "без текста"))
        except (subprocess.SubprocessError, OSError) as e:
            facts.append("компиляция: не вышла проверить — %s" % e)
    else:
        facts.append("компиляция: не .py — не проверяю")
    return ("разбор %s\n- %s\n\n%s"
            % (path, "\n- ".join(facts), text[:_ANALYZE_HEAD]))


def execute(tool: str, args) -> str:
    """Исполнить решение перехватчика. Ответ — русский текст (Reply
    строит вставка в agent.py). Броня — вне: исключение поймает
    вставка, урок полетит архитектору, ход не умрёт."""
    args = args if isinstance(args, dict) else {}
    tool = str(tool or "").strip()
    if tool == "restart_service":
        return _restart_service(args)
    if tool == "read_file":
        return _read_file(args)
    if tool == "repair":
        return _repair(args)
    if tool == "analyze_file":
        return _analyze_file(args)
    # карта Создателя может звать свои имена — мастерская Ф161:
    # скан-без-исполнения, отдельный процесс, белые импорты
    custom = customtools.call(tool, args)
    if custom is not None:
        return str(custom)
    return ("инструмент «%s» не найден: ни путь 3 (restart_service, "
            "read_file, repair, analyze_file), ни мастерская "
            "core\\customtools. Скажи Создателю — он либо добавит кнопку "
            "в interceptor_map.json, либо родит инструмент в мастерской"
            % tool)
