"""fix_path_key.py - add file_path/file/filename/target to explicit path check."""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

FILE = Path(r"C:\Marfa\core\agent.py")
BACKUP = FILE.with_suffix(f".py.bak_{datetime.now():%Y%m%d_%H%M%S}")

shutil.copy2(FILE, BACKUP)
print(f"[1/3] Backup: {BACKUP}")

text = FILE.read_text(encoding="utf-8")

old = '        _path = str(_args.get("path", "")).lower()'

new = (
    '        _path = str(\n'
    '            _args.get("path")\n'
    '            or _args.get("file_path")\n'
    '            or _args.get("file")\n'
    '            or _args.get("filename")\n'
    '            or _args.get("target")\n'
    '            or ""\n'
    '        ).lower()'
)

if old not in text:
    print("[!] Line not found. Already patched?")
    sys.exit(1)

text = text.replace(old, new, 1)
FILE.write_text(text, encoding="utf-8")
print("[2/3] File written")

r = subprocess.run(
    [r"C:\Marfa\venv\Scripts\python.exe", "-m", "py_compile", str(FILE)],
    capture_output=True, text=True,
)
if r.returncode != 0:
    print("[!] Syntax broken:")
    print(r.stderr)
    shutil.copy2(BACKUP, FILE)
    print("[3/3] Rolled back.")
    sys.exit(1)

print("[3/3] Syntax OK. Patch applied.")