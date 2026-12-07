"""fix_procedure.py — ослабляет процедурный блок для явных приказов.
Точная замена: блок 3395-3410 в agent.py.
"""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PATH = Path(r"C:\Marfa\core\agent.py")
BACKUP = PATH.with_suffix(f".py.bak_{datetime.now():%Y%m%d_%H%M%S}")

shutil.copy2(PATH, BACKUP)
print(f"[1/4] Бэкап: {BACKUP}")

text = PATH.read_text(encoding="utf-8")

old_block = '''        if tool in procedure.GATED_TOOLS:
            try:
                proc = procedure.load()
                if proc:
                    missing = procedure.unconfirmed_steps(
                        action, procedure.steps(proc))
                    if missing:
                        _lesson("процедура-стоп",
                                "%s: не подтверждено шагов: %d (%s)"
                                % (tool, len(missing),
                                   "; ".join(missing)[:160]))
                        return Reply(procedure.stop_text(missing),
                                     "python", "procedure_stop")
            except Exception as e:
                _lesson("орган-упал", "процедура: %s: %s"
                        % (type(e).__name__, e))'''

if old_block not in text:
    print("[!] Блок не найден. Файл не изменён.")
    sys.exit(1)

print("[2/4] Блок найден")

new_block = '''        # ИСКЛЮЧЕНИЕ (день-7): явный приказ Создателя писать файл —
        # не блокировать. Процедура нужна для САМОСТОЯТЕЛЬНЫХ действий
        # Марфы, а не когда Илья прямо говорит «запиши в файл».
        _EXPLICIT_WRITE = (
            "запиши в файл", "запиши в c", "запиши в data",
            "запиши в journal", "запиши в musings", "создай файл",
            "перезапиши", "сохрани в файл", "добавь в файл",
            "обнови файл", "запиши в буфер", "создай инструмент",
        )
        _explicit = any(w in user_text.lower() for w in _EXPLICIT_WRITE)
        if tool in procedure.GATED_TOOLS and not _explicit:
            try:
                proc = procedure.load()
                if proc:
                    missing = procedure.unconfirmed_steps(
                        action, procedure.steps(proc))
                    if missing:
                        _lesson("процедура-стоп",
                                "%s: не подтверждено шагов: %d (%s)"
                                % (tool, len(missing),
                                   "; ".join(missing)[:160]))
                        return Reply(procedure.stop_text(missing),
                                     "python", "procedure_stop")
            except Exception as e:
                _lesson("орган-упал", "процедура: %s: %s"
                        % (type(e).__name__, e))'''

new_text = text.replace(old_block, new_block, 1)
if new_text == text:
    print("[!] Замена не сработала (не изменилось).")
    sys.exit(1)

PATH.write_text(new_text, encoding="utf-8")
print("[3/4] Файл записан (UTF-8)")

r = subprocess.run(
    [r"C:\Marfa\venv\Scripts\python.exe", "-m", "py_compile", str(PATH)],
    capture_output=True, text=True,
)
if r.returncode != 0:
    print("[!] Синтаксис сломан:")
    print(r.stderr)
    shutil.copy2(BACKUP, PATH)
    print("[4/4] Откат выполнен.")
    sys.exit(1)

print("[4/4] Синтаксис OK. Патч применён.")
print(f"Бэкап: {BACKUP}")