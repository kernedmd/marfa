# -*- coding: utf-8 -*-
import ast, urllib.request
from pathlib import Path

ROOT = Path(r"C:\Marfa")
ok = True

def check(name, cond, detail=""):
    global ok
    status = "OK" if cond else "FAIL"
    if not cond:
        ok = False
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))

print("=== 1. СИНТАКСИС ФАЙЛОВ ===")
for rel in ("core/identity.py", "core/agent.py", "web/app.py",
            "core/repair.py", "core/selfbuild.py",
            "scripts/ears_watchdog.py"):
    p = ROOT / rel
    if p.exists():
        try:
            ast.parse(p.read_text(encoding="utf-8-sig", errors="ignore"))
            check("syntax " + rel, True)
        except Exception as e:
            check("syntax " + rel, False, str(e))
    else:
        check("exists " + rel, False, "нет файла")

print("\n=== 2. ЯДРО И TOOLS ===")
from core import identity
check("TOOLS все пары (len=2)", all(isinstance(t, tuple) and len(t) == 2 for t in identity.TOOLS),
      f"len={len(identity.TOOLS)}")

print("\n=== 3. ДИСПЕТЧЕР / РЕФЛЕКСЫ ===")
from core.agent import Agent
a = Agent()
r = a._fast("что было последним, о чём ты думала перед перезапуском?")
check("diaryday не перехватывает 'что было последним...'", r is None,
      "" if r is None else f"перехватил: {r.text[:60]}")
from core import agent as ag
check("_house_state содержит brain_log.jsonl", "brain_log.jsonl" in ag._house_state())
src_ag = (ROOT / "core/agent.py").read_text(encoding="utf-8", errors="ignore")
check("укол 'НЕ выдумывай путь' в agent.py", "НЕ выдумывай путь" in src_ag)
check("фоллбэк различает unpack", "too many values to unpack" in src_ag)

print("\n=== 4. WEB.APP / БУХГАЛТЕР / GUARD ===")
from web.app import _k68_accountant
trimmed = _k68_accountant([{"role": "user", "content": "x" * 5000}])
check("_k68_accountant режет 5000 -> <=1600", len(trimmed[0]["content"]) <= 1600,
      f"len={len(trimmed[0]['content'])}")
src_app = (ROOT / "web/app.py").read_text(encoding="utf-8", errors="ignore")
check("guard: fallback не судится", 'getattr(reply, "source", "") != "fallback"' in src_app)
check("history_texts фильтрует 'не разобрала дату'", "не разобрала дату" in src_app)

print("\n=== 5. САМОСТРОЙКА ===")
from core import selfbuild as sb
check("set_mode вживлён", hasattr(sb, "set_mode"))
try:
    cur = sb.set_mode(False)
    st = sb.load_state()
    check("set_mode(False) -> щадящий", st.get("щадящий_режим") is True and st.get("автоправка") is False,
          f"автоправка={st.get('автоправка')}, щадящий={st.get('щадящий_режим')}")
except Exception as e:
    check("set_mode работает", False, str(e))

print("\n=== 6. КОДЕР (ленивый подъём) ===")
from core import repair
check("_ensure_coder есть", hasattr(repair, "_ensure_coder"))
check("_ask_coder есть", hasattr(repair, "_ask_coder"))
check("ROOT-бага нет в repair.py", "ROOT / " not in (ROOT / "core/repair.py").read_text(encoding="utf-8", errors="ignore"))

try:
    coder_up = urllib.request.urlopen("http://127.0.0.1:8085/health", timeout=1).status == 200
except Exception:
    coder_up = False
print("   (инфо) кодер 8085 сейчас:", "жив" if coder_up else "выключен (норма для 6ГБ VRAM — поднимется по _ask_coder)")

print("\n=== 7. ГЛАЗА 8083 ===")
try:
    eyes_up = urllib.request.urlopen("http://127.0.0.1:8083/health", timeout=2).status == 200
except Exception:
    eyes_up = False
check("глаза 8083 отвечают 200", eyes_up)

print("\n=== 8. УШИ И СТОРОЖ ===")
try:
    diag = identity.ears_diagnosis()
    check("уши живы", ("жив" in diag.lower() or "ok" in diag.lower()), diag[:100])
except Exception as e:
    check("уши диагноз", False, str(e))
check("scripts/ears_watchdog.py создан", (ROOT / "scripts/ears_watchdog.py").exists())
check("Старт_Марфа_с_сторожем.bat создан", (ROOT / "Старт_Марфа_с_сторожем.bat").exists())

print("\n=== 9. БЭКАПЫ ===")
for rel in ("core/identity.py.bak", "core/agent.py.bak5", "web/app.py.bak5",
            "core/repair.py.bak9"):
    check("бэкап " + rel, (ROOT / rel).exists())

print("\n=== ИТОГ ===")
print("ALL OK" if ok else "ЕСТЬ FAIL — смотри строки выше")