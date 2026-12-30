# -*- coding: utf-8 -*-
"""Поднимает слуг дома в НЕЗАВИСИМЫХ консолях (CREATE_NEW_CONSOLE) —
живут отдельно от сессии архитектора. Запускать после остановки старых."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = str(ROOT / "venv" / "Scripts" / "python.exe")
CREATE_NEW_CONSOLE = 0x00000010

CMDS = {
    "panel": [PY, "-m", "flask", "--app", "web.app", "run",
              "--host", "127.0.0.1", "--port", "5001"],
    "drive": [PY, "-m", "core.drive", "--service"],
    "scheduler": [PY, "core\\scheduler_worker.py"],
    "bridge": [PY, "sensors\\ear_bridge.py", "--service"],
}

import sys as _sys
_only = [a for a in _sys.argv[1:] if a in CMDS]
_names = _only or list(CMDS)
for _n in _names:
    subprocess.Popen(CMDS[_n], cwd=str(ROOT),
                     creationflags=CREATE_NEW_CONSOLE, close_fds=True)
print("spawned %s in independent consoles" % ", ".join(_names))
