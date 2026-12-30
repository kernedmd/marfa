# -*- coding: utf-8 -*-
from pathlib import Path

p = Path(r"core\agent.py")
s = p.read_text(encoding="utf-8")
orig = s

# --- Патч B: укол после провала (4455-4461) ---
old_nudge = '''                    nudge = ("\\n\\n[система: действие «%s» НЕ ВЫШЛО: %s. "
                             "Задача активна — провал не финал: "
                             "выбери ДРУГОЙ путь из своих "
                             "инструментов (уши чинит fix_ears — "
                             "прямо, без bat-файлов и без subprocess) "
                             "или честно назови блокер.]"
                             % (_k66_name, str(acted.text)[:200]))'''

new_nudge = '''                    nudge = ("\\n\\n[система: действие «%s» НЕ ВЫШЛО: %s. "
                             "Задача активна — провал не финал. "
                             "Если файл не найден — НЕ выдумывай путь: "
                             "реальные логи дома: logs\\\\brain_log.jsonl "
                             "(мозг), logs\\\\web_panel.log (панель), "
                             "logs\\\\hands_log.jsonl (руки), "
                             "logs\\\\guard_log.jsonl (страж). "
                             "Проверь logs\\\\ (dir/список) или позови filefind. "
                             "Выбери ДРУГОЙ путь из своих инструментов "
                             "или честно назови блокер.]"
                             % (_k66_name, str(acted.text)[:200]))'''

if old_nudge in s:
    s = s.replace(old_nudge, new_nudge, 1)
    print("OK: патч B (укол) применён")
else:
    print("!! патч B: блок укола НЕ НАЙДЕН — файл не тронут (проверь отступы)")

# --- Патч A: логи в _house_state ---
# Ищем функцию _house_state и её return, добавляем logs_note перед return
marker = '    return (\n        "Состояние дома на " + clock +'
if marker in s:
    # вставляем logs_note перед return
    logs_block = (
        '    logs_note = ("логи дома: logs\\\\brain_log.jsonl (мозг), "\n'
        '                 "logs\\\\web_panel.log (панель), "\n'
        '                 "logs\\\\hands_log.jsonl (руки), "\n'
        '                 "logs\\\\guard_log.jsonl (страж); "\n'
        '                 "файла marfa.log НЕТ")\n'
    )
    # добавляем logs_note в конец итоговой строки: ищем " + pulse_note"
    tail_old = 'watch_note + pulse_note\n    )'
    tail_new = 'watch_note + pulse_note + "; " + logs_note\n    )'
    if tail_old in s:
        s = s.replace(tail_old, tail_new, 1)
        # вставляем logs_note перед return (
        s = s.replace(marker, logs_block + marker, 1)
        print("OK: патч A (логи в _house_state) применён")
    else:
        print("!! патч A: хвост 'watch_note + pulse_note' НЕ НАЙДЕН — файл не тронут")
else:
    print("!! патч A: маркер return _house_state НЕ НАЙДЕН — файл не тронут")

if s != orig:
    p.with_suffix(".py.bak4").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("Файл записан, бэкап: core\\agent.py.bak4")
else:
    print("Файл НЕ изменён")