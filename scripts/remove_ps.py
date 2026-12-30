"""remove_ps.py - remove misplaced powershell block."""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PATH = Path(r"C:\Marfa\core\agent.py")
BACKUP = PATH.with_suffix(f".py.bak_{datetime.now():%Y%m%d_%H%M%S}")
shutil.copy2(PATH, BACKUP)
print(f"[1/3] Backup: {BACKUP}")

text = PATH.read_text(encoding="utf-8")

bad = (
    '        if name == "powershell":\n'
    '            from tools import powershell as _ps\n'
    '            _cmd = (args or {}).get("command", "")\n'
    '            return Reply(_ps.run(_cmd), "python", "powershell")\n'
    '\n'
)

n = text.count(bad)
print(f"[2/3] Found {n}")

if n == 0:
    print("[!] Not found")
    sys.exit(1)

text = text.replace(bad, '')
PATH.write_text(text, encoding="utf-8")
print("[3/3] Removed")

r = subprocess.run(
    [r"C:\Marfa\venv\Scripts\python.exe", "-m", "py_compile", str(PATH)],
    capture_output=True, text=True,
)
if r.returncode != 0:
    print("[!] Syntax broken:", r.stderr)
    shutil.copy2(BACKUP, PATH)
    sys.exit(1)
print("DONE.")