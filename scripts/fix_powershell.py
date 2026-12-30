




"""fix_powershell.py - register powershell in agent.py."""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PATH = Path(r"C:\Marfa\core\agent.py")
BACKUP = PATH.with_suffix(f".py.bak_{datetime.now():%Y%m%d_%H%M%S}")
shutil.copy2(PATH, BACKUP)
print(f"[1/4] Backup: {BACKUP}")

text = PATH.read_text(encoding="utf-8")

act_marker = 'def _act(self, action: dict) -> Reply:'
if act_marker not in text:
    print("[!] _act not found")
    sys.exit(1)
idx = text.index(act_marker)
after = text[idx:]
ds = after.find('"""')
de = after.find('"""', ds + 3) if ds >= 0 else -1
if de < 0:
    print("[!] docstring not closed")
    sys.exit(1)
insert_at = idx + de + 3

ps_block = '''
        if name == "powershell":
            from tools import powershell as _ps
            _cmd = (args or {}).get("command", "")
            return Reply(_ps.run(_cmd), "python", "powershell")
'''
text = text[:insert_at] + ps_block + text[insert_at:]
print("[2/4] handler inserted")

man_marker = 'def manifest_slim() -> str:'
if man_marker not in text:
    print("[!] manifest_slim not found")
else:
    midx = text.index(man_marker)
    mafter = text[midx:]
    lines = mafter.split('\n')
    offset = 0
    found = None
    for line in lines:
        if 'read_file' in line or 'write_file' in line:
            found = offset + len(line)
            break
        offset += len(line) + 1
    if found is None:
        print("[!] read_file/write_file not found")
    else:
        insert_at2 = midx + found
        man_line = '\n- powershell(command) - PowerShell (whitelist: Get-Process, Get-Service, Get-Content, Get-Date, Test-*; forbidden: Remove-Item, Start-Process, Invoke-*, mshta, certutil)'
        text = text[:insert_at2] + man_line + text[insert_at2:]
        print("[3/4] manifest inserted")

PATH.write_text(text, encoding="utf-8")
print("[4/4] written")

r = subprocess.run(
    [r"C:\Marfa\venv\Scripts\python.exe", "-m", "py_compile", str(PATH)],
    capture_output=True, text=True,
)
if r.returncode != 0:
    print("[!] Syntax broken:", r.stderr)
    shutil.copy2(BACKUP, PATH)
    sys.exit(1)
print("DONE.")
