# -*- coding: utf-8 -*-
"""core/promptweight.py — Ф43 «ВЕС ПРОМПТА» (день-9, 24.11).

Фронт 1: скорость. Штамп «N с · мозг · N ток · промпт M» уже показывает
диагноз каждого хода, но Создателю нужна ЦЕЛАЯ картина: из чего промпт
состоит и сколько в нём свободно. «вес промпта» собирает её из двух
источников разной честности:

- ЖУРНАЛ МОЗГА (истина): последний ход нёс столько-то ток промпта —
  число от сервера, не оценка;
- РАСКЛАДКА ПО СЛОЯМ (оценка): ядро+манифест+законы, состояние дома,
  воспоминания RAG, история — считаются по тем же функциям, из которых
  агент собирает промпт. Оценка честно подписана «оценка»: токенайзер
  Qwen считает не так, как chars/4, но порядок величин верен.

Лечение читается из ответа: большой промпт = долгий ПРЕФИКС ответа
(мозг пересчитывает его каждый ход без KV-кэша; с Ф42 — один раз).
"""
from __future__ import annotations

import json
from pathlib import Path

from core import config

# эмпирика для русского текста в токенайзерах Qwen: ~3,6-4 симв/ток.
# Честная ОЦЕНКА, не истина — подпись «оценка» в ответе обязательна.
CHARS_PER_TOKEN = 3.8


def _est_tokens(text: str) -> int:
    """Оценка токенов текста (русская речь)."""
    return _est_tokens_from_chars(len(str(text or "")))


def _est_tokens_from_chars(chars: int) -> int:
    """Оценка токенов по ДЛИНЕ текста в символах."""
    return max(1, round(int(chars) / CHARS_PER_TOKEN))


def _last_brain_prompt_tokens() -> int | None:
    """Истина от сервера: prompt_tokens последнего хода из журнала
    мозга. Журнала/строки/поля нет — None (честно, не ноль)."""
    try:
        lines = Path(config.BRAIN_LOG_FILE).read_text(
            encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict):
            continue
        try:
            # день-13, урок живого чтения: журнал пишет «prompt_tokens»,
            # а читали «ptok» — на живой станции истина сервера была
            # всегда None, якорь проверял опечатку фикстуры
            v = int(rec.get("prompt_tokens") or 0)
        except (TypeError, ValueError):
            v = 0
        if v > 0:
            return v
    return None


def _layers() -> list[tuple[str, int]]:
    """Оценка слоёв контекста теми же кусками, что собирает агент
    (день-11, Ф77): СТАТИЧНЫЙ ПРЕФИКС (личность+стройный манифест+
    законы+доктрина — не меняется от хода к ходу, KV-кэш живёт) и
    ПОДВИЖНЫЙ ХВОСТ ХОДА (состояние+RAG — читается заново каждым
    ходом). Каждый слой в своей броне: упавший орган не роняет ответ,
    слой считается пустым (и честно подписывается)."""
    out: list[tuple[str, int]] = []
    try:
        # КРУГ 40 (№476): слой — сам _static_core() агента, не ручная
        # копия: прежняя ручная сборка (личность+манифест+скорость+тон)
        # молчала о трёх законах (ГОЛОС/УШИ/ФАКТ — ~540 ток кругов 23-29),
        # и «вес промпта» систематически занижал статику; зеркало веса
        # обязано видеть ту же правду, что и мозг
        from core import agent as _agent
        static = _agent.Agent._static_core()
        out.append(("статичный префикс: личность, стройный манифест, все "
                    "законы (ГОЛОС/УШИ/ФАКТ/СКОРОСТЬ/РАЗГОВОР)", len(static)))
    except Exception:
        out.append(("статичный префикс (не собрался — орган спит)", 0))
    # КРУГ 38 (аудит 370): подпись слоя — ПРАВДА о месте жизни. Уроки
    # с К10 круга 33 едут в ПОДВИЖНОМ ХВОСТЕ (статика не рвёт
    # KV-префикс) — прежняя подпись «в статичном префиксе» обещала
    # лишние ~450 ток статики каждый ход. Процедура (круг 37) — рядом
    # с уроками, тем же законом хвоста.
    try:
        from evolution import lessons as _lessons
        _ls = _lessons.prompt_lines()
        if _ls:
            out.append(("журнал уроков: девять заповедей — в ПОДВИЖНОМ "
                        "ХВОСТЕ хода (К10 круга 33: статика не рвёт "
                        "KV-префикс; круг 40 №464: хвост резервирует им "
                        "место — не режутся)",
                        len("\n".join(_ls))))
        else:
            out.append(("журнал уроков: пуст — блока в промпте нет (Ф77)",
                        0))
    except Exception:
        out.append(("журнал уроков (не собрался — орган спит)", 0))
    try:
        from evolution import procedure as _procedure
        _pb = _procedure.prompt_block()
        if _pb:
            out.append(("чек-лист процедуры — тоже в хвосте хода (круг 37)",
                        len(_pb)))
    except Exception:
        pass          # процедуры нет — слоя нет; organ в своей броне
    try:
        from core import agent as _agent
        out.append(("доктрина Создателя (тоже статична — в префиксе)",
                    len(_agent.load_doctrine())))
    except Exception:
        out.append(("доктрина (не собралась)", 0))
    try:
        from core import agent as _agent
        out.append(("хвост хода: состояние дома (часы, органы) + RAG — "
                    "перечитывается каждым ходом",
                    len(_agent._house_state())))
    except Exception:
        out.append(("хвост хода (не собрался)", 0))
    return out


def render() -> str:
    """«вес промпта» — картина одним ответом: истина журнала + оценка
    слоёв + бюджет + как это лечится.

    КРУГ 41 (№481): закон контекста честен ВШЕСТЕРОМ и картина — тоже:
    котёл (система+хвост) + история + слова Создателя + генерация +
    оверхед шаблона. Прежний отчёт молчал о преамбуле мозга и живом
    потолке хвоста — Создатель лечил медленность по неполной цифре.
    """
    lines = ["ВЕС ПРОМПТА:"]
    real = _last_brain_prompt_tokens()
    if real is not None:
        lines.append("последний ход нёс %d ток промпта — истина от "
                     "сервера (журнал мозга)" % real)
    else:
        lines.append("журнал мозга ещё пуст — ходов к мозгу не было "
                     "(или он ещё не думал); покажу только оценку слоёв")
    layers = _layers()
    total_est = 0
    for name, chars in layers:
        tok = _est_tokens_from_chars(chars)
        total_est += tok
        lines.append("  · %s — ~%d ток (оценка)" % (name, tok))
    # КРУГ 41: преамбула — тоже слой системы (закон считает её)
    try:
        from core.brain import BrainClient as _bc
        pre_tok = _est_tokens(_bc.PREAMBLE)
        lines.append("  · преамбула мозга (формат JSON, закон ключа) — "
                     "~%d ток (оценка)" % pre_tok)
    except Exception:
        pass
    lines.append("  · история диалога — до %d ток, отдельными сообщениями "
                 "поверх системы; прошлые дни — выжимкой (Ф79)"
                 % config.HISTORY_BUDGET_TOKENS)
    budget = config.PROMPT_BUDGET_TOKENS
    lines.append("итого ~%d ток из бюджета %d (+ история до %d, + вопрос)"
                 % (total_est, budget, config.HISTORY_BUDGET_TOKENS))
    # КРУГ 38 (аудит 370/371): картина ЦЕЛИКОМ — служебные токены
    # чат-шаблона (role-маркеры, BOS) и хвост хода входят в цену,
    # которую платит сервер; прежде отчёт молчал о них, и Создатель
    # лечил медленность по неполной цифре.
    # КРУГ 41 (№481): закон ВШЕСТЕРОМ — с котлом и словами Создателя.
    # КРУГ 46: котёл в отчёте — ЖИВОЙ (кран Ф185): сервер назвал 8192 —
    # котёл сжимается до живого остатка; молчит — номинал закона, его
    # держит второй замок brain.ask_json. Отчёт не врёт числом.
    try:
        from core import ctxvalve as _cv
        pot_live = _cv.live_pot_tokens()
        pot_note = (" (живой — кран /props)" if pot_live
                    < config.PROMPT_TAIL_POT_TOKENS
                    else " (номинал закона, сервер молчит — кран не знаю)")
    except Exception:
        pot_live = int(config.PROMPT_TAIL_POT_TOKENS)
        pot_note = " (номинал закона)"
    lines.append("закон контекста честен вшестером: котёл (система+хвост) "
                 "%d%s + история %d + слова Создателя %d + генерация %d + "
                 "оверхед шаблона %d = %d из %d живых"
                 % (pot_live, pot_note,
                    config.HISTORY_BUDGET_TOKENS,
                    config.USER_TEXT_RESERVE_TOKENS,
                    config.GENERATION_BUDGET_TOKENS,
                    config.CHAT_OVERHEAD_TOKENS,
                    pot_live
                    + config.HISTORY_BUDGET_TOKENS
                    + config.USER_TEXT_RESERVE_TOKENS
                    + config.GENERATION_BUDGET_TOKENS
                    + config.CHAT_OVERHEAD_TOKENS,
                    config.CONTEXT_TOKENS))
    # КРУГ 41 (№481): ЖИВОЙ ПОТОЛОК ХВОСТА — смета котла. Диета
    # манифеста (№482) покупает место хвосту: Создатель видит, сколько
    # хвосту осталось и КУДА делась разница.
    try:
        from core import agent as _agent_mod
        from core.brain import BrainClient as _bc2
        sys_tok = config.token_estimate(
            _bc2.PREAMBLE + "\n" + _agent_mod.Agent._static_core())
        tail_chars = max(0, config.PROMPT_TAIL_POT_TOKENS - sys_tok) \
            * config.CHARS_PER_TOKEN_EST
        tail_cap = int(max(0, min(int(config.TURN_CONTEXT_ABS_MAX_CHARS),
                                  tail_chars)))
        lines.append("хвост хода: потолок из котла — %d симв сейчас "
                     "(живая система ~%d ток оценки; база %d при системе "
                     "у потолка, максимум %d на диете)"
                     % (tail_cap, sys_tok, config.TURN_CONTEXT_MAX_CHARS,
                        config.TURN_CONTEXT_ABS_MAX_CHARS))
    except Exception:
        pass          # смета — орган, не страж: сбой не роняет отчёт
    # Ф185 «КРАН» (круг 31): живая правда о контексте сервера — верим
    # органу (/props), а не файлу. В броне: упавший кран не роняет отчёт
    try:
        from core import ctxvalve as _valve
        lines.append("  · " + _valve.truth_line())
    except Exception:
        pass
    lines.append("статичный префикс — KV-кэш сервера: платится один раз "
                "за сессию. Перечитывается каждым ходом только хвост: "
                "состояние+RAG+свежие ходы истории — диета дня-11 (Ф77). "
                "Большой хвост = долгий ПРЕФИКС ответа.")
    return "\n".join(lines)
