# -*- coding: utf-8 -*-
import sys
from pathlib import Path

P = Path(r"C:\Marfa\start_marfa.py")
src = P.read_text(encoding="utf-8")

if "sched_cmd" in src:
    print("sched_cmd already present - exit")
    sys.exit(1)

BLOCK = "\n".join([
    "    # -- 7th servant: scheduler as process (K75).",
    "    # flow died 01:52 on house restart; process+status file survives restarts.",
    "    def _sched_alive():",
    "        p = HOME / 'data' / 'scheduler_status.json'",
    "        try:",
    "            import time as _t",
    "            return (_t.time() - p.stat().st_mtime) <= 120",
    "        except OSError:",
    "            return False",
    "",
    "    sched_cmd = (cfg.get('sched_cmd') or",
    "                 'venv\\Scripts\\python.exe core\\scheduler_worker.py').strip()",
    "    if _sched_alive():",
    "        print('scheduler: alive - not touching')",
    "        skipped.append('scheduler')",
    "    else:",
    "        print('scheduler: spawning servant...')",
    "        _spawn(sched_cmd)",
    "        started.append('scheduler')",
    "",
])

ANCHOR = "    _start_warmup()"
n = src.count(ANCHOR)
if n != 1:
    print("anchor count = %d - file untouched" % n)
    sys.exit(2)

P.write_text(src.replace(ANCHOR, BLOCK + ANCHOR), encoding="utf-8")
print("patch applied: scheduler block inserted before warmup")
