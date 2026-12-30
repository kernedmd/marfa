# -*- coding: utf-8 -*-
from pathlib import Path
import sys, urllib.request

root = Path(r"C:\Marfa")
p = root / "core" / "selfbuild.py"
s = p.read_text(encoding="utf-8")

if "def set_mode" not in s:
    savefn = "save_state"
    if "def save_state" not in s:
        if "def _save_state" in s:
            savefn = "_save_state"
        elif "def save(" in s:
            savefn = "save"

    extra = f'''


def set_mode(автоправка=True):
    """Круг 63/65: переключить режим самостройки (автоправка vs щадящий)."""
    try:
        st = load_state()
    except Exception:
        st = {{}}
    auto = bool(автоправка)
    st["автоправка"] = auto
    st["щадящий_режим"] = not auto
    try:
        {savefn}(st)
    except Exception:
        pass
    return auto
'''
    if "def log_event" not in s:
        extra += '''

def log_event(*a, **k):
    return None
'''
    s = s.rstrip() + extra
    p.write_text(s, encoding="utf-8")
    print("OK: set_mode добавлен, savefn=" + savefn)
else:
    print("OK: set_mode уже есть")

# перечитать модуль
if "core.selfbuild" in sys.modules:
    del sys.modules["core.selfbuild"]
from core import selfbuild as sb
print("set_mode:", hasattr(sb, "set_mode"))

if hasattr(sb, "set_mode"):
    try:
        print("set_mode(False) ->", sb.set_mode(False))
        print("set_mode(True)  ->", sb.set_mode(True))
        sb.set_mode(False)   # оставляем щадящий режим
        print("оставлен щадящий режим")
    except Exception as e:
        print("Ошибка set_mode:", e)

try:
    with urllib.request.urlopen("http://127.0.0.1:8083/health", timeout=3) as r:
        print("eyes 8083:", r.status)
except Exception as e:
    print("eyes 8083 недоступны:", e, "— перезапусти дом: python start_marfa.py")