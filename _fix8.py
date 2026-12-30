# -*- coding: utf-8 -*-
import subprocess, urllib.request, time, inspect
from pathlib import Path

ROOT = Path(r"C:\Marfa")

print("=== 1. KILL HUNG 8085 ===")
try:
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore", encoding="cp866")
    for line in out.splitlines():
        if ":8085" in line:
            print(line.strip())
            pid = line.split()[-1]
            if pid.isdigit() and pid != "0":
                print("kill pid", pid)
                subprocess.call(["taskkill", "/F", "/PID", pid])
except Exception as e:
    print("netstat err:", e)

for f in ("start_marfa.json", "data/start_marfa.json", "scripts/start_marfa.json"):
    p = ROOT / f
    if p.exists():
        print("FOUND", p)
        print(p.read_text(encoding="utf-8", errors="ignore")[:2000])

rs = ROOT / "core" / "customtools" / "restart_service.py"
if rs.exists():
    print("=== restart_service.py ===")
    print(rs.read_text(encoding="utf-8", errors="ignore"))

try:
    from core import repair
    print("=== _ask_coder ===")
    print(inspect.getsource(repair._ask_coder))
except Exception as e:
    print("repair err:", e)

# --- Вживить автоподъём в _ask_coder, если его нет ---
rp = ROOT / "core" / "repair.py"
src = rp.read_text(encoding="utf-8")
if "_ensure_coder" not in src:
    helper = '''

def _ensure_coder():
    """Поднять слугу-кодера (8085) по требованию, чтобы не держать 7B в 6GB VRAM."""
    import urllib.request, time
    from core import config
    url = "http://127.0.0.1:%d/health" % int(getattr(config, "PORT_CODER", 8085))
    try:
        urllib.request.urlopen(url, timeout=2).read()
        return True
    except Exception:
        pass
    try:
        from core.customtools import restart_service as rs
        for fn in ("restart", "run", "handle", "execute", "main", "restart_service"):
            f = getattr(rs, fn, None)
            if callable(f):
                try:
                    f("coder")
                except Exception:
                    pass
                break
    except Exception:
        pass
    for _ in range(60):
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return True
        except Exception:
            time.sleep(2)
    return False
'''
    src = src.rstrip() + helper
    # вставить вызов в начало _ask_coder
    marker = "def _ask_coder("
    i = src.find(marker)
    if i != -1:
        j = src.find(":\n", i)
        if j != -1:
            # найти отступ следующей строки
            k = j + 2
            line_end = src.find("\n", k)
            line = src[k:line_end] if line_end != -1 else ""
            indent = ""
            for ch in line:
                if ch in " \t":
                    indent += ch
                else:
                    break
            if not indent:
                indent = "    "
            src = src[:j+2] + indent + "_ensure_coder()\n" + src[j+2:]
    rp.with_suffix(".py.bak8").write_text(rp.read_text(encoding="utf-8"), encoding="utf-8")
    rp.write_text(src, encoding="utf-8")
    print("OK: _ensure_coder вживлён в repair.py (бэкап repair.py.bak8)")
else:
    print("OK: _ensure_coder уже есть")

print("=== DONE ===")