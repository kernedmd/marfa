# -*- coding: utf-8 -*-
import time, subprocess, sys, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS = ROOT / "data" / "ears_status.json"
LOG = ROOT / "logs" / "ears_watchdog.log"
EARS = ROOT / "sensors" / "ears.py"
# КРУГ 74 (баг 9): единый интерпретатор дома — venv. Bat раньше звал
# watchdog голым `python` (system), и тот плодил system‑уши рядом с
# venv‑слугами (двойники, разная среда). Теперь watchdog сам берёт venv.
_VENV_PY = ROOT / "venv" / "Scripts" / "python.exe"
PY = str(_VENV_PY) if _VENV_PY.exists() else sys.executable

LOG.parent.mkdir(parents=True, exist_ok=True)

def log(s):
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + s + "\n")
    except Exception:
        pass

def alive():
    try:
        return STATUS.exists() and (time.time() - STATUS.stat().st_mtime) < 90
    except Exception:
        return False

time.sleep(60)  # даём start_marfa.py время поднять уши
last_launch = 0.0

while True:
    try:
        if not alive() and (time.time() - last_launch) > 120:
            log("уши не живы — запускаю sensors/ears.py --service")
            flags = 0x08000000 if os.name == "nt" else 0
            subprocess.Popen(
                [PY, str(EARS), "--service"],
                cwd=str(ROOT),
                creationflags=flags,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            last_launch = time.time()
    except Exception as e:
        log("watchdog error: %s: %s" % (type(e).__name__, e))
    time.sleep(60)
