# -*- coding: utf-8 -*-
import sys, inspect
sys.path.insert(0, r"C:\Marfa")
from pathlib import Path

out = []
import web.app as webapp
for rule in webapp.app.url_map.iter_rules():
    if "chat" in rule.rule:
        fn = webapp.app.view_functions[rule.endpoint]
        out.append("===== %s -> %s =====" % (rule.rule, fn.__name__))
        out.append(inspect.getsource(fn))

from core import agent, tasks
out.append("===== Agent._dispatch =====")
out.append(inspect.getsource(agent.Agent._dispatch))

out.append("===== tasks.start =====")
out.append(inspect.getsource(tasks.start))
out.append("===== tasks: функции с 'прогресс' =====")
for name in dir(tasks):
    fn = getattr(tasks, name, None)
    if callable(fn) and hasattr(fn, "__code__"):
        try:
            src = inspect.getsource(fn)
        except Exception:
            continue
        if "прогресс" in src or "живой диалог" in src:
            out.append("---- %s ----" % name)
            out.append(src)

from core import config
out.append("===== config: мозг/сеть =====")
for ln in Path(r"C:\Marfa\core\config.py").read_text(encoding="utf-8").splitlines():
    if "BRAIN_URL" in ln or "PROBE_TIMEOUT" in ln:
        out.append(ln)

import importlib
for mod_name in ("memory", "mem", "greet"):
    try:
        m = importlib.import_module("core." + mod_name)
    except Exception:
        continue
    if hasattr(m, "Memory"):
        out.append("===== Memory (core.%s) =====" % mod_name)
        out.append(inspect.getsource(m.Memory.remember))
        out.append(inspect.getsource(m.Memory.recent))
        break

# как тесты поднимают клиента и фейковый сервер
out.append("===== tests/conftest.py (первые 120 строк) =====")
ct = Path(r"C:\Marfa\tests\conftest.py")
if ct.exists():
    out.append("\n".join(ct.read_text(encoding="utf-8").splitlines()[:120]))
out.append("===== _client из test_dialog_k58 =====")
tk = Path(r"C:\Marfa\tests\test_dialog_k58.py").read_text(encoding="utf-8")
i = tk.find("def _client")
out.append(tk[i:i+1200] if i >= 0 else "(не найдено)")

Path(r"C:\Marfa\_diag15.txt").write_text("\n".join(out), encoding="utf-8")
print("DONE, строк:", len("\n".join(out).splitlines()))
