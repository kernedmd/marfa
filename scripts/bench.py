# -*- coding: utf-8 -*-
"""scripts/bench.py — Ф187 «ЗАМЕР»: CLI-обёртка над core/benchlog.py
(логика живёт в ядре — чат «замер» и кнопка читают один и тот же закон).

Режимы:
  python scripts\\bench.py            # прогон 10 промптов (~2 минуты)
  python scripts\\bench.py --quick    # 5 промптов — быстрая проверка
  python scripts\\bench.py --summary  # только показать последний прогон
"""
from __future__ import annotations

import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__)
                      .resolve().parents[1]))

from core import benchlog  # noqa: E402


def main() -> None:
    args = sys.argv[1:]
    if "--summary" in args:
        print(benchlog.render_last())
        return
    n = 5 if "--quick" in args else 10
    print("ЗАМЕР: %d промптов по %d ток (~%d минут на CPU)…"
          % (n, benchlog.BENCH_GEN_TOKENS,
             max(1, n * benchlog.BENCH_GEN_TOKENS // 60)))
    entry = benchlog.run(n=n)
    if entry["ok"] == 0:
        print("[x] ни один промпт не прошёл — сервер мозга спит?")
        for err in entry["errors"]:
            print("    · %s" % err)
        print("    Лечение: scripts\\92_brain_fix.bat, потом повтори замер.")
        return
    print("ГОТОВО: медиана %s ток/с · p95 %s ток/с · RAM %s%%"
          % (entry["median_tps"], entry["p95_tps"], entry["ram_pct"]))
    if entry["errors"]:
        print("честные спотыкания (%d):" % len(entry["errors"]))
        for err in entry["errors"]:
            print("    · %s" % err)
    print("Журнал: data\\bench_log.jsonl (сравнимо между прогонами).")
    print(benchlog.render_last())


if __name__ == "__main__":
    main()
