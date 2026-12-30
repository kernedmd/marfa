# -*- coding: utf-8 -*-
from pathlib import Path
import ast

p = Path(r"C:\Marfa\core\selfbuild.py")
s = p.read_text(encoding="utf-8")
orig = s

anchor = "def log_event(event, goal=\"\", detail=\"\", result=\"\", logs_dir=None):"
lock_block = ("import threading as _threading\n"
              "_log_lock = _threading.Lock()\n\n")
if "_log_lock" in s:
    print("OK: блокировка уже стоит")
elif anchor in s:
    s = s.replace(anchor, lock_block + anchor, 1)
    print("OK: _log_lock добавлен")
else:
    print("!! якорь def log_event не найден")

old = ('    with open(p, "a", encoding="utf-8") as f:\n'
       '        f.write(json.dumps(rec, ensure_ascii=False) + "\\n")')
new = ('    with _log_lock:\n'
       '        with open(p, "a", encoding="utf-8") as f:\n'
       '            f.write(json.dumps(rec, ensure_ascii=False) + "\\n")')
if old in s:
    s = s.replace(old, new, 1)
    print("OK: запись в log_event под замком")
elif "    with _log_lock:" in s:
    print("OK: log_event уже под замком")
else:
    print("!! шаблон записи не найден")

if s != orig:
    ast.parse(s)
    p.with_suffix(".py.bak12").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("selfbuild.py записан, бэкап selfbuild.py.bak12")

print("DONE")
