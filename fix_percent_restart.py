# -*- coding: utf-8 -*-
# fix_percent_restart.py — микролекарство круга 67 (запустить ДО ремонта)
#
# Болезнь: в _слуги_пиды powershell-маска 'python%' попадает в %-шаблон Питона.
#          Питон, парся шаблон, требует после % букву-спецификатор (s, d, f...),
#          видит кавычку и умирает: ValueError: unsupported format character
#          Фаза ПЕРЕЗАПУСК падала на первом же вдохе — в кругах 65 и 66.
# Лечение: 'python%%' -> 'python%%'   (%% внутри %-шаблона = буквальный %)
# Музей:   перед правкой рядом кладётся копия <файл>.bak_процент
# Запуск:  cd C:\Marfa
#          python fix_percent_restart.py            (лечит все marfa_repair_*.py)
#          python fix_percent_restart.py имя.py     (можно добавить имена руками)

import glob
import sys

try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

БОЛЕЗНЬ   = "like 'python%'"
ЛЕКАРСТВО = "like 'python%%'"

цели = sorted(set(glob.glob("marfa_repair_*.py"))
              | set(a for a in sys.argv[1:] if a.endswith(".py")))

вылечено, чисто, нечитаемо = [], [], []

for путь in цели:
    текст, кодировка = None, None
    for кодировка in ("utf-8", "cp1251"):
        try:
            with open(путь, encoding=кодировка, newline="") as р:
                текст = р.read()
            break
        except UnicodeDecodeError:
            текст = None
    if текст is None:
        нечитаемо.append(путь)
        continue
    if ЛЕКАРСТВО in текст or БОЛЕЗНЬ not in текст:
        чисто.append(путь)      # уже лечен, либо перезапуск устроен иначе
        continue
    with open(путь + ".bak_процент", "w", encoding=кодировка, newline="") as б:
        б.write(текст)          # музей: копия до лекарства
    with open(путь, "w", encoding=кодировка, newline="") as р:
        р.write(текст.replace(БОЛЕЗНЬ, ЛЕКАРСТВО))
    вылечено.append(путь)

print()
print("ВЫЛЕЧЕНЫ :", ", ".join(вылечено) if вылечено else "—")
print("ЧИСТЫЕ   :", ", ".join(чисто) if чисто else "—")
print("НЕЧИТАЕМЫ:", ", ".join(нечитаемо) if нечитаемо else "—")
print()
if вылечено:
    print("Дальше: запусти круг 67 (его скрипт ремонта)")
    print("и доведи взглядом: фаза ПЕРЕЗАПУСК должна дойти до OK,")
    print("скрипт — дожить до фазы «урок».")
else:
    print("Царапины не найдено: круг 67 либо уже чист,")
    print("либо перезапуск у него устроен иначе.")
    print("Если имя 67-го не подходит под marfa_repair_*.py —")
    print("запусти так: python fix_percent_restart.py <имя_67.py>")
