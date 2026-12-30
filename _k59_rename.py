# -*- coding: utf-8 -*-
from pathlib import Path

p = Path(r"C:\Marfa\tests\test_k59_dialog_regression.py")
s = p.read_text(encoding="utf-8")
assert "тест-fb" in s, "на месте уже новая версия — проверь pytest"
s = s.replace("тест-fb", "k59-fb").replace("тест-фильтр", "k59-filter")
p.write_text(s, encoding="utf-8")
print("OK: имена сессий заменены")
