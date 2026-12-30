# -*- coding: utf-8 -*-
import sys, inspect, re
sys.path.insert(0, r"C:\Marfa")
from pathlib import Path

out = []
from core import agent, ctxvalve

out.append("===== Agent.handle =====")
out.append(inspect.getsource(agent.Agent.handle))

txt = Path(r"C:\Marfa\web\app.py").read_text(encoding="utf-8")
idx = txt.find('/api/chat')
start = txt.rfind("@app.route", 0, idx)
end = txt.find("@app.route", idx)
out.append("===== web/app.py /api/chat endpoint =====")
out.append(txt[start:end if end > 0 else start + 12000])

out.append("===== ctxvalve.turn_cap_chars =====")
out.append(inspect.getsource(ctxvalve.turn_cap_chars))
out.append("===== ctxvalve.truth_line =====")
out.append(inspect.getsource(ctxvalve.truth_line))
out.append("===== ctxvalve: функции с 'props' =====")
for name in dir(ctxvalve):
    fn = getattr(ctxvalve, name, None)
    if callable(fn) and hasattr(fn, "__code__"):
        try:
            src = inspect.getsource(fn)
        except Exception:
            continue
        if "props" in src:
            out.append("---- %s ----" % name)
            out.append(src)

Path(r"C:\Marfa\_diag14.txt").write_text("\n".join(out), encoding="utf-8")
print("DONE, строк:", len("\n".join(out).splitlines()))
