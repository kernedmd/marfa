# -*- coding: utf-8 -*-
r"""
МАРФА — осмотр дома и мелкий ремонт запуска.

Положите файл в C:\Marfa, рядом со start_marfa.py, и запустите тем же
интерпретатором, которым стартует Марфа:

    py -3 C:\Marfa\marfa_repair.py

Если старт идёт через venv или конкретный питон, указанный в .bat, —
запустите этим самым питоном:

    C:\Marfa\.venv\Scripts\python.exe C:\Marfa\marfa_repair.py

Что делает:
  1) показывает, каким интерпретатором его запустили — сюда же ставятся пакеты;
  2) если requests отсутствует (из-за него падает start_marfa.py, строка 55) —
     ставит его именно в ЭТОТ интерпретатор;
  3) пробует поднять core/config и показывает, где проходит граница дома
     и молчит ли проверка К1 аудита-5; подсказывает, что чинить.

Что НЕ делает: ничего не переписывает в доме и не отключает аудит.

Коды выхода: 0 — порядок; 1 — requests поставить не удалось;
2 — core/config не поднимается (смотрите подсказку в выводе).
"""

import os
import sys
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LINE = "=" * 62


def step(msg):
    print("  " + msg)


def ensure_requests():
    try:
        import requests
        step(f"requests уже на месте ({requests.__version__}).")
        return True
    except ImportError:
        pass

    step("requests нет — ставлю его в этот интерпретатор…")
    cmd = [sys.executable, "-m", "pip", "install", "requests"]
    try:
        subprocess.check_call(cmd)
    except Exception as exc:
        step(f"Автоматически не вышло: {exc}")
        step("Выполните вручную:")
        print("      " + " ".join(cmd))
        return False
    try:
        import requests
        step(f"requests поставлен ({requests.__version__}).")
        return True
    except ImportError:
        step("Странно: пакет поставился, но не импортируется.")
        step("Проверьте, что pip и python из одной среды.")
        return False


def inspect_home():
    env_home = os.environ.get("MARFA_HOME", "")
    if env_home:
        step(f"MARFA_HOME из окружения: {env_home}")
    else:
        step("MARFA_HOME не задан — core/config возьмёт умолчание.")

    try:
        from core import config
    except Exception as exc:
        step(f"core/config НЕ поднимается: {type(exc).__name__}: {exc}")
        msg = str(exc)
        if "No module named" in msg and "core" in msg:
            step("Похоже, скрипт лежит не в C:\\Marfa — переложите его")
            step("рядом со start_marfa.py и запустите снова.")
        elif "системной папке" in msg or "К1" in msg:
            step("Это К1 аудита-5: проверяемый путь попадает в системную папку.")
            if env_home:
                step("MARFA_HOME задан — судя по всему, это тест-дом батареи в Temp.")
                step("Лечение: разрешить тест-домам жить в Temp — точечная правка")
                step("_resolve_home в core/config.py по флагу MARFA_TEST_HOME=1,")
                step("который батарея ставит рядом с MARFA_HOME. Либо перенести")
                step("тест-дом батареи из Temp в несистемную папку.")
            else:
                step("MARFA_HOME не задан — значит, само УМОЛЧАНИЕ дома сидит")
                step("в системной земле (например, в AppData). Перенесите умолчание")
                step("в core/config.py в несистемную папку, например C:\\Users\\<вы>\\Marfa.")
        return False

    home = getattr(config, "HOME_DIR", None)
    if home is not None:
        step(f"HOME_DIR = {home}")
    step("core/config поднялся, К1 молчит — граница дома в порядке.")
    return True


def main():
    print(LINE)
    print("МАРФА — осмотр дома и мелкий ремонт")
    print(LINE)
    step(f"Интерпретатор: {sys.executable}")
    step(f"Версия Python: {sys.version.split()[0]}")
    print(LINE)

    print("Шаг 1. Модуль requests (старт дома падает на нём)")
    if not ensure_requests():
        return 1
    print(LINE)

    print("Шаг 2. Граница дома (проверка К1 аудита-5)")
    if not inspect_home():
        return 2
    print(LINE)

    print("Итог: старт должен дышать. Дальше по ритуалу:")
    step("1) запустите Марфу как обычно (start_marfa.py);")
    step("2) прогоните батарею: ДО и ПОСЛЕ должны пройти зелёно;")
    step("3) если батарея опять падает на К1 — примените правку для тест-домов.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
