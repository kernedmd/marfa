# -*- coding: utf-8 -*-
from pathlib import Path

p = Path(r"core\agent.py")
s = p.read_text(encoding="utf-8")

old = '''        except ValueError as e:
            import traceback; traceback.print_exc()
            # Закон контекста (H8 раунда 2): ядро+доктрина не влезают в
            # бюджет — это ЗАКОН дома, а не сбой сенсора. Доктрина нерушима:
            # отвечать без неё мозг не будет, честный отказ + зов архитектору
            _lesson("контекст-чп", str(e))
            return Reply("промпт не влез в закон дома (%d ток) — скажи "
                         "архитектору, вот что вышло: %s"
                         % (config.PROMPT_BUDGET_TOKENS, e), "fallback", None)'''

new = '''        except ValueError as e:
            import traceback; traceback.print_exc()
            msg = str(e)
            if "too many values to unpack" in msg or "not enough values" in msg:
                # это не закон контекста, а сбой распаковки — не врём про бюджет
                _lesson("промпт-сбой", "%s: %s" % (type(e).__name__, msg))
                return Reply("сбой сборки промпта: %s: %s — скажи архитектору"
                             % (type(e).__name__, msg), "fallback", None)
            # Закон контекста (H8 раунда 2): ядро+доктрина не влезают в
            # бюджет — это ЗАКОН дома, а не сбой сенсора. Доктрина нерушима:
            # отвечать без неё мозг не будет, честный отказ + зов архитектору
            _lesson("контекст-чп", msg)
            return Reply("промпт не влез в закон дома (%d ток) — скажи "
                         "архитектору, вот что вышло: %s"
                         % (config.PROMPT_BUDGET_TOKENS, e), "fallback", None)'''

if old not in s:
    print("НЕ НАЙДЕНО — файл не тронут")
else:
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("OK: блок заменён")