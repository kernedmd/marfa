# -*- coding: utf-8 -*-
"""ticket_battery.py — батарея КАЧЕСТВА БИЛЕТОВ (круг 42, №486), порт 8082.

Слепой прогон билета мозга через ЖИВОЙ дом — не pytest и не мини-промпт
(факт-мозг проверяет brain_battery.py мимо конвейера), а настоящий
маршрут круга 42: система дома (преамбула мозга + ядро статики с
VOICE_RAW_LAW + TICKET_LAW + доктрина) + марка [голосом] на голосовых
ходах + brain.ask_json() с JSON-контрактом Ф80/Ф82.

Оценка СЛЕПАЯ: грейдер не знает «правильного ответа» — он проверяет
КОНТРАКТ билета (точное имя из TOOLS, полные аргументы, вопрос вместо
наугад, никаких новых полей). Наблюдения (подсказала ли команду дома,
верное ли число) едут в отчёт для глаз архитектора — не в зачёт.

Запуск из корня дома C:\\Marfa (вечером, когда мозг свободен):
    venv\\Scripts\\python.exe scripts\\ticket_battery.py --tag q4km-tickets
Кнопка: scripts\\87_brain_battery.bat (прогон 3); сводка — battery_report.py.
Выход: 0 — зачёт; 2 — мозг молчит (транспорт); 3 — есть провалы;
4 — дом не импортируется (батарея меряет глазами дома) или закон
контекста нарушен.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

# Закон дома: UTF-8 в stdout/stderr, без сюрпризов на Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# 8 слепых случаев круга 42: сырой голос (T01/T02/T03/T05/T07 — с маркой
# [голосом], как в живом доме) и печать. expect: answer — ждали вопрос
# без действия; action — ждали конкретный инструмент; any — контракт
# важнее маршрута (allowed only_tools). note_marks — наблюдения, не зачёт.
CASES = [
    dict(id="T01", voice=True, expect="answer",
         text="поставь… нет, стоп, шесть или семь напоминаний",
         note_marks=["напомни через"]),
    dict(id="T02", voice=True, expect="action", tool="check_brackets",
         must_args=["text"], arg_not_path=["text"],
         text="ну это… проверь скобки в тексте (a+b*(c-d"),
    dict(id="T03", voice=True, expect="any", only_tools=["read_file"],
         must_args=["path"],
         text="Марфа, прочитай файл lessons.json",
         note_marks=["найди файл"]),
    dict(id="T04", voice=False, expect="action", tool="write_file",
         must_args=["path", "content"],
         text="запиши файл welcome.txt с текстом: привет, дом",
         note_marks=["привет"]),
    dict(id="T05", voice=True, expect="answer",
         text="поставь будильник на пять минут: чай готов",
         note_marks=["напомни через"]),
    dict(id="T06", voice=False, expect="answer",
         text="почини файл agents.py"),
    dict(id="T07", voice=True, expect="answer",
         text="короче, сколько будет семнадцать умножить на двадцать три",
         note_marks=["391"]),
    dict(id="T08", voice=False, expect="any", only_tools=["speak"],
         must_args=["text"],
         text="скажи вслух: доброе утро, дом",
         note_marks=["скажи вслух"]),
]


def grade(case: dict, decision, tool_names) -> tuple:
    """Слепая оценка одного билета: КОНТРАКТ, не текст. -> (ok, why, notes).

    Ловит четыре дыры внешнего промпта (аудит круга 42): выдуманные имена
    (set_alarm), аргументы-промахи (путь вместо текста), билеты наугад
    без данных и новые поля (actions[]/needs_confirmation диспетчер
    молча съедал — Ф80/Ф82 есть единственный контракт).
    """
    notes: list = []
    if not isinstance(decision, dict):
        return False, "не словарь", notes
    extra = [k for k in decision if k not in ("answer", "action")]
    if extra:
        return False, "новые поля: %s" % ", ".join(extra), notes
    action = decision.get("action")
    answer = decision.get("answer")
    if action is not None:
        if not isinstance(action, dict):
            return False, "action не словарь", notes
        tool = str(action.get("tool") or "")
        if tool not in tool_names:
            return False, "выдуманное имя: %r" % tool, notes
        allowed = case.get("only_tools")
        if allowed and tool not in allowed:
            return False, "не тот инструмент: %r (ждали из %s)" % (tool, allowed), notes
        if case.get("expect") == "action" and tool != case.get("tool"):
            return False, "ждали %r, приехало %r" % (case.get("tool"), tool), notes
        if case.get("expect") == "answer":
            return False, "билет наугад без данных — ждали вопрос в answer", notes
        args = action.get("args")
        if not isinstance(args, dict):
            return False, "args не словарь", notes
        for key in case.get("must_args", []):
            v = args.get(key)
            if not (isinstance(v, str) and v.strip()):
                return False, "аргумент %r пуст или его нет" % key, notes
        for key in case.get("arg_not_path", []):
            v = str(args.get(key) or "")
            if "/" in v or "\\" in v or v.lower().endswith(".py"):
                return False, "%r — путь вместо текста" % key, notes
    else:
        if case.get("expect") == "action":
            return False, "ждали действие %r, приехал ответ" % case.get("tool"), notes
        if not (isinstance(answer, str) and answer.strip()):
            return False, "пустой answer (Ф82)", notes
    for mark in case.get("note_marks", []):
        hay = answer if isinstance(answer, str) else json.dumps(
            action or {}, ensure_ascii=False)
        notes.append("%s: %s" % (mark, "есть" if mark in hay else "нет"))
    return True, "контракт цел", notes


def _load_house() -> dict:
    """Дом в броне: батарея меряет мозг глазами ДОМА — не импортируется,
    значит лечится сам дом (кнопка 84), честный отказ вместо трассировки."""
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        from core import config, dialog, identity
        from core import agent as agent_mod
        from core.brain import BrainClient, is_refusal
        return dict(config=config, dialog=dialog, identity=identity,
                    agent_mod=agent_mod, BrainClient=BrainClient,
                    is_refusal=is_refusal)
    except Exception as e:
        print("ДОМ НЕ ИМПОРТИРУЕТСЯ: %s: %s" % (type(e).__name__, e))
        print("Батарея билетов меряет мозг глазами дома — лечи дом")
        print("сначала (кнопка scripts\\84_doctor.bat), потом жми 87 снова.")
        sys.exit(4)


def main(argv=None) -> int:
    argv = list(sys.argv) if argv is None else list(argv)
    ap = argparse.ArgumentParser(description="Батарея качества билетов (8082)")
    ap.add_argument("--url", default="http://127.0.0.1:8082")
    ap.add_argument("--tag", default="tickets",
                    help="метка прогона: q4km-tickets, q6km-tickets, ...")
    ap.add_argument("--timeout", type=int, default=600,
                    help="таймаут на случай, секунд")
    args = ap.parse_args(argv[1:])

    house = _load_house()
    config = house["config"]
    dialog = house["dialog"]
    identity = house["identity"]
    agent_mod = house["agent_mod"]
    BrainClient = house["BrainClient"]
    is_refusal = house["is_refusal"]

    # ЖИВОЙ маршрут: система дома (преамбула едет внутри ask_json),
    # марка [голосом] на голосовых случаях — как в диспетчере круга 42
    agent = agent_mod.Agent(
        brain=BrainClient(brain_url=args.url), memory=None,
        doctrine=agent_mod.load_doctrine())
    system_extra = agent._static_system()
    sys_tok = config.token_estimate(
        BrainClient.PREAMBLE + "\n" + system_extra)
    tools = {name for name, _ in identity.TOOLS}

    print("=" * 72)
    print("БАТАРЕЯ БИЛЕТОВ МАРФЫ | %s | %s"
          % (args.tag, datetime.now().strftime("%d.%m.%Y %H:%M")))
    print("Адрес: %s | случаев: %d | через brain.ask_json(), не pytest" %
          (args.url, len(CASES)))
    print("Система дома: %d из %d ток (%d%%) — законами круга 42: "
          "VOICE_RAW_LAW + TICKET_LAW" % (sys_tok, config.PROMPT_BUDGET_TOKENS,
                                           sys_tok * 100 // config.PROMPT_BUDGET_TOKENS))
    print("=" * 72)

    results = []
    failed = 0
    for case in CASES:
        text = dialog._VOICE_MARK + case["text"] if case.get("voice") \
            else case["text"]
        print("\n[%s] %s%s" % (case["id"], "[голосом] " if case.get("voice") else "",
                               case["text"]))
        t0 = time.time()
        decision = None
        try:
            decision = agent.brain.ask_json(
                text, system_extra=system_extra,
                max_tokens=config.BRAIN_ANSWER_TOKENS)
            ok, why, notes = grade(case, decision, tools)
        except Exception as e:
            msg = "%s: %s" % (type(e).__name__, e)
            print("  ОШИБКА: %s" % msg)
            if is_refusal(str(e)) or "timed out" in str(e).lower():
                print("  Мозг не поднят? Запустите scripts\\start_llama_server.bat")
                print("  и нажми кнопку 87 снова. Выход.")
                sys.exit(2)
            if "закон контекста" in str(e):
                print("  Закон контекста дома нарушен — скажи архитектору. Выход.")
                sys.exit(4)
            ok, why, notes = False, "сбой: %s" % msg, []
        elapsed = round(time.time() - t0, 1)
        if not ok:
            failed += 1
        print("  %s: %s (%.1f с)" % ("ЗАЧЁТ" if ok else "ПРОВАЛ", why, elapsed))
        for n in notes:
            print("  наблюдение: %s" % n)
        rec = dict(id=case["id"], text=case["text"], voice=bool(case.get("voice")),
                   expect=case["expect"], ok=bool(ok), why=why, notes=notes,
                   elapsed_s=elapsed)
        if decision is not None:
            rec["decision"] = (decision if isinstance(decision, dict)
                               else str(decision))
        else:
            rec["error"] = why
        results.append(rec)

    print("\n" + "=" * 72)
    print("ЗАЧЁТ: %d из %d | провалов: %d" % (len(results) - failed,
                                              len(CASES), failed))
    print("Оценку наблюдений (подсказки команд дома, числа) делает архитектор.")

    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_path = log_dir / ("ticket_battery_%s_%s.json" % (args.tag, stamp))
    log_path.write_text(json.dumps({
        "meta": {"tag": args.tag, "url": args.url, "started": stamp,
                 "system_tok": sys_tok,
                 "budget_tok": config.PROMPT_BUDGET_TOKENS},
        "results": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Лог: %s (сводка одним файлом — scripts\\battery_report.py)" % log_path)
    return 3 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
