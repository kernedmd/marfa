# -*- coding: utf-8 -*-
"""core/context.py — Ф51 «ИЕРАРХИЧЕСКИЙ КОНТЕКСТ» (ТЗ 3.1, 0.3, ADR-005).

Контекст 8192 — терапия Этапа 2 (§15, 23.11: живой промпт дорос до
4143 ток и сервер молча резал ЯДРО). День-11 «диета» (24.11): бюджет
промпта 5500, история (Ф53) до 1000 ЕДЕТ ПОВЕРХ — отдельными
сообщениями; генерация 768. Закон честен вчетвером с оверхедом
чат-шаблона (К6 аудита-5: role-маркеры/BOS — CHAT_OVERHEAD_TOKENS=200):
5500 + 1000 + 768 + 200 = 7468 <= 8192 — ЯДРО не выталкивается никогда.

Иерархия (при нехватке бюджета режем СНИЗУ ВВЕРХ):
  L0 доктрина        — нерушима, не режется никогда (Раздел 7);
  L1 состояние дома  — время, RAM, квант; короткое, но при нехватке
                        режется ЦЕЛИКОМ (докстринг прежде обещал «не
                        режется» — круг 38 говорит правду кода); в бою
                        агент ходит с пустым state_text (Ф77);
  L2 правила генома  — режем целиком с конца, никогда не разрезаем правило;
  L2.5 уроки-законы  — ядерные правила журнала уроков (круг 20, Ф112):
                        свой потолок, те же законы резки, что у L2;
  L3 RAG-воспоминания — режем целиком с конца по слабейшей релевантности;
  L4 история диалога — ВСТРОЕННЫЙ путь прямых вызовов (свой лимит 1000
                        ВНУТРИ промпта); в бою история ездит отдельными
                        сообщениями поверх (Ф53, core/brain.py) — агент
                        зовёт build_system БЕЗ history_text.

Ф77 «СТАБИЛЬНЫЙ ПРЕФИКС» (день-11): агент собирает здесь ТОЛЬКО
статику (ядро+стройный манифест+законы+доктрина) — сообщение-система
не меняется от хода к ходу, KV-кэш llama-server живёт. Состояние и
RAG (меняются каждый ход) уехали в хвостовой контекст хода
(core/agent._turn_context), уроки — туда же (К10 круга 33), процедура —
рядом с ними (круг 37). Живыми в бою остаются L0 здесь и хвост хода:
L1-L4 этой функции — путь ПРЯМЫХ вызовов и тестов (не мусор — но и не
бой; прежний докстринг умалчивал, кто из детей ходит в бой).

КРУГ 38 (аудит 362-368): бухгалтерия одна и резервы честны. Прежде
_fit_block считал потолок по строкам, вызывающий — оценкой целого
блока, и Σlevel_tokens ≠ prompt_tokens (урок K2, воспроизведённый в
собственном коде); переводы-разделители между блоками не считались
вовсе; «неприкосновенные» 1000 истории отбирались геномом и уроками
ДО L4; финальная проверка поднимала ValueError вместо дожима. Теперь:
один счётчик (оценка целого блока + разделитель), резерв истории
неприкосновенен до L4, финал — дожим обрезкой снизу; raise — только
когда ядро не влезает само по себе.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core import config

# КРУГ 38 (аудит 362/363): прежний комментарий «внутри промпта 6500,
# на иерархию <= 5500» — бухгалтерия ДО дня-11 (и числа устарели ещё
# раз при диете 6500→5500). Сегодня (Ф53): история ездит отдельными
# сообщениями, системный промпт получает полные PROMPT_BUDGET_TOKENS.
# HIERARCHY_BUDGET — потолок ВСТРОЕННОГО пути (прямой вызов с
# history_text): тогда 1000 истории неприкосновенны ВНУТРИ промпта,
# и ядро обязано влезть без них.
HIERARCHY_BUDGET = config.PROMPT_BUDGET_TOKENS - config.HISTORY_BUDGET_TOKENS


@dataclass
class ContextReport:
    """Прозрачность: что вошло в промпт, что обрезалось (правило 6.6 — логи правды)."""
    prompt_tokens: int = 0
    level_tokens: dict = field(default_factory=dict)
    dropped: list = field(default_factory=list)


def _fit_block(title: str, body: str, remaining: int, report: ContextReport,
               level: str, splittable_lines: Optional[list[str]] = None) -> str:
    """Вписать блок в остаток бюджета. Цельные строки не разрезаем — режем целиком.

    День-11: ПУСТОЕ тело — блока нет вовсе (заголовок без содержания —
    мусор в промпте: Ф77 оставляет состояние пустым в статичной системе).

    КРУГ 38 (аудит 364): level_tokens — ОЦЕНКА ЦЕЛОГО блока, той же
    формулой, что считает вызывающий (used). Прежде здесь был свой
    счёт по строкам с потолком на каждую — и отчёт жил своей жизнью
    (урок K2 из докстринга config.token_estimate, воспроизведённый
    в собственном коде).

    КРУГ 38 (аудит 368): пустой блок — ОДНА беда в журнале («ничего
    не влезло»), а не две («отброшено N строк» о пустоте + «ничего»).
    """
    header = f"[{title}]"
    if not (body or "").strip() and not splittable_lines:
        return ""
    if splittable_lines is None:
        need = config.token_estimate(header + "\n" + body)
        if need <= remaining:
            report.level_tokens[level] = report.level_tokens.get(level, 0) \
                + config.token_estimate(header + "\n" + body + "\n")
            return header + "\n" + body + "\n"
        report.dropped.append(f"{level}: блок {need} ток > остатка {remaining}")
        return ""

    kept, need_total = [], config.token_estimate(header)
    for line in splittable_lines:
        need = config.token_estimate(line) + 1
        if need_total + need > remaining:
            break
        kept.append(line)
        need_total += need
    if not kept:
        report.dropped.append(f"{level}: ничего не влезло (остаток {remaining} ток)")
        return ""
    if len(kept) < len(splittable_lines):
        report.dropped.append(f"{level}: отброшено {len(splittable_lines) - len(kept)} строк")
    block = header + "\n" + "\n".join(kept) + "\n"
    report.level_tokens[level] = report.level_tokens.get(level, 0) \
        + config.token_estimate(block)
    return block


def build_system(doctrine: str, state_text: str, genome_rules: list[str],
                 rag_memories: Optional[list[str]] = None,
                 history_text: str = "",
                 budget: int = config.PROMPT_BUDGET_TOKENS,
                 core: str = "",
                 lessons_rules: Optional[list[str]] = None
                 ) -> tuple[str, ContextReport]:
    """Собрать системный промпт по иерархии с гарантией бюджета (0.3).

    Возвращает (промпт, отчёт). Встроенная история (прямой вызов с
    history_text) вписывается последней из остатка — у неё свой жёсткий
    лимит 1000, и он НЕПРИКОСНОВЕНЕН для L1-L3; иерархия занимает
    остальное.

    H8 аудита: core — статичное нерушимое ядро ДО доктрины (личность,
    манифест, закон скорости): агент сводит свой промпт сюда, и бюджет
    перестаёт быть пожеланием. Ядро не режется никогда; ядро+доктрина
    не влезают в бюджет — ЧП дома (ValueError), а не молчаливое
    переполнение.
    """
    report = ContextReport()
    if budget > config.PROMPT_BUDGET_TOKENS:
        raise ValueError("бюджет промпта выше закона %d — 0.3"
                         % config.PROMPT_BUDGET_TOKENS)

    # L0: доктрина нерушима (Раздел 7). Слишком длинная доктрина — ЧП дома.
    # КРУГ 38 (аудит 363): потолок доктрины — половина ЗАКОННОГО бюджета
    # промпта (5500 // 2 = 2750). Прежний HIERARCHY_BUDGET // 2 = 2250
    # держал доктрину на 500 токенов туже, чем требует закон, — наследие
    # эпохи «история внутри промпта»: двойной урез, который день-11 отменил.
    core = (core or "").strip()
    c_tok = config.token_estimate(core)
    d_tok = config.token_estimate(doctrine)
    if d_tok > config.PROMPT_BUDGET_TOKENS // 2:
        raise ValueError(f"доктрина раздулась до {d_tok} ток — нарушение Раздела 7, чинить руками Ильи")
    l0 = ((core + "\n\n" + doctrine.strip()) if core else doctrine.strip())
    l0_tok = c_tok + d_tok + (1 if core else 0)
    # Ф53-резерв: встроенная история заказана — её 1000 неприкосновенны,
    # ядро+доктрина обязаны влезть БЕЗ них (в бою агент истории сюда не
    # передаёт — она ездит отдельными сообщениями поверх, см. brain.py)
    reserve = config.HISTORY_BUDGET_TOKENS if history_text else 0
    if l0_tok > budget - reserve:
        raise ValueError(
            f"ядро+доктрина {l0_tok} ток не влезают в бюджет {budget} "
            f"(минус {reserve} на историю) — ЧП дома, чинить руками Ильи")
    if core:
        report.level_tokens["L0_core"] = c_tok
    report.level_tokens["L0_doctrine"] = d_tok
    blocks: list[str] = [l0]
    levels: list[str] = ["L0"]
    used = l0_tok

    # КРУГ 38 (аудит 364/365/368): бухгалтерия одна и резервы честны:
    #  - каждый блок считается ОЦЕНКОЙ ЦЕЛОГО блока + 1 ток на
    #    перевод-разделитель между блоками (прежде разделители не
    #    считались вовсе — пустые строки в промпте были бесплатны);
    #  - L1-L3 укладываются в остаток МИНУС резерв истории: геном и
    #    уроки больше не отбирают «неприкосновенные» 1000 у L4;
    #  - финал — дожим (ниже), а не ValueError на ровном месте.
    def _add(level: str, block: str) -> None:
        nonlocal used
        if not block:
            return
        used += config.token_estimate(block) + 1   # блок + разделитель
        blocks.append(block)
        levels.append(level)

    def _soft_left() -> int:
        """Потолок для L1-L3: бюджет минус занятое минус резерв L4."""
        return budget - used - reserve

    # L1: состояние (короткое; не влезло целиком — блока нет, честно)
    _add("L1_state", _fit_block("СОСТОЯНИЕ ДОМА", state_text, _soft_left(),
                                report, "L1_state"))

    # L2: геном — целиком правило, режем с конца
    _add("L2_genome", _fit_block("ПРАВИЛА ГЕНОМА", "", _soft_left(),
                                 report, "L2_genome",
                                 splittable_lines=["- " + r for r in genome_rules]))

    # L2.5: УРОКИ-ЗАКОНЫ (круг 20, Ф112) — ядерные правила журнала
    # уроков: «ошибка -> урок -> правило -> проверка» доезжает до
    # мозга в каждом ходе. Свой потолок (диета: правило — не трактат)
    # поверх остатка; законы резки — как у генома: ЦЕЛЫЕ правила, с
    # конца, никогда не разрезаем (полузакон опаснее отсутствия).
    # Пусто — блока нет вовсе (Ф77: заголовок без содержания — мусор).
    if lessons_rules:
        cap = min(_soft_left(), config.LESSONS_PROMPT_CAP_TOKENS)
        _add("L2_lessons",
             _fit_block("УРОКИ-ЗАКОНЫ — из ошибок дома, читаю до действия",
                        "", cap, report, "L2_lessons",
                        splittable_lines=["- " + r for r in lessons_rules]))

    # L3: RAG — целиком воспоминание, режем с конца (слабейшие внизу списка)
    _add("L3_rag", _fit_block("ПАМЯТЬ (RAG)", "", _soft_left(),
                              report, "L3_rag",
                              splittable_lines=["- " + m for m in (rag_memories or [])]))

    # L4: сжатая история Ф53 — свой лимит, иначе последняя.
    # K1 аудита: блок ВЫЧИСЛЯЛСЯ, считался в used и level_tokens — но не
    # ложился в parts. Отчёт говорил «история включена», а её не было.
    if history_text:
        # КРУГ 38 (аудит 365): резерв сработал — L1-L3 не трогали эти
        # 1000; потолок L4 — свой лимит или что осталось после L0.
        h_budget = min(config.HISTORY_BUDGET_TOKENS, budget - used)
        _add("L4_history", _fit_block("ИСТОРИЯ", history_text, h_budget,
                                      report, "L4_history"))

    prompt = "\n".join(b for b in blocks if b)
    report.prompt_tokens = config.token_estimate(prompt)
    # КРУГ 38 (аудит 367): финал — ДОЖИМ, а не крах. Накопленное
    # округление оценки (ceil по блокам) прежде поднимало
    # ValueError("баг сборки"), и агент трактовал его как ЧП дома —
    # законный ход отказывался отвечать из-за пары токенов. Режем
    # снизу вверх: L3 → L2 → L2.5 → L1; L0 и L4 не трогаем (ядро
    # нерушимо, история неприкосновенна). Не помогло — честный raise.
    if report.prompt_tokens > budget:
        for lvl in ("L3_rag", "L2_genome", "L2_lessons", "L1_state"):
            for i in range(len(blocks) - 1, 0, -1):
                if blocks[i] and levels[i] == lvl:
                    report.dropped.append(
                        "дожим сборки: %s снят (%d ток сверх бюджета)"
                        % (lvl, report.prompt_tokens - budget))
                    del blocks[i], levels[i]
                    prompt = "\n".join(b for b in blocks if b)
                    report.prompt_tokens = config.token_estimate(prompt)
                    if report.prompt_tokens <= budget:
                        return prompt, report
                    break
        if report.prompt_tokens > budget:
            raise ValueError(f"промпт {report.prompt_tokens} ток превысил бюджет {budget} — баг сборки")
    return prompt, report
