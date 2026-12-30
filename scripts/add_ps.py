"""add_ps.py - insert powershell handler into _act, before read_file."""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PATH = Path(r"C:\Marfa\core\agent.py")
BACKUP = PATH.with_suffix(f".py.bak_{datetime.now():%Y%m%d_%H%M%S}")
shutil.copy2(PATH, BACKUP)
print(f"[1/5] Backup: {BACKUP}")

lines = PATH.read_text(encoding="utf-8").splitlines(keepends=True)

# 1. find def _act
act_idx = -1
for i, line in enumerate(lines):
    if "def _act(self" in line:
        act_idx = i
        break
if act_idx < 0:
    print("[!] _act not found")
    sys.exit(1)
print(f"[2/5] _act at line {act_idx + 1}")

# 2. find first if name == "read_file" or "write_file" AFTER _act
insert_idx = -1
for i in range(act_idx + 1, min(act_idx + 1500, len(lines))):
    line = lines[i]
    if 'if name ==' in line and ('read_file' in line or 'write_file' in line):
        insert_idx = i
        break
if insert_idx < 0:
    print("[!] if name == read_file/write_file not found in _act")
    sys.exit(1)
print(f"[3/5] insert before line {insert_idx + 1}: {lines[insert_idx].rstrip()}")

# 3. build block
block = (
    '        if name == "powershell":\n'
    '            from tools import powershell as _ps\n'
    '            _cmd = (args or {}).get("command", "")\n'
    '            return Reply(_ps.run(_cmd), "python", "powershell")\n'
    '\n'
)

new_lines = lines[:insert_idx] + [block] + lines[insert_idx:]
PATH.write_text("".join(new_lines), encoding="utf-8")
print("[4/5] inserted")

# 4. py_compile
r = subprocess.run(
    [r"C:\Marfa\venv\Scripts\python.exe", "-m", "py_compile", str(PATH)],
    capture_output=True, text=True,
)
if r.returncode != 0:
    print("[!] SYNTAX BROKEN - rollback")
    print(r.stderr)
    shutil.copy2(BACKUP, PATH)
    sys.exit(1)
print("[5/5] DONE. Syntax OK.")
