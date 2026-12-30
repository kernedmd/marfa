# -*- coding: utf-8 -*-
import sys, inspect, re
sys.path.insert(0, r"C:\Marfa")
from pathlib import Path

out = []
from core import agent
import web.app as webapp
from core import tasks  # noqa

txt = Path(r"C:\Marfa\web\app.py").read_text(encoding="utf-8")

def section(title, needle, span):
    for m in re.finditer(re.escape(needle), txt):
        out.append("===== %s (@ %d) =====" % (title, m.start()))
        out.append(txt[max(0, m.start() - 500):m.start() + span])
        break

section("/api/chat (оригинал + G73)", "_g73_старый", 9000)
section("маркер ОТВЕТ-НА", "ОТВЕТ-НА", 1500)

a_src = Path(r"C:\Marfa\core\agent.py").read_text(encoding="utf-8")
out.append("===== agent.py: строки с camera =====")
for i, ln in enumerate(a_src.splitlines(), 1):
    if "camera" in ln:
        out.append("%4d: %s" % (i, ln.rstrip()))
out.append("===== agent.py: строки с ОТВЕТ-НА =====")
for i, ln in enumerate(a_src.splitlines(), 1):
    if "ОТВЕТ-НА" in ln:
        out.append("%4d: %s" % (i, ln.rstrip()))
out.append("===== _action_is_empty =====")
out.append(inspect.getsource(agent._action_is_empty))

from core import memory
for nm in ("_now", "_ts"):
    fn = getattr(memory, nm, None)
    if fn is None:
        out.append("===== memory.%s: НЕТ на уровне модуля =====" % nm)
    else:
        out.append("===== memory.%s =====" % nm)
        out.append(inspect.getsource(fn))

db = Path(r"C:\Marfa\core\dialog_bridge.py")
if db.exists():
    out.append("===== core/dialog_bridge.py (целиком) =====")
    out.append(db.read_text(encoding="utf-8"))

Path(r"C:\Marfa\_diag16.txt").write_text("\n".join(out), encoding="utf-8")
print("DONE, строк:", len("\n".join(out).splitlines()))
